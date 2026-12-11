
"""Camera settings and geometry-preserving preview filters."""
import json
import math
import tkinter as tk
from tkinter import ttk

import cv2
import numpy as np
from PIL import Image

FILTERS = ('Orijinal', 'Gri ton', 'Kırmızı kanal', 'Yeşil kanal', 'Mavi kanal',
           'CLAHE kontrast', 'Keskinleştir', 'Kenarlar (Canny)', 'Çizik vurgula', 'Negatif')
PREVIEW_CONTROLS = (
    ('contrast', 'Kontrast', .5, 2.5, 1.),
    ('brightness', 'Parlaklık', -80, 80, 0.),
    ('sharpness', 'Keskinlik', 0, 3, 1.2),
    ('edge_low', 'Kenar alt eşiği', 0, 255, 45.),
    ('edge_high', 'Kenar üst eşiği', 0, 255, 130.),
)
HARDWARE_CONTROLS = (
    ('ExposureTime', 'Pozlama (µs)'),
    ('Gain', 'Gain (dB)'),
    ('AcquisitionFrameRate', 'Kare hızı (fps)'),
)


def read_preferences(path):
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
        if not isinstance(data, dict):
            return {}
        for key in ('preview', 'devices', 'selection'):
            if not isinstance(data.get(key), dict):
                data.pop(key, None)
        if 'devices' in data:
            data['devices'] = {key: value for key, value in data['devices'].items()
                               if isinstance(value, dict)}
        return data
    except (OSError, ValueError):
        return {}


def preview_settings(data):
    result = {'mode': data.get('mode') if data.get('mode') in FILTERS else 'Orijinal'}
    for key, _, low, high, default in PREVIEW_CONTROLS:
        value = data.get(key)
        result[key] = value if type(value) in (float, int) and low <= value <= high else default
    return result


def filtered_preview(image, options):
    mode = options['mode']
    contrast, brightness = options['contrast'], options['brightness']
    if mode == 'Orijinal' and contrast == 1 and brightness == 0:
        return image
    display_size = image.size
    working = image.copy()
    working.thumbnail((1100, 850), Image.Resampling.BILINEAR)
    result = np.asarray(working)
    if mode == 'Gri ton':
        result = cv2.cvtColor(result, cv2.COLOR_RGB2GRAY)
    elif mode in FILTERS[2:5]:
        channel = result[:, :, FILTERS.index(mode) - 2]
        result = cv2.cvtColor(cv2.applyColorMap(channel, cv2.COLORMAP_TURBO), cv2.COLOR_BGR2RGB)
    elif mode == 'CLAHE kontrast':
        luma, a, b = cv2.split(cv2.cvtColor(result, cv2.COLOR_RGB2LAB))
        luma = cv2.createCLAHE(clipLimit=2.5, tileGridSize=(8, 8)).apply(luma)
        result = cv2.cvtColor(cv2.merge((luma, a, b)), cv2.COLOR_LAB2RGB)
    elif mode == 'Keskinleştir':
        sharpness = options['sharpness']
        result = cv2.addWeighted(result, 1 + sharpness, cv2.GaussianBlur(result, (0, 0), 2), -sharpness, 0)
    elif mode in ('Kenarlar (Canny)', 'Çizik vurgula'):
        gray = cv2.cvtColor(result, cv2.COLOR_RGB2GRAY)
        if mode == 'Kenarlar (Canny)':
            low, high = sorted((options['edge_low'], options['edge_high']))
            result = cv2.Canny(cv2.GaussianBlur(gray, (3, 3), 0), low, high)
            palette = cv2.COLORMAP_TURBO
        else:
            gray = cv2.createCLAHE(clipLimit=2, tileGridSize=(8, 8)).apply(gray)
            responses = []
            for length in (9, 17, 27):
                for size in ((length, 1), (1, length)):
                    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, size)
                    responses.extend(cv2.morphologyEx(gray, operation, kernel)
                                     for operation in (cv2.MORPH_BLACKHAT, cv2.MORPH_TOPHAT))
            result = cv2.normalize(np.maximum.reduce(responses), None, 0, 255, cv2.NORM_MINMAX)
            palette = cv2.COLORMAP_INFERNO
        result = cv2.cvtColor(cv2.applyColorMap(result, palette), cv2.COLOR_BGR2RGB)
    elif mode == 'Negatif':
        result = cv2.bitwise_not(result)
    if contrast != 1 or brightness != 0:
        result = np.clip(result.astype(np.float32) * contrast + brightness, 0, 255).astype(np.uint8)
    preview = Image.fromarray(result)
    return preview if preview.size == display_size else preview.resize(display_size, Image.Resampling.BILINEAR)


