"""Drawing coordinates: X is depth (up on screen), Y is left-to-right."""
import json
import math
import time
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog
from path_filter import smooth_path
from path_commands import compile_paths

LIMIT_X, LIMIT_Y, LIMIT_Z = 155.0, 217.0, 110.0
MACHINE_X = 235.0
EDGE_X = 170.0


def paper_to_machine(point, edge_x=EDGE_X):
    """Outer paper edge is under the head at machine X=edge_x.

    The table carries paper: increasing paper X requires decreasing table X.
    Electrical DIR inversion is a separate, unchanged calibration setting.
    This transform is its own inverse (also used for the position marker).
    """
    finite(edge_x, 0, MACHINE_X)
    x, y = point
    return (edge_x - x, y)


def finite(value, low, high):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not low <= value <= high:
        raise ValueError('Değer çalışma alanının dışında veya geçersiz.')
    return float(value)


def validate_paths(paths, paper_depth=LIMIT_X):
    finite(paper_depth, 1, MACHINE_X)
    if not isinstance(paths, list) or not paths:
        raise ValueError('Önce en az bir çizgi çizin.')
    result, total = [], 0
    for path in paths:
        if not isinstance(path, (list, tuple)) or len(path) < 2:
            raise ValueError('Her çizginin en az iki noktası olmalı.')
        points = []
        for point in path:
            if not isinstance(point, (list, tuple)) or len(point) != 2:
                raise ValueError('Geçersiz çizim noktası.')
            xy = (finite(point[0], 0, paper_depth), finite(point[1], 0, LIMIT_Y))
            if not points or xy != points[-1]:
                points.append(xy)
            total += 1
            if total > 10000:
                raise ValueError('Bir çizimde en fazla 10000 nokta kullanılabilir.')
        if len(points) < 2:
            raise ValueError('Sıfır uzunlukta çizgi çizilemez.')
        result.append(points)
    return result


def build_job(paths, safe_z=70, draw_z=100, feed=10, travel_feed=30, z_feed=5, air=False, edge_x=EDGE_X, paper_depth=LIMIT_X, path_filter=None):
    paths = validate_paths(paths, paper_depth)
    finite(edge_x, 0, MACHINE_X)
    if edge_x - paper_depth < 0:
        raise ValueError('Kâğıdın iç kenarı X hareket alanının dışında. Kâğıt ölçüsünü/hizasını kontrol edin.')
    safe_z = finite(safe_z, 0, LIMIT_Z)
    draw_z = finite(draw_z, 0, LIMIT_Z)
    if safe_z >= draw_z:
        raise ValueError('Z aşağı indikçe artar: geçiş Z değeri çizim Z değerinden küçük olmalı.')
    for speed in (feed, travel_feed, z_feed):
        finite(speed, 0, float('inf'))
        if speed <= 0:
            raise ValueError('Hızlar sıfırdan büyük olmalı.')
    commands = [dict(cmd='abs', axis='Z', position=safe_z, speed=z_feed)]
    for path in paths:
        machine_path = [paper_to_machine(p, edge_x) for p in path]
        if path_filter is not None:machine_path=smooth_path(machine_path,path_filter)
        commands.append(dict(cmd='line', x=machine_path[0][0], y=machine_path[0][1], speed=travel_feed))
        commands.append(dict(cmd='abs', axis='Z', position=safe_z if air else draw_z, speed=z_feed))
        for x, y in machine_path[1:]:
            command = dict(cmd='line', x=x, y=y, speed=feed)
            if path_filter is not None: command['_stroke'] = True
            commands.append(command)
        commands.append(dict(cmd='abs', axis='Z', position=safe_z, speed=z_feed))
    return commands


