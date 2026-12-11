"""Continuous camera view with pinned gesture frames and persistent references."""
import json
import math
import os
from pathlib import Path
import time
import tkinter as tk
from tkinter import ttk, filedialog
import numpy as np
from PIL import Image, ImageTk

from camera_capture import CameraCapture
from camera_settings_window import CameraSettingsWindow, filtered_preview, preview_settings, read_preferences
from screen_geometry import centered_in_fixture
from camera_geometry import (LABELS, ALL_LABELS, EXPECTED, FixtureProfile, motor_signature,
                             fit_homography, transform, interaction_job, numeric, reference_labels)
from camera_geometry import SurfaceCorrection, nominal_target, simplify_pointer_path
from drawing import PlotJob
from link import DemoLink
from ramps import apply_job_ramps, KEYS

PROFILE_PATH = Path(os.environ.get('LOCALAPPDATA', str(Path.home()))) / 'PicoCameraAuto_3_1' / 'fixture_calibration.json'
V30_PROFILE = PROFILE_PATH.parent.parent / 'PicoCameraAuto_3_0' / PROFILE_PATH.name
PREVIOUS_PROFILE = PROFILE_PATH.parent.parent / 'PicoCameraAuto_2_8' / PROFILE_PATH.name
LEGACY_PROFILE = PROFILE_PATH.parent.parent / 'PicoCamera' / 'fixture_calibration.json'
ASSETS = Path(__file__).resolve().parents[1] / 'assets'


