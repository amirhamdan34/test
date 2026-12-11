"""Windows Tk interface. Run with --demo to exercise without hardware."""
import argparse
import json
import math
import os
from pathlib import Path
import time
import tkinter as tk
from tkinter import ttk, messagebox
import uuid

from link import DemoLink, SerialLink
from controller import PROTOCOL, FIRMWARE, MACHINE_LIMITS
from drawing import DrawingPanel
from camera_panel import CameraPanel
from ramps import KEYS
from auto_panel import AutoPanel
from path_filter import DEFAULTS as FILTER_DEFAULTS, settings as validate_filter

AXES = ('X', 'Y', 'Z')
SETTINGS = Path(os.environ.get('LOCALAPPDATA', str(Path.home()))) / 'PicoCameraAuto_2_8' / 'settings.json'
LEGACY_SETTINGS = SETTINGS.parent.parent / 'PicoCamera' / 'settings.json'
PALETTE = {
    'primary': '#5426A8',
    'primary_hover': '#7848D8',
    'accent': '#A78BFA',
    'soft': '#EDE7FA',
    'background': '#F7F5FC',
    'surface': '#FFFFFF',
    'camera': '#151426',
    'text': '#211B35',
    'secondary': '#716982',
    'border': '#E3DDF0',
    'success': '#16845B',
    'warning': '#D99A24',
    'danger': '#C93636',
}
DEFAULT = dict(pulse_rev=200, mm_rev=8.0, min_mm=0.0,
               max_mm=235.0, soft_limits=True, invert_dir=False, ramp_up_ms=150, ramp_down_ms=150,
               ramp_up_enabled=True, ramp_down_enabled=True)

ERRORS = {
    'ZERO_REQUIRED': 'Önce bu eksende mevcut konumu sıfırlayın.',
    'DISARMED': 'Önce hareket iznini açın.',
    'BUSY': 'Başka bir hareket sürüyor; bitmesini bekleyin veya STOP kullanın.',
    'POSITIVE_SPEED_REQUIRED': 'Hız sıfırdan büyük olmalı.',
    'SOFT_LIMIT': 'İstenen hareket yazılımsal sınırların dışında.',
    'NOT_CONFIGURED': 'Kalibrasyonu Pico’ya uygulayın.',
    'NO_SESSION': 'Oturum kapandı. Bağlantıyı yeniden kurun.',
    'LINK_TIMEOUT': 'Bağlantı zaman aşımı. Yeniden bağlanın.',
    'ZERO_OUTSIDE_LIMITS': 'Sınırlar 0 mm konumunu içermeli.',
}