class PlotJob:
    """Only one command may await completion; stopping drops the whole tail."""
    def __init__(self, send, notify):
        self.send, self.notify = send, notify
        self.running = False
        self.waiting = None
        self.index = 0
        self.commands = []
        self.wait_until = None

    def start(self, commands):
        if self.running:
            raise ValueError('Bir çizim zaten sürüyor.')
        self.commands = compile_paths(commands)
        self.index = 0
        self.running = True
        self.advance()

    def advance(self):
        if self.index >= len(self.commands):
            self.running = False
            self.waiting = None
            self.notify('Çizim tamamlandı; Z geçiş yüksekliğinde.')
            return
        command = self.commands[self.index]
        self.index += 1
        cmd = command['cmd']
        if cmd == 'wait':
            self.waiting = None
            self.wait_until = time.monotonic()+command['seconds']
            return
        self.waiting = self.send(cmd, **{k: v for k, v in command.items() if k != 'cmd'})
        self.wait_for_ack = cmd in ('path_begin','path_chunk')
        if self.waiting is None:
            self.cancel('Çizim durdu: bağlantı yok.')
        else:
            self.notify(f'Çizim adımı {self.index}/{len(self.commands)}')

    def receive(self, msg):
        if not self.running:
            return
        if self.waiting is not None and msg.get('id') == self.waiting:
            if not msg.get('ok', True):
                self.cancel('Çizim durdu: komut reddedildi. Yeni hareket gönderilmedi.')
            elif self.wait_for_ack:
                self.advance()
            elif msg.get('state', {}).get('active') is None and msg.get('state', {}).get('reason') == 'DONE_ZERO_DISTANCE':
                self.advance()
        elif self.waiting is not None and msg.get('event') == 'done' and msg.get('move_id') == self.waiting:
            self.advance()
        elif msg.get('event') == 'stopped':
            self.cancel('Çizim durduruldu; otomatik devam edilmeyecek.')

    def tick(self):
        if self.running and self.wait_until is not None and time.monotonic() >= self.wait_until:
            self.wait_until = None
            self.advance()

    def cancel(self, reason='Çizim iptal edildi; kuyruk temizlendi.'):
        was_running = self.running
        self.running = False
        self.wait_until = None
        self.waiting = None
        self.commands = []
        if was_running:
            self.notify(reason)


