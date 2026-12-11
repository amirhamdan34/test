"""Arbitrary surface reference pairs -> planar image/machine homography."""
import json
import math
from pathlib import Path
import numpy as np
from path_filter import settings as filter_settings, smooth_path, simplify_indices

LABELS = ('A', 'B', 'C', 'D')
ALL_LABELS = LABELS + ('E',)
BOUNDARY = ('A', 'B', 'D', 'C')
EXPECTED = {'AB': 62.0, 'BD': 123.0, 'DC': 64.0, 'AC': 121.0}
LIMITS = {'X': 235.0, 'Y': 217.0, 'Z': 110.0}


def numeric(value, low=-float('inf'), high=float('inf')):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not low <= value <= high:
        raise ValueError('Geçersiz sayı veya çalışma aralığı dışı değer.')
    return float(value)


def motor_signature(state):
    if not state or not all(state['axes'][a]['config'] for a in 'XYZ'):
        raise ValueError('Önce motor kalibrasyonunu Pico’ya uygulayın.')
    result = {}
    for axis in 'XYZ':
        c = state['axes'][axis]['config']
        result[axis] = {k: c[k] for k in ('pulse_rev', 'mm_rev', 'invert_dir')}
    return result


def reference_labels(pixels, machine):
    if not set(LABELS).issubset(pixels) or not set(LABELS).issubset(machine):
        raise ValueError('A/B/C/D için hem görüntü hem gerçek makine noktalarını tanımlayın.')
    if ('E' in pixels) != ('E' in machine):
        raise ValueError('E için hem gerçek XY kaydı hem görüntü merkezi gerekli; dört nokta için E kaydını kaldırın.')
    return [a for a in ALL_LABELS if a in pixels and a in machine]


def convex_hull(points):
    pts = sorted(set(tuple(p) for p in points))
    def cross(a, b, c):
        return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])
    lower, upper = [], []
    for collection, values in ((lower, pts), (upper, reversed(pts))):
        for point in values:
            while len(collection) >= 2 and cross(collection[-2], collection[-1], point) <= 0:
                collection.pop()
            collection.append(point)
    return lower[:-1] + upper[:-1]


def inside(point, polygon):
    p = np.asarray(point, dtype=float)
    q = convex_hull(polygon)
    if len(q) < 3:
        return False
    signs = []
    for i in range(len(q)):
        a, b = np.asarray(q[i]), np.asarray(q[(i+1) % len(q)])
        signs.append((b[0]-a[0])*(p[1]-a[1]) - (b[1]-a[1])*(p[0]-a[0]))
    return all(s >= -1e-7 for s in signs) or all(s <= 1e-7 for s in signs)


def fit_homography(pixels, machine):
    # Hartley normalization keeps DLT stable for rotated/high-res cameras.
    labels = reference_labels(pixels, machine)
    src = np.array([pixels[a] for a in labels], dtype=float)
    dst = np.array([machine[a][:2] for a in labels], dtype=float)
    for points in (src, dst):
        if points.shape != (len(labels), 2) or not np.isfinite(points).all():
            raise ValueError('Geçerli referans XY noktaları gerekli.')
        if len(set(map(tuple, points))) != len(labels):
            raise ValueError('Referans noktaları çakışıyor.')
    def normalize(p):
        center = p.mean(axis=0)
        rms = np.sqrt(np.mean(np.sum((p-center)**2, axis=1)))
        if rms < 1e-8:
            raise ValueError('Referanslar birbirine çok yakın.')
        scale = np.sqrt(2) / rms
        t = np.array([[scale, 0, -scale*center[0]], [0, scale, -scale*center[1]], [0, 0, 1]])
        ph = np.column_stack((p, np.ones(len(p))))
        return (t @ ph.T).T[:, :2], t
    s, ts = normalize(src)
    d, td = normalize(dst)
    rows = []
    for (u, v), (x, y) in zip(s, d):
        rows.extend(([-u, -v, -1, 0, 0, 0, x*u, x*v, x],
                     [0, 0, 0, -u, -v, -1, y*u, y*v, y]))
    _, singular, vh = np.linalg.svd(np.array(rows, dtype=float), full_matrices=True)
    if singular[7] < singular[0] * 1e-9:
        raise ValueError('Referans geometrisi hesap için kararsız.')
    h = np.linalg.inv(td) @ vh[-1].reshape(3, 3) @ ts
    h /= np.linalg.norm(h)
    if not np.isfinite(h).all() or abs(np.linalg.det(h)) < 1e-14:
        raise ValueError('Kamera dönüşümü hesaplanamadı.')
    denominators = np.column_stack((src, np.ones(len(src)))) @ h[2]
    if not (np.all(denominators > 1e-12) or np.all(denominators < -1e-12)):
        raise ValueError('Referans eşleşmesi yüzey içinde tek bir düzlem dönüşümü oluşturmuyor; etiketleri kontrol edin.')
    return h


