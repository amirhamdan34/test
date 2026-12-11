"""One-phone automatic Phonecheck workflow, isolated from the working 1.7."""
import json
import os
from pathlib import Path
import queue
import threading
import time
from datetime import datetime, timezone, timedelta
import tkinter as tk
from tkinter import ttk
import numpy as np
from PIL import Image

from guided_flow import GuidedFlow, STEP_NAMES, STAGE_ORDER
from screen_flow import ProximitySetupMissing, ScreenFlow
from system_vision import SystemVision
from auto_vision import screen_crop
from screen_reference import crop_to_raw
from camera_geometry import interaction_job, motor_signature
from link import DemoLink
from screen_geometry import centered_in_fixture, valid_footprint

FOLDER = Path(os.environ.get('LOCALAPPDATA', str(Path.home())))/'PicoCameraAuto_2_8'
REFERENCES = Path(__file__).resolve().parents[1]/'assets'/'auto_references'
SYSTEM_REFERENCES = Path(__file__).resolve().parents[1]/'assets'/'system_references'


class AutoPanel:
    def __init__(self, app, tabs):
        self.app, self.camera, self.tabs = app, app.camera, tabs
        self.previous_folder = getattr(app, 'settings_path', FOLDER / 'settings.json').parent
        self.folder = FOLDER.with_name('PicoCameraAuto_3_1') if self.previous_folder == FOLDER else self.previous_folder
        self.config_sources = (self.folder, FOLDER.with_name('PicoCameraAuto_3_0'), FOLDER) if self.previous_folder == FOLDER else (self.folder,)
        self.vision = SystemVision(SYSTEM_REFERENCES)
        self.flow = GuidedFlow(self.act, self.inspect, self.note, time.monotonic)
        self.execution_mode=tk.StringVar(value='Ekrana göre')
        self.corners, self.sensor, self.anchor, self.frame_size = [], None, None, None
        self.sensor_line=[]; self.teach_pending=None; self.noise_centers=[]; self.last_detection={}
        self.baselines = {}; self.worker = None; self.queue = queue.Queue()
        self.last_tick = 0; self.last_frame = None; self.report_saved = False
        self.analysis_thread=None;self.analysis_queue=queue.Queue();self.analysis_token=0
        self.path_preview=[]
        self.orientation_verified=False
        self.last_locate_attempt=-float('inf')
        self.begin_blue_level = None
        self.near_z=tk.StringVar(value=''); self.hold=tk.StringVar(value='1')
        self.brightness_seconds=tk.StringVar(value='10'); self.brightness_delta=tk.StringVar(value='15')
        self.audio_count=tk.StringVar(value='3'); self.touch_passes=tk.StringVar(value='3')
        self.ack=tk.BooleanVar(value=False); self.no_uncertain=tk.BooleanVar(value=False)
        self.zoom_phone=tk.BooleanVar(value=True)
        self.status=tk.StringVar(value='Hazır • Kalite değerlendirmesi kapalı; LCD/siyah sonuçlarında Looks Good seçilecek.')
        self.setup_text=tk.StringVar(); self.step_title=tk.StringVar(value='Otomatik test • Hazır')
        self.detected_text=tk.StringVar(value='Görülen sayfa: —')
        self.frame=ttk.Frame(tabs,padding=8); tabs.add(self.frame,text='  Otomatik test  ')
        header=ttk.Frame(self.frame);header.pack(fill='x',pady=(0,6))
        ttk.Label(header,textvariable=self.step_title,font=('Segoe UI',14,'bold')).pack(side='left')
        ttk.Button(header,text='BAŞLAT',command=self.start).pack(side='right',padx=4)
        ttk.Button(header,text='Duraklat / Devam',command=self.toggle_pause).pack(side='right',padx=4)
        self.end_button=ttk.Button(header,text='Akışı sonlandır',command=self.end_flow)
        self.end_button.pack(side='right',padx=4)
        self.skip_button=ttk.Button(header,text='Bu aşamayı atla',command=self.skip_stage)
        self.skip_button.pack(side='right',padx=4)
        tk.Button(header,text='ACİL STOP [Esc]',bg='#C93636',fg='white',font=('Segoe UI',11,'bold'),command=app.stop).pack(side='right',padx=8)
        # Reserve status space before the expanding camera. A large canvas
        # must never hide why Start refused to run.
        self.start_status_label=ttk.Label(self.frame,textvariable=self.status,
                                         wraplength=1000,foreground='#1f2937',font=('Segoe UI',10,'bold'))
        self.start_status_label.pack(fill='x',pady=(0,6))
        self.start_status_label.bind('<Configure>',lambda e:self.start_status_label.configure(wraplength=max(250,e.width-12)))
        ttk.Label(self.frame,textvariable=self.detected_text).pack(fill='x',pady=(0,4))
        moderow=ttk.Frame(self.frame);moderow.pack(fill='x',pady=(0,4))
        ttk.Label(moderow,text='Çalışma modu:').pack(side='left')
        self.mode_select=ttk.Combobox(moderow,textvariable=self.execution_mode,values=('Ekrana göre','Sıralı (2.7)'),state='readonly',width=18)
        self.mode_select.pack(side='left',padx=5)
        ttk.Label(moderow,text='Ekrana göre: sıra beklemez; tanınan sayfanın işlemini yapar. Aynı sayfa otomatik tekrar tıklanmaz.').pack(side='left')
        body=ttk.Panedwindow(self.frame,orient='horizontal');body.pack(fill='both',expand=True)
        left=ttk.Frame(body);body.add(left,weight=4)
        imagebar=ttk.Frame(left);imagebar.pack(fill='x')
        ttk.Button(imagebar,text='Kamera ayarları…',command=self.camera.open_camera_settings).pack(side='left')
        ttk.Button(imagebar,text='Kamerayı aç',command=self.camera.open_camera).pack(side='left',padx=3)
        ttk.Button(imagebar,text='X=0 getir',command=self.camera.return_to_camera).pack(side='left',padx=3)
        ttk.Button(imagebar,text='Canlı',command=self.camera.go_live).pack(side='left')
        ttk.Button(imagebar,text='Tam ekran [F11]',command=self.camera.toggle_large_view).pack(side='left',padx=3)
        ttk.Checkbutton(imagebar,text='Telefonu büyüt',variable=self.zoom_phone,command=self.toggle_phone_zoom).pack(side='right')
        self.canvas=tk.Canvas(left,bg='#101c2b',highlightthickness=0,width=850,height=480)
        self.canvas.pack(fill='both',expand=True); self.camera.bind_canvas(self.canvas)
        self.canvas.bind('<Button-1>',self.on_canvas_press)
        ttk.Label(left,text='Görüntü tıklaması: öğretim / önizleme. Test hareketi: Başlat.',wraplength=1000).pack(fill='x')
        ttk.Label(left,textvariable=self.setup_text,wraplength=1000).pack(fill='x')
        right=ttk.Notebook(body,width=350);body.add(right,weight=1)
        run=app.scroll_tab(right,'Akış');teach=app.scroll_tab(right,'Öğretim');motion=app.scroll_tab(right,'Hareket')
        self.step_list=ttk.Treeview(run,columns=('status',),show='tree headings',height=14,selectmode='browse')
        self.step_list.column('#0',width=215,stretch=True);self.step_list.heading('#0',text='Adım')
        self.step_list.column('status',width=78,stretch=False);self.step_list.heading('status',text='Durum')
        for key in STAGE_ORDER:
            self.step_list.insert('', 'end', iid=key,text=STEP_NAMES[key],values=('Sırada',))
        self.step_list.pack(fill='x');self.step_list.tag_configure('active',background='#dbeafe')
        self.stage_menu=tk.Menu(self.step_list,tearoff=False)
        self.stage_menu.add_command(label='Buraya atla',command=self.jump_selected_stage)
        self.step_list.bind('<Button-3>',self.stage_context_menu)
        ttk.Button(run,text='Görünen sayfayı yeniden işle',command=self.repeat_visible_page).pack(fill='x',pady=4)
        ttk.Label(run,text='LCD / siyah sonuç: Looks Good • Kalite değerlendirmesi yapılmadı.',wraplength=300,foreground='#7c4600').pack(anchor='w',pady=7)
        for label,var in [('Parlaklık izleme (s)',self.brightness_seconds),('En az parlaklık farkı (%)',self.brightness_delta),('Ses sayısı (sıralı mod)',self.audio_count),('En fazla baloncuk taraması',self.touch_passes)]:self.entry(run,label,var)
        ttk.Button(run,text='Ayarları kaydet',command=self.save).pack(fill='x',pady=8)
        ttk.Label(run,text='Buton testleri ve fotoğraf çekimi beklenir. Please Wait görünürken tıklanmaz. Flaş/titreşim/ses onayları isteğinizle verilir; ölçüm yapıldığı anlamına gelmez.',wraplength=300).pack(anchor='w')
        ttk.Label(teach,text='1. A/B/C/D/E eşleştirmesi',font=('Segoe UI',11,'bold')).pack(anchor='w')
        ttk.Label(teach,text='Gerçek motor noktaları kayıtlıysa yalnız Görüntüde seç düğmelerini kullanın; mevcut XY kayıtlarını gereksiz yere değiştirmeyin.',wraplength=300).pack(anchor='w')
        for axis in 'ABCDE':
            row=ttk.Frame(teach);row.pack(fill='x')
            ttk.Label(row,text=axis,width=3).pack(side='left')
            ttk.Button(row,text='XY kaydet',command=lambda a=axis:self.camera.record_machine(a)).pack(side='left')
            ttk.Button(row,text='Görüntüde seç',command=lambda a=axis:self.select_reference(a)).pack(side='left')
        ttk.Button(teach,text='Referansları eşleştir',command=self.camera.apply_mapping).pack(fill='x',pady=4)
        ttk.Button(teach,text='Motor referanslarını kaydet',command=self.camera.save_profile).pack(fill='x')
        ttk.Label(teach,text='2. Telefon ekranı',font=('Segoe UI',11,'bold')).pack(anchor='w',pady=(12,0))
        ttk.Button(teach,text='Ekranı ve sensörü otomatik bul',command=self.find_screen).pack(fill='x',pady=3)
        ttk.Button(teach,text='Ekranın 4 köşesini bu görüntüde seç',command=lambda:self.begin_teach('corners')).pack(fill='x',pady=3)
        ttk.Label(teach,text='Ekranın çevresindeki dört köşeyi sırayla seçin. Telefonun okuma yönü referans sayfalardan otomatik bulunur. A/B/C/D/E yüzey noktaları bu köşelerden ayrıdır.',wraplength=300).pack(anchor='w')
        ttk.Label(teach,text='3. Gerçek ön sensör çizgisi',font=('Segoe UI',11,'bold')).pack(anchor='w',pady=(12,0))
        ttk.Button(teach,text='Çizginin iki ucunu görüntüde seç',command=lambda:self.begin_teach('sensor')).pack(fill='x',pady=3)
        self.entry(teach,'Sensör Z (mm)',self.near_z);self.entry(teach,'Sensörde bekle (s)',self.hold)
        ttk.Label(teach,text='Çizgi gerçek telefonun ön kamera/sensörü üzerinden geçsin. Proximity sayfasındaki telefon çizimine basılmaz.',wraplength=300).pack(anchor='w')
        ttk.Button(teach,text='Öğretimi ve ayarları kaydet',command=self.save).pack(fill='x',pady=8)
        ttk.Label(motion,text='Kamera ve hareket',font=('Segoe UI',11,'bold')).pack(anchor='w')
        self.entry(motion,'Windows kamera no',self.camera.camera_index)
        ttk.Combobox(motion,values=('DSHOW','MSMF'),textvariable=self.camera.backend,state='readonly',width=14).pack(anchor='w')
        for key,label in [('safe_z','Geçiş Z (mm)'),('touch_z','Dokunma Z (mm)'),('xy_speed','XY geçiş (mm/s)'),('z_speed','Z hız (mm/s)'),('swipe_speed','Kaydırma (mm/s)'),('frame_wait_ms','Dönüşte bekle (ms)')]:self.entry(motion,label,self.camera.values[key])
        ttk.Label(motion,text='Dokunma / kaydırma rampaları').pack(anchor='w',pady=6)
        for a in 'XYZ':
            row=ttk.Frame(motion);row.pack(fill='x');ttk.Label(row,text=a).pack(side='left')
            for key,label in [('ramp_up_ms','Kalkış'),('ramp_down_ms','Duruş')]:ttk.Checkbutton(row,text=label,variable=self.camera.ramp_flags[a][key]).pack(side='left')
        self.app.build_path_filter_controls(motion)
        ttk.Label(motion,text='Başlamadan değerleri kontrol edin. Girilen Z/hız ayarları test başında sabitlenir. Kamera sekmesindeki ayarlarla aynıdır.',wraplength=300).pack(anchor='w',pady=8)
        self.tabs.bind('<<NotebookTabChanged>>',self.tab_changed,add='+')
        self.load();self.update_text();tabs.select(self.frame)

    def entry(self,parent,label,var):
        row=ttk.Frame(parent);row.pack(fill='x',pady=3)
        ttk.Label(row,text=label,width=24).pack(side='left');ttk.Entry(row,textvariable=var,width=8).pack(side='right')

    def is_selected(self):
        return self.tabs.select()==str(self.frame)

    def tab_changed(self,event=None):
        if self.camera.view_window is not None:return
        self.camera.cancel_pointer_for_resize()
        self.camera.canvas=self.canvas if self.is_selected() else self.camera.normal_canvas
        self.camera.redraw()

    def toggle_pause(self):
        self.flow.pause()

    def stage_context_menu(self,event):
        row=self.step_list.identify_row(event.y)
        if not row:return
        self.menu_stage=row
        self.stage_menu.entryconfigure(0,label='Bu sayfayı yeniden işlemeye izin ver' if getattr(self.flow,'screen_driven',False) else 'Buraya atla')
        self.step_list.selection_set(row);self.step_list.focus(row)
        try:self.stage_menu.tk_popup(event.x_root,event.y_root)
        finally:self.stage_menu.grab_release();self.menu_stage=None

    def navigation_ready(self):
        if self.camera.job.running or self.camera.refreshing or self.app.drawing.job.running or (self.app.state and self.app.state['active']):
            raise ValueError('Hareket ve X=0 dönüşü bitmeden aşama değiştirilemez.')
        if not self.flow.running:raise ValueError('Önce Başlat ile otomatik testi açın; sonra istediğiniz aşamaya atlayın.')

    def skip_stage(self):
        try:
            self.navigation_ready();self.analysis_token+=1;self.path_preview=[]
            self.flow.skip_current()
        except ValueError as exc:self.status.set(str(exc));self.app.note(str(exc))

    def repeat_visible_page(self):
        try:
            self.navigation_ready()
            if not getattr(self.flow,'screen_driven',False):raise ValueError('Bu düğme Ekrana göre modunda kullanılır.')
            key=self.flow.observed_key
            if key is None:raise ValueError('Önce güncel bir sayfa tanınmalı.')
            self.analysis_token+=1
            self.flow.jump_to(self.flow.row(key[0]))
        except ValueError as exc:self.status.set(str(exc));self.app.note(str(exc))

    def jump_selected_stage(self):
        try:
            selected=self.step_list.selection()
            target=getattr(self,'menu_stage',None) or (selected[0] if selected else None)
            if target is None:raise ValueError('Önce listeden bir aşama seçin.')
            if not self.flow.running:
                self.start()
                if not self.flow.running:return
            self.navigation_ready();self.analysis_token+=1;self.path_preview=[]
            self.flow.jump_to(target)
        except ValueError as exc:self.status.set(str(exc));self.app.note(str(exc))

    def end_flow(self):
        if not self.flow.running:
            self.status.set('Otomatik akış zaten kapalı. Yeni test için Başlat kullanın.')
            return
        moving=self.camera.job.running
        self.cancel('Otomatik akış kullanıcı tarafından sonlandırıldı; yeni adım gönderilmeyecek.')
        if moving:
            self.app.soft_stop()
            self.status.set('Akış sonlandırıldı; mevcut hareket yumuşak duruyor. Otomatik Z veya X hareketi gönderilmeyecek.')

    def toggle_phone_zoom(self):
        self.camera.manual_bounds = None
        self.camera.cancel_pointer_for_resize();self.camera.redraw()

    def on_canvas_press(self,event):
        if self.flow.running:return
        if self.teach_pending is None and not self.camera.mode.get().endswith(' merkezi'):
            self.camera.mode.set('Hedef önizleme')
        self.camera.click(event)

    def select_reference(self,label):
        try:
            self.idle();self.teach_pending=None
            self.zoom_phone.set(False);self.camera.redraw()
            self.camera.mode.set(label+' merkezi')
            self.status.set(label+' merkezini soldaki görüntüde seçin.')
        except ValueError as exc:self.status.set(str(exc))

    def begin_teach(self,kind):
        try:
            self.idle();image,_=self.fresh()
            if not self.camera.pin_live_frame():return
            if kind=='corners':self.zoom_phone.set(False);self.camera.redraw()
            self.teach_pending=dict(kind=kind,points=[])
            self.status.set('Ekranın 4 köşesini sırayla seçin.' if kind=='corners' else 'Gerçek sensör çizgisinin başlangıç ve bitişini seçin.')
        except ValueError as exc:self.status.set(str(exc))

    def teach_click(self,point):
        if self.teach_pending is None:return False
        data=self.teach_pending;data['points'].append(list(point))
        count=4 if data['kind']=='corners' else 2
        if len(data['points'])==count:
            try:
                image,_=self.fresh()
                if data['kind']=='corners':
                    screen_crop(image,data['points']);self.corners=data['points'];self.save_anchor(image);self.sensor_line=[]
                else:
                    self.sensor_line=data['points'];self.sensor=self.sensor_line[0]
                self.teach_pending=None;self.update_text();self.status.set('Öğretim tamamlandı. Ayarları kaydedin; Canlı ile devam edin.')
            except ValueError as exc:self.status.set(str(exc));self.teach_pending=None
        else:self.status.set(f'{len(data["points"])}/{count} nokta seçildi; devam edin.')
        self.camera.redraw();return True

    def update_text(self):
        self.setup_text.set(f'Ekran: {len(self.corners)}/4 köşe • Sensör çizgisi: {len(self.sensor_line)}/2 uç • Kalite değerlendirmesi kapalı')

    def note(self, text):
        self.status.set(text)
        self.camera.status.set('Otomatik: '+text)
        stage=getattr(self.flow,'active_step',self.flow.state)
        if stage=='touch_followup':stage='touch'
        self.step_title.set('Otomatik test • Tamamlandı' if self.flow.state=='DONE' else ('Otomatik test • Durduruldu' if self.flow.state=='STOPPED' else STEP_NAMES.get(stage,text)))
        rows=list(self.step_list.get_children());index=rows.index(stage) if stage in rows else -1
        for i,item in enumerate(rows):
            value='Geçildi' if i<index or self.flow.state=='DONE' else ('İşlemde' if item==stage else 'Sırada')
            if item in getattr(self.flow,'skipped_steps',set()):value='Atlandı'
            if item=='proximity' and item!=stage and self.flow.results.get('proximity',{}).get('result')=='AUTO_ADVANCED':value='Oto geçti'
            if item==stage and self.flow.state=='STOPPED':value='Durduruldu'
            if getattr(self.flow,'screen_driven',False):
                value=self.flow.page_states.get(item,'Görülmedi')
                if item==stage and self.flow.state=='STOPPED':value='Durduruldu'
            self.step_list.item(item,tags=('active',) if item==stage else (),values=(value,))
        if self.step_list.exists(stage):self.step_list.selection_set(stage);self.step_list.see(stage)
        self.app.note('Otomatik: '+text)

    def idle(self):
        if self.flow.running or self.camera.job.running or self.camera.refreshing or self.app.drawing.job.running or (self.app.state and self.app.state['active']):
            raise ValueError('Önce devam eden hareketi/otomatik testi bitirin veya durdurun.')

    def fresh(self):
        if self.camera.capture is None or self.camera.capture.error or not self.camera.at_camera_pose():
            raise ValueError('X=0, bağlı Pico ve açık kamera gerekli.')
        image, stamp = self.camera.capture.latest()
        if image is None or time.monotonic()-stamp > 1.5:
            raise ValueError('Güncel kamera karesi yok.')
        if self.camera.mapping is None or self.camera.needs_new_frame or not self.camera.valid_home_cache(image.size):
            raise ValueError('Önce A/B/C/D ve varsa E eşleştirmesini X=0 görüntüsünde tamamlayın.')
        return image, stamp

    def fingerprint(self):
        return dict(pixels=self.camera.home_cache['pixels'], signature=motor_signature(self.app.state))

    def save_anchor(self, image):
        self.orientation_verified=False
        self.anchor, self.frame_size = self.fingerprint(), list(image.size)
        self.baselines = {}
        self.sensor = None
        self.sensor_line=[]
        self.analysis_token+=1

    def current_point(self):
        self.idle()
        image, _ = self.fresh()
        if self.camera.target is None:
            raise ValueError('Kamera Hedef önizleme modunda noktaya tıklayıp seçin.')
        return list(self.camera.target), image

    def reset_corners(self):
        if self.flow.running: return
        self.corners = []; self.baselines = {}; self.anchor = None; self.sensor = None;self.sensor_line=[];self.analysis_token+=1;self.orientation_verified=False
        self.update_text()

    def record_corner(self, index):
        try:
            point, image = self.current_point()
            if index > len(self.corners): raise ValueError('Köşeleri sırayla kaydedin.')
            if index == len(self.corners): self.corners.append(point)
            else: self.corners[index] = point
            if len(self.corners)==4: screen_crop(image, self.corners)
            self.save_anchor(image); self.update_text()
        except ValueError as exc: self.status.set(str(exc))

    def record_sensor(self):
        try:
            self.sensor, _ = self.current_point()
            self.update_text()
        except ValueError as exc: self.status.set(str(exc))

    def find_screen(self):
        try:
            self.idle()
            self.teach_pending=None
            if self.worker and self.worker.is_alive(): return
            image, _ = self.fresh()
            self.request_locate(image)
            self.status.set('Fikstür içinde telefon ekranı aranıyor; motor hareketi gönderilmez…')
        except ValueError as exc: self.status.set(str(exc))

    def request_locate(self,image):
        if self.teach_pending is not None:return
        if (self.worker and self.worker.is_alive()) or not self.queue.empty():return
        anchor=self.fingerprint();token=self.analysis_token;source=self.camera.capture
        self.last_locate_attempt=time.monotonic()
        def work():
            try:self.queue.put((self.vision.locate_details(image, fixture=anchor['pixels']),anchor,list(image.size),None,token,source))
            except Exception as exc:self.queue.put((None,None,None,str(exc),token,source))
        self.worker=threading.Thread(target=work,daemon=True);self.worker.start()

    def record_baseline(self, stage):
        try:
            self.idle(); image, _ = self.fresh()
            rgb = screen_crop(image, self.corners)
            if not self.vision.matches(stage, rgb): raise ValueError('Beklenen düz '+stage+' ekran görünmüyor.')
            self.baselines[stage] = rgb
            self.update_text()
        except ValueError as exc: self.status.set(str(exc))

    def save(self):
        try:
            self.idle()
            if isinstance(self.app.link, DemoLink) or self.camera.demo_only: raise ValueError('Demo öğretimi gerçek otomatik ayarlara kaydedilmez.')
            self.folder.mkdir(parents=True, exist_ok=True)
            data = dict(version=2, corners=self.corners, sensor=self.sensor, anchor=self.anchor, frame_size=self.frame_size,
                        near_z=self.near_z.get(), hold=self.hold.get(), no_uncertain=False, baselines=[],sensor_line=self.sensor_line,brightness_seconds=self.brightness_seconds.get(),brightness_delta=self.brightness_delta.get(),audio_count=self.audio_count.get(),touch_passes=self.touch_passes.get(),quality_mode='assume_good_not_evaluated')
            data['camera_values']={k:v.get() for k,v in self.camera.values.items()}
            data['camera_index']=self.camera.camera_index.get();data['backend']=self.camera.backend.get()
            data['camera_ramps']={a:{k:v.get() for k,v in flags.items()} for a,flags in self.camera.ramp_flags.items()}
            data['path_filter']=self.app.get_path_filter()
            data['execution_mode']=self.execution_mode.get()
            temp=self.folder/'auto_config.tmp'; temp.write_text(json.dumps(data, indent=2),encoding='utf-8'); temp.replace(self.folder/'auto_config.json')
            self.app.save_path_filter(note=False)
            for stage, rgb in self.baselines.items(): Image.fromarray(rgb).save(self.folder/(stage+'_camera.png'))
            self.status.set('3.1 otomatik ayarları kaydedildi.')
        except (ValueError, OSError) as exc: self.status.set(str(exc))

    def load(self):
        try:
            file = next((folder / 'auto_config.json' for folder in self.config_sources
                         if (folder / 'auto_config.json').exists()), None)
            if file is None:
                return
            previous_config = file.parent != self.folder
            data=json.loads(file.read_text(encoding='utf-8'))
            if data.get('version') not in (1,2): raise ValueError('Geçersiz otomatik ayar sürümü.')
            self.corners=data['corners']; self.sensor=data['sensor']; self.anchor=data['anchor']; self.frame_size=data['frame_size']
            self.execution_mode.set(data.get('execution_mode','Ekrana göre'))
            self.orientation_verified=False;self.analysis_token+=1
            self.near_z.set(data['near_z']); self.hold.set(data['hold']); self.no_uncertain.set(False)
            self.sensor_line=data.get('sensor_line',[])
            if 'path_filter' in data:
                from path_filter import settings
                config=settings(data['path_filter']);self.app.path_filter_enabled.set(config['enabled'])
                for k,var in self.app.path_filter_values.items():var.set(str(config[k]))
            if not self.camera.camera_selection_saved and (not previous_config or not self.camera.has_saved_profile):
                if 'camera_index' in data:self.camera.camera_index.set(str(data['camera_index']))
                if data.get('backend') in ('DSHOW','MSMF','HIKROBOT'):self.camera.backend.set(data['backend'])
            for key in ('brightness_seconds','brightness_delta','audio_count','touch_passes'):
                if key in data:getattr(self,key).set(data[key])
            for key,value in data.get('camera_values',{}).items():
                if key in self.camera.values:self.camera.values[key].set(str(value))
            for a,flags in data.get('camera_ramps',{}).items():
                if a not in self.camera.ramp_flags:continue
                for k,value in flags.items():
                    if k in self.camera.ramp_flags[a] and type(value) is bool:self.camera.ramp_flags[a][k].set(value)
            for stage in data.get('baselines', []):
                if stage not in ('black','white'): continue
                path=file.parent/(stage+'_camera.png')
                if path.exists(): self.baselines[stage]=np.array(Image.open(path).convert('RGB'))
        except (OSError, ValueError, KeyError) as exc: self.status.set('Otomatik ayarlar açılamadı: '+str(exc))

    def validate_geometry(self, image):
        if list(image.size)!=self.frame_size or not self.anchor: raise ValueError('Telefon ekranını önce OpenCV ile bulun veya köşelerini öğretin.')
        current=self.fingerprint()
        if current['signature']!=self.anchor['signature'] or set(current['pixels'])!=set(self.anchor['pixels']):
            raise ValueError('Makine/referanslar değişti; otomatik ekran alanını yeniden öğretin.')
        if any(np.linalg.norm(np.array(current['pixels'][a])-self.anchor['pixels'][a])>3 for a in current['pixels']):
            raise ValueError('Kamera referansları değişti; telefon ekran alanını yeniden öğretin.')
        if not centered_in_fixture(self.corners, current['pixels']):
            raise ValueError('Kayıtlı ekran fikstürün dışında. Telefon ekranı yeniden aranıyor.')
        screen_crop(image,self.corners)
        if not valid_footprint(self.corners,image.size):raise ValueError('Telefon ekran alanı küçük veya görüntünün dışında; ekran yeniden aranıyor.')

    def start(self):
        try:
            self.idle();image,_=self.fresh();self.validate_geometry(image)
            if (self.worker and self.worker.is_alive()) or not self.queue.empty():raise ValueError('OpenCV ekran aramasının bitmesini bekleyin.')
            state=self.app.state
            if not state['armed'] or not all(state['axes'][a]['homed'] for a in 'XYZ'):raise ValueError('Hareket izni ve XYZ sıfırları gerekli.')
            if self.camera.demo_only and not isinstance(self.app.link,DemoLink):raise ValueError('Demo noktaları gerçek motorda kullanılamaz.')
            independent=self.execution_mode.get()=='Ekrana göre'
            near=None;hold=self.app.field_value(self.hold, 'Sensör bekleme süresi (s)', 0, 30)
            try:
                if len(self.sensor_line)!=2 and self.sensor is None:raise ValueError('Öğretim bölümünde gerçek sensör noktasını veya çizgisini seçin.')
                if not self.near_z.get().strip():raise ValueError('Sensör Z yüksekliğini belirleyip girin.')
                near=self.app.field_value(self.near_z, 'Sensör Z (mm)', 0, 110)
            except ValueError:
                near=None
                if not independent:raise
            seconds=self.app.field_value(self.brightness_seconds, 'Parlaklık izleme (s)', 3, 60)
            minimum=self.app.field_value(self.brightness_delta, 'En az parlaklık farkı (%)', 1, 100)/100
            audio=self.app.field_value(self.audio_count, 'Ses sayısı (sıralı mod)', 1, 6, whole=True)
            passes=self.app.field_value(self.touch_passes, 'En fazla baloncuk taraması', 1, 6, whole=True)
            if not independent:self.build_commands('proximity',screen_crop(image,self.corners))
            self.run_near,self.run_hold=near,hold
            self.run_options=self.camera.gesture_options()
            self.run_id=datetime.now(timezone(timedelta(hours=3))).strftime('%Y%m%d_%H%M%S_%f')
            self.analysis_token+=1;self.noise_centers=[];self.report_saved=False;self.teach_pending=None
            self.start_status_label.configure(foreground='#1f2937')
            target_class=ScreenFlow if independent else GuidedFlow
            if type(self.flow) is not target_class:self.flow=target_class(self.act,self.inspect,self.note,time.monotonic)
            self.begin_blue_level = None
            self.flow.start(brightness_seconds=seconds,brightness_minimum=minimum,audio_count=int(audio),touch_passes=int(passes))
            self.camera.go_live()
        except (ValueError,KeyError) as exc:
            message='Test başlatılamadı: '+str(exc)
            self.start_status_label.configure(foreground='#9b1c1c')
            self.status.set(message)
            self.step_title.set('Otomatik test • Ayar kontrolü gerekli')
            self.app.note(message)

    def build_commands(self,choice,rgb):
        camera=self.camera
        options=dict(self.run_options) if self.flow.running and hasattr(self,'run_options') else camera.gesture_options()
        path=None
        if choice=='camera_good_all':
            targets=self.vision.camera_targets(rgb)
            commands=[]
            for target in targets:
                if not target['active']:continue
                point=crop_to_raw(target['point'],self.corners,rgb.shape)
                _,part=interaction_job(camera.profile,camera.pixels,camera.mapping,point,allow_outside=True,**options)
                # Each tap retracts Z. X=0 is appended once after all taps.
                part=part[:-1]
                part.insert(len(part)-1,dict(cmd='wait',seconds=.12))
                if commands:part=part[1:]
                commands.extend(part)
                commands.append(dict(cmd='wait',seconds=.20))
            if not commands:
                commands=[dict(cmd='abs',axis='Z',position=options['safe_z'],speed=options['z_speed'])]
            commands.append(dict(cmd='abs',axis='X',position=0.0,speed=options['xy_speed']))
            self.camera_batch_targets=targets
        elif choice=='proximity':
            if len(self.sensor_line) == 2:
                path = self.sensor_line
            point = path[0] if path else self.sensor
            near = (self.run_near if self.flow.running and hasattr(self, 'run_near')
                    else self.app.field_value(self.near_z, 'Sensör Z (mm)', 0, 110))
            if point is None or near is None:
                raise ProximitySetupMissing('Sensör noktası veya Sensör Z eksik. Proximity sayfasını telefonda elle geçebilirsiniz.')
            # When the requested approach is above normal transit, stay at that
            # height for the entire sweep and the return to X=0.
            if near > options['safe_z']:
                options['touch_z'] = near
        elif choice=='touch':
            candidates=self.last_detection.get('bubbles')
            self.last_touch_bubbles=[(p[0]/rgb.shape[1],p[1]/rgb.shape[0]) for p in (candidates or self.vision.bubbles(rgb))]
            points=self.last_detection.get('path') or self.vision.touch_path(rgb,candidates if candidates else None)
            center=((rgb.shape[1]-1)/2,(rgb.shape[0]-1)/2)
            points=list(points)
            if not points or np.linalg.norm(np.array(points[0])-center)>1e-6:points.insert(0,center)
            path=[crop_to_raw(p,self.corners,rgb.shape) for p in points]
            self.path_preview=list(path)
            if len(path)==1:path.append((path[0][0]+.05,path[0][1]))
            point=path[0]
        else:
            point=crop_to_raw(self.vision.button(choice,rgb),self.corners,rgb.shape)
        if choice!='camera_good_all':
            _,commands=interaction_job(camera.profile,camera.pixels,camera.mapping,point,path=path,allow_outside=True,**options)
        if choice=='proximity':
            if near <= options['safe_z']:
                for command in commands:
                    if command.get('axis') == 'Z':
                        command['position'] = near
            seconds=self.run_hold if self.flow.running and hasattr(self,'run_hold') else self.app.field_value(self.hold, 'Sensör bekleme süresi (s)', 0, 30)
            if seconds:commands.insert(len(commands)-2,dict(cmd='wait',seconds=seconds))
        if choice=='touch':
            # Establish contact at the screen centre before the first XY
            # segment. Retries follow the same rule; no lift before the path.
            commands.insert(3,dict(cmd='wait',seconds=.4))
        for c in commands:
            if c['cmd']=='wait':continue
            coords={c['axis']:c['position']} if c['cmd']=='abs' else dict(X=c['x'],Y=c['y'])
            for a,value in coords.items():
                cfg=self.app.state['axes'][a]['config']
                if not cfg['min_mm']<=value<=cfg['max_mm']:raise ValueError('Otomatik hedef motor sınırlarının dışında.')
        return commands

    def act(self,choice):
        commands=self.build_commands(choice,self.last_frame)
        if choice=='touch':
            self.app.note(f'Dokunmatik başlangıcı: EKRAN ORTASI • X={commands[1]["x"]:.3f} Y={commands[1]["y"]:.3f} mm • merkezde 400 ms temas, sonra çapraz/kenar taraması.')
        stats=getattr(self.camera.profile,'last_path_filter',None)
        if stats:self.flow.results.setdefault('path_filters',[]).append(dict(action=choice,**stats))
        self.expected_completion=self.camera.completed_jobs+1
        self.analysis_token+=1
        self.camera.start_commands(commands,'auto',allow_auto=True)
        if choice == 'begin':
            capture = self.camera.capture
            if getattr(capture, 'backend', None) == 'HIKROBOT':
                self.begin_blue_level = self.vision.blue_button_level('begin', self.last_frame)
                if capture.exposure:
                    exposure = capture.exposure[2]
                    self.flow.results['hikrobot_begin_exposure_us'] = exposure
                    self.app.note(f'Hikrobot pozlaması test boyunca sabit: {exposure:.0f} µs.')
        if choice=='camera_good_all':
            self.flow.results['camera_targets']=[dict(t) for t in self.camera_batch_targets]

    def inspect(self,frames,stage):
        # Preserve optical evidence for a future evaluator, without judging it.
        image=np.median(np.stack(frames),axis=0).astype(np.uint8)
        if stage=='black':self.noise_centers=self.vision.bubbles(image)
        folder=self.folder/'reports'/self.run_id;folder.mkdir(parents=True,exist_ok=True)
        Image.fromarray(image).save(folder/(stage+'.png'))
        return dict(result='SKIPPED',reason='Kalite değerlendirmesi yapılmadı.')

    def cancel(self, reason='Kullanıcı durdurdu; otomatik devam yok.'):
        self.analysis_token+=1
        if self.flow.running: self.flow.stop(reason)

    def submit_analysis(self,image,stamp):
        token=self.analysis_token;corners=list(self.corners)
        orient=not self.orientation_verified
        hikrobot = getattr(self.camera.capture, 'backend', None) == 'HIKROBOT'
        search_brightness = self.flow.running and (
            self.flow.state == 'brightness' or getattr(self.flow, 'brightness_active', False)
            or getattr(self.flow, 'pending_page', None) == 'glass')
        blue_reference = self.begin_blue_level
        def work():
            try:
                if orient:
                    ordered,rgb,detection=self.vision.orient_screen(image,corners)
                else:
                    ordered=corners;rgb=screen_crop(image,corners)
                    detection=self.vision.classify(rgb)
                action_frame = rgb
                if hikrobot:
                    stage = detection['stage']
                    if stage in ('begin', 'brightness') or search_brightness:
                        expected = 'begin' if stage == 'begin' else 'brightness'
                        processed, verified = self.vision.correct_blue_view(rgb, expected, blue_reference)
                        if verified is not None:
                            orientation_verified = detection.get('orientation_verified', False)
                            action_frame = processed
                            detection = dict(verified, orientation_verified=orientation_verified)
                detection=dict(detection,screen_corners=ordered,input_corners=corners)
                if action_frame is not rgb:
                    detection['action_frame'] = action_frame
                if detection['stage']=='touch':detection['path']=self.vision.touch_path(rgb,detection.get('bubbles'))
                if detection['stage']=='camera_quality' and getattr(self.flow,'screen_driven',False):
                    try:detection['camera_buttons']=[t['active'] for t in self.vision.camera_targets(rgb)]
                    except ValueError as exc:detection['target_warning']=str(exc)
                raw=np.asarray(image.convert('RGB'));h,w=raw.shape[:2]
                control=float(np.median(raw[round(h*.06):round(h*.13),round(w*.25):round(w*.75)]))
                self.analysis_queue.put((token,rgb,stamp,detection,control,None))
            except Exception as exc:self.analysis_queue.put((token,None,stamp,None,1.,str(exc)))
        self.analysis_thread=threading.Thread(target=work,daemon=True);self.analysis_thread.start()

    def tick(self):
        try:
            self.mode_select.configure(state='disabled' if self.flow.running else 'readonly')
            while not self.queue.empty():
                details,anchor,size,error,token,source=self.queue.get_nowait()
                if token!=self.analysis_token or source is not self.camera.capture:continue
                if error:self.status.set(error)
                else:
                    if not self.camera.at_camera_pose() or self.camera.job.running or self.app.state.get('active'):continue
                    if not self.camera.home_cache:continue
                    if anchor!=self.fingerprint():continue
                    self.corners,self.anchor,self.frame_size=details['corners'],anchor,size
                    self.orientation_verified=details['method']=='bright_rectangle_notch'
                    self.baselines={};self.sensor_line=details.get('sensor_line',[])
                    self.sensor=self.sensor_line[0] if self.sensor_line else None
                    self.analysis_token+=1;self.update_text();self.camera.redraw()
                    self.status.set('Ekran beyaz dış sınırdan bulundu; sensör çizgisi siyah çentiğe yerleştirildi. Sensör Z ayarı korundu.' if self.sensor_line else 'Fikstür içinde telefon ekranı bulundu. Siyah sensör çizgisini öğretin.')
            busy=self.camera.job.running or self.camera.refreshing
            ready=False;image=None;stamp=-1
            if not busy:
                try:
                    image,stamp=self.fresh();self.validate_geometry(image);ready=True
                except ValueError:
                    if image is not None and (self.flow.running or self.is_selected()) and time.monotonic()-self.last_locate_attempt>2:
                        self.request_locate(image)
            now=time.monotonic()
            if self.flow.running:
                state=self.app.state
                if not self.app.ready or not state or not state['armed'] or not all(state['axes'][a]['homed'] for a in 'XYZ'):
                    self.cancel('Bağlantı/izin/referans kaybı; otomatik test durdu.');return
                if self.flow.state.startswith('moving:') and not busy and self.camera.completed_jobs<self.expected_completion:
                    self.cancel('Hareket tamamlanmadan iptal edildi; sonraki sayfaya geçilmedi.');return
                self.flow.tick_detection(None,-1,dict(stage='unknown'),busy,ready)
            while not self.analysis_queue.empty():
                token,rgb,frame_stamp,detection,control,error=self.analysis_queue.get_nowait()
                if token!=self.analysis_token or busy or not ready or now-frame_stamp>1.5:continue
                if error:
                    if self.flow.running:self.cancel('Görüntü işleme hatası: '+error)
                    else:self.status.set(error)
                    continue
                ordered=detection.get('screen_corners')
                if ordered is not None:
                    if detection.get('input_corners')!=self.corners:continue
                    changed=ordered!=self.corners
                    self.corners=ordered
                    if detection.get('orientation_verified'):self.orientation_verified=True
                    if changed:
                        self.app.note('Telefon ekranının okuma yönü referanslara göre düzeltildi; motor referansları değiştirilmedi.')
                        self.camera.redraw()
                self.last_frame,self.last_detection=detection.pop('action_frame', rgb),detection
                name=STEP_NAMES.get(detection['stage'],detection['stage'])
                if detection['stage']=='unknown':
                    self.detected_text.set('Görülen sayfa: Tanınmadı • Doğrulanmış sayfa yok; işlem yapılmıyor.')
                    if image is not None and (not self.flow.running or self.flow.state=='begin' or getattr(self.flow,'screen_driven',False)) and now-self.last_locate_attempt>2:
                        self.request_locate(image)
                else:
                    self.detected_text.set('Görülen sayfa: '+name+f' • Eşleşme %{detection.get("score",0)*100:.0f}')
                screen_touch=getattr(self.flow,'screen_driven',False) and self.flow.blocked_key and self.flow.blocked_key[0]=='touch'
                if self.flow.running and (self.flow.state=='touch_followup' or screen_touch) and detection['stage']=='black':
                    remaining=[p for p in detection.get('bubbles',[]) if not self.noise_centers or min(np.linalg.norm(np.array(p)-q) for q in self.noise_centers)>14*rgb.shape[1]/369]
                    if screen_touch:
                        reference=getattr(self,'last_touch_bubbles',[])
                        remaining=[p for p in remaining if reference and min(np.linalg.norm(np.array((p[0]/rgb.shape[1],p[1]/rgb.shape[0]))-q) for q in reference)<.035]
                    if remaining:
                        detection=dict(detection,stage='touch',bubbles=remaining,path=self.vision.touch_path(rgb,remaining));self.last_detection=detection
                self.path_preview=[crop_to_raw(p,self.corners,rgb.shape) for p in detection.get('path',[])]
                if self.flow.running:
                    self.flow.tick_detection(rgb,frame_stamp,detection,busy,ready,control)
            active=self.flow.running or self.is_selected()
            if active and ready and image is not None and now-self.last_tick>.20 and (self.analysis_thread is None or not self.analysis_thread.is_alive()):
                self.last_tick=now;self.submit_analysis(image.copy(),stamp)
        except Exception as exc:
            self.cancel('Otomatik test hatası: '+str(exc));self.app.stop()
        finally:
            if not self.flow.running and self.flow.state=='STOPPED' and self.camera.job.running and self.camera.workflow=='auto':self.app.stop()
            if not self.flow.running and self.flow.state in ('DONE','STOPPED') and not self.report_saved:
                self.report_saved=True
                try:
                    name=getattr(self,'run_id',datetime.now(timezone(timedelta(hours=3))).strftime('%Y%m%d_%H%M%S_%f'))
                    folder=self.folder/'reports'/name;folder.mkdir(parents=True,exist_ok=True)
                    data=dict(state=self.flow.state,results=self.flow.results,scope='motion_only_quality_not_evaluated',message=self.status.get())
                    (folder/'report.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
                except OSError:self.status.set(self.status.get()+' • Rapor kaydedilemedi.')
