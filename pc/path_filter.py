"""PC-only, millimetre-space simplification and bounded circular corner fillets.

    Output is still line commands. This cannot blend firmware stop/start speed.
"""
import math
import numpy as np

DEFAULTS=dict(enabled=True,tolerance_mm=.25,radius_mm=1.0,min_segment_mm=1.0)


def settings(value=None):
    result=dict(DEFAULTS)
    if value is not None:
        if not isinstance(value,dict):raise ValueError('Yol filtresi ayarları geçersiz.')
        result.update({k:value[k] for k in DEFAULTS if k in value})
    if type(result['enabled']) is not bool:raise ValueError('Yol filtresi açık/kapalı olmalı.')
    for key in ('tolerance_mm','radius_mm','min_segment_mm'):
        v=result[key]
        if isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) or v<=0:
            raise ValueError('Yol filtresi ölçüleri pozitif ve sonlu olmalı.')
    return result


def distance(a,b):return math.hypot(a[0]-b[0],a[1]-b[1])


def segment_distance(p,a,b):
    dx,dy=b[0]-a[0],b[1]-a[1]
    norm=dx*dx+dy*dy
    t=max(0.,min(1.,((p[0]-a[0])*dx+(p[1]-a[1])*dy)/norm)) if norm else 0.
    return math.hypot(p[0]-a[0]-t*dx,p[1]-a[1]-t*dy)


def simplify_indices(points,tolerance):
    data=np.asarray(points,dtype=float);n=len(data)
    keep={0,n-1};work=0
    # Ordinary RDP erases a collinear out-and-back stroke completely. Detect
    # salient reversals over an arc-length window and pin them first.
    prefix=np.r_[0.,np.cumsum(np.linalg.norm(np.diff(data,axis=0),axis=1))]
    window=max(tolerance*2,1e-8)
    left=np.clip(np.searchsorted(prefix,prefix-window,side='right')-1,0,n-1)
    right=np.clip(np.searchsorted(prefix,prefix+window),0,n-1)
    u=data-data[left];v=data[right]-data
    lu=np.linalg.norm(u,axis=1);lv=np.linalg.norm(v,axis=1)
    cosine=np.sum(u*v,axis=1)/np.maximum(lu*lv,1e-30)
    candidates=np.flatnonzero((cosine<-.866)&(np.minimum(lu,lv)>tolerance*.5))
    if len(candidates):
        incoming_dot=np.sum(u[candidates[:-1]]*u[candidates[1:]],axis=1)
        splits=(np.diff(candidates)>1)|(incoming_dot<0)
        groups=np.split(candidates,np.flatnonzero(splits)+1)
        for group in groups:keep.add(int(group[np.argmax(np.minimum(lu,lv)[group])]))
    anchors=sorted(keep);stack=list(zip(anchors,anchors[1:]))
    while stack:
        a,b=stack.pop()
        if b-a<2:continue
        work+=b-a-1
        if work>250000:
            # Preserve difficult detail instead of monopolising the heartbeat UI.
            keep.update(range(a+1,b));continue
        delta=data[b]-data[a];norm=float(delta@delta);relative=data[a+1:b]-data[a]
        projection=np.clip(relative@delta/norm,0,1) if norm else np.zeros(b-a-1)
        errors=np.linalg.norm(relative-projection[:,None]*delta,axis=1)
        maximum=float(errors.max());candidates=np.flatnonzero(errors>=maximum-1e-12)
        index=a+1+int(candidates[len(candidates)//2])
        if maximum>tolerance:
            keep.add(index);stack.extend(((a,index),(index,b)))
    return sorted(keep)


def smooth_path(points,options=None):
    options=settings(options)
    source=[]
    for point in points:
        if len(point)!=2 or not all(isinstance(v,(float,int)) and not isinstance(v,bool) and math.isfinite(v) for v in point):
            raise ValueError('Yol noktaları sonlu XY olmalı.')
        p=tuple(point)
        if not source or distance(source[-1],p)>1e-9:source.append(p)
    if len(source)<2:raise ValueError('Yol için en az iki farklı nokta gerekli.')
    if not options['enabled'] or len(source)<3:return source
    tolerance=options['tolerance_mm'];target=options['min_segment_mm']
    # Budget: 40% source simplification, 40% corner gap, 10% arc chords,
    # 10% final simplification. Never accumulate greedy deletion errors.
    indices=simplify_indices(source,tolerance*.4)
    if len(indices)==2 and distance(source[0],source[-1])<1e-9:return source
    cleaned=[]
    for index in indices:
        if not cleaned or distance(source[cleaned[-1]],source[index])>1e-9:cleaned.append(index)
    indices=cleaned
    simplified=[source[i] for i in indices]
    result=[simplified[0]]
    for i in range(1,len(simplified)-1):
        a,p,b=simplified[i-1:i+2]
        incoming,outgoing=distance(a,p),distance(p,b)
        u=((p[0]-a[0])/incoming,(p[1]-a[1])/incoming)
        v=((b[0]-p[0])/outgoing,(b[1]-p[1])/outgoing)
        dot=max(-1.,min(1.,u[0]*v[0]+u[1]*v[1]))
        turn=math.acos(dot);cross=u[0]*v[1]-u[1]*v[0]
        original_index=indices[i]
        tiny_neighbours=min(distance(source[original_index-1],p),distance(p,source[original_index+1]))<target*2
        # Keep purposeful coarse corners, reversals and already gentle curves.
        if not tiny_neighbours or turn<math.radians(25) or turn>math.radians(165) or abs(cross)<1e-8:
            result.append(p);continue
        tangent=math.tan(turn/2)
        # Vertex-to-arc gap r*(sec(turn/2)-1) is bounded to half the budget.
        radius=min(options['radius_mm'],incoming*.40/tangent,outgoing*.40/tangent,
                   (tolerance*.4)/(1/math.cos(turn/2)-1))
        trim=radius*tangent
        if trim<1e-7:result.append(p);continue
        start=(p[0]-u[0]*trim,p[1]-u[1]*trim)
        end=(p[0]+v[0]*trim,p[1]+v[1]*trim)
        sign=1 if cross>0 else -1
        center=(start[0]-u[1]*sign*radius,start[1]+u[0]*sign*radius)
        angle=math.atan2(start[1]-center[1],start[0]-center[0])
        # Only enough chords to meet the same geometric tolerance. A target
        # length is a goal, not permission to erase a legitimate small feature.
        sagitta=min(tolerance*.1,radius)
        chord_angle=2*math.acos(max(-1.,min(1.,1-sagitta/radius)))
        count=max(1,math.ceil(turn/max(1e-6,chord_angle)))
        result.append(start)
        for j in range(1,count):
            theta=angle+sign*turn*j/count
            result.append((center[0]+radius*math.cos(theta),center[1]+radius*math.sin(theta)))
        result.append(end)
    result.append(simplified[-1])
    final=simplify_indices(result,tolerance*.1)
    if not (len(final)==2 and distance(result[0],result[-1])<1e-9):
        result=[result[i] for i in final]
    # Exact endpoints and bounding box are preserved, including closed strokes.
    lo=[min(p[k] for p in source) for k in (0,1)];hi=[max(p[k] for p in source) for k in (0,1)]
    result=[tuple(max(lo[k],min(hi[k],p[k])) for k in (0,1)) for p in result]
    result[0],result[-1]=source[0],source[-1]
    return [p for i,p in enumerate(result) if i==0 or distance(p,result[i-1])>1e-9]