def transform(h, pixel):
    u, v = [numeric(x) for x in pixel]
    q = np.asarray(h) @ np.array([u, v, 1.0])
    if not np.isfinite(q).all() or abs(q[2]) < 1e-12:
        raise ValueError('Bu görüntü noktası güvenilir biçimde dönüştürülemiyor.')
    return numeric(float(q[0]/q[2])), numeric(float(q[1]/q[2]))


class SurfaceCorrection:
    """Measured residual field on the actual touch plane (thin plate spline).

    This is an empirical correction, not inferred camera intrinsics. Normalize
    machine coordinates before solving to avoid millimetre/polynomial scaling.
    """
    def __init__(self, samples):
        source = np.array([s['nominal'] for s in samples], dtype=float)
        actual = np.array([s['actual'] for s in samples], dtype=float)
        self.center = source.mean(axis=0)
        self.scale = max(float(np.linalg.norm(source-self.center, axis=1).max()), 1.)
        self.nodes = (source-self.center)/self.scale
        poly = np.column_stack((np.ones(len(source)), self.nodes))
        if np.linalg.matrix_rank(poly) < 3:
            raise ValueError('İnce ayar noktaları tek çizgide olmamalı; ekran geneline dağıtın.')
        distances = ((self.nodes[:, None]-self.nodes[None, :])**2).sum(axis=2)
        kernel = self.kernel(distances)
        system = np.block([[kernel, poly], [poly.T, np.zeros((3, 3))]])
        try:
            self.weights = np.linalg.solve(system, np.vstack((actual-source, np.zeros((3, 2)))))
        except np.linalg.LinAlgError as exc:
            raise ValueError('İnce ayar noktaları çakışıyor; aynı noktayı yeniden eklemeyin.') from exc

    @staticmethod
    def kernel(r2):
        return r2*np.log(np.maximum(r2, 1e-30))/2

    def apply(self, point):
        q = (np.asarray(point)-self.center)/self.scale
        row = np.r_[self.kernel(((self.nodes-q)**2).sum(axis=1)), 1., q]
        result = np.asarray(point) + row @ self.weights
        return tuple(float(v) for v in result)


def nominal_target(profile, h, point, image_center=None):
    target = np.asarray(transform(h, point))
    if profile.operation.get('height_enabled', False):
        if image_center is None:
            raise ValueError('Yükseklik telafisi için görüntü merkezi gerekli.')
        distance = numeric(profile.operation['camera_distance_mm'], 1, 10000)
        height = numeric(profile.operation['screen_height_mm'], 0, 1000)
        center = np.asarray(transform(h, image_center))
        # Parallel planes with a near-perpendicular camera. The real screen
        # is closer to the lens than the fixture reference plane.
        target = center + (target-center)*distance/(distance+height)
    return tuple(float(v) for v in target)


def simplify_pointer_path(points, tolerance):
    """Drop redundant mouse events without erasing an intentional reversal."""
    if len(points)<3:return list(points)
    return [points[i] for i in simplify_indices(points,tolerance)]