class App:
    def __init__(self, root, demo=False):
        self.root = root
        root.configure(bg=PALETTE['background'])
        for sequence in ('<MouseWheel>', '<Button-4>', '<Button-5>'):
            root.bind_class('RemaWheel', sequence, self.scroll_under_pointer)
        root.bind_all('<Map>', self.register_wheel_widget, add='+')
        self.settings_path = SETTINGS
        self.link = None
        self.state = None
        self.session = ''
        self.ident = 0
        self.ready = False
        self.last_rx = 0.0
        self.next_ping = 0.0
        self.pending = {}
        self.settings = {a: DEFAULT.copy() for a in AXES}
        new_settings = SETTINGS.exists()
        try:
            saved = json.loads((SETTINGS if SETTINGS.exists() else LEGACY_SETTINGS).read_text(encoding='utf-8'))
            for a in AXES:
                if isinstance(saved.get(a), dict):
                    self.settings[a].update({k: saved[a][k] for k in DEFAULT if k in saved[a]})
        except (OSError, ValueError, AttributeError):
            pass
        for a in AXES:
            lo, hi = self.settings[a]['min_mm'], self.settings[a]['max_mm']
            valid = new_settings and isinstance(lo, (int, float)) and isinstance(hi, (int, float)) and 0 <= lo < hi <= MACHINE_LIMITS[a]
            self.settings[a].update(min_mm=lo if valid else 0.0,
                                    max_mm=hi if valid else MACHINE_LIMITS[a], soft_limits=True)
        self.motion_buttons = []
        self.cal = {}
        self.controls = {}
        self.path_filter_enabled=tk.BooleanVar(value=True)
        self.path_filter_values={k:tk.StringVar(value=str(v)) for k,v in FILTER_DEFAULTS.items() if k!='enabled'}
        root.title('Pico Camera Auto 3.1 • Sensör altında dikdörtgen tarama')
        root.geometry(f'1120x{min(880, root.winfo_screenheight() - 80)}')
        root.minsize(1020, 700)
        style = ttk.Style()
        style.theme_use('clam')
        style.configure('TButton', padding=7, background=PALETTE['surface'],
                        foreground=PALETTE['text'], bordercolor=PALETTE['border'],
                        lightcolor=PALETTE['surface'], darkcolor=PALETTE['border'])
        style.map('TButton',
                  background=[('active', PALETTE['soft']), ('disabled', PALETTE['background'])],
                  foreground=[('disabled', PALETTE['secondary'])],
                  bordercolor=[('active', PALETTE['accent'])])
        style.configure('TLabel', padding=3, background=PALETTE['background'],
                        foreground=PALETTE['text'])
        style.configure('TFrame', background=PALETTE['background'])
        style.configure('TLabelframe', background=PALETTE['background'],
                        foreground=PALETTE['text'], bordercolor=PALETTE['border'])
        style.configure('TLabelframe.Label', background=PALETTE['background'],
                        foreground=PALETTE['primary'])
        style.configure('TNotebook', background=PALETTE['background'],
                        borderwidth=0)
        style.configure('TNotebook.Tab', padding=(12, 8),
                        background=PALETTE['soft'], foreground=PALETTE['secondary'],
                        bordercolor=PALETTE['border'])
        style.map('TNotebook.Tab',
                  background=[('selected', PALETTE['primary']), ('active', PALETTE['accent'])],
                  foreground=[('selected', '#FFFFFF'), ('active', PALETTE['text'])])
        style.configure('TEntry', fieldbackground=PALETTE['surface'],
                        foreground=PALETTE['text'], bordercolor=PALETTE['border'])
        style.map('TEntry', bordercolor=[('focus', PALETTE['accent'])])
        style.configure('TCombobox', fieldbackground=PALETTE['surface'],
                        foreground=PALETTE['text'], bordercolor=PALETTE['border'],
                        arrowcolor=PALETTE['primary'])
        style.map('TCombobox', bordercolor=[('focus', PALETTE['accent'])])
        style.configure('TCheckbutton', background=PALETTE['background'],
                        foreground=PALETTE['text'])
        style.map('TCheckbutton',
                  background=[('active', PALETTE['soft'])],
                  foreground=[('disabled', PALETTE['secondary'])])
        top = ttk.Frame(root, padding=10)
        top.pack(fill='x')
        ttk.Label(top, text='USB seri port').pack(side='left')
        self.port = ttk.Combobox(top, width=23, state='readonly')
        self.port.pack(side='left', padx=6)
        ttk.Button(top, text='Portları yenile', command=self.refresh_ports).pack(side='left')
        self.connect_button = ttk.Button(top, text='Bağlan', command=self.connect)
        self.connect_button.pack(side='left', padx=6)
        ttk.Button(top, text='Bağlantıyı kes', command=self.disconnect).pack(side='left')
        self.arm_button = ttk.Button(top, text='Hareket iznini aç', command=lambda: self.send('arm'))
        self.arm_button.pack(side='left', padx=12)
        tk.Button(top, text='ACİL STOP [Esc]', bg=PALETTE['danger'], fg='white', font=('Segoe UI', 12, 'bold'),
                  command=self.stop, padx=22, pady=5).pack(side='right')
        self.banner = tk.StringVar(value='Pico Camera • BAĞLI DEĞİL • Hareket izni kapalı')
        ttk.Label(root, textvariable=self.banner, font=('Segoe UI', 12, 'bold')).pack(fill='x', padx=12)
        ramp_bar = ttk.Frame(root)
        ramp_bar.pack(fill='x', padx=12)
        ttk.Label(ramp_bar, text='S eğrisi • Küçük süre: hızlı tepki • Büyük süre: daha yumuşak geçiş').pack(side='left')
        self.soft_button = ttk.Button(ramp_bar, text='Yumuşak duruş', command=self.soft_stop)
        self.soft_button.pack(side='right')
        ttk.Label(root, text='Pico Camera • X tabla: 0–235 • Y kafa sol→sağ: 0–217 • Z kafa üst→alt: 0–110 mm • Koordineli XY').pack(fill='x', padx=12)
        tabs = ttk.Notebook(root)
        tabs.pack(fill='both', expand=True, padx=12, pady=8)
        motion = self.scroll_tab(tabs, '  Hareket  ')
        calibration = self.scroll_tab(tabs, '  Kalibrasyon ve sınırlar  ')
        for a in AXES:
            self.build_motion(motion, a)
        ttk.Label(motion, text='Jog: Her tıklama girilen mesafe kadar hareket eder. Basılı tutma / otomatik tekrar yok.\n'
                  'Hareket sırasında gösterilen konum başlangıç değeridir; kesin sayaç hareket bitince güncellenir.\n'
                  'Sayaç, gönderilen darbeleri izler; fiziksel konumu veya motorun adım kaçırmasını ölçmez.').pack(anchor='w', pady=12)
        for a in AXES:
            self.build_cal(calibration, a)
        self.drawing = DrawingPanel(self, tabs)
        self.camera = CameraPanel(self, tabs)
        self.auto = AutoPanel(self, tabs)
        self.load_path_filter()
        ttk.Label(calibration, text='pulse/rev = sürücü mikrostep ayarı dahil bir motor turundaki STEP darbesi sayısı.\n'
                  'mm/rev = bir motor turundaki doğrusal hareket (aktarma oranı dahil).\n'
                  'Uygula: Bu eksenin sıfır bilgisini siler. Ayarlar bilgisayarda saklanır; her bağlantıda Pico’ya gönderilir.\n'
                  'Kalkış ve duruş S eğrisiyle yumuşatılır. İlk denemeyi düşük hızla yapın.').pack(anchor='w', pady=8)
        self.feedback = tk.StringVar(value='Hazır. Kalibrasyon değerlerini doğrulayın.')
        feedback_label = ttk.Label(root, textvariable=self.feedback, wraplength=1060, foreground=PALETTE['danger'])
        self.log = tk.Text(root, height=3, state='disabled', font=('Consolas', 9))
        # Reserve the footer before allowing the notebook to consume space.
        tabs.pack_forget()
        self.log.pack(side='bottom', fill='x', padx=12, pady=(5, 12))
        feedback_label.pack(side='bottom', fill='x', padx=12)
        tabs.pack(fill='both', expand=True, padx=12, pady=8)
        root.bind('<Escape>', lambda event: self.stop())
        root.protocol('WM_DELETE_WINDOW', self.close)
        self.refresh_ports()
        if demo:
            self.port.set('SIMÜLATÖR')
            # Let Windows finish the first window layout before starting the
            # firmware heartbeat deadline (especially on high-DPI desktops).
            root.after(300, self.connect)
        self.render()
        root.after(50, self.pump)

    @staticmethod
    def register_wheel_widget(event):
        widget = event.widget
        if isinstance(widget, tk.Misc) and 'RemaWheel' not in widget.bindtags():
            widget.bindtags(('RemaWheel', *widget.bindtags()))

    @staticmethod
    def scroll_under_pointer(event):
        widget = event.widget
        delta = getattr(event, 'delta', 0)
        direction = -1 if delta > 0 or getattr(event, 'num', None) == 4 else 1
        units = direction * max(1, abs(delta) // 120)
        scroll_area = False
        while isinstance(widget, tk.Misc):
            target = getattr(widget, 'wheel_scroll_target', None)
            if target is None and isinstance(widget, (tk.Listbox, ttk.Treeview, tk.Text)):
                target = widget
            if target is not None:
                scroll_area = True
                first, last = target.yview()
                if (units < 0 and first > 0) or (units > 0 and last < 1):
                    target.yview_scroll(units, 'units')
                    return 'break'
            widget = widget.master
        return 'break' if scroll_area else None

    def scroll_tab(self, tabs, title):
        outer = ttk.Frame(tabs)
        tabs.add(outer, text=title)
        bar = ttk.Scrollbar(outer, orient='vertical')
        bar.pack(side='right', fill='y')
        canvas = tk.Canvas(outer, highlightthickness=0, yscrollcommand=bar.set)
        canvas.pack(fill='both', expand=True)
        bar.configure(command=canvas.yview)
        outer.wheel_scroll_target = canvas
        canvas.wheel_scroll_target = canvas
        inner = ttk.Frame(canvas, padding=12)
        item = canvas.create_window(0, 0, anchor='nw', window=inner)
        inner.bind('<Configure>', lambda event: canvas.configure(scrollregion=canvas.bbox('all')))
        canvas.bind('<Configure>', lambda event: canvas.itemconfigure(item, width=event.width))
        return inner

    def build_motion(self, parent, a):
        frame = ttk.LabelFrame(parent, text=f'{a} ekseni', padding=10)
        frame.pack(fill='x', pady=5)
        c = self.controls[a] = {}
        c['status'] = tk.StringVar(value='Konum bilinmiyor')
        ttk.Label(frame, textvariable=c['status'], wraplength=960).grid(row=0, column=0, columnspan=8, sticky='w')
        for col, (key, label, default) in enumerate((('jog', 'Jog mesafesi (mm)', '1'), ('speed', 'Hız (mm/s)', '1'), ('target', 'ABS hedef (mm)', '0'))):
            inner = ttk.Frame(frame)
            inner.grid(row=1, column=col, padx=5, sticky='w')
            ttk.Label(inner, text=label).pack(side='left')
            c[key] = tk.StringVar(value=default)
            ttk.Entry(inner, textvariable=c[key], width=9).pack(side='left')
        for col, (text, command) in enumerate((('Jog − geri', lambda: self.jog(a, -1)),
                                              ('Jog + ileri', lambda: self.jog(a, 1)),
                                              ('Home yapıldı varsay / Sıfırla', lambda: self.send('zero', axis=a)),
                                              ('ABS START', lambda: self.absolute(a)))):
            button = ttk.Button(frame, text=text, command=command)
            button.grid(row=2, column=col, sticky='w', padx=5, pady=(8, 0))
            self.motion_buttons.append((button, text.startswith('Home'), a, text == 'ABS START'))
        ramp_frame = ttk.Frame(frame)
        ramp_frame.grid(row=3, column=0, columnspan=4, sticky='w', padx=5, pady=(8, 0))
        for key, label in (('ramp_up_ms', 'Kalkış yumuşaklığı (ms)'), ('ramp_down_ms', 'Duruş yumuşaklığı (ms)')):
            enabled = key.replace('_ms', '_enabled')
            c[enabled] = tk.BooleanVar(value=bool(self.settings[a][enabled]))
            ttk.Checkbutton(ramp_frame, text='Kalkış açık' if key == 'ramp_up_ms' else 'Duruş açık',
                            variable=c[enabled], command=lambda axis=a: self.save_ramp_controls(axis)).pack(side='left')
            ttk.Label(ramp_frame, text=label).pack(side='left')
            c[key] = tk.StringVar(value=str(self.settings[a][key]))
            ttk.Entry(ramp_frame, textvariable=c[key], width=9).pack(side='left', padx=(0, 14))
        ttk.Label(ramp_frame, text='Sonraki harekette uygulanır').pack(side='left')

    def build_cal(self, parent, a):
        frame = ttk.LabelFrame(parent, text=f'{a} kalibrasyonu', padding=8)
        frame.pack(fill='x', pady=4)
        values = self.cal[a] = {}
        for key in ('ramp_up_ms', 'ramp_down_ms'):
            values[key] = self.controls[a][key]
        labels = [('pulse_rev', 'pulse/rev'), ('mm_rev', 'mm/rev'),
                  ('min_mm', 'Alt sınır mm'), ('max_mm', 'Üst sınır mm')]
        for col, (key, label) in enumerate(labels):
            ttk.Label(frame, text=label).grid(row=0, column=col, sticky='w', padx=4)
            values[key] = tk.StringVar(value=str(self.settings[a][key]))
            ttk.Entry(frame, textvariable=values[key], width=15).grid(row=1, column=col, padx=4)
        ttk.Label(frame, text='Tur hızı mm/s').grid(row=0, column=5, padx=4)
        ttk.Entry(frame, textvariable=self.controls[a]['speed'], width=12).grid(row=1, column=5, padx=4)
        for col, (key, label) in enumerate((('soft_limits', 'Soft limit açık'), ('invert_dir', 'DIR yönünü tersle'))):
            values[key] = tk.BooleanVar(value=bool(self.settings[a][key]))
            check = ttk.Checkbutton(frame, text=label, variable=values[key])
            check.grid(row=2, column=col, sticky='w')
            if key == 'soft_limits':
                check.configure(state='disabled')
        button = ttk.Button(frame, text='Uygula ve kaydet', command=lambda: self.apply_config(a))
        button.grid(row=2, column=2, pady=5)
        self.motion_buttons.append((button, True, a, False))
        for col, sign in ((3, -1), (4, 1)):
            button = ttk.Button(frame, text=f'Tam tur {"− geri" if sign < 0 else "+ ileri"}', command=lambda s=sign: self.turn(a, s))
            button.grid(row=2, column=col, padx=4)
            self.motion_buttons.append((button, False, a, False))
        ttk.Label(frame, textvariable=self.controls[a]['status']).grid(row=3, column=0, columnspan=5, sticky='w')

    def note(self, text):
        self.feedback.set(text)
        self.log.configure(state='normal')
        self.log.insert('end', time.strftime('%H:%M:%S') + '  ' + text + '\n')
        if int(self.log.index('end-1c').split('.')[0]) > 150:
            self.log.delete('1.0', '30.0')
        self.log.see('end')
        self.log.configure(state='disabled')

    def refresh_ports(self):
        ports = ['SIMÜLATÖR']
        try:
            from serial.tools import list_ports
            ports += [p.device for p in list_ports.comports()]
        except ImportError:
            pass
        self.port['values'] = ports
        if self.port.get() not in ports:
            self.port.set(ports[-1])

    def connect(self):
        self.disconnect()
        try:
            self.link = DemoLink() if self.port.get() == 'SIMÜLATÖR' else SerialLink(self.port.get())
            self.session = uuid.uuid4().hex
            self.ident = 0
            self.last_rx = time.monotonic()
            self.send('hello', protocol=PROTOCOL)
            self.note('Bağlantı doğrulanıyor…')
        except Exception as exc:
            self.disconnect()
            self.note(str(exc))

    def send(self, cmd, **kwargs):
        if not self.link:
            return
        self.ident += 1
        msg = dict(cmd=cmd, id=self.ident, session=self.session, **kwargs)
        self.pending[self.ident] = (cmd, kwargs)
        try:
            self.link.send(msg)
        except Exception as exc:
            self.disconnect()
            self.note('Bağlantı hatası: ' + str(exc))
            return None
        return self.ident

    def stop(self):
        if hasattr(self, 'auto'):
            self.auto.cancel()
        if hasattr(self, 'camera'):
            self.camera.cancel_action()
        if hasattr(self, 'drawing'):
            self.drawing.job.cancel()
        if self.link:
            self.send('stop')
            self.note('STOP gönderildi; hareket izni kapatılıyor.')

    def soft_stop(self):
        if hasattr(self, 'auto'):
            self.auto.cancel('Yumuşak duruş; otomatik akış iptal edildi.')
        if hasattr(self, 'camera'):
            self.camera.cancel_action()
        if hasattr(self, 'drawing'):
            self.drawing.job.cancel()
        if self.link:
            self.send('soft_stop')
            self.note('Yumuşak duruş istendi; motor S eğrisiyle yavaşlayacak.')

    def disconnect(self):
        if hasattr(self, 'auto'):
            self.auto.cancel('Bağlantı kapandı; otomatik akış iptal edildi.')
        if hasattr(self, 'camera'):
            self.camera.disconnect()
        if hasattr(self, 'drawing'):
            self.drawing.job.cancel('Bağlantı kapandı; çizim kuyruğu iptal edildi.')
        link, self.link = self.link, None
        if link:
            try:
                link.send({'cmd': 'stop'})
            except Exception:
                pass
            link.close()
        self.ready = False
        self.state = None
        self.pending.clear()
        if hasattr(self, 'banner'):
            self.render()

    def value(self, var):
        value = float(var.get().strip().replace(',', '.'))
        if not math.isfinite(value):
            raise ValueError('Sonlu bir sayı girin.')
        return value

    def field_value(self, var, label, low=None, high=None, *, whole=False):
        try:
            value = self.value(var)
        except ValueError:
            raise ValueError(f'{label} için sayı girin (girilen: {var.get().strip() or "boş"}).') from None
        if low is not None and value < low or high is not None and value > high:
            expected = f'{low:g}–{high:g}' if high is not None else f'en az {low:g}'
            raise ValueError(f'{label} {expected} olmalı (girilen: {value:g}).')
        if whole and not value.is_integer():
            raise ValueError(f'{label} tam sayı olmalı (girilen: {value:g}).')
        return value

    def get_path_filter(self):
        enabled=self.path_filter_enabled.get();values={}
        for k,var in self.path_filter_values.items():
            try:
                value=self.value(var)
                if value<=0:raise ValueError('Pozitif ölçü gerekli.')
                values[k]=value
            except ValueError:
                if enabled:raise
                values[k]=FILTER_DEFAULTS[k]
        return validate_filter(dict(enabled=enabled,**values))

    def load_path_filter(self):
        try:
            config=validate_filter(json.loads((self.settings_path.parent/'path_filter.json').read_text(encoding='utf-8')))
            self.path_filter_enabled.set(config['enabled'])
            for key,var in self.path_filter_values.items():var.set(str(config[key]))
        except (OSError,ValueError):pass

    def save_path_filter(self,note=True):
        if isinstance(self.link,DemoLink) or (hasattr(self,'camera') and self.camera.demo_only):return
        try:
            config=self.get_path_filter();folder=self.settings_path.parent;folder.mkdir(parents=True,exist_ok=True)
            temp=folder/'path_filter.tmp';temp.write_text(json.dumps(config,indent=2),encoding='utf-8');temp.replace(folder/'path_filter.json')
            if note:self.note('PC yol filtresi ayarları kaydedildi.')
        except (OSError,ValueError) as exc:
            if note:self.note('Yol filtresi kaydedilemedi: '+str(exc))

    def build_path_filter_controls(self,parent):
        ttk.Label(parent,text='PC çizim / kaydırma filtresi',font=('Segoe UI',10,'bold')).pack(anchor='w',pady=(8,0))
        ttk.Checkbutton(parent,text='Yakın noktaları birleştir / köşeleri yuvarla',variable=self.path_filter_enabled).pack(anchor='w')
        for key,label in [('tolerance_mm','En fazla yol sapması mm'),('radius_mm','İstenen köşe yarıçapı mm'),('min_segment_mm','Yakın nokta eşiği mm')]:
            row=ttk.Frame(parent);row.pack(fill='x')
            ttk.Label(row,text=label,width=26).pack(side='left')
            ttk.Entry(row,textvariable=self.path_filter_values[key],width=7).pack(side='left')
        ttk.Label(parent,text='2.3: Çok noktalı yollar Pico tamponunda akıcı yürütülür. Virajlarda otomatik yavaşlar. Bu kutu yalnız şekil filtresini kapatır; Z ve tek tık ayrı kalır.',wraplength=290).pack(anchor='w')
        ttk.Button(parent,text='Filtre ayarlarını kaydet',command=self.save_path_filter).pack(anchor='w',pady=3)

    def jog(self, a, sign):
        try:
            distance = self.value(self.controls[a]['jog'])
            if distance <= 0:
                raise ValueError('Jog mesafesi sıfırdan büyük olmalı.')
            self.send('jog', distance=distance * sign, **self.motion_args(a))
        except ValueError as exc:
            self.note('Giriş hatası: ' + str(exc))

    def absolute(self, a):
        try:
            self.send('abs', position=self.value(self.controls[a]['target']), **self.motion_args(a))
        except ValueError as exc:
            self.note('Giriş hatası: ' + str(exc))

    def turn(self, a, direction):
        try:
            self.send('turn', direction=direction, **self.motion_args(a))
        except ValueError as exc:
            self.note('Giriş hatası: ' + str(exc))

    def motion_args(self, a):
        ramps = self.ramp_values(a)
        for key in KEYS:
            if self.controls[a][key.replace('_ms', '_enabled')].get():
                self.settings[a][key] = ramps[key]
        return dict(axis=a, speed=self.value(self.controls[a]['speed']),
                    **ramps)

    def save_ramp_controls(self, a):
        for key in KEYS:
            enabled = key.replace('_ms', '_enabled')
            self.settings[a][enabled] = self.controls[a][enabled].get()
        self.save()

    def ramp_values(self, a, camera=False):
        result = {}
        for key in KEYS:
            enabled = (self.camera.ramp_flags[a][key].get() if camera else
                       self.controls[a][key.replace('_ms', '_enabled')].get())
            value = self.value(self.controls[a][key]) if enabled else 0
            if not 0 <= value <= 60000:
                raise ValueError('Rampa süresi 0–60000 ms olmalı.')
            result[key] = value
        return result

    def apply_config(self, a):
        try:
            c = {k: self.value(self.cal[a][k]) for k in DEFAULT if k not in ('soft_limits', 'invert_dir', 'ramp_up_enabled', 'ramp_down_enabled')}
            c.update({k: self.cal[a][k].get() for k in ('soft_limits', 'invert_dir')})
            self.send('config', axis=a, config=c)
        except ValueError as exc:
            self.note('Kalibrasyon giriş hatası: ' + str(exc))

    def save(self):
        if isinstance(self.link, DemoLink):
            return
        try:
            SETTINGS.parent.mkdir(parents=True, exist_ok=True)
            temp = SETTINGS.with_suffix('.tmp')
            temp.write_text(json.dumps(self.settings, indent=2), encoding='utf-8')
            temp.replace(SETTINGS)
        except OSError as exc:
            self.note('Pico ayarı uygulandı; bilgisayarda kaydedilemedi: ' + str(exc))

    def receive(self, msg):
        if 'link_error' in msg:
            self.disconnect()
            self.note('Bağlantı kesildi: ' + msg['link_error'])
            return
        state = msg.get('state')
        if not isinstance(state, dict) or 'axes' not in state:
            return
        if state.get('protocol') != PROTOCOL or state.get('firmware') != FIRMWARE:
            self.disconnect()
            self.note('Pico Camera 2.3 firmware gerekli. firmware klasöründeki main.py, controller.py ve path_motion.py dosyalarını Pico’ya yükleyip yeniden başlatın.')
            return
        self.last_rx = time.monotonic()
        pending = self.pending.pop(msg.get('id'), None)
        if state.get('session') != self.session:
            self.disconnect()
            self.note('Pico oturumu sonlandı; yeniden bağlanın ve sıfırlayın.')
            return
        self.state = state
        if not msg.get('ok', True):
            error = msg.get('error', 'Bilinmeyen hata')
            self.note(ERRORS.get(error, error))
            if hasattr(self, 'drawing'):
                self.drawing.receive(msg)
            if hasattr(self, 'camera'):
                self.camera.receive(msg)
            return
        if pending:
            cmd, args = pending
            if cmd == 'hello':
                self.ready = True
                self.note('Pico Camera 2.3 firmware doğrulandı. X/Y/Z sıfırlarını tanımlayın; hareket izni kapalı.')
                for a in AXES:
                    self.send('config', axis=a, config=self.settings[a])
            elif cmd == 'config':
                a = args['axis']
                self.settings[a].update(state['axes'][a]['config'])
                self.save()
                self.note(f'{a} kalibrasyonu uygulandı. Bu eksende sıfırlama gerekli.')
            elif cmd not in ('ping', 'status'):
                if cmd in ('jog', 'abs', 'turn'):
                    a = args['axis']
                    # Per-command camera overrides must not replace normal ramps.
                    self.save()
                self.note(f'{args.get("axis", "")} {cmd}: {state["reason"]}')
            if cmd in ('zero', 'config') and hasattr(self, 'camera'):
                self.camera.coordinates_changed()
        if msg.get('event') == 'done':
            self.note(f'{msg["axis"]} hareketi tamamlandı (#{msg["move_id"]}).')
        elif msg.get('event') == 'stopped' and msg.get('reason') == 'SOFT_STOPPED':
            self.note(f'{msg["axis"]} yumuşak durdu; sayaç korundu, hareket izni kapandı.')
        if hasattr(self, 'drawing'):
            self.drawing.receive(msg)
        if hasattr(self, 'camera'):
            self.camera.receive(msg)

    def render(self):
        state = self.state
        active = state.get('active') if state else None
        armed = bool(state and state['armed'])
        job_running = (hasattr(self, 'drawing') and self.drawing.job.running) or (hasattr(self, 'camera') and (self.camera.job.running or self.camera.refreshing))
        job_running = job_running or (hasattr(self, 'auto') and self.auto.flow.running)
        available = bool(self.ready and state and not active and not job_running)
        self.soft_button.configure(state='normal' if active and not active.get('stopping') else 'disabled')
        self.arm_button.configure(state='normal' if available and not armed else 'disabled')
        self.connect_button.configure(state='disabled' if self.link else 'normal')
        mode = 'SİMÜLATÖR' if isinstance(self.link, DemoLink) else 'PICO 2'
        self.banner.set(f'Pico Camera • {mode} • {"HAREKET İZNİ AÇIK" if armed else "Hareket izni kapalı"} • {state["reason"]}' if state else 'Pico Camera • BAĞLI DEĞİL • Konum bilinmiyor')
        for button, setup, a, absolute in self.motion_buttons:
            homed = bool(state and state['axes'][a]['homed'])
            button.configure(state='normal' if available and (setup or armed) and (not absolute or homed) else 'disabled')
        for a in AXES:
            if not state:
                text = 'Konum bilinmiyor • Sıfır tanımlı değil'
            else:
                item = state['axes'][a]
                mm = item['mm']
                pos = f'{mm:.4f} mm' if mm is not None else '—'
                text = f'{pos} • {"SIFIR TANIMLI (varsayılan home)" if item["homed"] else "SIFIR BELİRSİZ / göreli sayaç"}'
                text += f' • Soft limit: {"AÇIK" if item["config"] and item["config"]["soft_limits"] else "KAPALI"}'
                if active and a in active.get('axes', (active['axis'],)):
                    target = active.get('target_' + a.lower(), active.get('target_mm'))
                    text += f' • Hedef: {target:.4f} mm'
                    phases = {'ACCEL': 'Yumuşak kalkış', 'CRUISE': 'Sabit hız', 'DECEL': 'Yumuşak duruş', 'BRAKING': 'Yumuşak fren'}
                    text += ' • ' + phases.get(active.get('phase'), '')
                    if 'peak_speed' in active:
                        text += f' • Hedef hız: {active["requested_speed"]:g} / Tepe: {active["peak_speed"]:g} mm/s'
            self.controls[a]['status'].set(text)
        if hasattr(self, 'drawing'):
            self.drawing.render()
        if hasattr(self, 'camera'):
            self.camera.render()

    def pump(self):
        try:
            self.camera.job.tick()
            self.drawing.job.tick()
            if self.link:
                for msg in self.link.poll():
                    if not self.link:
                        break
                    self.receive(msg)
                now = time.monotonic()
                if self.link and now - self.last_rx > 1.2:
                    self.disconnect()
                    self.note('Pico yanıt vermiyor. Bağlantı kapandı; konum bilgisi kullanılamaz.')
                elif self.link and self.ready and now >= self.next_ping:
                    self.next_ping = now + 0.2
                    self.send('ping')
            self.auto.tick()
            self.render()
        except Exception as exc:
            self.disconnect()
            self.note('İletişim durduruldu: ' + str(exc))
        self.root.after(10 if hasattr(self, 'camera') and self.camera.job.running else 50, self.pump)

    def close(self):
        self.disconnect()
        if hasattr(self, 'camera'):
            self.camera.close()
        self.root.destroy()


def main():
    from settings_migration import migrate_settings
    migrate_settings()
    parser = argparse.ArgumentParser()
    parser.add_argument('--demo', action='store_true')
    args = parser.parse_args()
    root = tk.Tk()
    App(root, args.demo)
    try:
        root.state('zoomed')
    except tk.TclError:
        pass
    root.mainloop()


if __name__ == '__main__':
    main()