class CameraSettingsWindow(tk.Toplevel):
    def __init__(self, panel):
        super().__init__(panel.app.root)
        self.panel = panel
        self.title('Kamera ayarları')
        self.transient(panel.app.root)
        self.protocol('WM_DELETE_WINDOW', self.close)
        self.bind('<Escape>', lambda _: (panel.app.stop(), 'break')[1])
        self.hardware = {}
        self.preview_vars = {}
        self.capture_snapshot = None
        self.syncing = False
        self.pending = None
        self.entry_timers = {}
        self.source_timer = None
        body = ttk.Frame(self, padding=14)
        body.pack(fill='both', expand=True)

        source = ttk.LabelFrame(body, text='Kamera bağlantısı', padding=8)
        source.pack(fill='x')
        self.source_menu = ttk.Combobox(source, values=tuple(panel.camera_backends),
                                        textvariable=panel.camera_label, state='readonly', width=18)
        self.source_menu.pack(side='left')
        self.source_menu.bind('<<ComboboxSelected>>', self.change_source)
        ttk.Label(source, text='Kamera no').pack(side='left', padx=(12, 4))
        self.index = ttk.Spinbox(source, from_=0, to=20, textvariable=panel.camera_index, width=4)
        self.index.pack(side='left')
        self.index_trace = panel.camera_index.trace_add('write', self.schedule_source_change)
        self.open_button = ttk.Button(source, text='Kamerayı aç', command=panel.open_camera)
        self.open_button.pack(side='left', padx=8)

        hardware = ttk.LabelFrame(body, text='Hikrobot • Kamera donanımı', padding=8)
        hardware.pack(fill='x', pady=8)
        self.connection_status = tk.StringVar()
        ttk.Label(hardware, textvariable=self.connection_status, wraplength=440).pack(anchor='w', pady=(0, 5))
        for node, label in HARDWARE_CONTROLS:
            row = ttk.Frame(hardware)
            row.pack(fill='x', pady=2)
            ttk.Label(row, text=label, width=19).pack(side='left')
            var = tk.StringVar()
            scale = ttk.Scale(row, from_=0, to=1, length=205,
                              command=lambda fraction, key=node: self.move_hardware(key, fraction))
            scale.pack(side='left', fill='x', expand=True, padx=(0, 6))
            entry = ttk.Entry(row, width=13, textvariable=var)
            entry.pack(side='right')
            self.hardware[node] = (var, scale, entry)
            var.trace_add('write', lambda *_, key=node: self.schedule_entry(key))
            for event in ('<Return>', '<FocusOut>'):
                entry.bind(event, lambda _, key=node: self.flush_entry(key))

        preview = ttk.LabelFrame(body, text='Görüntü önizlemesi', padding=8)
        preview.pack(fill='x')
        self.mode = tk.StringVar(value=panel.preview_options['mode'])
        menu = ttk.Combobox(preview, textvariable=self.mode, values=FILTERS, state='readonly')
        menu.pack(fill='x')
        menu.bind('<<ComboboxSelected>>', lambda _: self.update_preview())
        for key, label, low, high, _ in PREVIEW_CONTROLS:
            row = ttk.Frame(preview)
            row.pack(fill='x', pady=2)
            ttk.Label(row, text=label, width=19).pack(side='left')
            value = tk.DoubleVar(value=panel.preview_options[key])
            shown = tk.StringVar(value=f'{value.get():g}')
            self.preview_vars[key] = (value, shown)
            ttk.Scale(row, from_=low, to=high, length=205, variable=value,
                      command=lambda _: self.update_preview()).pack(side='left', fill='x', expand=True)
            ttk.Label(row, textvariable=shown, width=8, anchor='e').pack(side='right')
        ttk.Label(preview, text='Bu filtreler yalnızca ekrandaki önizlemeyi değiştirir.').pack(anchor='w', pady=(4, 0))
        bar = ttk.Frame(body)
        bar.pack(fill='x', pady=(10, 0))
        ttk.Button(bar, text='Filtreleri sıfırla', command=self.reset_preview).pack(side='left')
        ttk.Button(bar, text='Kapat', command=self.close).pack(side='right')
        self.save_button = ttk.Button(bar, text='Ayarları kaydet', command=self.save)
        self.save_button.pack(side='right', padx=6)
        self.message = tk.StringVar()
        ttk.Label(body, textvariable=self.message, wraplength=450).pack(fill='x', pady=(6, 0))
        self.refresh()

    def active_controls(self):
        capture = self.panel.capture
        try:
            selected_index = int(self.panel.camera_index.get())
        except ValueError:
            return None, {}
        if (getattr(capture, 'backend', None) == self.panel.backend.get() == 'HIKROBOT'
                and capture.index == selected_index and not capture.error):
            return capture, capture.camera_controls
        return None, {}

    def refresh(self):
        capture, controls = self.active_controls()
        busy = self.panel.busy()
        if self.pending and self.pending[0] is not capture:
            self.message.set(self.pending[0].error or 'Ayar uygulanırken kamera bağlantısı değişti.')
            self.pending = None
        if self.pending and capture.controls_applied >= self.pending[1]:
            self.pending = None
            self.message.set(capture.exposure_error or 'Kamera değerleri uygulandı.')
        snapshot = (capture, controls, capture.controls_applied if capture else None)
        if snapshot != self.capture_snapshot:
            previous_capture = self.capture_snapshot[0] if self.capture_snapshot else None
            self.capture_snapshot = snapshot
            self.syncing = True
            try:
                same_source = snapshot[0] is previous_capture
                for node, (var, slider, entry) in self.hardware.items():
                    if same_source and (self.pending or node in self.entry_timers or self.focus_get() is entry):
                        continue
                    if node in controls:
                        low, high, current = controls[node]
                        base = max(.001, low)
                        fraction = (math.log(max(base, current) / base) / math.log(high / base)
                                    if node in ('ExposureTime', 'AcquisitionFrameRate') and high > base
                                    else (current - low) / (high - low) if high > low else 0)
                        slider.configure(state='normal')
                        slider.set(fraction)
                        var.set(f'{current:.5f}'.rstrip('0').rstrip('.'))
                    else:
                        var.set('—')
            finally:
                self.syncing = False
        if capture and controls:
            self.connection_status.set(capture.exposure_error or 'Pozlama ve gain test boyunca sabit kalır.')
        elif self.panel.backend.get() == 'HIKROBOT':
            self.connection_status.set('Hikrobot kamera bağlı değil veya açılıyor.')
        else:
            self.connection_status.set('DroidCam pozlama ve gain ayarları kendi uygulamasından yapılır.')
        for node, (_, scale, entry) in self.hardware.items():
            state = 'normal' if node in controls and controls[node][1] > controls[node][0] and not busy else 'disabled'
            for widget in (scale, entry):
                widget.configure(state=state)
        self.update_save_button()
        self.source_menu.configure(state='disabled' if busy else 'readonly')
        for widget in (self.index, self.open_button):
            widget.configure(state='disabled' if busy else 'normal')
        self.refresh_timer = self.after(180, self.refresh)

    def move_hardware(self, node, fraction):
        _, controls = self.active_controls()
        if self.syncing or node not in controls:
            return
        low, high, _ = controls[node]
        fraction = float(fraction)
        if node in ('ExposureTime', 'AcquisitionFrameRate'):
            base = max(.001, low)
            value = base * (high / base) ** fraction
        else:
            value = low + (high - low) * fraction
        self.cancel_entry_timer(node)
        self.syncing = True
        try:
            self.hardware[node][0].set(f'{value:.2f}')
        finally:
            self.syncing = False
        self.send_hardware(node, value)

    def change_source(self, _):
        self.panel.backend.set(self.panel.camera_backends[self.panel.camera_label.get()])
        self.schedule_source_change()

    def schedule_source_change(self, *_):
        for node in tuple(self.entry_timers):
            self.cancel_entry_timer(node)
        if self.source_timer is not None:
            self.after_cancel(self.source_timer)
            self.source_timer = None
        if self.panel.capture:
            self.source_timer = self.after(300, self.reopen_selected_camera)

    def reopen_selected_camera(self):
        self.source_timer = None
        capture = self.panel.capture
        if capture and (capture.backend != self.panel.backend.get()
                        or str(capture.index) != self.panel.camera_index.get().strip()):
            try:
                index = int(self.panel.camera_index.get())
            except ValueError:
                return
            if 0 <= index <= 20:
                self.panel.open_camera()

    def update_save_button(self):
        blocked = self.panel.busy() or self.pending or self.entry_timers
        self.save_button.configure(state='disabled' if blocked else 'normal')

    def cancel_entry_timer(self, node):
        timer = self.entry_timers.pop(node, None)
        if timer is not None:
            self.after_cancel(timer)

    def schedule_entry(self, node):
        if self.syncing:
            return
        self.cancel_entry_timer(node)
        self.entry_timers[node] = self.after(275, self.flush_entry, node)
        self.update_save_button()

    def flush_entry(self, node):
        if node not in self.entry_timers:
            return
        self.cancel_entry_timer(node)
        try:
            value = self.panel.app.value(self.hardware[node][0])
            self.send_hardware(node, value)
        except ValueError:
            self.message.set(f'{dict(HARDWARE_CONTROLS)[node]} için geçerli bir sayı girin.')
        self.update_save_button()

    def send_hardware(self, node, value):
        capture, controls = self.active_controls()
        if capture is None or node not in controls or self.panel.busy():
            return
        low, high, _ = controls[node]
        if not low - .005 <= value <= high + .005:
            self.message.set(f'{dict(HARDWARE_CONTROLS)[node]} {low:g}–{high:g} aralığında olmalı.')
            return
        self.pending = (capture, capture.set_camera_controls({node: min(max(value, low), high)}))
        self.message.set('Kameranın yanıtı bekleniyor…')
        self.update_save_button()

    def update_preview(self):
        settings = {'mode': self.mode.get()}
        for key, (value, display) in self.preview_vars.items():
            settings[key] = value.get()
            display.set(f'{value.get():.2f}')
        self.panel.preview_options = preview_settings(settings)
        self.panel.redraw()

    def reset_preview(self):
        defaults = preview_settings({})
        self.mode.set(defaults['mode'])
        for key, (value, _) in self.preview_vars.items():
            value.set(defaults[key])
        self.update_preview()

    def save(self):
        if self.panel.busy() or self.pending or self.entry_timers:
            return
        try:
            self.panel.save_camera_preferences()
            self.message.set('Kamera ve önizleme ayarları kaydedildi.')
        except (ValueError, OSError) as exc:
            self.message.set(str(exc))

    def close(self, *, closing_app=False):
        self.after_cancel(self.refresh_timer)
        self.panel.camera_index.trace_remove('write', self.index_trace)
        if self.source_timer is not None:
            self.after_cancel(self.source_timer)
            if not closing_app:
                self.reopen_selected_camera()
        for node in tuple(self.entry_timers):
            if closing_app:
                self.cancel_entry_timer(node)
            else:
                self.flush_entry(node)
        self.panel.settings_window = None
        self.destroy()