class FixtureProfile:
    def __init__(self):
        self.machine = {}
        self.signature = None
        self.expected = dict(EXPECTED)
        self.marker_diameter = 2.0
        self.fine_points = []
        self.fine_basis = None
        self._correction_key = None
        self._correction = None
        self.operation = dict(camera_index=0, backend='DSHOW', exposure_us=None, safe_z=70.0, touch_z=100.0,
                              xy_speed=30.0, z_speed=5.0, swipe_speed=30.0,
                              frame_wait_ms=500.0, camera_distance_mm=170.0,
                              screen_height_mm=8.0, height_enabled=True,
                              fine_enabled=False, allow_outside=True)
        self.operation['ramps'] = {a: {'ramp_up_ms': True, 'ramp_down_ms': True} for a in 'XYZ'}
        self.operation['path_filter'] = filter_settings()

    def record(self, label, xyz, signature):
        if label not in ALL_LABELS:
            raise ValueError('Referans A/B/C/D/E olmalı.')
        values = [numeric(xyz[i], 0, LIMITS[a]) for i, a in enumerate('XYZ')]
        if self.signature is not None and signature != self.signature:
            raise ValueError('Motor kalibrasyonu değişti. Dört gerçek referansı yeniden öğretin.')
        self.signature = signature
        self.machine[label] = values

    def report(self):
        if not set(LABELS).issubset(self.machine):
            raise ValueError('A, B, C ve D gerçek motor referanslarını kaydedin.')
        result = {}
        for edge, expected in self.expected.items():
            measured = math.dist(self.machine[edge[0]][:2], self.machine[edge[1]][:2])
            result[edge] = (measured, expected, measured-expected)
        return result

    def validate(self):
        # Nominal AB/BD/DC/AC lengths must never reject the user's teaching.
        # Mathematical degeneracy is checked separately when fitting a map.
        return self.report()

    def to_dict(self):
        return dict(version=1, machine=self.machine, signature=self.signature,
                    expected=self.expected, marker_diameter=self.marker_diameter,
                    operation=self.operation, fine_points=self.fine_points, fine_basis=self.fine_basis)

    def height_basis(self):
        return [self.operation['height_enabled'], self.operation['camera_distance_mm'], self.operation['screen_height_mm']]

    def corrected(self, point):
        if not self.operation.get('fine_enabled') or len(self.fine_points) < 3:
            return point
        if self.fine_basis is not None and self.fine_basis != self.height_basis():
            raise ValueError('Yükseklik ayarları değişti; ekran ince ayarını temizleyip yeniden öğretin veya kapatın.')
        key = repr(self.fine_points)
        if key != self._correction_key:
            self._correction = SurfaceCorrection(self.fine_points)
            self._correction_key = key
        return self._correction.apply(point)

    @classmethod
    def from_dict(cls, data):
        if not isinstance(data, dict) or data.get('version') != 1:
            raise ValueError('Pico Camera profil dosyası değil.')
        obj = cls()
        obj.expected = {e: numeric(data.get('expected', EXPECTED)[e], .001, 1000) for e in EXPECTED}
        # Ignore legacy tolerance fields: lengths are no longer an acceptance gate.
        obj.marker_diameter = numeric(data.get('marker_diameter', 2), .1, 20)
        operation = data.get('operation', {})
        if not isinstance(operation, dict):
            raise ValueError('Geçersiz kamera/Z ayarları.')
        obj.operation['path_filter'] = filter_settings(operation.get('path_filter'))
        for key in ('safe_z', 'touch_z'):
            obj.operation[key] = numeric(operation.get(key, obj.operation[key]), 0, 110)
        for key in ('xy_speed', 'z_speed', 'swipe_speed'):
            obj.operation[key] = numeric(operation.get(key, obj.operation[key]), 0)
            if obj.operation[key] <= 0:
                raise ValueError('Kayıtlı hız sıfırdan büyük olmalı.')
        obj.operation['frame_wait_ms'] = numeric(operation.get('frame_wait_ms', 500), 0, 10000)
        obj.operation['camera_distance_mm'] = numeric(operation.get('camera_distance_mm', 170), 1, 10000)
        obj.operation['screen_height_mm'] = numeric(operation.get('screen_height_mm', 8), 0, 1000)
        if type(operation.get('height_enabled', True)) is not bool:
            raise ValueError('Geçersiz yükseklik telafisi anahtarı.')
        obj.operation['height_enabled'] = operation.get('height_enabled', True)
        if type(operation.get('fine_enabled', False)) is not bool:
            raise ValueError('Geçersiz ince ayar anahtarı.')
        obj.operation['fine_enabled'] = operation.get('fine_enabled', False)
        ramps = operation.get('ramps', obj.operation['ramps'])
        if not isinstance(ramps, dict):
            raise ValueError('Geçersiz kamera rampa ayarları.')
        for a in 'XYZ':
            axis = ramps.get(a, {})
            if not isinstance(axis, dict):
                raise ValueError('Geçersiz eksen rampa ayarları.')
            for key in ('ramp_up_ms', 'ramp_down_ms'):
                value = axis.get(key, True)
                if type(value) is not bool:
                    raise ValueError('Rampa açık/kapalı olmalı.')
                obj.operation['ramps'][a][key] = value
        index = numeric(operation.get('camera_index', 0), 0, 20)
        if index != int(index) or operation.get('backend', 'DSHOW') not in ('DSHOW', 'MSMF', 'HIKROBOT') or type(operation.get('allow_outside', False)) is not bool:
            raise ValueError('Geçersiz kamera ayarları.')
        obj.operation.update(camera_index=int(index), backend=operation.get('backend', 'DSHOW'),
                             allow_outside=operation.get('allow_outside', False))
        exposure = operation.get('exposure_us')
        if exposure is not None:
            obj.operation['exposure_us'] = numeric(exposure, 0, 1e12)
        if obj.operation['safe_z'] >= obj.operation['touch_z']:
            raise ValueError('Kayıtlı geçiş Z, dokunma Z değerinden küçük olmalı.')
        machine = data.get('machine', {})
        if not isinstance(machine, dict) or not set(machine).issubset(ALL_LABELS):
            raise ValueError('Geçersiz referans kayıtları.')
        for label, xyz in machine.items():
            if not isinstance(xyz, (list, tuple)) or len(xyz) != 3:
                raise ValueError('Geçersiz motor referansı.')
            obj.record(label, xyz, data.get('signature'))
        points = data.get('fine_points', [])
        if not isinstance(points, list):
            raise ValueError('Geçersiz ince ayar noktaları.')
        for sample in points:
            if not isinstance(sample, dict):
                raise ValueError('Geçersiz ince ayar noktası.')
            checked = {}
            for key in ('nominal', 'actual'):
                xy = sample.get(key)
                if not isinstance(xy, (list, tuple)) or len(xy) != 2:
                    raise ValueError('İnce ayar XY noktası olmalı.')
                checked[key] = [numeric(v) for v in xy]
            for i, a in enumerate('XY'):
                numeric(checked['actual'][i], 0, LIMITS[a])
            obj.fine_points.append(checked)
        if len(obj.fine_points) >= 3:
            SurfaceCorrection(obj.fine_points)
        basis = data.get('fine_basis')
        if basis is not None:
            if not isinstance(basis, list) or len(basis) != 3 or type(basis[0]) is not bool:
                raise ValueError('Geçersiz ince ayar yükseklik kaydı.')
            obj.fine_basis = [basis[0], numeric(basis[1], 1, 10000), numeric(basis[2], 0, 1000)]
        return obj

    def save(self, path):
        self.validate()
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_suffix('.tmp')
        temporary.write_text(json.dumps(self.to_dict(), indent=2, allow_nan=False), encoding='utf-8')
        temporary.replace(path)

    @classmethod
    def load(cls, path):
        path = Path(path)
        if path.stat().st_size > 100000:
            raise ValueError('Profil dosyası çok büyük.')
        return cls.from_dict(json.loads(path.read_text(encoding='utf-8')))


