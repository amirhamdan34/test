"""Classical OpenCV page/button/pattern recognition for the supplied real frames."""
import json
from pathlib import Path
import cv2
import numpy as np
from PIL import Image
from screen_reference import ScreenReferences
from auto_vision import screen_crop
from screen_geometry import bright_candidates, notch_line, valid_footprint, inside_fixture, screen_in_fixture

BUTTON_STAGES = ('buttons_power','buttons_volume','buttons_back','buttons_forward')
CAPTURE_STAGES = ('camera_rear','camera_front','camera_front_busy')


def gray_image(rgb):
    gray = cv2.cvtColor(rgb,cv2.COLOR_RGB2GRAY)
    return cv2.GaussianBlur(gray,(3,3),0)


def ncc(a,b):
    if min(a.shape)<3 or min(b.shape)<3 or np.std(b)<1:
        return 0.
    # Allow a small translation from camera crop/rounded edges.
    pad=8
    search=cv2.copyMakeBorder(a,pad,pad,pad,pad,cv2.BORDER_REPLICATE)
    return float(cv2.matchTemplate(search,b,cv2.TM_CCOEFF_NORMED).max())


class SystemVision(ScreenReferences):
    def __init__(self,folder):
        self.manifest=json.loads((Path(folder)/'manifest.json').read_text())
        self.images={s:np.array(Image.open(Path(folder)/r['screen']).convert('RGB')) for s,r in self.manifest.items()}
        self.size=(369,800)
        self.orb=cv2.ORB_create(nfeatures=2500,fastThreshold=10)
        self.matcher=cv2.BFMatcher(cv2.NORM_HAMMING)
        self.templates={s:gray_image(rgb) for s,rgb in self.images.items()}
        self.prepared_templates={s:self.prepare_gray(g) for s,g in self.templates.items()}
        self.last_detection=dict(stage='unknown',score=0.)
        self.proximity_hand=self.templates['proximity'][94:237,202:308].copy()

    def feature_mask(self,image):
        h,w=image.shape[:2];mask=np.full((h,w),255,np.uint8)
        mask[:round(h*.07)]=0
        mask[:,round(w*.15):round(w*.33)]=0
        mask[round(h*.43):round(h*.57),round(w*.43):round(w*.57)]=0
        return mask

    def locate_details(self,image,fixture=None):
        candidates=bright_candidates(image)
        if fixture is not None:
            candidates = [candidate for candidate in candidates if inside_fixture(candidate['corners'], fixture)]
        if candidates:return candidates[0]
        if fixture is not None:
            corners = screen_in_fixture(image, fixture)
            if corners and valid_footprint(corners, image.size):
                return dict(corners=corners, sensor_line=[], method='fixture_edges')
        corners=super().locate(image)
        if not valid_footprint(corners,image.size) or (fixture is not None and not inside_fixture(corners, fixture)):
            raise ValueError('Bulunan küçük/çarpık alan telefon ekranına uymuyor; açık ekranı kameraya getirin.')
        return dict(corners=corners,sensor_line=notch_line(image,corners) or [],method='reference_features')

    def locate(self,image,stage='begin'):
        return self.locate_details(image)['corners']

    def patch(self,gray,rect):
        x0,y0,x1,y1=rect
        h,w=gray.shape
        return gray[round(y0*h):round(y1*h),round(x0*w):round(x1*w)]

    def prepare_gray(self,gray):
        # Do not let shared DroidCam text / rendered E reticle decide a page.
        g=gray.copy();value=int(np.median(g))
        g[:,int(369*.16):int(369*.30)]=value
        g[round(800*.43):round(800*.57),round(369*.43):round(369*.57)]=value
        g[self.watermark_mask(gray)>0]=value
        return g

    def watermark_mask(self,gray):
        """Locate the vertical text strip after portrait rectification.

        DroidCam text moves with the camera framing; a fixed x strip alone
        cannot mask it. Only tall, narrow groups of bright strokes qualify.
        """
        h,w=gray.shape
        strokes=cv2.subtract(gray,cv2.GaussianBlur(gray,(0,0),7))
        mask=(strokes>16).astype(np.uint8)*255
        joined=cv2.morphologyEx(mask,cv2.MORPH_CLOSE,np.ones((31,3),np.uint8))
        contours,_=cv2.findContours(joined,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)
        result=np.zeros_like(gray)
        for contour in contours:
            x,y,bw,bh=cv2.boundingRect(contour)
            if bh>h*.25 and bw<w*.15 and x>w*.05 and x+bw<w*.95:
                result[max(0,y-3):min(h,y+bh+3),max(0,x-3):min(w,x+bw+3)]=255
        return result

    def outlined_results(self,rgb):
        gray=gray_image(cv2.resize(rgb,self.size));h,w=gray.shape
        edge=cv2.Canny(gray,12,35)
        edge[:round(h*.68)]=0
        edge=cv2.morphologyEx(edge,cv2.MORPH_CLOSE,np.ones((3,3),np.uint8))
        contours,_=cv2.findContours(edge,cv2.RETR_LIST,cv2.CHAIN_APPROX_SIMPLE)
        boxes=[]
        for contour in contours:
            x,y,bw,bh=cv2.boundingRect(contour)
            if bw>w*.55 and h*.025<bh<h*.12 and .73<(y+bh/2)/h<.96:
                center=(x+bw/2,y+bh/2)
                if not any(abs(center[1]-p[1])<h*.025 for p in boxes):boxes.append(center)
        return sorted(boxes,key=lambda p:p[1])

    def touch_pattern(self,points,shape):
        if len(points)<20:return False
        h,w=shape[:2]
        # Text glyphs can vote as Hough circles. A touch page has circles
        # distributed around the screen frame, not merely a column of text.
        sides=[sum(x<w*.22 for x,y in points),sum(x>w*.78 for x,y in points),
               sum(y<h*.18 for x,y in points),sum(y>h*.82 for x,y in points)]
        return all(n>=3 for n in sides)

    def score(self,stage,rgb,prepared=None):
        gray=self.prepare_gray(gray_image(cv2.resize(rgb,self.size))) if prepared is None else prepared
        ref=self.prepared_templates[stage]
        if stage=='proximity':
            evidence=self.proximity_evidence(rgb)
            return evidence['score'] if evidence['title']>=.62 and evidence['hand']>=.48 else min(.62,evidence['score'])
        header=ncc(self.patch(gray,(.32,.055,.84,.16)),self.patch(ref,(.32,.055,.84,.16)))
        if stage in ('audio_wait','audio_ready'):
            a,b=self.patch(gray,(.30,.795,.78,.84)),self.patch(ref,(.30,.795,.78,.84))
            action=ncc(cv2.Canny(a,25,65),cv2.Canny(b,25,65))
            # Thin text edges disappear at a 640x480 camera resolution. Raw
            # normalised correlation keeps Please Wait / Both Sound Good
            # distinct even after optical blur and brightness changes.
            return .20*max(0,header)+.35*max(0,action)+.45*max(0,ncc(a,b))
        if stage in CAPTURE_STAGES:
            return .7*max(0,header)+.3*max(0,ncc(self.patch(gray,(.34,.78,.90,.92)),self.patch(ref,(.34,.78,.90,.92))))
        if stage=='camera_quality':
            return .6*max(0,header)+.4*max(0,ncc(self.patch(gray,(.48,.15,.95,.86)),self.patch(ref,(.48,.15,.95,.86))))
        body=ncc(self.patch(gray,(.32,.16,.94,.92)),self.patch(ref,(.32,.16,.94,.92)))
        return .60*max(0,header)+.40*max(0,body)

    def proximity_evidence(self,rgb):
        # Read the static Proximity title above the moving illustration.
        # Match the hand anywhere in the phone illustration, including a
        # mirrored animation frame; its old fixed left/right position is not
        # part of the decision. This is template matching, not OCR/AI grading.
        gray=gray_image(cv2.resize(rgb,self.size));ref=self.templates['proximity']
        rect=(.35,.06,.73,.105)
        title=max(0,ncc(self.patch(gray,rect),self.patch(ref,rect)))
        rect=(.30,.79,.92,.865)
        instruction=max(0,ncc(self.patch(gray,rect),self.patch(ref,rect)))
        search=gray[85:600,20:350]
        hand=max(float(cv2.matchTemplate(search,t,cv2.TM_CCOEFF_NORMED).max())
                 for t in (self.proximity_hand,cv2.flip(self.proximity_hand,1)))
        return dict(title=title,hand=hand,instruction=instruction,score=.60*title+.25*max(0,hand)+.15*instruction)

    def classify(self,rgb):
        prepared=self.prepare_gray(gray_image(cv2.resize(rgb,self.size)))
        scored=sorted(((self.score(s,rgb,prepared),s) for s in self.images if s not in ('black','white','touch')),reverse=True)
        score,stage=scored[0]
        dark=float(np.median(gray_image(cv2.resize(rgb,self.size))[65:750,35:335]))<95
        outlines=self.outlined_results(rgb) if dark else []
        # The recording page is never actionable unless Ready beats Please Wait.
        if stage in ('audio_wait','audio_ready') and scored[1][1] in ('audio_wait','audio_ready') and score-scored[1][0]<.06:
            stage='audio_wait'
        brightness_button = stage == 'brightness' and score >= .63 and self.blue_button_level('brightness', rgb) is not None
        if not brightness_button and len(outlines)==2 and outlines[1][1]-outlines[0][1]>800*.045:
            result=dict(stage='glass',score=max(.85,score),evidence='two_dark_result_buttons')
        elif score>=.63:
            result=dict(stage=stage,score=score)
        else:
            normalized=cv2.resize(rgb,self.size)
            gray=gray_image(normalized)
            inner=gray[65:750,35:335]
            # Menus (including dark Glass) must be recognised before flat pages.
            spread=float(np.percentile(inner,85)-np.percentile(inner,15))
            median=float(np.median(inner))
            hsv=cv2.cvtColor(normalized,cv2.COLOR_RGB2HSV)
            saturation=max(90,float(np.median(hsv[:,:,1]))+45)
            value=max(35,float(np.percentile(hsv[:,:,2],90))*.65)
            has_blue=float(np.mean((hsv[:,:,0]>=85)&(hsv[:,:,0]<=130)&(hsv[:,:,1]>saturation)&(hsv[:,:,2]>value)))>.004
            if median<75 and spread<35:
                circles=self.bubbles(rgb)
                result=dict(stage='touch' if self.touch_pattern(circles,rgb.shape) else 'black',score=1.,bubbles=circles)
            elif median>95 and spread<40 and np.std(inner)<25 and not has_blue:
                result=dict(stage='white',score=1.)
            else:
                circles=self.bubbles(rgb)
                result=dict(stage='touch' if self.touch_pattern(circles,rgb.shape) else 'unknown',score=score,bubbles=circles)
        self.last_detection=result
        result['template_stage']=scored[0][1]
        result['template_score']=scored[0][0]
        if result['stage'] in ('audio_wait','audio_ready'):
            normalized=cv2.resize(rgb,self.size)
            status=[]
            for x in (.14,.50,.865):
                patch=normalized[118:158,round((x-.04)*369):round((x+.04)*369)]
                hsv=cv2.cvtColor(patch,cv2.COLOR_RGB2HSV)
                red=(patch[:,:,0]>patch[:,:,1].astype(float)*1.2)&(patch[:,:,0]>patch[:,:,2].astype(float)*1.03)
                blue=(hsv[:,:,0]>90)&(hsv[:,:,0]<135)&(hsv[:,:,1]>95)
                status.append('R' if red.mean()>.08 else ('B' if blue.mean()>.10 else 'G'))
            result['audio_cycle']=''.join(status)
        return result

    def orient_screen(self,image,corners):
        """Try cyclic corner orders; return the winning order AND its crop.

        Reordering raw corners keeps crop_to_raw exact. Never rotate only the
        display and then send targets through the old transformation.
        Flat pages cannot establish orientation and must not win with score 1.
        """
        candidates=[]
        for shift in range(4):
            ordered=np.roll(np.asarray(corners),shift,axis=0).tolist()
            rgb=screen_crop(image,ordered);detection=self.classify(rgb)
            candidates.append((ordered,rgb,detection))
        menus=[c for c in candidates if c[2]['stage'] not in ('unknown','black','white','touch')]
        if menus:
            menus.sort(key=lambda c:c[2]['score'],reverse=True)
            best=menus[0]
            if len(menus)==1 or best[2]['score']-menus[1][2]['score']>=.06:
                self.last_detection=best[2]
                return best[0],best[1],dict(best[2],orientation_verified=True)
        original=candidates[0]
        return original[0],original[1],dict(original[2],orientation_verified=False)

    def matches(self,stage,rgb):
        actual=self.classify(rgb)['stage']
        if stage=='buttons': return actual in BUTTON_STAGES
        if stage=='camera_wait': return actual in CAPTURE_STAGES
        return actual==stage

    def blue_buttons(self,rgb, minimum_value=None, minimum_saturation=90):
        hsv=cv2.cvtColor(rgb,cv2.COLOR_RGB2HSV)
        vmin=max(35,float(np.percentile(hsv[:,:,2],90))*.65) if minimum_value is None else minimum_value
        mask=((hsv[:,:,0]>=85)&(hsv[:,:,0]<=130)&(hsv[:,:,1]>minimum_saturation)&(hsv[:,:,2]>vmin)).astype(np.uint8)*255
        contours,_=cv2.findContours(mask,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)
        h,w=rgb.shape[:2]
        boxes=[cv2.boundingRect(c) for c in contours if cv2.contourArea(c)/max(1,np.prod(cv2.boundingRect(c)[2:]))>.62]
        return sorted([r for r in boxes if r[2]>w*.10 and r[3]>h*.025 and r[2]*r[3]>w*h*.003 and r[0]>w*.03 and r[0]+r[2]<w*.97 and r[1]>h*.06 and r[1]+r[3]<h*.96],key=lambda r:r[1])

    def blue_button_level(self, stage, rgb, *, dim=False):
        height, width = rgb.shape[:2]
        top, bottom, min_width = (.12, .35, .5) if stage == 'begin' else (.60, .94, .45)
        boxes = [box for box in self.blue_buttons(rgb, minimum_value=14 if dim else None)
                 if top < (box[1] + box[3] / 2) / height < bottom and box[2] > width * min_width]
        if not boxes:
            return None
        x, y, w, h = max(boxes, key=lambda box: box[2] * box[3])
        # Sample the fill, away from the lettering and rounded corners.
        fill = rgb[y + h // 4:y + 3 * h // 4, x + w // 8:x + w // 3]
        hsv = cv2.cvtColor(fill, cv2.COLOR_RGB2HSV)
        blue = (hsv[:, :, 0] >= 85) & (hsv[:, :, 0] <= 130) & (hsv[:, :, 1] > 90)
        if np.mean(blue) < .65:
            return None
        lightness = cv2.cvtColor(fill, cv2.COLOR_RGB2GRAY)
        level = float(np.median(lightness[blue]))
        return level if level >= (7 if dim else 18) else None

    def correct_blue_view(self, rgb, stage, begin_level=None):
        level = self.blue_button_level(stage, rgb, dim=True)
        if level is None:
            return rgb, None
        template_level = self.blue_button_level(stage, self.images[stage])
        # Use the Begin blue as a guide, within the level needed to read this page.
        target = template_level if begin_level is None else max(.85 * template_level, min(1.15 * template_level, begin_level))
        gain = max(.50, min(4., target / level))
        if abs(gain - 1) < .08:
            return rgb, None
        # This copy is only for page/button detection. The measurement keeps the camera frame.
        corrected = cv2.convertScaleAbs(rgb, alpha=gain)
        detection = self.classify(corrected)
        if detection['stage'] != stage or self.blue_button_level(stage, corrected) is None:
            return rgb, None
        return corrected, detection

    def button(self,kind,rgb):
        h,w=rgb.shape[:2]
        if kind in ('black','white','center'):
            return ((w-1)/2,(h-1)/2)
        stage=self.classify(rgb)['stage']
        if kind.startswith('camera_good_'):
            index=int(kind.rsplit('_',1)[1])
            if not 0<=index<3:raise ValueError('Geçersiz kamera onayı.')
            target=self.camera_targets(rgb)[index]
            if not target['active']:raise ValueError('Bu kamera onayı zaten verilmiş görünüyor.')
            return tuple(target['point'])
        if kind in ('glass_good','glass_no'):
            if stage!='glass': raise ValueError('Siyah sonuç sayfası doğrulanamadı.')
            outlined=self.outlined_results(rgb)
            if len(outlined)==2:
                x,y=outlined[0 if kind.endswith('good') else 1]
                return (x*w/369,y*h/800)
            target=.82 if kind.endswith('good') else .905
            return self.outline_button(rgb,target)
        if kind.endswith('_no') or kind=='no':
            expected='brightness' if kind=='brightness_no' else 'lcd'
            if stage!=expected:raise ValueError('No seçimi için beklenen sayfa doğrulanamadı.')
            return self.outline_button(rgb,.91)
        boxes=self.blue_buttons(rgb)
        if kind.startswith('camera_good_'):
            if stage!='camera_quality': raise ValueError('Üç resimli kamera sonuç sayfası görünmüyor.')
            index=int(kind.rsplit('_',1)[1]); target=(.26,.54,.82)[index]
            boxes=[r for r in boxes if .43<(r[0]+r[2]/2)/w<.70 and .12<r[2]/w<.36 and abs((r[1]+r[3]/2)/h-target)<.13]
            if boxes: box=min(boxes,key=lambda r:abs((r[1]+r[3]/2)/h-target))
            else: raise ValueError('Sıradaki kamera Looks Good düğmesi bulunamadı.')
        else:
            if kind=='begin':
                if stage!='begin': raise ValueError('Başlangıç ekranı doğrulanamadı.')
                boxes=[r for r in boxes if .12<(r[1]+r[3]/2)/h<.35 and r[2]>w*.5]
            else:
                expected=dict(lcd_good='lcd',brightness_good='brightness',vibration_yes='vibration',flash_yes='flash',audio_yes='audio_earpiece',audio_good='audio_ready',good='lcd')
                if kind in expected and stage!=expected[kind]: raise ValueError('Beklenen onay sayfası doğrulanamadı: '+kind)
                if stage=='audio_wait': raise ValueError('Please Wait görünürken tıklama yapılmaz.')
                def confirmation_buttons(candidates):
                    return [r for r in candidates if .60 < (r[1] + r[3] / 2) / h < .94 and r[2] > w * .45]

                boxes = confirmation_buttons(boxes)
                if not boxes and stage == 'lcd' and kind in ('lcd_good', 'good'):
                    boxes = confirmation_buttons(self.blue_buttons(rgb, minimum_value=95, minimum_saturation=55))
            if not boxes: raise ValueError('Etkin mavi onay düğmesi bulunamadı.')
            box=max(boxes,key=lambda r:r[2]*r[3])
        x,y,bw,bh=box
        return (x+bw/2,y+bh/2)

    def camera_targets(self,rgb):
        """Snapshot all three slots before the table leaves the camera.

        Current camera exposure can make the blue buttons pale cyan. Limit
        the relaxed colour threshold to the three known action slots only.
        """
        if self.classify(rgb)['stage']!='camera_quality':
            raise ValueError('Üç resimli kamera sonuç sayfası doğrulanamadı.')
        image=cv2.resize(rgb,self.size);h,w=image.shape[:2]
        hsv=cv2.cvtColor(image,cv2.COLOR_RGB2HSV)
        vmin=max(35,float(np.percentile(hsv[:,:,2],90))*.65)
        mask=((hsv[:,:,0]>=65)&(hsv[:,:,0]<=135)&(hsv[:,:,1]>25)&(hsv[:,:,2]>vmin)).astype(np.uint8)*255
        targets=[]
        for index,y in enumerate((.26,.54,.82)):
            roi=mask.copy();roi[:round(h*(y-.11))]=0;roi[round(h*(y+.11)):]=0
            roi[:,:round(w*.43)]=0;roi[:,round(w*.72):]=0
            contours,_=cv2.findContours(roi,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)
            boxes=[]
            for c in contours:
                x0,y0,bw,bh=cv2.boundingRect(c)
                if bw>w*.12 and bh>h*.055 and cv2.contourArea(c)/max(1,bw*bh)>.58:
                    boxes.append((x0,y0,bw,bh))
            if boxes:
                x0,y0,bw,bh=max(boxes,key=lambda b:b[2]*b[3])
                point=(x0+bw/2,y0+bh/2);active=True
            else:
                # A confirmed slot becomes a black button with light text.
                # Accept only this local, textured dark slot; never invent a
                # clickable target when an active button cannot be found.
                patch=image[round(h*(y-.045)):round(h*(y+.045)),round(w*.48):round(w*.65)]
                gray=cv2.cvtColor(patch,cv2.COLOR_RGB2GRAY)
                if float(np.median(gray))>85 or float(np.mean(cv2.Canny(gray,25,65)>0))<.035:
                    raise ValueError(f'{index+1}. kamera Looks Good alanı doğrulanamadı; hareket başlatılmadı.')
                point=(w*.55,h*y);active=False
            targets.append(dict(row=index+1,active=active,point=[point[0]*rgb.shape[1]/w,point[1]*rgb.shape[0]/h]))
        return targets

    def outline_button(self,rgb,target):
        gray=cv2.cvtColor(rgb,cv2.COLOR_RGB2GRAY);h,w=gray.shape
        edge=cv2.Canny(gray,5,15)
        edge[:round(h*(target-.06))]=0;edge[round(h*(target+.06)):]=0
        edge=cv2.morphologyEx(edge,cv2.MORPH_CLOSE,np.ones((3,3),np.uint8))
        contours,_=cv2.findContours(edge,cv2.RETR_LIST,cv2.CHAIN_APPROX_SIMPLE)
        boxes=[cv2.boundingRect(c) for c in contours]
        boxes=[r for r in boxes if r[2]>w*.5 and r[3]>h*.025]
        if not boxes: raise ValueError('Çerçeveli sonuç düğmesi doğrulanamadı.')
        x,y,bw,bh=min(boxes,key=lambda r:abs((r[1]+r[3]/2)/h-target))
        return (x+bw/2,y+bh/2)

    def bubbles(self,rgb):
        # Work at a fixed optical scale, return points in the original crop.
        image=cv2.resize(rgb,self.size)
        gray=cv2.cvtColor(image,cv2.COLOR_RGB2GRAY)
        mask=self.watermark_mask(gray)
        gray=gray.copy();gray[mask>0]=int(np.median(gray))
        gray=cv2.GaussianBlur(gray,(5,5),1)
        found=cv2.HoughCircles(gray,cv2.HOUGH_GRADIENT,1.1,18,param1=65,param2=17,minRadius=8,maxRadius=24)
        if found is None: return []
        h,w=rgb.shape[:2]; result=[]
        for x,y,r in found[0]:
            if 8<x<361 and 8<y<792:
                result.append((float(x*w/369),float(y*h/800)))
        return sorted(result,key=lambda p:(p[1],p[0]))

    def touch_path(self,rgb,points=None):
        points=self.bubbles(rgb) if points is None else list(points)
        if not points: raise ValueError('Dokunmatik baloncukları bulunamadı.')
        center=((rgb.shape[1]-1)/2,(rgb.shape[0]-1)/2)
        if len(points)>=30:
            data=np.asarray(points);x0,x1=np.percentile(data[:,0],[4,96]);y0,y1=np.percentile(data[:,1],[3,97])
            sx=max(1,x1-x0);sy=max(1,y1-y0)
            top=sorted([p for p in points if p[1]<y0+sy*.035],key=lambda p:p[0])
            right=sorted([p for p in points if p[0]>x1-sx*.05],key=lambda p:p[1])
            bottom=sorted([p for p in points if p[1]>y1-sy*.035],key=lambda p:-p[0])
            left=sorted([p for p in points if p[0]<x0+sx*.05],key=lambda p:-p[1])
            d1=sorted([p for p in points if abs((p[0]-x0)/sx-(p[1]-y0)/sy)<.08],key=lambda p:p[1])
            d2=sorted([p for p in points if abs((p[0]-x0)/sx+(p[1]-y0)/sy-1)<.08],key=lambda p:-p[1])
            if all((top,right,bottom,left,d1,d2)):
                # Frame, first diagonal, bottom connection, second diagonal.
                # No lift or individual tap is inserted between bubbles.
                route=top+right+bottom+left+[top[0]]+d1+bottom+d2
                result=[]
                for point in route:
                    if not result or np.linalg.norm(np.array(point)-result[-1])>1:result.append(point)
                # Enter the closed frame/diagonal walk at its nearest centre
                # bubble. Merely prepending centre to a corner-first walk
                # still makes the first visited bubble a corner.
                start=min(range(len(result)),key=lambda i:np.linalg.norm(np.array(result[i])-center))
                extra=[p for sweep in self.notch_rectangles(rgb) for p in sweep]
                return [center]+result[start:]+result[:start]+extra
        # A small residual set is visited in one additional continuous stroke.
        pending=list(points)
        first=min(range(len(pending)),key=lambda i:np.linalg.norm(np.array(pending[i])-center))
        path=[center,pending.pop(first)]
        while pending:
            index=min(range(len(pending)),key=lambda i:(pending[i][0]-path[-1][0])**2+(pending[i][1]-path[-1][1])**2)
            path.append(pending.pop(index))
        path.extend(p for sweep in self.notch_rectangles(rgb) for p in sweep)
        return path

    def notch_rectangles(self,rgb):
        """One rectangle below the notch, then a slightly lower rectangle.

        Stay in the same screen band as before, without zigzag teeth or a
        return to centre. The caller retracts Z at the final rectangle point.
        """
        h,w=rgb.shape[:2]
        x0,x1=float(w*.08),float(w*.92)
        result=[]
        for top,bottom in ((.05,.095),(.08,.125)):
            y0,y1=float(h*top),float(h*bottom)
            result.append([(x0,y0),(x1,y0),(x1,y1),(x0,y1),(x0,y0)])
        return result


class BrightnessMonitor:
    def __init__(self,seconds=10,minimum=.15):
        self.seconds,self.minimum=seconds,minimum
        self.samples=[]

    def add(self,rgb,stamp,control=1.):
        h,w=rgb.shape[:2]
        value=float(np.median(cv2.cvtColor(rgb,cv2.COLOR_RGB2GRAY)[round(h*.25):round(h*.70),round(w*.35):round(w*.85)]))/max(1.,control)
        self.samples.append((stamp,value))
        if stamp-self.samples[0][0]<self.seconds: return None
        values=np.array([s[1] for s in self.samples]); scale=max(.01,float(np.median(values)))
        span=float((values.max()-values.min())/scale)
        smooth=np.array([np.median(values[i:i+3]) for i in range(max(1,len(values)-2))])
        # Require an increase and a decrease; one exposure step is insufficient.
        up=down=0.
        if len(smooth)>1:
            up=float(max((smooth[i]-smooth[:i+1].min())/scale for i in range(len(smooth))))
            down=float(max((smooth[:i+1].max()-smooth[i])/scale for i in range(len(smooth))))
        return dict(changed=span>=self.minimum and up>=self.minimum*.5 and down>=self.minimum*.5,span=span,increase=up,decrease=down,seconds=self.seconds)