class DrawingPanel:
    def __init__(self, app, tabs):
        self.app = app
        self.paths = []
        self.pending = None
        self.drag_points = []
        self.job = PlotJob(app.send, app.note)
        self.frame = ttk.Frame(tabs, padding=8)
        tabs.insert(0, self.frame, text='  Çizim • V3  ')
        tabs.select(self.frame)
        self.tools = []
        toolbar = ttk.Frame(self.frame)
        toolbar.pack(fill='x')
        ttk.Checkbutton(self.frame,text='PC yol filtresi • Ayarlar: Kamera / Otomatik → Hareket',variable=self.app.path_filter_enabled).pack(anchor='w')
        self.mode = tk.StringVar(value='Çizgi')
        ttk.Label(toolbar, text='Basılı tutup sürükleyin:').pack(side='left')
        modes = ttk.Combobox(toolbar, values=('Çizgi', 'Serbest çizim'), textvariable=self.mode, state='readonly', width=15)
        modes.pack(side='left', padx=6)
        self.tools.append(modes)
        for title, callback in (('Son çizgiyi sil', self.undo), ('Temizle', self.clear), ('Kaydet', self.save), ('Aç', self.load)):
            button = ttk.Button(toolbar, text=title, command=callback)
            button.pack(side='left', padx=3)
            self.tools.append(button)
        settings = ttk.Frame(self.frame)
        settings.pack(fill='x', pady=5)
        self.values = {}
        fields = [('safe_z', 'Geçiş Z', '70'), ('draw_z', 'Çizim Z', '100'),
                  ('feed', 'Çizim mm/s', '10'), ('travel_feed', 'Geçiş mm/s', '30'), ('z_feed', 'Z mm/s', '5')]
        for key, label, default in fields:
            ttk.Label(settings, text=label).pack(side='left')
            self.values[key] = tk.StringVar(value=default)
            entry = ttk.Entry(settings, textvariable=self.values[key], width=7)
            entry.pack(side='left', padx=(0, 8))
            self.tools.append(entry)
        geometry_bar = ttk.Frame(self.frame)
        geometry_bar.pack(fill='x')
        for key, label, default in (('paper_depth', 'Kâğıt X boyu (mm)', '155'), ('edge_x', 'Dış kenar hizası • Makine X (mm)', '170')):
            ttk.Label(geometry_bar, text=label).pack(side='left')
            self.values[key] = tk.StringVar(value=default)
            entry = ttk.Entry(geometry_bar, textvariable=self.values[key], width=8)
            entry.pack(side='left', padx=(0, 12))
            entry.bind('<FocusOut>', lambda e: self.redraw())
            entry.bind('<Return>', lambda e: self.redraw())
            self.tools.append(entry)
        ttk.Label(geometry_bar, text='Kâğıt X = dış kenar hizası − tabla X').pack(side='left')
        actions = ttk.Frame(self.frame)
        actions.pack(fill='x')
        self.run_button = ttk.Button(actions, text='Çizimi çalıştır', command=lambda: self.start(False))
        self.run_button.pack(side='left')
        self.air_button = ttk.Button(actions, text='Havada dene • Geçiş Z', command=lambda: self.start(True))
        self.air_button.pack(side='left', padx=6)
        self.info = tk.StringVar(value='X tabla: 0–235 • Y kafa: 0–217 • Z kafa: 0–110')
        ttk.Label(actions, textvariable=self.info).pack(side='left', padx=5)
        ttk.Label(self.frame, text='Kâğıt görünümü: Y →, kâğıt X ↑. Tabla hareketi otomatik dönüştürülür. Siyah: çizim; kesikli gri: geçiş.').pack(anchor='w')
        self.canvas = tk.Canvas(self.frame, bg='#F7F5FC', highlightthickness=1, highlightbackground='#E3DDF0')
        self.canvas.pack(fill='both', expand=True, pady=5)
        self.canvas.bind('<Configure>', lambda e: self.redraw())
        self.canvas.bind('<ButtonPress-1>', self.press)
        self.canvas.bind('<B1-Motion>', self.drag)
        self.canvas.bind('<ButtonRelease-1>', self.release)
        self.canvas.bind('<Motion>', self.cursor)
        self.xy_label = tk.StringVar(value='Sol alt kâğıt X0,Y0 = tabla X170, kafa Y0. Kâğıt X155 = tabla X15.')
        ttk.Label(self.frame, textvariable=self.xy_label).pack(anchor='w')

    def geometry(self):
        width, height = max(160, self.canvas.winfo_width()), max(160, self.canvas.winfo_height())
        scale = min((width - 100) / LIMIT_Y, (height - 65) / self.depth())
        left = (width - LIMIT_Y * scale) / 2
        bottom = height - 30
        return left, bottom, scale

    def pixel(self, point):
        left, bottom, scale = self.geometry()
        return left + point[1] * scale, bottom - point[0] * scale

    def point(self, event, clamp=False):
        left, bottom, scale = self.geometry()
        x, y = (bottom - event.y) / scale, (event.x - left) / scale
        if not clamp and not (0 <= x <= self.depth() and 0 <= y <= LIMIT_Y):
            return None
        return (round(max(0, min(self.depth(), x)), 3), round(max(0, min(LIMIT_Y, y)), 3))

    def press(self, event):
        if self.job.running:
            return
        self.pending = self.point(event)
        self.drag_points = [self.pending] if self.pending else []

    def drag(self, event):
        if self.pending is None or self.job.running:
            return
        point = self.point(event, True)
        if self.mode.get() == 'Çizgi':
            self.drag_points = [self.pending, point]
        elif math.dist(self.drag_points[-1], point) >= 1.0:
            self.drag_points.append(point)
        self.redraw()

    def release(self, event):
        if self.pending is None or self.job.running:
            return
        point = self.point(event, True)
        points = [self.pending, point] if self.mode.get() == 'Çizgi' else self.drag_points + [point]
        self.pending = None
        self.drag_points = []
        try:
            self.paths.extend(validate_paths([points], self.depth()))
        except ValueError:
            pass
        self.redraw()

    def cursor(self, event):
        point = self.point(event)
        if point:
            machine = paper_to_machine(point, self.edge())
            self.xy_label.set(f'Kâğıt: X={point[0]:.2f}, Y={point[1]:.2f} mm → Tabla X={machine[0]:.2f}, kafa Y={machine[1]:.2f} mm • {len(self.paths)} çizgi')

    def depth(self):
        try:
            return finite(self.app.value(self.values['paper_depth']), 1, MACHINE_X)
        except ValueError:
            return LIMIT_X

    def edge(self):
        try:
            return finite(self.app.value(self.values['edge_x']), 0, MACHINE_X)
        except ValueError:
            return EDGE_X

    def redraw(self):
        c = self.canvas
        c.delete('all')
        depth = self.depth()
        p0, p1 = self.pixel((0, 0)), self.pixel((depth, LIMIT_Y))
        c.create_rectangle(p0[0], p1[1], p1[0], p0[1], fill='white', outline='#64748b', width=2)
        for x in range(0, int(depth) + 1, 10):
            a, b = self.pixel((x, 0)), self.pixel((x, LIMIT_Y))
            c.create_line(*a, *b, fill='#e4eaf0')
            if x % 50 == 0:
                c.create_text(a[0] - 8, a[1], text=str(x), anchor='e', fill='#475569')
        for y in range(0, 218, 10):
            a, b = self.pixel((0, y)), self.pixel((depth, y))
            c.create_line(*a, *b, fill='#e4eaf0')
            if y % 50 == 0:
                c.create_text(a[0], a[1] + 12, text=str(y), fill='#475569')
        previous = None
        for i, path in enumerate(self.paths):
            pixels = [self.pixel(p) for p in path]
            if previous:
                c.create_line(*previous, *pixels[0], fill='#94a3b8', dash=(4, 4))
            c.create_line(*(v for p in pixels for v in p), fill='#16324f', width=2)
            c.create_oval(pixels[0][0]-3, pixels[0][1]-3, pixels[0][0]+3, pixels[0][1]+3, fill='#059669', outline='')
            c.create_text(pixels[0][0]+8, pixels[0][1]-8, text=str(i+1), fill='#059669')
            previous = pixels[-1]
        if len(self.drag_points) > 1:
            c.create_line(*(v for p in self.drag_points for v in self.pixel(p)), fill='#0284c7', width=2)
        state = self.app.state
        if state and all(state['axes'][a]['homed'] for a in ('X', 'Y')):
            x, y = state['axes']['X']['mm'], state['axes']['Y']['mm']
            paper = paper_to_machine((x, y), self.edge())
            if 0 <= paper[0] <= depth and 0 <= paper[1] <= LIMIT_Y:
                a, b = self.pixel(paper)
                c.create_line(a-6, b, a+6, b, fill='#dc2626', width=2)
                c.create_line(a, b-6, a, b+6, fill='#dc2626', width=2)
        c.create_text(p1[0], p1[1]-12, text='Y sağa 217 mm →', anchor='e', fill='#334155')
        c.create_text(p0[0], p1[1]-12, text=f'Kâğıt X{depth:g} ↑', anchor='w', fill='#334155')

    def undo(self):
        if not self.job.running and self.paths:
            self.paths.pop()
            self.redraw()

    def clear(self):
        if not self.job.running:
            self.paths.clear()
            self.redraw()

    def save(self):
        try:
            validate_paths(self.paths, self.depth())
            filename = filedialog.asksaveasfilename(defaultextension='.json', filetypes=[('V3 çizim', '*.json')])
            if filename:
                Path(filename).write_text(json.dumps({'version': 3, 'paths': self.paths, 'paper_depth': self.depth(), 'edge_x': self.edge()}, indent=2), encoding='utf-8')
        except (ValueError, OSError) as exc:
            self.app.note(str(exc))

    def load(self):
        filename = filedialog.askopenfilename(filetypes=[('V3 çizim', '*.json')])
        if not filename:
            return
        try:
            if Path(filename).stat().st_size > 2000000:
                raise ValueError('Çizim dosyası çok büyük.')
            data = json.loads(Path(filename).read_text(encoding='utf-8'))
            depth = finite(data.get('paper_depth', LIMIT_X), 1, MACHINE_X)
            edge = finite(data.get('edge_x', EDGE_X), 0, MACHINE_X)
            paths = validate_paths(data['paths'], depth)
            if edge - depth < 0:
                raise ValueError('Kâğıt ölçüsü/hizası hareket alanına sığmıyor.')
            self.paths = paths
            self.values['paper_depth'].set(str(depth))
            self.values['edge_x'].set(str(edge))
            self.redraw()
        except (ValueError, OSError, KeyError, TypeError) as exc:
            self.app.note('Çizim açılamadı: ' + str(exc))

    def start(self, air):
        try:
            if hasattr(self.app, 'auto') and self.app.auto.flow.running:
                raise ValueError('Önce otomatik testi durdurun.')
            if hasattr(self.app, 'camera') and (self.app.camera.job.running or self.app.camera.refreshing):
                raise ValueError('Önce kamera hedef işinin bitmesini bekleyin.')
            state = self.app.state
            if not self.app.ready or not state or state['active'] or not state['armed']:
                raise ValueError('Bağlanın, hareketi bitirin ve hareket iznini açın.')
            if not all(state['axes'][a]['homed'] for a in ('X', 'Y', 'Z')):
                raise ValueError('Önce X, Y ve Z sıfırlarını tanımlayın.')
            commands = build_job(self.paths, **{k: self.app.value(v) for k, v in self.values.items()}, air=air,path_filter=self.app.get_path_filter())
            ramps = {axis: self.app.ramp_values(axis) for axis in 'XYZ'}
            for command in commands:
                coordinates = {'Z': command['position']} if command['cmd'] == 'abs' else {'X': command['x'], 'Y': command['y']}
                for axis, value in coordinates.items():
                    config = state['axes'][axis]['config']
                    if not config['min_mm'] <= value <= config['max_mm']:
                        raise ValueError(f'{axis} hedefi uygulanmış eksen sınırlarının dışında. Çizim başlatılmadı.')
            from ramps import apply_job_ramps
            apply_job_ramps(commands, {a: state['axes'][a]['mm'] for a in 'XYZ'}, ramps)
            self.app.save()
            self.job.start(commands)
        except ValueError as exc:
            self.app.note(str(exc))

    def receive(self, msg):
        self.job.receive(msg)
        self.redraw()

    def render(self):
        camera_busy = hasattr(self.app, 'camera') and (self.app.camera.job.running or self.app.camera.refreshing)
        auto_busy = hasattr(self.app, 'auto') and self.app.auto.flow.running
        available = self.app.ready and self.app.state and not self.app.state['active'] and not self.job.running and not camera_busy and not auto_busy
        self.run_button.configure(state='normal' if available else 'disabled')
        self.air_button.configure(state='normal' if available else 'disabled')
        for widget in self.tools:
            widget.configure(state='disabled' if self.job.running else ('readonly' if isinstance(widget, ttk.Combobox) else 'normal'))