def click_job(profile, pixels, h, point, safe_z=70, touch_z=100, xy_speed=30, z_speed=5, air=False, allow_outside=False, image_center=None):
    profile.validate()
    polygon = [pixels[a] for a in reference_labels(pixels, profile.machine)]
    if not allow_outside and not inside(point, polygon):
        raise ValueError('Hedef A-B-D-C referans alanının dışında.')
    x, y = profile.corrected(nominal_target(profile, h, point, image_center))
    # Do not apply V3 paper/table inversion again: destination coordinates
    # came directly from the four actual machine touch positions.
    for axis, coordinate in (('X', x), ('Y', y)):
        try:
            numeric(coordinate, 0, LIMITS[axis])
        except ValueError:
            raise ValueError(f'Hesaplanan {axis} hedefi {coordinate:g} mm. Makine aralığı 0–{LIMITS[axis]:g} mm.') from None
    safe_z, touch_z = numeric(safe_z, 0, 110), numeric(touch_z, 0, 110)
    if safe_z >= touch_z:
        raise ValueError('Geçiş Z değeri dokunma Z değerinden küçük olmalı.')
    for speed in (xy_speed, z_speed):
        numeric(speed, 0)
        if speed <= 0:
            raise ValueError('Hız sıfırdan büyük olmalı.')
    commands = [dict(cmd='abs', axis='Z', position=safe_z, speed=z_speed),
                dict(cmd='line', x=x, y=y, speed=xy_speed)]
    if not air:
        commands.append(dict(cmd='abs', axis='Z', position=touch_z, speed=z_speed))
    commands.append(dict(cmd='abs', axis='Z', position=safe_z, speed=z_speed))
    return (x, y), commands


