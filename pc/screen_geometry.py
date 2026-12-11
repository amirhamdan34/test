"""Bright phone outline and top-notch geometry; no text/OCR dependence."""
import cv2
import numpy as np
from auto_vision import screen_crop
from screen_reference import crop_to_raw


def valid_footprint(corners,size):
    p=np.asarray(corners,dtype=np.float32)
    if p.shape!=(4,2) or not np.isfinite(p).all():return False
    w,h=size
    if np.any(p[:,0]<0) or np.any(p[:,0]>=w) or np.any(p[:,1]<0) or np.any(p[:,1]>=h):return False
    if not cv2.isContourConvex(p) or not .015*w*h<abs(cv2.contourArea(p))<.85*w*h:return False
    a=(np.linalg.norm(p[1]-p[0])+np.linalg.norm(p[3]-p[2]))/2
    b=(np.linalg.norm(p[2]-p[1])+np.linalg.norm(p[0]-p[3]))/2
    return min(a,b)>0 and 1.35<max(a,b)/min(a,b)<3.2


def notch_line(image,corners):
    crop=screen_crop(image,corners)
    gray=cv2.cvtColor(cv2.resize(crop,(369,800)),cv2.COLOR_RGB2GRAY)
    band=gray[:100]
    flank=float(np.median(np.concatenate((band[8:35,30:80].ravel(),band[8:35,289:339].ravel()))))
    if flank<70:return None
    dark=(band<flank*.48).astype(np.uint8)*255
    # Application overlays in regression screenshots must not split a black
    # notch into two pieces. Real-camera pixels usually have no such marks.
    hsv=cv2.cvtColor(cv2.resize(crop,(369,800)),cv2.COLOR_RGB2HSV)[:100]
    dark[hsv[:,:,1]>180]=255
    dark[:,:65]=0;dark[:,304:]=0
    count,labels,stats,_=cv2.connectedComponentsWithStats(dark)
    candidates=[]
    for x,y,w,h,area in stats[1:]:
        if y<12 and 55<w<245 and 10<h<90 and abs(x+w/2-184.5)<55 and area>w*h*.55:
            candidates.append((area,x,y,w,h))
    if not candidates:return None
    _,x,y,w,h=max(candidates)
    # The physical sensor's exact internal location cannot be seen through
    # black glass. Sweep the visible notch, without inventing a sensor Z.
    points=[(x+w*.12,y+h*.5),(x+w*.88,y+h*.5)]
    return [list(crop_to_raw(p,corners,(800,369,3))) for p in points]


def bright_candidates(image):
    raw=np.asarray(image.convert('RGB'));gray=cv2.cvtColor(raw,cv2.COLOR_RGB2GRAY)
    _,mask=cv2.threshold(cv2.GaussianBlur(gray,(5,5),0),0,255,cv2.THRESH_BINARY+cv2.THRESH_OTSU)
    hsv=cv2.cvtColor(raw,cv2.COLOR_RGB2HSV)
    annotations=cv2.dilate((hsv[:,:,1]>160).astype(np.uint8),np.ones((3,3),np.uint8))
    mask[annotations>0]=0
    mask=cv2.morphologyEx(mask,cv2.MORPH_CLOSE,np.ones((7,7),np.uint8))
    contours,_=cv2.findContours(mask,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)
    candidates=[]
    for c in contours:
        if cv2.contourArea(c)<raw.shape[0]*raw.shape[1]*.015:continue
        box=cv2.boxPoints(cv2.minAreaRect(c))
        # boxPoints already follows the perimeter; cyclic shifts are the
        # four possible portrait orientations of this same screen.
        if not valid_footprint(box,image.size):continue
        if cv2.contourArea(c)/max(1,abs(cv2.contourArea(box)))<.65:continue
        for shift in range(4):
            ordered=np.roll(box,shift,axis=0).tolist()
            if np.linalg.norm(np.asarray(ordered[1])-ordered[0])>np.linalg.norm(np.asarray(ordered[3])-ordered[0]):continue
            line=notch_line(image,ordered)
            if line:
                candidates.append(dict(corners=ordered,sensor_line=line,method='bright_rectangle_notch',area=abs(cv2.contourArea(box))))
    return sorted(candidates,key=lambda d:d['area'],reverse=True)


def fixture_points(pixels):
    return np.float32([pixels[label] for label in ('B', 'A', 'C', 'D')])


def inside_fixture(corners, pixels):
    boundary = fixture_points(pixels)
    return all(cv2.pointPolygonTest(boundary, (float(x), float(y)), False) >= 0 for x, y in corners)


def centered_in_fixture(corners, pixels):
    if len(corners) != 4:
        return False
    x, y = np.mean(corners, axis=0)
    return cv2.pointPolygonTest(fixture_points(pixels), (float(x), float(y)), False) >= 0


def screen_in_fixture(image, pixels):
    boundary = fixture_points(pixels)
    crop = screen_crop(image, boundary)
    height, width = crop.shape[:2]
    gray = cv2.cvtColor(crop, cv2.COLOR_RGB2GRAY)
    gray = cv2.GaussianBlur(gray, (5, 5), 0)
    edges = cv2.Canny(gray, 25, 75)
    kernel_size = max(3, round(min(width, height) * .02) | 1)
    edges = cv2.morphologyEx(edges, cv2.MORPH_CLOSE, np.ones((kernel_size, kernel_size), np.uint8))
    contours, _ = cv2.findContours(edges, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
    candidates = []
    for contour in contours:
        fraction = cv2.contourArea(contour) / (width * height)
        if not .22 <= fraction <= .88:
            continue
        box = cv2.boxPoints(cv2.minAreaRect(contour))
        if not valid_footprint(box, (width, height)):
            continue
        if cv2.contourArea(contour) < .86 * cv2.contourArea(box):
            continue
        edge_margin = np.minimum(box, np.float32([width - 1, height - 1]) - box)
        if np.any(edge_margin < .025 * min(width, height)):
            continue
        if np.any(np.abs(box.mean(axis=0) / [width, height] - .5) > .19):
            continue
        candidates.append((fraction, box))
    if not candidates:
        return None
    _, box = max(candidates, key=lambda item: item[0])
    for shift in np.argsort(box.sum(axis=1)):
        ordered = np.roll(box, -shift, axis=0)
        if np.linalg.norm(ordered[1] - ordered[0]) < np.linalg.norm(ordered[3] - ordered[0]):
            return [list(crop_to_raw(point, boundary, crop.shape)) for point in ordered]
    return None