class CameraPanel:
    def __init__(self, app, tabs):
        self.app = app
        self.capture = None
        self.settings_window = None
        self.preferences_path = PROFILE_PATH.with_name('camera_preferences.json')
        self.camera_preferences = read_preferences(self.preferences_path)
        self.preview_options = preview_settings(self.camera_preferences.get('preview', {}))
        self.camera_selection_saved = False
        self.manual_bounds = None
        self.pan_origin = None
        self.zoom_image_size = None
        self.image = None
        self.image_stamp = 0
        self.frozen = False
        self.preview_live = True
        self.live_block_until = 0.0
        self.pixels = {}
        self.mapping = None
        self.mapping_session = None
        self.target = None
        self.swipe_start = None
        self.swipe_end = None
        self.gesture_path = []
        self.pointer_down = False
        self.gesture_invalid = False
        self.fine_target = None
        self.fine_target_basis = None
        self.clock = time.monotonic
        self.refreshing = False
        self.needs_new_frame = False
        self.workflow = None
        self.completed_jobs = 0
        self.home_cache = None
        self.image_pose_x = None
        self.image_source = None
        self.demo_only = False
        self.profile = FixtureProfile()
        self.view_window = None
        self.sidebar_visible = True
        self.job = PlotJob(app.send, self.job_note)
        self.frame = ttk.Frame(tabs, padding=8)
        tabs.insert(0, self.frame, text='  Pico Camera  ')
        tabs.select(self.frame)
        self.tools = []
        row = ttk.Frame(self.frame)
        row.pack(fill='x')
        self.camera_index = tk.StringVar(value='0')
        self.camera_backends = {'DroidCam / DSHOW': 'DSHOW', 'DroidCam / MSMF': 'MSMF',
                                'Hikrobot': 'HIKROBOT'}
        self.backend = tk.StringVar(value='DSHOW')
        self.camera_label = tk.StringVar(value='DroidCam / DSHOW')
        self.backend.trace_add('write', self.camera_source_changed)
        ttk.Label(row, textvariable=self.camera_label, width=19).pack(side='left')
        for title, callback in (('Kamera ayarları…', self.open_camera_settings),
                                ('Kamerayı aç', self.open_camera), ('Canlı görüntüye dön', self.go_live),
                                ('Görüntüyü sabitle', self.freeze), ('Fotoğraf aç', self.open_photo), ('Demo', self.demo)):
            b = ttk.Button(row, text=title, command=callback)
            b.pack(side='left', padx=3)
            if callback not in (self.go_live, self.open_camera_settings):
                self.tools.append(b)
        row = ttk.Frame(self.frame)
        row.pack(fill='x', pady=2)
        b = ttk.Button(row, text='Kamera konumuna git • X=0 • Yeni görüntü', command=self.return_to_camera)
        b.pack(side='left')
        self.tools.append(b)
        ttk.Button(row, text='Görüntüyü büyüt [F11]', command=self.toggle_large_view).pack(side='right')
        ttk.Button(row, text='Yakınlaştırmayı sıfırla', command=self.reset_zoom).pack(side='right', padx=4)
        self.sidebar_button = ttk.Button(row, text='Ayarları gizle', command=self.toggle_sidebar)
        self.sidebar_button.pack(side='right', padx=4)
        ttk.Label(row, text='Referansları X=0 görüntüsünde eşleştirin. Kamera çalışma boyunca sabit kalmalı.').pack(side='left', padx=8)
        row = ttk.Frame(self.frame)
        row.pack(fill='x', pady=4)
        self.mode = tk.StringVar(value='A merkezi')
        mode = ttk.Combobox(row, values=tuple(a+' merkezi' for a in ALL_LABELS)+('Otomatik dokun / kaydır', 'Hedef önizleme', 'İnce ayar noktası'),
                            textvariable=self.mode, state='readonly', width=24)
        mode.pack(side='left')
        self.tools.append(mode)
        for title, callback in (('Referansları eşleştir (4 / 5)', self.apply_mapping), ('Seçimi uygula', lambda: self.run_selection(False)),
                                ('Seçimi havada dene', lambda: self.run_selection(True))):
            b = ttk.Button(row, text=title, command=callback)
            b.pack(side='left', padx=4)
            self.tools.append(b)
        self.status = tk.StringVar(value='DroidCam’i Windows’ta başlatın. Kamera açılırken hiçbir motor hareket etmez.')
        ttk.Label(self.frame, textvariable=self.status, wraplength=1040).pack(fill='x')
        body = ttk.Frame(self.frame)
        body.pack(fill='both', expand=True)
        self.canvas = tk.Canvas(body, bg='#151426', highlightthickness=0)
        self.normal_canvas = self.canvas
        self.canvas.pack(side='left', fill='both', expand=True)
        self.bind_canvas(self.canvas)
        sidebar = ttk.Frame(body, width=300)
        self.sidebar = sidebar
        sidebar.pack(side='right', fill='y', padx=(8, 0))
        viewport = tk.Canvas(sidebar, width=300, highlightthickness=0)
        bar = ttk.Scrollbar(sidebar, orient='vertical', command=viewport.yview)
        bar.pack(side='right', fill='y')
        viewport.pack(fill='both', expand=True)
        viewport.configure(yscrollcommand=bar.set)
        viewport.wheel_scroll_target = viewport
        sidebar.wheel_scroll_target = viewport
        side = ttk.Frame(viewport)
        item = viewport.create_window(0, 0, anchor='nw', window=side)
        side.bind('<Configure>', lambda e: viewport.configure(scrollregion=viewport.bbox('all')))
        viewport.bind('<Configure>', lambda e: viewport.itemconfigure(item, width=e.width))
        ttk.Label(side, text='1. Ucu gerçek merkezlere dokundurun', font=('Segoe UI', 10, 'bold')).pack(anchor='w')
        self.reference_text = {}
        for a in ALL_LABELS:
            row = ttk.Frame(side)
            row.pack(fill='x', pady=2)
            b = ttk.Button(row, text=a+' XY kaydet', command=lambda name=a: self.record_machine(name), width=11)
            b.pack(side='left')
            self.tools.append(b)
            self.reference_text[a] = tk.StringVar(value='Öğretilmedi')
            ttk.Label(row, textvariable=self.reference_text[a], font=('Consolas', 8)).pack(side='left')
        row = ttk.Frame(side)
        row.pack(fill='x', pady=5)
        for title, callback in (('Kaydet', self.save_profile), ('Profil aç', self.load_profile), ('Yeni gerçek profil', self.new_profile)):
            b = ttk.Button(row, text=title, command=callback)
            b.pack(side='left', padx=2)
            self.tools.append(b)
        b = ttk.Button(side, text='E referansını kaldır (4 noktaya dön)', command=self.remove_e)
        b.pack(anchor='w')
        self.tools.append(b)
        ttk.Label(side, text='A/B/C/D yüzeydeki işaretlerdir; köşe/sınır olmak zorunda değil. E ortalarda ek bir referanstır. Hepsi aynı fiziksel düzlemde olmalı.', wraplength=275).pack(anchor='w')
        ttk.Label(side, text='Merkez mesafeleri: AB 62 / BD 123\nDC 64 / AC 121 mm • Nokta Ø2 mm').pack(anchor='w')
        self.values = {}
        for key, label, default in (('safe_z', 'Geçiş Z', '70'), ('touch_z', 'Dokunma Z', '100'),
                                     ('xy_speed', 'XY geçiş mm/s', '30'), ('z_speed', 'Z hız mm/s', '5'),
                                     ('swipe_speed', 'Kaydırma mm/s', '30'), ('frame_wait_ms', 'Yeni ekran bekleme ms', '500'),
                                     ('camera_distance_mm', 'Lens → ekran mm', '170'),
                                     ('screen_height_mm', 'Ekran → ABCD yükseklik mm', '8')):
            row = ttk.Frame(side)
            row.pack(fill='x')
            ttk.Label(row, text=label, width=22).pack(side='left')
            self.values[key] = tk.StringVar(value=default)
            entry = ttk.Entry(row, textvariable=self.values[key], width=7)
            entry.pack(side='left')
            self.tools.append(entry)
        ttk.Label(side, text='Dokunma / kaydırma rampaları', font=('Segoe UI', 10, 'bold')).pack(anchor='w', pady=(8, 0))
        self.ramp_flags = {}
        for axis in 'XYZ':
            row = ttk.Frame(side)
            row.pack(fill='x')
            ttk.Label(row, text=axis, width=3).pack(side='left')
            self.ramp_flags[axis] = {}
            for key, label in zip(KEYS, ('Kalkış açık', 'Duruş açık')):
                flag = self.ramp_flags[axis][key] = tk.BooleanVar(value=True)
                widget = ttk.Checkbutton(row, text=label, variable=flag)
                widget.pack(side='left')
                self.tools.append(widget)
        ttk.Label(side, text='Normal hareketten bağımsızdır. Süreler Hareket sekmesinden alınır. X=0 dönüşünde normal rampalar kullanılır.', wraplength=275).pack(anchor='w')
        self.app.build_path_filter_controls(side)
        self.height_enabled = tk.BooleanVar(value=True)
        check = ttk.Checkbutton(side, text='Dik kamera: yükseklik telafisi açık', variable=self.height_enabled)
        check.pack(anchor='w')
        self.tools.append(check)
        ttk.Label(side, text='170 / (170+8) = %95,51. Yaklaşık dik kamera ve paralel ekran/ABCD varsayımı; Z iniş değeri değişmez.', wraplength=275).pack(anchor='w')
        ttk.Label(side, text='Ekran yüzeyi / kenar ince ayarı', font=('Segoe UI', 10, 'bold')).pack(anchor='w', pady=(8, 0))
        self.fine_enabled = tk.BooleanVar(value=False)
        check = ttk.Checkbutton(side, text='Öğretilmiş ekran düzeltmesini kullan', variable=self.fine_enabled)
        check.pack(anchor='w')
        self.tools.append(check)
        self.fine_text = tk.StringVar(value='0 nokta • En az 3; merkez + 4 köşe önerilir.')
        ttk.Label(side, textvariable=self.fine_text, wraplength=275).pack(anchor='w')
        for label, callback in (('Seçili ekran noktası → mevcut XY kaydet', self.record_fine),
                                ('Son ince ayar noktasını sil', self.undo_fine),
                                ('Ekran ince ayarını temizle', self.clear_fine)):
            button = ttk.Button(side, text=label, command=callback)
            button.pack(anchor='w', pady=2)
            self.tools.append(button)
        ttk.Label(side, text='İnce ayar noktası modunda ekranda seçin; ucu gerçek noktaya jog ile getirip XY kaydedin. Kamera/açı/telefon yüksekliği değişince yeniden öğretin. Yükseklik telafisi lens bozulmasını ölçmez.', wraplength=275).pack(anchor='w')
        ttk.Label(side, text='Ölçüler yalnız bilgi amaçlıdır.\nÖğrettiğiniz referanslar esas alınır.', wraplength=275).pack(anchor='w', pady=4)
        self.outside = tk.BooleanVar(value=True)
        ttk.Label(side, text='Referans noktaları çalışma sınırı oluşturmaz. Görüntüdeki hedefler motorun fiziksel sınırları içinde kullanılabilir.', wraplength=275).pack(anchor='w')
        self.report_text = tk.StringVar(value='Dört gerçek referans henüz tamamlanmadı.')
        ttk.Label(side, textvariable=self.report_text, wraplength=275).pack(fill='x', pady=4)
        ttk.Label(side, text='2. Görüntüde A/B/C/D ve varsa E\nOk tuşları: son merkezi 1 piksel düzeltir').pack(anchor='w')
        self.zoom = tk.Canvas(side, width=160, height=120, bg='#151426', highlightthickness=0)
        self.zoom.pack(anchor='w', pady=4)
        self.target_text = tk.StringVar(value='Dokun: bir yere tıklayın. Kaydır: basılı tutup sürükleyin. Her işlemden sonra Z kalkar, X=0 ve yeni görüntü gelir.')
        ttk.Label(self.frame, textvariable=self.target_text, wraplength=1040).pack(fill='x')
        self.has_saved_profile = False
        try:
            source_profile = next((p for p in (PROFILE_PATH, V30_PROFILE, PREVIOUS_PROFILE, LEGACY_PROFILE) if p.exists()), PROFILE_PATH)
            if source_profile.exists():
                self.profile = FixtureProfile.load(source_profile)
                self.has_saved_profile = source_profile in (PROFILE_PATH, V30_PROFILE)
                self.status.set('Referans profili yüklendi. Görüntüde A/B/C/D ve kayıtlıysa E merkezini işaretleyin.')
                self.restore_options()
        except (OSError, ValueError, KeyError, TypeError) as exc:
            self.status.set('Profil açılamadı: '+str(exc))
        selection = self.camera_preferences.get('selection', {})
        if selection.get('backend') in self.camera_backends.values() and type(selection.get('index')) is int and 0 <= selection['index'] <= 20:
            self.camera_selection_saved = True
            self.backend.set(selection['backend'])
            self.camera_index.set(str(selection['index']))
        self.update_references()
        self.app.root.bind('<F11>', lambda e: self.toggle_large_view())
        self.app.root.after(33, self.poll_camera)

    def bind_canvas(self, canvas):
        canvas.bind('<Configure>', lambda e: self.redraw())
        canvas.bind('<MouseWheel>', self.zoom_wheel)
        canvas.bind('<Button-4>', self.zoom_wheel)
        canvas.bind('<Button-5>', self.zoom_wheel)
        canvas.bind('<ButtonPress-2>', self.start_pan)
        canvas.bind('<B2-Motion>', self.drag_pan)
        canvas.bind('<ButtonRelease-2>', self.end_pan)
        canvas.bind('<Button-1>', self.click)
        canvas.bind('<B1-Motion>', self.drag_swipe)
        canvas.bind('<ButtonRelease-1>', self.release_swipe)
        canvas.bind('<Motion>', self.hover)
        canvas.bind('<Left>', lambda e: self.nudge(-1, 0))
        canvas.bind('<Right>', lambda e: self.nudge(1, 0))
        canvas.bind('<Up>', lambda e: self.nudge(0, -1))
        canvas.bind('<Down>', lambda e: self.nudge(0, 1))

    def toggle_sidebar(self):
        self.cancel_pointer_for_resize()
        if self.sidebar_visible:
            self.sidebar.pack_forget()
        else:
            self.sidebar.pack(side='right', fill='y', padx=(8, 0))
        self.sidebar_visible = not self.sidebar_visible
        self.sidebar_button.configure(text='Ayarları gizle' if self.sidebar_visible else 'Ayarları göster')
        return 'break'

    def cancel_pointer_for_resize(self):
        if self.pointer_down:
            self.pointer_down = False
            self.swipe_start = self.swipe_end = None
            self.gesture_path = []
            self.target_text.set('Görünüm değişti; tamamlanmamış fare seçimini yeniden çizin.')

    def toggle_large_view(self):
        if self.view_window is not None:
            self.close_large_view()
            return 'break'
        self.cancel_pointer_for_resize()
        window = self.view_window = tk.Toplevel(self.app.root)
        window.withdraw()
        window.title('Pico Camera • Büyük görüntü')
        window.attributes('-fullscreen', True)
        bar = ttk.Frame(window, padding=5)
        bar.pack(fill='x')
        ttk.Button(bar, text='Normal görünüme dön [F11]', command=self.close_large_view).pack(side='left')
        ttk.Button(bar, text='Canlı görüntüye dön', command=self.go_live).pack(side='left', padx=8)
        tk.Button(bar, text='ACİL STOP [Esc]', bg='#C93636', fg='white',
                  font=('Segoe UI', 12, 'bold'), command=self.app.stop, padx=20).pack(side='right')
        ttk.Label(bar, textvariable=self.app.banner).pack(side='left', padx=8)
        ttk.Label(window, textvariable=self.status, wraplength=self.app.root.winfo_screenwidth()-30).pack(fill='x')
        self.canvas = tk.Canvas(window, bg='#151426', highlightthickness=0)
        self.canvas.pack(fill='both', expand=True)
        self.bind_canvas(self.canvas)
        ttk.Label(window, textvariable=self.target_text, wraplength=self.app.root.winfo_screenwidth()-30).pack(fill='x')
        if hasattr(self.app,'auto') and self.app.auto.is_selected():
            self.canvas.bind('<Button-1>',self.app.auto.on_canvas_press)
        window.bind('<F11>', lambda e: self.toggle_large_view())
        # Esc retains emergency-stop semantics; F11/the button exits the view.
        window.bind('<Escape>', lambda e: (self.app.stop(), 'break')[1])
        window.protocol('WM_DELETE_WINDOW', self.close_large_view)
        window.deiconify()
        self.canvas.focus_set()
        self.redraw()
        return 'break'

    def close_large_view(self):
        if self.view_window is None:
            return
        self.cancel_pointer_for_resize()
        window, self.view_window = self.view_window, None
        self.canvas = self.app.auto.canvas if hasattr(self.app,'auto') and self.app.auto.is_selected() else self.normal_canvas
        window.destroy()
        self.redraw()

    def busy(self, allow_auto=False):
        auto_busy = hasattr(self.app, 'auto') and self.app.auto.flow.running and not allow_auto
        return auto_busy or self.job.running or self.refreshing or self.app.drawing.job.running or bool(self.app.state and self.app.state['active'])

    def job_note(self, text):
        self.app.note(text.replace('Çizim tamamlandı', 'İşlem tamamlandı').replace('Çizim adımı', 'İşlem adımı'))
        if text.startswith('Çizim tamamlandı') and self.workflow is not None:
            self.completed_jobs += 1
            self.workflow = None
            self.begin_refresh()
        elif not self.job.running and not text.startswith('Çizim adımı'):
            self.workflow = None

    def restore_options(self):
        config=self.profile.operation['path_filter']
        self.app.path_filter_enabled.set(config['enabled'])
        for key,var in self.app.path_filter_values.items():var.set(str(config[key]))
        self.height_enabled.set(self.profile.operation['height_enabled'])
        self.fine_enabled.set(self.profile.operation['fine_enabled'])
        self.update_fine_text()
        for a in 'XYZ':
            for key in KEYS:
                self.ramp_flags[a][key].set(self.profile.operation['ramps'][a][key])
        for key in ('safe_z', 'touch_z', 'xy_speed', 'z_speed', 'swipe_speed', 'frame_wait_ms', 'camera_distance_mm', 'screen_height_mm'):
            self.values[key].set(str(self.profile.operation[key]))
        self.camera_index.set(str(self.profile.operation['camera_index']))
        self.backend.set(self.profile.operation['backend'])
        # Reference marks are not a work envelope, including old profiles.
        self.outside.set(True)

    def set_status(self, text):
        self.status.set(text)

    def invalidate(self, clear_pixels=True, keep_home=False):
        self.mapping = None
        self.mapping_session = None
        self.target = None
        self.swipe_start = self.swipe_end = None
        self.gesture_path = []
        self.pointer_down = False
        self.fine_target = None
        if not keep_home:
            self.home_cache = None
        if clear_pixels:
            self.pixels = {}

    def camera_source_changed(self, *_):
        self.camera_label.set(next(label for label, code in self.camera_backends.items()
                                   if code == self.backend.get()))

    def open_camera_settings(self):
        if self.settings_window:
            self.settings_window.deiconify()
            self.settings_window.lift()
        else:
            self.settings_window = CameraSettingsWindow(self)

    def save_camera_preferences(self):
        index = int(self.camera_index.get())
        if not 0 <= index <= 20:
            raise ValueError('Kamera numarası 0–20 olmalı.')
        backend = self.backend.get()
        devices = dict(self.camera_preferences.get('devices', {}))
        capture = self.capture
        if (getattr(capture, 'backend', None) == backend == 'HIKROBOT'
                and capture.index == index and not capture.error and capture.camera_controls):
            devices[f'{backend}:{index}'] = {node: values[2] for node, values in capture.camera_controls.items()}
        data = dict(selection=dict(backend=backend, index=index), devices=devices, preview=self.preview_options)
        self.preferences_path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.preferences_path.with_suffix('.tmp')
        temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')
        temporary.replace(self.preferences_path)
        self.camera_preferences = data
        self.camera_selection_saved = True

    def open_camera(self):
        if self.busy():
            return
        try:
            index = int(self.camera_index.get())
            if not 0 <= index <= 20:
                raise ValueError('Kamera numarası 0–20 olmalı.')
            previous = self.capture
            if previous:
                previous.stopped.set()
            self.invalidate()
            self.frozen = False
            self.preview_live = True
            self.image = None
            backend = self.backend.get()
            preset = self.camera_preferences.get('devices', {}).get(f'{backend}:{index}', {})
            settings = {node: value for node, value in preset.items()
                        if node in ('ExposureTime', 'Gain', 'AcquisitionFrameRate')
                        and type(value) in (int, float) and math.isfinite(value)}
            if backend == 'HIKROBOT':
                exposure = self.profile.operation['exposure_us']
                if exposure is not None and 'ExposureTime' not in settings:
                    settings['ExposureTime'] = exposure
                if getattr(previous, 'backend', None) == backend and previous.index == index:
                    settings.update({node: values[2] for node, values in previous.camera_controls.items()})
            self.manual_bounds = None
            self.capture = CameraCapture(index, backend, previous=previous, settings=settings)
            self.set_status(f'{self.camera_label.get()} açılıyor…')
        except ValueError as exc:
            self.set_status(str(exc))

    def go_live(self):
        if self.capture is None:
            self.set_status('Canlı görüntü için önce Kamerayı aç seçin; fotoğraf dosyası canlı güncellenmez.')
            return
        self.invalidate(keep_home=True)
        self.frozen = False
        self.preview_live = True
        self.set_status('SÜREKLİ CANLI GÖRÜNTÜ • Motor hareketi başlatılmaz. X=0 ve geçerli eşleştirme varsa yeni karelerden hedef seçebilirsiniz.')
        self.redraw()

    def freeze(self):
        if self.busy() or self.image is None:
            return
        if self.preview_live and self.mapping is not None and self.home_cache is not None:
            if self.pin_live_frame():
                self.set_status('GÖRÜNTÜ SABİT • Eşleştirme korundu. Devam etmek için Canlı görüntüye dön seçin.')
                self.redraw()
            return
        if not self.frozen and self.clock()-self.image_stamp > 1.5:
            self.set_status('Güncel kamera karesi yok; kamerayı kontrol edin.')
            return
        if not self.frozen:
            self.image = self.image.copy()
            self.invalidate()
            state = self.app.state
            self.image_pose_x = state['axes']['X']['mm'] if state and state['axes']['X']['homed'] else None
            self.image_source = self.capture
        self.frozen = True
        self.preview_live = False
        self.set_status('ÇALIŞMA GÖRÜNTÜSÜ SABİT — A/B/C/D ve varsa E merkezini işaretleyin.')
        self.redraw()

    def set_photo(self, image):
        self.manual_bounds = None
        self.invalidate()
        self.image = image.convert('RGB')
        self.frozen = True
        self.preview_live = False
        self.image_pose_x = None
        self.image_source = None
        self.needs_new_frame = False
        self.set_status('Fotoğraf sabit. Gerçek motor referansları ve karşılık gelen görüntü merkezleri gerekli.')
        self.redraw()

    def open_photo(self):
        if self.busy():
            return
        # Pure Tk picker keeps scheduled heartbeats running on Windows.
        filename = filedialog.LoadFileDialog(self.app.root, 'Fotoğraf seç').go(dir_or_file=str(ASSETS))
        if not filename:
            return
        try:
            with Image.open(filename) as img:
                if img.width * img.height > 25000000:
                    raise ValueError('Görüntü en fazla 25 megapiksel olmalı.')
                self.set_photo(img.copy())
        except (OSError, ValueError) as exc:
            self.set_status(str(exc))

    def demo(self):
        if self.busy():
            return
        if not isinstance(self.app.link, DemoLink) or not self.app.ready:
            self.set_status('Demo için önce SIMÜLATÖR portuna bağlanın.')
            return
        try:
            profile = FixtureProfile()
            profile.operation['height_enabled'] = False
            signature = motor_signature(self.app.state)
            a, b, c = (170., 30.), (108., 30.), (170., 151.)
            dx, dy = c[0]-b[0], c[1]-b[1]
            distance = math.hypot(dx, dy)
            along = (123**2-64**2+distance**2)/(2*distance)
            height = math.sqrt(123**2-along**2)
            d = (b[0]+along*dx/distance-height*dy/distance,
                 b[1]+along*dy/distance+height*dx/distance)
            for label, point in zip(LABELS, (a, b, c, d)):
                profile.record(label, [*point, 100.], signature)
            self.profile = profile
            self.restore_options()
            self.demo_only = True
            with Image.open(ASSETS/'ornek_fikstur.png') as image:
                self.set_photo(image.copy())
            self.pixels = dict(A=(180., 116.), B=(180., 384.), C=(708., 110.), D=(714., 393.))
            self.update_references()
            self.apply_mapping()
            self.set_status('DEMO — motor referansları temsilidir. Yalnız simülatörde çalışır; gerçek profile kaydedilmez.')
        except (OSError, ValueError) as exc:
            self.set_status(str(exc))

    def record_machine(self, label):
        try:
            state = self.app.state
            if self.busy() or not self.app.ready or not state or not all(state['axes'][a]['homed'] for a in 'XYZ'):
                raise ValueError('Önce XYZ sıfırlarını tanımlayın ve hareketin bitmesini bekleyin.')
            if time.monotonic()-self.app.last_rx > 1:
                raise ValueError('Pico konumu güncel değil.')
            simulated = isinstance(self.app.link, DemoLink)
            if simulated and self.profile.machine and not self.demo_only:
                raise ValueError('Gerçek referansları simülatörde değiştirmeyin; önce Yeni gerçek profil seçin.')
            if self.demo_only and not simulated:
                self.profile = FixtureProfile()
                self.demo_only = False
            if simulated:
                self.demo_only = True
            self.profile.record(label, [state['axes'][a]['mm'] for a in 'XYZ'], motor_signature(state))
            self.profile.fine_points = []
            self.profile.fine_basis = None
            self.fine_enabled.set(False)
            self.update_fine_text()
            self.invalidate(False)
            self.update_references()
            self.set_status(label+' gerçek merkezi kaydedildi (bellekte). Dördü bitince Profili kaydet seçin.')
        except ValueError as exc:
            self.set_status(str(exc))

    def update_references(self):
        for label in ALL_LABELS:
            point = self.profile.machine.get(label)
            self.reference_text[label].set(f'X{point[0]:.2f} Y{point[1]:.2f}' if point else 'Öğretilmedi')
        try:
            self.report_text.set('\n'.join(f'{e}: {v[0]:.2f} / {v[1]:g} mm (Δ{v[2]:+.2f})' for e, v in self.profile.report().items()))
        except ValueError as exc:
            self.report_text.set(str(exc))

    def remove_e(self):
        if self.busy():
            return
        self.profile.machine.pop('E', None)
        self.pixels.pop('E', None)
        self.invalidate(False)
        self.clear_fine()
        self.update_references()
        self.redraw()
        self.set_status('E kaldırıldı; A/B/C/D korunuyor. Yeniden eşleştirin; kalıcı değişiklik için Kaydet seçin.')

    def update_fine_text(self):
        count = len(self.profile.fine_points)
        self.fine_text.set(f'{count} ekran noktası • '+('Düzeltme kullanılabilir; Kaydet ile saklayın.' if count >= 3 else 'En az 3; merkez + 4 köşe önerilir.'))

    def record_fine(self):
        try:
            state = self.app.state
            if self.busy() or not self.app.ready or not state or self.fine_target is None:
                raise ValueError('Önce İnce ayar noktası modunda görüntüde hedef seçin; hareket bitince XY kaydedin.')
            if not all(state['axes'][a]['homed'] for a in 'XYZ'):
                raise ValueError('Önce XYZ sıfırlarını tanımlayın.')
            if self.mapping_session != self.app.session or motor_signature(state) != self.profile.signature:
                raise ValueError('Geçerli yüzey referansı eşleştirmesi gerekli.')
            if self.demo_only and not isinstance(self.app.link, DemoLink):
                raise ValueError('Demo verileri gerçek cihazda kullanılamaz.')
            if time.monotonic()-self.app.last_rx > 1:
                raise ValueError('Makine konumu güncel değil.')
            sample = dict(nominal=list(self.fine_target), actual=[state['axes'][a]['mm'] for a in 'XY'])
            self.sync_geometry_options()
            if self.fine_target_basis != self.profile.height_basis():
                raise ValueError('Yükseklik ayarı değişti; görüntüde ince ayar hedefini yeniden seçin.')
            if self.profile.fine_basis is not None and self.profile.fine_basis != self.profile.height_basis():
                raise ValueError('Yükseklik ayarı değişti; eski ekran ince ayarını temizleyip yeniden öğretin.')
            candidate = self.profile.fine_points + [sample]
            if len(candidate) >= 3:
                SurfaceCorrection(candidate)
            self.profile.fine_points = candidate
            self.profile.fine_basis = self.profile.height_basis()
            self.fine_target = None
            if len(candidate) >= 3:
                self.fine_enabled.set(True)
            self.update_fine_text()
            self.set_status('Ekran ince ayar noktası kaydedildi (bellekte). Merkez ve köşelere yayarak öğretin; ardından Kaydet ve ayrı kontrol noktasında havada deneyin.')
        except ValueError as exc:
            self.set_status(str(exc))

    def undo_fine(self):
        if self.busy():
            return
        self.profile.fine_points = self.profile.fine_points[:-1]
        if len(self.profile.fine_points) < 3:
            self.fine_enabled.set(False)
        self.update_fine_text()

    def clear_fine(self):
        if self.busy():
            return
        self.profile.fine_points = []
        self.profile.fine_basis = None
        self.fine_enabled.set(False)
        self.fine_target = None
        self.update_fine_text()
        self.set_status('Ekran ince ayarı temizlendi. Kalıcı değişiklik için Kaydet seçin.')

    def save_profile(self):
        try:
            if self.demo_only or isinstance(self.app.link, DemoLink):
                raise ValueError('Simülatör referansları gerçek kalibrasyon dosyasına kaydedilmez.')
            index = int(self.camera_index.get())
            if not 0 <= index <= 20:
                raise ValueError('Kamera numarası geçersiz.')
            operation = {key: self.app.value(value) for key, value in self.values.items()}
            backend = self.backend.get()
            exposure = self.profile.operation['exposure_us']
            if (backend == 'HIKROBOT' and self.capture and self.capture.backend == backend
                    and self.capture.index == index and self.capture.exposure):
                exposure = self.capture.exposure[2]
            operation.update(camera_index=index, backend=backend, exposure_us=exposure,
                             allow_outside=self.outside.get())
            operation['fine_enabled'] = self.fine_enabled.get()
            operation['height_enabled'] = self.height_enabled.get()
            operation['path_filter'] = self.app.get_path_filter()
            operation['ramps'] = {a: {key: flag.get() for key, flag in flags.items()}
                                  for a, flags in self.ramp_flags.items()}
            data = self.profile.to_dict()
            data['operation'] = operation
            self.profile = FixtureProfile.from_dict(data)
            self.profile.save(PROFILE_PATH)
            self.app.save_path_filter(note=False)
            self.set_status('Motor referansları (A/B/C/D ve varsa E) kalıcı kaydedildi. Kamera değişince görüntü merkezlerini yeniden işaretleyin.')
        except (ValueError, OSError) as exc:
            self.set_status(str(exc))

    def new_profile(self):
        if self.busy():
            return
        self.profile = FixtureProfile()
        self.restore_options()
        self.demo_only = False
        self.invalidate()
        self.update_references()
        self.redraw()
        self.set_status('Yeni kalibrasyon. A/B/C/D ve isterseniz E merkezlerini dokundurarak kaydedin. Eski dosya Kaydet seçilene kadar korunur.')

    def load_profile(self):
        if self.busy():
            return
        directory = PROFILE_PATH.parent if PROFILE_PATH.parent.exists() else Path.home()
        filename = filedialog.LoadFileDialog(self.app.root, 'Pico Camera profili seç').go(dir_or_file=str(directory), pattern='*.json')
        if filename:
            try:
                self.profile = FixtureProfile.load(filename)
                self.demo_only = False
                self.invalidate()
                self.restore_options()
                self.update_references()
                self.redraw()
                self.set_status('Profil açıldı. Yeni görüntüde merkezleri işaretleyin; kalıcı varsayılan için Profili kaydet seçin.')
            except (OSError, ValueError, KeyError, TypeError) as exc:
                self.set_status(str(exc))

    def apply_mapping(self):
        try:
            if not self.frozen or self.image is None:
                raise ValueError('Önce görüntüyü sabitleyin.')
            labels = reference_labels(self.pixels, self.profile.machine)
            self.profile.validate()
            if self.app.ready and motor_signature(self.app.state) != self.profile.signature:
                raise ValueError('Kayıtlı motor kalibrasyonu bu bağlantıyla uyuşmuyor. Gerçek referansları yeniden öğretin.')
            self.mapping = fit_homography(self.pixels, self.profile.machine)
            self.mapping_session = self.app.session if self.app.ready else None
            self.needs_new_frame = False
            if self.app.ready and self.capture is not None and self.image_source is self.capture and self.image_pose_x is not None and abs(self.image_pose_x) < .001:
                self.home_cache = dict(matrix=self.mapping.copy(), pixels=dict(self.pixels),
                                       source=self.capture, size=self.image.size,
                                       session=self.mapping_session, signature=motor_signature(self.app.state))
            else:
                self.home_cache = None
            self.preview_live = self.home_cache is not None
            self.mode.set('Otomatik dokun / kaydır')
            self.set_status(f'{len(labels)} yüzey referansı kabul edildi ve eşleştirildi ({", ".join(labels)}). Noktalar köşe/sınır kabul edilmez; görüntüde hedef seçin.')
            self.redraw()
        except (ValueError, KeyError, np.linalg.LinAlgError) as exc:
            self.mapping = None
            self.set_status(str(exc))

    def image_point(self, event):
        if self.image is None or not hasattr(self, 'fit_scale'):
            return None
        u = (event.x-self.fit_left)/self.fit_scale
        v = (event.y-self.fit_top)/self.fit_scale
        x0,y0,x1,y1=getattr(self,'display_bounds',(0,0,self.image.width,self.image.height))
        if x0 <= u < x1 and y0 <= v < y1:
            return (u, v)
        return None

    def at_camera_pose(self):
        state = self.app.state
        return bool(self.app.ready and state and not state['active'] and
                    state['axes']['X']['homed'] and abs(state['axes']['X']['mm']) < .001)

    def valid_home_cache(self, size):
        cache = self.home_cache
        return bool(cache is not None and self.capture is not None and
                    cache['source'] is self.capture and cache['size'] == size and
                    cache['session'] == self.app.session and self.app.state and
                    cache['signature'] == motor_signature(self.app.state))

    def pin_live_frame(self):
        if not self.preview_live:
            return True
        if (self.image is None or self.capture is None or self.capture.error or
                not self.at_camera_pose() or self.clock() < self.live_block_until or
                self.clock()-self.image_stamp > 1.5 or self.needs_new_frame or
                self.mapping is None or not self.valid_home_cache(self.image.size)):
            self.set_status('Görüntü canlı. Hedef seçimi için güncel kare, X=0 ve geçerli referans eşleştirmesi gerekli.')
            return False
        self.image = self.image.copy()
        self.frozen = True
        self.preview_live = False
        self.image_pose_x, self.image_source = 0.0, self.capture
        return True

    def click(self, event):
        if self.busy():
            return
        point = self.image_point(event)
        if point is None:
            return
        if hasattr(self.app,'auto') and self.app.auto.is_selected() and self.app.auto.teach_click(point):
            return
        self.canvas.focus_set()
        if self.preview_live and not self.mode.get().endswith(' merkezi'):
            if not self.pin_live_frame():
                return
        elif not self.frozen:
            self.freeze()
        if not self.frozen:
            return
        mode = self.mode.get()
        if mode == 'İnce ayar noktası':
            if self.mapping is None:
                self.set_status('Önce yüzey referanslarını eşleştirin.')
                return
            try:
                self.sync_geometry_options()
                self.fine_target = nominal_target(self.profile, self.mapping, point, (self.image.width/2, self.image.height/2))
                self.fine_target_basis = self.profile.height_basis()
            except ValueError as exc:
                self.set_status(str(exc))
                return
            self.target = point
            self.set_status('Ekran hedefi seçildi. Hareket sekmesinde ucu gerçek hedefe getirip mevcut XY kaydedin. Görüntü X=0 anına ait kalır.')
            self.redraw()
            return
        if not mode.endswith(' merkezi'):
            self.swipe_start, self.swipe_end = point, None
            self.gesture_path = [point]
            self.pointer_down = True
            self.gesture_invalid = False
            self.target = None
            self.target_text.set('Bırakınca dokunur; basılı sürüklerseniz çizdiğiniz yolu kaydırır.')
            self.redraw()
            return
        self.swipe_start = self.swipe_end = None
        if mode.endswith(' merkezi'):
            label = mode[0]
            self.pixels[label] = point
            self.last_label = label
            self.invalidate(False)
            index = ALL_LABELS.index(label)
            self.mode.set(ALL_LABELS[index+1]+' merkezi' if index < len(ALL_LABELS)-1 else 'Hedef önizleme')
        else:
            self.target = point
            self.preview_target()
        self.redraw()

    def nudge(self, du, dv):
        if self.busy() or not self.frozen or not hasattr(self, 'last_label') or self.last_label not in self.pixels:
            return
        u, v = self.pixels[self.last_label]
        self.pixels[self.last_label] = (max(0, min(self.image.width-1, u+du)), max(0, min(self.image.height-1, v+dv)))
        self.invalidate(False)
        self.redraw()

    def preview_target(self):
        try:
            if self.mapping is None or self.target is None:
                raise ValueError('Önce yüzey referanslarını eşleştirin.')
            (x, y), _ = self.target_job(True)
            self.target_text.set(f'Seçili hedef: makine X={x:.3f} mm, Y={y:.3f} mm • Z geçiş {self.values["safe_z"].get()} / dokunma {self.values["touch_z"].get()}')
        except ValueError as exc:
            self.target_text.set(str(exc))

    def target_job(self, air):
        if self.mapping is None or self.target is None:
            raise ValueError('Önce görüntü eşleştirmesini ve hedef seçimini tamamlayın.')
        (first, _), commands = interaction_job(self.profile, self.pixels, self.mapping, self.target,
                         **self.gesture_options(), air=air, allow_outside=self.outside.get())
        return first, commands

    def gesture_options(self):
        self.sync_geometry_options()
        self.profile.operation['fine_enabled'] = self.fine_enabled.get()
        if self.fine_enabled.get() and len(self.profile.fine_points) < 3:
            raise ValueError('İnce ayar için ekran üzerinde en az üç, tek çizgide olmayan nokta öğretin.')
        options = {k: self.app.value(v) for k, v in self.values.items() if k not in ('frame_wait_ms', 'camera_distance_mm', 'screen_height_mm')}
        options['image_center'] = (self.image.width/2, self.image.height/2)
        options['path_filter'] = self.app.get_path_filter()
        return options

    def sync_geometry_options(self):
        self.profile.operation['camera_distance_mm'] = self.app.field_value(self.values['camera_distance_mm'], 'Lens → ekran (mm)', 1, 10000)
        self.profile.operation['screen_height_mm'] = self.app.field_value(self.values['screen_height_mm'], 'Ekran yüksekliği (mm)', 0, 1000)
        self.profile.operation['height_enabled'] = self.height_enabled.get()

    def run_selection(self, air=False):
        self.run_target(air, swipe=len(self.gesture_path) >= 2 and self.swipe_end is not None)

    def drag_swipe(self, event):
        if self.busy() or not self.pointer_down or self.swipe_start is None:
            return
        point = self.image_point(event)
        if point is None:
            self.gesture_invalid = True
            return
        if math.dist(point, self.gesture_path[-1])*self.fit_scale >= 1:
            self.gesture_path.append(point)
        self.swipe_end = point
        self.redraw()

    def release_swipe(self, event):
        if self.busy() or not self.pointer_down or self.swipe_start is None:
            return
        self.drag_swipe(event)
        self.pointer_down = False
        if self.gesture_invalid:
            self.gesture_path = []
            self.swipe_start = self.swipe_end = None
            self.set_status('Yol görüntü dışına çıktı; hareket başlatılmadı. Yeniden çizin.')
            return
        try:
            swipe = max(math.dist(p, self.swipe_start)*self.fit_scale for p in self.gesture_path) >= 5
            if swipe:
                self.gesture_path = simplify_pointer_path(self.gesture_path, .35/self.fit_scale)
                if self.mode.get()=='Hedef önizleme':
                    (first, last), _ = self.swipe_job(True)
                    self.target_text.set(f'Serbest kaydırma • {len(self.gesture_path)} nokta • X{first[0]:.2f} Y{first[1]:.2f} → X{last[0]:.2f} Y{last[1]:.2f}')
                else:
                    self.target_text.set(f'Serbest kaydırma • {len(self.gesture_path)} nokta • Yol filtrelenip doğrulanıyor…')
            else:
                self.target = self.swipe_start
                self.swipe_start = self.swipe_end = None
                self.gesture_path = []
                self.preview_target()
            if self.mode.get() != 'Hedef önizleme':
                self.run_target(False, swipe=swipe)
        except ValueError as exc:
            self.set_status(str(exc))
        self.redraw()

    def swipe_job(self, air):
        if self.mapping is None or self.swipe_start is None or self.swipe_end is None:
            raise ValueError('Önce görüntüde kaydırma başlangıcını ve bitişini seçin.')
        return interaction_job(self.profile, self.pixels, self.mapping, self.swipe_start, self.swipe_end,
                               **self.gesture_options(), air=air, allow_outside=self.outside.get(), path=self.gesture_path)

    def run_target(self, air=False, swipe=False):
        try:
            state = self.app.state
            if self.busy() or not self.app.ready or not state or not state['armed'] or not all(state['axes'][a]['homed'] for a in 'XYZ'):
                raise ValueError('XYZ sıfırları, hareket izni ve boş makine gerekli.')
            if self.preview_live and not self.pin_live_frame():
                return
            if not self.frozen or self.mapping_session != self.app.session:
                raise ValueError('Bu bağlantı için görüntüde A/B/C/D ve varsa E noktasını eşleştirin.')
            if self.needs_new_frame:
                raise ValueError('Önce X=0 konumunda yeni kamera görüntüsü alın.')
            if self.demo_only and not isinstance(self.app.link, DemoLink):
                raise ValueError('Demo referansları gerçek motorda kullanılamaz. Gerçek profili açın.')
            if motor_signature(state) != self.profile.signature:
                raise ValueError('Motor mm/yön kalibrasyonu değişti; gerçek referansları yeniden öğretin.')
            _, commands = self.swipe_job(air) if swipe else self.target_job(air)
            self.start_commands(commands, 'swipe' if swipe else 'touch')
        except (ValueError, KeyError) as exc:
            self.set_status(str(exc))

    def start_commands(self, commands, kind, allow_auto=False):
        state = self.app.state
        if self.busy(allow_auto=allow_auto) or not self.app.ready or not state or not state['armed'] or not all(state['axes'][a]['homed'] for a in 'XYZ'):
            raise ValueError('XYZ sıfırları, hareket izni ve boş makine gerekli.')
        numeric(self.app.value(self.values['frame_wait_ms']), 0, 10000)
        ramps = {a: self.app.ramp_values(a, camera=kind != 'return') for a in 'XYZ'}
        for command in commands:
            if command['cmd'] == 'wait':
                numeric(command['seconds'], 0, 30)
                continue
            coords = {command['axis']: command['position']} if command['cmd']=='abs' else {'X': command['x'], 'Y': command['y']}
            for axis, value in coords.items():
                c = state['axes'][axis]['config']
                if not c['min_mm'] <= value <= c['max_mm']:
                    raise ValueError('Hedef motor sınırlarının dışında.')
        positions = {a: state['axes'][a]['mm'] for a in 'XYZ'}
        apply_job_ramps([c for c in commands if c['cmd'] != 'wait'], positions, ramps)
        if kind != 'return':
            # The final X=0 is a normal travel, not a gesture approach.
            commands[-1].update(self.app.ramp_values('X'))
        self.workflow = kind
        stats=getattr(self.profile,'last_path_filter',None)
        if stats and stats['enabled']:
            self.app.note(f'PC yol filtresi: {stats["input_points"]} → {stats["output_points"]} XY noktası • sapma {stats["tolerance_mm"]:g} mm')
        self.needs_new_frame = True
        self.job.start(commands)
        if self.capture is not None:
            self.preview_live = True
            self.frozen = False

    def return_to_camera(self):
        try:
            safe_z = numeric(self.app.value(self.values['safe_z']), 0, 110)
            xy_speed = numeric(self.app.value(self.values['xy_speed']), 0)
            z_speed = numeric(self.app.value(self.values['z_speed']), 0)
            if min(xy_speed, z_speed) <= 0:
                raise ValueError('Hızlar sıfırdan büyük olmalı.')
            self.start_commands([dict(cmd='abs', axis='Z', position=safe_z, speed=z_speed),
                                 dict(cmd='abs', axis='X', position=0.0, speed=xy_speed)], 'return')
        except ValueError as exc:
            self.set_status(str(exc))

    def begin_refresh(self):
        self.invalidate(False, keep_home=True)
        self.needs_new_frame = True
        if self.capture is None:
            self.set_status('Z kaldırıldı, X=0. Yeni ekran için kamerayı açın; fotoğraf dosyası otomatik yenilenemez.')
            self.redraw()
            return
        self.refreshing = True
        self.refresh_after = self.clock() + self.app.value(self.values['frame_wait_ms'])/1000
        self.refresh_timeout = self.refresh_after + 5
        self.set_status('Z kalktı, X=0. Yeni ekranın oturması ve yeni kamera karesi bekleniyor…')

    def finish_refresh(self, frame, stamp):
        cache = self.home_cache
        self.image, self.image_stamp = frame.copy(), stamp
        self.frozen = False
        self.preview_live = True
        self.image_pose_x, self.image_source = 0.0, self.capture
        self.refreshing = False
        if self.valid_home_cache(frame.size):
            self.mapping = cache['matrix'].copy()
            self.pixels = dict(cache['pixels'])
            self.mapping_session = self.app.session
            self.needs_new_frame = False
            self.set_status('X=0 • YENİ EKRAN ALINDI • SÜREKLİ CANLI • Eşleştirme korundu; sonraki kareler otomatik gelir.')
        else:
            self.invalidate()
            self.mode.set('A merkezi')
            self.set_status('X=0 • YENİ EKRAN ALINDI • Kayıtlı referansların görüntü merkezlerini bir kez eşleştirin; sonraki işlemlerde korunacak.')
        self.redraw()

    def cancel_action(self):
        self.workflow = None
        self.refreshing = False
        self.needs_new_frame = True
        self.job.cancel('Kamera işi iptal edildi; X=0 dönüşü ve yenileme otomatik devam etmeyecek.')

    def reset_zoom(self, event=None):
        self.pan_origin = None
        self.cancel_pointer_for_resize()
        self.manual_bounds = None
        self.redraw()
        return 'break'

    def zoom_wheel(self, event):
        point = self.image_point(event)
        if point is None:
            return 'break'
        steps = (getattr(event, 'delta', 0) / 120 or
                 (1 if getattr(event, 'num', None) == 4 else -1))
        if steps < 0 and self.manual_bounds is None:
            return 'break'
        self.pan_origin = None
        self.cancel_pointer_for_resize()
        x0, y0, x1, y1 = self.display_bounds
        width, height = self.image.size
        factor = 1.23 ** max(-4, min(4, steps))
        span_x = max(width / 8, min(width, (x1 - x0) / factor))
        span_y = max(height / 8, min(height, (y1 - y0) / factor))
        if span_x >= width and span_y >= height:
            return self.reset_zoom()
        u, v = point
        left = min(width - span_x, max(0, u - (u - x0) * span_x / (x1 - x0)))
        top = min(height - span_y, max(0, v - (v - y0) * span_y / (y1 - y0)))
        self.manual_bounds = (round(left), round(top), round(left + span_x), round(top + span_y))
        self.redraw()
        return 'break'

    def start_pan(self, event):
        if self.manual_bounds is not None and event.widget is self.canvas and self.image_point(event) is not None:
            self.cancel_pointer_for_resize()
            self.pan_origin = (event.widget, event.x, event.y, self.manual_bounds, self.fit_scale)
        return 'break'

    def drag_pan(self, event):
        if self.pan_origin is None or self.manual_bounds is None or event.widget is not self.canvas:
            return 'break'
        canvas, start_x, start_y, (x0, y0, x1, y1), scale = self.pan_origin
        if event.widget is not canvas:
            return 'break'
        span_x, span_y = x1 - x0, y1 - y0
        left = min(self.image.width - span_x, max(0, round(x0 - (event.x - start_x) / scale)))
        top = min(self.image.height - span_y, max(0, round(y0 - (event.y - start_y) / scale)))
        bounds = (left, top, left + span_x, top + span_y)
        if bounds != self.manual_bounds:
            self.manual_bounds = bounds
            self.redraw()
        return 'break'

    def end_pan(self, event):
        self.pan_origin = None
        return 'break'

    def redraw(self):
        c = self.canvas
        c.delete('all')
        if self.image is None:
            c.create_text(max(100, c.winfo_width()/2), max(80, c.winfo_height()/2),
                          text='Kamerayı açın veya fotoğraf yükleyin\nA / B / C / D merkezlerini işaretleyin', fill='white', justify='center')
            return
        width, height = max(100, c.winfo_width()), max(100, c.winfo_height())
        bounds=(0,0,self.image.width,self.image.height)
        auto_panel = getattr(self.app, 'auto', None)
        screen_current = (auto_panel and self.home_cache and len(auto_panel.corners) == 4
                          and auto_panel.frame_size == list(self.image.size)
                          and centered_in_fixture(auto_panel.corners, self.home_cache['pixels']))
        if (auto_panel and auto_panel.is_selected() and auto_panel.zoom_phone.get()
                and len(auto_panel.corners) == 4 and auto_panel.frame_size == list(self.image.size)
                and (not self.home_cache or screen_current)):
            points=auto_panel.corners
            bounds=(max(0,int(min(p[0] for p in points))-20),max(0,int(min(p[1] for p in points))-20),min(self.image.width,int(max(p[0] for p in points))+20),min(self.image.height,int(max(p[1] for p in points))+20))
        if self.zoom_image_size != self.image.size:
            self.zoom_image_size = self.image.size
            self.manual_bounds = None
            self.pan_origin = None
        self.display_bounds = bounds = self.manual_bounds or bounds
        x0,y0,x1,y1=bounds;region=self.image.crop(bounds)
        self.fit_scale = min(width/region.width, height/region.height)
        size = (max(1, int(region.width*self.fit_scale)), max(1, int(region.height*self.fit_scale)))
        left,top=(width-size[0])/2,(height-size[1])/2
        self.fit_left,self.fit_top=left-x0*self.fit_scale,top-y0*self.fit_scale
        display = region.resize(size, Image.Resampling.BILINEAR)
        self.tk_image = ImageTk.PhotoImage(filtered_preview(display, self.preview_options))
        c.create_image(left,top, image=self.tk_image, anchor='nw')
        def xy(p): return (self.fit_left+p[0]*self.fit_scale, self.fit_top+p[1]*self.fit_scale)
        if screen_current and self.at_camera_pose():
            points = [xy(p) for p in auto_panel.corners]
            c.create_line(*(v for p in points+[points[0]] for v in p), fill='#34d399', width=2)
            c.create_text(*points[0], text='Telefon ekranı', fill='#34d399', anchor='sw')
        if hasattr(self.app,'auto') and self.app.auto.is_selected():
            if self.mapping is not None and self.at_camera_pose() and len(self.app.auto.path_preview)>1:
                c.create_line(*(v for p in self.app.auto.path_preview for v in xy(p)),fill='#f97316',width=2)
            pending=self.app.auto.teach_pending
            line=self.app.auto.sensor_line
            if pending:line=pending['points']
            if len(line)>1:
                c.create_line(*(v for p in line for v in xy(p)),fill='#fb923c',width=3,arrow='last')
            for p in line:
                u,v=xy(p);c.create_oval(u-5,v-5,u+5,v+5,outline='#fb923c',width=2)
        # Suppress calibrated overlays on a live frame of a moving table.
        show_marks = not self.preview_live or (self.mapping is not None and self.at_camera_pose())
        for label, point in (self.pixels.items() if show_marks else []):
            u, v = xy(point)
            c.create_oval(u-7, v-7, u+7, v+7, outline='#22d3ee', width=2)
            c.create_line(u-12, v, u+12, v, fill='#22d3ee')
            c.create_line(u, v-12, u, v+12, fill='#22d3ee')
            c.create_text(u+13, v-13, text=label, fill='#facc15', font=('Segoe UI', 12, 'bold'))
        if self.target is not None and not self.preview_live:
            u, v = xy(self.target)
            c.create_line(u-12, v-12, u+12, v+12, fill='#fb7185', width=2)
            c.create_line(u-12, v+12, u+12, v-12, fill='#fb7185', width=2)
        if self.swipe_start is not None and not self.preview_live:
            u, v = xy(self.swipe_start)
            c.create_oval(u-6, v-6, u+6, v+6, outline='#34d399', width=3)
            if len(self.gesture_path) > 1:
                vertices = [xy(p) for p in self.gesture_path]
                c.create_line(*(v for p in vertices for v in p), fill='#fb7185', width=3, arrow='last')
        c.create_text(8, 8, text=('DEMO • ' if self.demo_only else '')+('SÜREKLİ CANLI GÖRÜNTÜ' if self.preview_live else 'SABİT ÇALIŞMA GÖRÜNTÜSÜ'),
                      fill='#facc15', anchor='nw', font=('Segoe UI', 10, 'bold'))

    def hover(self, event):
        point = self.image_point(event)
        if point is None:
            return
        u, v = point
        region = self.image.crop((int(u)-20, int(v)-15, int(u)+20, int(v)+15)).resize((160, 120), Image.Resampling.NEAREST)
        self.tk_zoom = ImageTk.PhotoImage(region)
        self.zoom.delete('all')
        self.zoom.create_image(0, 0, image=self.tk_zoom, anchor='nw')
        self.zoom.create_line(80, 0, 80, 120, fill='#fb7185')
        self.zoom.create_line(0, 60, 160, 60, fill='#fb7185')

    def poll_camera(self):
        if self.capture:
            frame, stamp = self.capture.latest()
            now = self.clock()
            if not self.at_camera_pose():
                try:
                    wait = numeric(self.app.value(self.values['frame_wait_ms']), 0, 10000)/1000
                except ValueError:
                    wait = .5
                self.live_block_until = now + wait
            if self.refreshing:
                if self.capture.error:
                    self.refreshing = False
                    self.set_status('X=0; yeni görüntü alınamadı: '+self.capture.error)
                elif frame is not None and stamp > self.refresh_after and stamp > self.image_stamp:
                    state = self.app.state
                    if state and not state['active'] and state['axes']['X']['homed'] and abs(state['axes']['X']['mm']) < .001:
                        self.finish_refresh(frame, stamp)
                    else:
                        self.refreshing = False
                        self.set_status('Yeni kare alınırken X konumu değişti. Kamera konumuna yeniden gidin.')
                elif now > self.refresh_timeout:
                    self.refreshing = False
                    self.set_status('X=0; güncel kamera karesi gelmedi. Eski ekranla işlem başlatılmayacak. Kamerayı kontrol edin.')
            if self.preview_live:
                usable = (frame is not None and not self.capture.error and now-stamp <= 1.5 and
                          self.at_camera_pose() and stamp >= self.live_block_until and not self.refreshing and
                          not self.job.running and not self.app.drawing.job.running)
                if usable and self.valid_home_cache(frame.size):
                    if self.mapping is None:
                        self.mapping = self.home_cache['matrix'].copy()
                        self.pixels = dict(self.home_cache['pixels'])
                        self.mapping_session = self.app.session
                        self.set_status('X=0 • SÜREKLİ CANLI • Referans eşleştirmesi hazır; güncel görüntüden hedef seçebilirsiniz.')
                    self.needs_new_frame = False
                    self.image_pose_x, self.image_source = 0.0, self.capture
                else:
                    if self.mapping is not None:
                        self.invalidate(False, keep_home=True)
                        if frame is None or now-stamp > 1.5:
                            self.set_status('Güncel kamera karesi gelmiyor. Görüntü eski; yeni hedef için canlı akış bekleniyor.')
                    self.needs_new_frame = True
                    if frame is not None and self.home_cache is not None and frame.size != self.home_cache['size']:
                        self.invalidate()
                        self.set_status('Kamera çözünürlüğü değişti. Referansları yeni görüntüde yeniden eşleştirin.')
                if frame is not None and stamp != self.image_stamp:
                    if self.image is None and not self.refreshing:
                        self.set_status('Kamera bağlı • Canlı görüntü')
                    self.image, self.image_stamp = frame, stamp
                    self.frozen = False
                    self.redraw()
            if self.capture.error:
                self.set_status(self.capture.error)
        self.app.root.after(33, self.poll_camera)

    def receive(self, msg):
        self.job.receive(msg)

    def coordinates_changed(self):
        if self.mapping is not None or self.home_cache is not None:
            self.invalidate(False)
            self.set_status('Makine sıfırı/kalibrasyonu değişti. Aynı fiziksel referansı doğrulayıp görüntüyü yeniden eşleştirin.')

    def disconnect(self):
        self.cancel_action()
        self.invalidate(False)

    def render(self):
        disabled = self.busy()
        for widget in self.tools:
            widget.configure(state='disabled' if disabled else ('readonly' if isinstance(widget, ttk.Combobox) else 'normal'))

    def close(self):
        if self.settings_window:
            self.settings_window.close(closing_app=True)
        self.close_large_view()
        self.cancel_action()
        if self.capture:
            self.capture.close()