def interaction_job(profile, pixels, h, start, end=None, safe_z=70, touch_z=100,
                    xy_speed=30, z_speed=5, swipe_speed=30, air=False, allow_outside=False,
                    path=None, image_center=None, path_filter=None):
    """Validate the entire gesture before any motion. Always retract before X0."""
    profile.last_path_filter=None
    options = dict(safe_z=safe_z, touch_z=touch_z, xy_speed=xy_speed, z_speed=z_speed,
                   air=air, allow_outside=allow_outside, image_center=image_center)
    first, commands = click_job(profile, pixels, h, start, **options)
    last = None
    if end is not None or path is not None:
        points = [start, end] if path is None else list(path)
        if len(points) < 2 or math.dist(points[0], start) > 1e-6:
            raise ValueError('Kaydırma yolu başlangıçtan itibaren en az iki nokta içermeli.')
        destinations = []
        previous = first
        # Every vertex is checked before returning any commands. Intermediate
        # samples also follow nonlinear surface correction along each segment.
        for a, b in zip(points, points[1:]):
            divisions = max(1, math.ceil(math.dist(a, b)/4)) if profile.operation.get('fine_enabled') else 1
            for i in range(1, divisions+1):
                p = tuple(a[k]+(b[k]-a[k])*i/divisions for k in range(2))
                xy, _ = click_job(profile, pixels, h, p, **options)
                if math.dist(previous, xy) >= 1e-6:
                    destinations.append(xy)
                    previous = xy
        last = previous
        numeric(swipe_speed, 0)
        if swipe_speed <= 0:
            raise ValueError('Kaydırma hızı sıfırdan büyük olmalı.')
        if not destinations:
            raise ValueError('Kaydırma yolu sıfır uzunlukta olamaz.')
        if path_filter is not None:
            filtered=smooth_path([first]+destinations,path_filter)
            profile.last_path_filter=dict(input_points=1+len(destinations),output_points=len(filtered),**filter_settings(path_filter))
            destinations=filtered[1:]
            last=filtered[-1]
        commands = commands[:-1]
        commands.extend(dict(cmd='line', x=xy[0], y=xy[1], speed=swipe_speed,
                             **({'_stroke':True} if path_filter is not None else {})) for xy in destinations)
        commands.append(dict(cmd='abs', axis='Z', position=safe_z, speed=z_speed))
    commands.append(dict(cmd='abs', axis='X', position=0.0, speed=xy_speed))
    return (first, last), commands
