"""The user's ordered motion-only test table. Quality claims are never inferred."""
from system_vision import BUTTON_STAGES,CAPTURE_STAGES,BrightnessMonitor

STEP_NAMES={'begin':'1 • Begin','proximity':'2 • Sensör çizgisi','black':'3 • Siyah ekran',
 'white':'4 • Beyaz ekran','lcd':'5 • LCD onayı','glass':'6 • Siyah sonuç onayı',
 'brightness':'7 • Parlaklık değişimi','buttons':'8 • Fiziksel butonlar bekleniyor',
 'vibration':'9 • Titreşim onayı','camera_wait':'10 • Fotoğraflar bekleniyor',
 'camera_quality':'11 • Üç kamera onayı','flash':'12 • Flaş onayı','touch':'13 • Baloncuk yolu',
 'touch_followup':'13 • Kalan baloncuklar / ses sayfası bekleniyor','audio_earpiece':'14 • Kulaklık sesi onayı',
 'audio_record':'14 • Kayıt / Please Wait bekleniyor'}

STAGE_ORDER=tuple(s for s in STEP_NAMES if s!='touch_followup')


class GuidedFlow:
    def __init__(self,act,capture,notify,clock):
        self.act,self.capture,self.notify,self.clock=act,capture,notify,clock
        self.running=False; self.paused=False; self.state='IDLE'; self.results={}

    def start(self,no_if_uncertain=False,brightness_seconds=10,brightness_minimum=.15,audio_count=3,touch_passes=3,initial_stage='begin'):
        if self.running: raise ValueError('Otomatik test zaten çalışıyor.')
        self.running=True; self.paused=False; self.state=initial_stage; self.results={}
        self.active_step=initial_stage
        self.skipped_steps=set()
        self.candidates=[];self.last_stamp=-1;self.deadline=self.clock()+180
        self.auto_black_candidates=[]
        self.camera_index=0;self.audio_done=0;self.audio_count=audio_count
        self.touch_done=0;self.touch_passes=touch_passes;self.seen_audio_wait=False
        self.last_audio_signature=None
        self.brightness=BrightnessMonitor(brightness_seconds,brightness_minimum)
        self.brightness_result=None
        self.notify(STEP_NAMES.get(self.state,'Ekran izleniyor; tanınan sayfanın işlemi yapılacak.'))

    def stop(self,reason):
        self.running=False;self.state='STOPPED';self.notify(reason)

    def jump_to(self,stage,action='jump'):
        if not self.running:raise ValueError('Önce otomatik testi başlatın.')
        if self.state.startswith('moving:'):raise ValueError('Hareket ve X=0 dönüşü bitmeden aşama değiştirilemez.')
        if stage not in STAGE_ORDER and stage!='DONE':raise ValueError('Geçersiz aşama.')
        current='touch' if self.state=='touch_followup' else self.state
        old=STAGE_ORDER.index(current)
        dest=len(STAGE_ORDER) if stage=='DONE' else STAGE_ORDER.index(stage)
        if dest>old:self.skipped_steps.update(STAGE_ORDER[old:dest])
        else:self.skipped_steps.difference_update(STAGE_ORDER[dest:])
        self.results.setdefault('navigation',[]).append(dict(action=action,source=current,target=stage,
                      skipped=list(STAGE_ORDER[old:dest]) if dest>old else [],quality_evaluated=False))
        self.candidates=[];self.paused=False
        if dest<=STAGE_ORDER.index('camera_quality'):self.camera_index=0
        if dest<=STAGE_ORDER.index('touch'):self.touch_done=0
        self.audio_done=0;self.seen_audio_wait=False;self.last_audio_signature=None
        self.brightness=BrightnessMonitor(self.brightness.seconds,self.brightness.minimum);self.brightness_result=None
        if stage=='DONE':
            self.running=False;self.state='DONE'
            self.notify('Son aşama kullanıcı tarafından atlandı; akış tamamlandı. Kalite değerlendirmesi yapılmadı.')
        else:
            self.enter(stage)
            self.notify('Kullanıcı seçimi: '+STEP_NAMES[stage]+' • Güncel ekranda bu aşama bekleniyor.')

    def skip_current(self):
        current='touch' if self.state=='touch_followup' else self.state
        if not self.running:raise ValueError('Önce otomatik testi başlatın.')
        if self.state.startswith('moving:'):raise ValueError('Önce hareketin tamamlanmasını bekleyin.')
        index=STAGE_ORDER.index(current)+1
        self.jump_to(STAGE_ORDER[index] if index<len(STAGE_ORDER) else 'DONE','skip')

    def pause(self):
        if not self.running:return
        self.paused=not self.paused
        self.candidates=[]
        self.auto_black_candidates=[]
        if self.state=='brightness':
            self.brightness=BrightnessMonitor(self.brightness.seconds,self.brightness.minimum);self.brightness_result=None
        self.deadline=self.clock()+300
        self.notify('Duraklatıldı; başlamış hareket tamamlanıp X=0’a dönecek.' if self.paused else 'Otomatik akış devam ediyor.')

    def enter(self,stage):
        self.active_step=stage
        self.state=stage;self.candidates=[];self.deadline=self.clock()+300
        self.auto_black_candidates=[]
        self.notify(STEP_NAMES.get(stage,stage))

    def dispatch(self,choice,next_stage):
        self.active_step=self.state
        try:self.act(choice)
        except (ValueError,KeyError) as exc:
            self.stop('Hedef doğrulanamadı; hareket gönderilmedi: '+str(exc));return
        self.after_motion=next_stage;self.state='moving:'+choice
        self.deadline=self.clock()+240;self.candidates=[]
        self.notify('Hareket: '+choice+' • Bitim, X=0 ve yeni görüntü bekleniyor.')

    def tick_detection(self,frame,stamp,detection,motion_busy,ready,control=1.):
        if not self.running:return
        if self.paused:return
        if self.clock()>self.deadline:
            self.stop('Beklenen sayfa/hareket zaman aşımı; otomatik kuyruk durduruldu.');return
        if self.state.startswith('moving:'):
            if motion_busy or not ready:return
            if self.state=='moving:camera_good_all':
                self.results['camera']=[dict(row=i+1,quality_evaluated=False,batch_completed=True) for i in range(3)]
            if self.after_motion=='DONE':
                self.running=False;self.state='DONE'
                self.notify('Tablodaki hareketler tamamlandı. Kalite/ses/titreşim/flaş değerlendirmesi yapılmadı.');return
            self.enter(self.after_motion)
        if not ready or motion_busy or frame is None or stamp<=self.last_stamp:return
        self.last_stamp=stamp
        actual=detection['stage'];state=self.state
        if state=='proximity' and actual=='black':
            self.candidates=[]
            self.auto_black_candidates.append(frame.copy())
            if len(self.auto_black_candidates)<5:return
            frames=self.auto_black_candidates[-5:]
            self.results['proximity']=dict(result='AUTO_ADVANCED',quality_evaluated=False,
                reason='Sensör sayfası uygulama tarafından geçildi; beş güncel karede siyah ekran doğrulandı.')
            self.enter('black');state='black'
            self.candidates=frames[:-1]
            self.notify('Sensör sayfası otomatik geçildi; siyah ekran adımı devam ediyor.')
        elif state=='proximity':
            self.auto_black_candidates=[]
        if state=='buttons':
            if actual in BUTTON_STAGES:
                self.candidates=[];return
            if actual=='vibration':self.enter('vibration');state='vibration'
        if state=='camera_wait':
            if actual in CAPTURE_STAGES:
                self.candidates=[];return
            if actual=='camera_quality':self.enter('camera_quality');state='camera_quality'
        if state=='touch_followup':
            if actual=='audio_earpiece':self.enter('audio_earpiece');state='audio_earpiece'
            elif actual=='touch':
                if self.touch_done>=self.touch_passes:
                    self.stop('Baloncuklar kaldı; otomatik tekrar sınırında durdu. Canlı görüntüden kontrol edin.');return
                self.enter('touch');state='touch'
        if state=='audio_record':
            if actual=='audio_wait':
                self.seen_audio_wait=True;self.candidates=[];return
            if actual!='audio_ready':
                self.candidates=[];return
            # After each recording confirmation a new wait cycle must be seen.
            new_cycle=detection.get('audio_cycle') is not None and detection.get('audio_cycle')!=self.last_audio_signature
            if self.audio_done and not self.seen_audio_wait and not new_cycle:return
        expected='audio_ready' if state=='audio_record' else state
        if state=='brightness' and actual in ('brightness','black','white','unknown'):
            if self.brightness_result is None:self.brightness_result=self.brightness.add(frame,stamp,control)
            if self.brightness_result is not None and actual=='brightness':
                self.results['brightness']=self.brightness_result
                self.dispatch('brightness_good' if self.brightness_result['changed'] else 'brightness_no','buttons')
            return
        if actual!=expected:
            self.candidates=[];return
        self.candidates.append(frame.copy())
        if len(self.candidates)<5:return
        if state in ('black','white'):
            self.capture(self.candidates[-5:],state)
            self.results[state]=dict(result='SKIPPED',reason='Kalite değerlendirmesi yapılmadı; yalnız hareket akışı.')
        choices={'begin':('begin','proximity'),'proximity':('proximity','black'),
                 'black':('black','white'),'white':('white','lcd'),
                 'lcd':('lcd_good','glass'),'glass':('glass_good','brightness'),
                 'vibration':('vibration_yes','camera_wait'),'flash':('flash_yes','touch'),
                 'audio_earpiece':('audio_yes','audio_record')}
        if state in choices:
            if state in ('lcd','glass','vibration','flash','audio_earpiece'):
                self.results[state]=dict(result='CONFIRMED_AS_REQUESTED',quality_evaluated=False)
            self.dispatch(*choices[state]);return
        if state=='camera_quality':
            self.dispatch('camera_good_all','flash');return
        if state=='touch':
            self.touch_done+=1
            self.results['touch']=dict(strokes=self.touch_done,detected_bubbles=len(detection.get('bubbles',[])),quality_evaluated=False)
            self.dispatch('touch','touch_followup');return
        if state=='audio_record':
            self.audio_done+=1;self.seen_audio_wait=False
            self.last_audio_signature=detection.get('audio_cycle')
            self.results.setdefault('audio',[]).append(dict(recording=self.audio_done,quality_evaluated=False))
            self.dispatch('audio_good','DONE' if self.audio_done>=self.audio_count else 'audio_record')
