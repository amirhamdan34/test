"""Provided Phonecheck screenshots -> screen localisation and button targets."""
from pathlib import Path
import cv2
import numpy as np
from PIL import Image


class ScreenReferences:
    def __init__(self, folder):
        self.images = {}
        for stage, name in dict(begin='Test_Baslangic.png', proximity='Proxsimity.png', lcd='LCD_Test.png', glass='Glass.png').items():
            rgb = np.array(Image.open(Path(folder)/name).convert('RGB'))
            mask = ((rgb[:, :, 0] > 160) & (rgb[:, :, 1] < 100) & (rgb[:, :, 2] < 100)).astype(np.uint8)*255
            mask = cv2.dilate(mask, np.ones((3, 3), np.uint8))
            self.images[stage] = cv2.inpaint(rgb, mask, 5, cv2.INPAINT_TELEA)
        self.size = (369, 800)
        self.orb = cv2.ORB_create(nfeatures=2500, fastThreshold=10)
        self.matcher = cv2.BFMatcher(cv2.NORM_HAMMING)

    def locate(self, image, stage='begin'):
        reference = cv2.resize(self.images[stage], self.size)
        raw = np.asarray(image.convert('RGB'))
        feature_mask=self.feature_mask(reference) if hasattr(self,'feature_mask') else None
        kp1, d1 = self.orb.detectAndCompute(cv2.cvtColor(reference, cv2.COLOR_RGB2GRAY), feature_mask)
        scale = min(1., 1280/max(raw.shape[:2]))
        scene = cv2.resize(raw, None, fx=scale, fy=scale)
        kp2, d2 = self.orb.detectAndCompute(cv2.cvtColor(scene, cv2.COLOR_RGB2GRAY), None)
        if d1 is None or d2 is None:
            raise ValueError('Başlangıç sayfası bulunamadı; ekran köşelerini elle öğretin.')
        matches = [a for pair in self.matcher.knnMatch(d1, d2, k=2) if len(pair)==2 for a, b in [pair] if a.distance < .72*b.distance]
        if len(matches) < 14:
            raise ValueError('Yeterli görüntü eşleşmesi yok; ekran köşelerini elle öğretin.')
        src = np.float32([kp1[m.queryIdx].pt for m in matches])
        dst = np.float32([kp2[m.trainIdx].pt for m in matches])/scale
        matrix, mask = cv2.findHomography(src, dst, cv2.RANSAC, 3.)
        if matrix is None or mask.sum() < 12 or mask.mean() < .45:
            raise ValueError('Ekran perspektifi güvenle bulunamadı; elle köşe öğretin.')
        corners = cv2.perspectiveTransform(np.float32([[[0, 0], [368, 0], [368, 799], [0, 799]]]), matrix)[0]
        if not cv2.isContourConvex(corners) or abs(cv2.contourArea(corners)) < 5000:
            raise ValueError('Bulunan ekran alanı geçersiz.')
        if np.any(corners < 0) or np.any(corners[:, 0] >= raw.shape[1]) or np.any(corners[:, 1] >= raw.shape[0]):
            raise ValueError('Telefon ekranının tamamı kamera görüntüsünde olmalı.')
        return corners.tolist()

    def matches(self, stage, rgb):
        view = cv2.resize(rgb, self.size)
        gray = cv2.cvtColor(view, cv2.COLOR_RGB2GRAY)
        center = gray[25:-15, 10:-10]
        if stage in ('black', 'white'):
            if stage == 'black':
                header_edges = cv2.Canny(gray[45:90, 65:305], 70, 140)
                return bool(np.mean(center < 85) > .98 and np.count_nonzero(header_edges) < 40)
            # Blue buttons/headers must not be mistaken for an all-white test.
            saturation = view[25:-15, 10:-10].max(axis=2)-view[25:-15, 10:-10].min(axis=2)
            return bool(np.mean((center > 165) & (saturation < 45)) > .98)
        ref = cv2.resize(self.images[stage], self.size)
        header_brightness = float(np.median(gray[40:95]))
        if (stage == 'glass' and header_brightness > 100) or (stage != 'glass' and header_brightness < 140):
            return False
        a = cv2.Canny(gray, 70, 140)
        b = cv2.Canny(cv2.cvtColor(ref, cv2.COLOR_RGB2GRAY), 70, 140)
        # Ignore the variable time/battery status bar, but retain the page title.
        a[:40], b[:40] = 0, 0
        kernel = np.ones((5, 5), np.uint8)
        near_a, near_b = cv2.dilate(a, kernel)>0, cv2.dilate(b, kernel)>0
        overlap = ((np.sum((a>0)&near_b)/max(1,np.sum(a>0))) +
                   (np.sum((b>0)&near_a)/max(1,np.sum(b>0))))/2
        title_a, title_b = a[40:90], b[40:90]
        title = np.sum((title_b>0)&near_a[40:90])/max(1,np.sum(title_b>0))
        return bool(overlap > .62 and title > .58)

    def button(self, kind, rgb):
        """Find the actual button inside its screenshot-derived search band."""
        h, w = rgb.shape[:2]
        if kind in ('begin', 'good'):
            top, bottom = (.16, .26) if kind == 'begin' else (.77, .87)
            hsv = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV)
            blue = cv2.inRange(hsv, np.array([85, 80, 60]), np.array([125, 255, 255]))
            blue[:int(h*top)] = 0
            blue[int(h*bottom):] = 0
            contours, _ = cv2.findContours(blue, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            candidates = [cv2.boundingRect(c) for c in contours if cv2.contourArea(c) > w*h*.01]
            if not candidates:
                raise ValueError('Beklenen mavi düğme doğrulanamadı; hareket gönderilmedi.')
            x, y, bw, bh = max(candidates, key=lambda r:r[2]*r[3])
            if bw < w*.5:
                raise ValueError('Düğme şekli yeterince büyük değil.')
            return (x+bw/2, y+bh/2)
        if kind == 'no':
            if not self.matches('lcd', rgb):
                raise ValueError('LCD sonuç sayfası doğrulanamadı.')
            # White outlined No button from the supplied LCD screenshot.
            gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
            edge = cv2.Canny(gray, 50, 120)
            edge[:int(h*.87)] = 0
            edge[int(h*.96):] = 0
            contours, _ = cv2.findContours(edge, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
            boxes = [cv2.boundingRect(c) for c in contours]
            boxes = [r for r in boxes if r[2] > w*.5 and r[3] > h*.025]
            if not boxes:
                raise ValueError('No düğmesi doğrulanamadı.')
            x, y, bw, bh = max(boxes, key=lambda r:r[2]*r[3])
            return (x+bw/2, y+bh/2)
        return ((w-1)/2, (h-1)/2)


def crop_to_raw(point, corners, shape):
    height, width = shape[:2]
    matrix = cv2.getPerspectiveTransform(np.float32([[0,0],[width-1,0],[width-1,height-1],[0,height-1]]), np.float32(corners))
    return tuple(float(v) for v in cv2.perspectiveTransform(np.float32([[point]]), matrix)[0,0])
