"""Camera-visible defects only: no claim of individual LCD pixel certification."""
import cv2
import numpy as np

STAGES = ('begin', 'proximity', 'black', 'white', 'lcd')


def screen_crop(image, corners):
    points = np.asarray(corners, dtype=np.float32)
    if points.shape != (4, 2) or not np.isfinite(points).all():
        raise ValueError('Ekranın sol üst, sağ üst, sağ alt, sol alt köşelerini öğretin.')
    edges = np.roll(points, -1, axis=0)-points
    other = np.roll(edges, -1, axis=0)
    crosses = edges[:,0]*other[:,1]-edges[:,1]*other[:,0]
    if not (np.all(crosses > 0) or np.all(crosses < 0)) or abs(cv2.contourArea(points)) < 400:
        raise ValueError('Telefon ekran alanı çakışıyor veya köşe sırası yanlış.')
    # Never invent more optical detail than the source contains.
    width = max(20, min(1000, round(max(np.linalg.norm(points[1]-points[0]), np.linalg.norm(points[2]-points[3])))))
    height = max(20, min(1600, round(max(np.linalg.norm(points[3]-points[0]), np.linalg.norm(points[2]-points[1])))))
    matrix = cv2.getPerspectiveTransform(points, np.float32([[0, 0], [width-1, 0], [width-1, height-1], [0, height-1]]))
    return cv2.warpPerspective(np.asarray(image.convert('RGB')), matrix, (width, height))


def template_distance(image, reference):
    a = cv2.resize(image, (32, 64), interpolation=cv2.INTER_AREA).astype(float)
    b = cv2.resize(reference, (32, 64), interpolation=cv2.INTER_AREA).astype(float)
    return float(np.abs(a-b).mean()/255)


def inspect_flat(frames, reference, kind):
    if len(frames) < 5:
        return dict(result='UNCERTAIN', reason='En az beş güncel kare gerekli.')
    shapes = {f.shape for f in frames}
    if len(shapes) != 1 or reference.shape != frames[0].shape:
        return dict(result='UNCERTAIN', reason='Kamera/ekran çözünürlüğü değişti.')
    stack = np.stack(frames).astype(np.float32)
    if float(np.median(np.std(stack, axis=0))) > 5:
        return dict(result='UNCERTAIN', reason='Görüntü hareketli veya pozlama oturmadı.')
    current = np.median(stack, axis=0)
    gray = cv2.cvtColor(current.astype(np.uint8), cv2.COLOR_RGB2GRAY)
    baseline = cv2.cvtColor(reference, cv2.COLOR_RGB2GRAY).astype(float)
    # Trim display edges; borders/bezels are not LCD defects.
    margin = max(2, round(min(gray.shape)*.025))
    current = current[margin:-margin, margin:-margin]
    gray = gray[margin:-margin, margin:-margin].astype(float)
    baseline = baseline[margin:-margin, margin:-margin]
    if (kind == 'black' and (np.median(gray) > 80 or np.median(baseline) > 80)) or (kind == 'white' and (np.median(gray) < 160 or np.median(baseline) < 160)):
        return dict(result='UNCERTAIN', reason='Beklenen siyah/beyaz sayfa veya sağlam referans görünmüyor.')
    shift = float(np.median(gray-baseline))
    if abs(shift) > 30:
        return dict(result='UNCERTAIN', reason='Işık/pozlama referanstan çok farklı.')
    reference_rgb = reference[margin:-margin, margin:-margin].astype(float)
    difference = current-reference_rgb-shift
    mask = ((np.max(difference,axis=2) > 25) if kind == 'black' else (np.min(difference,axis=2) < -25)).astype(np.uint8)
    temporal = np.std(stack[:,margin:-margin,margin:-margin],axis=0).max(axis=2)
    if mask.any() and float(np.mean(temporal[mask>0] > 6)) > .1:
        return dict(result='UNCERTAIN', reason='Kusur adayı kareler arasında değişiyor; yansıma/hareket olabilir.')
    count, labels, stats, _ = cv2.connectedComponentsWithStats(mask, 8)
    regions = [dict(x=int(s[0]+margin), y=int(s[1]+margin), width=int(s[2]), height=int(s[3]), area=int(s[4]))
               for s in stats[1:] if s[4] >= 3]
    ratio = float(mask.mean())
    if ratio > .15:
        return dict(result='UNCERTAIN', reason='Alan/ışık/ekran değişimi çok büyük; sonuç otomatik verilmez.', ratio=ratio)
    return dict(result='DEFECT' if regions else 'GOOD', regions=regions, ratio=ratio,
                reason='Kamerada görünür fark bulundu.' if regions else 'Kameranın çözebildiği ölçekte görünür fark bulunmadı.')
