"""React to the observed page, without assuming a global test order."""
from guided_flow import GuidedFlow, STEP_NAMES
from system_vision import BUTTON_STAGES, CAPTURE_STAGES, BrightnessMonitor

CHOICES={'begin':'begin','proximity':'proximity','black':'black','white':'white',
         'lcd':'lcd_good','glass':'glass_good','vibration':'vibration_yes',
         'camera_quality':'camera_good_all','flash':'flash_yes',
         'touch':'touch','audio_earpiece':'audio_yes','audio_ready':'audio_good'}


class ProximitySetupMissing(ValueError):
    pass


class ScreenFlow(GuidedFlow):
    screen_driven=True

    def start(self,**kwargs):
        self.page_states={}
        super().start(initial_stage='watching',**kwargs)
        self.results={'mode':'screen_driven','actions':[]}
        self.page_states={}
        self.blocked_key=None
        self.muted_key=None
        self.observed_key=None
        self.observed_frames=[]
        self.retry_after=0.
        self.touch_epoch=0
        self.seen_audio_wait=False
        self.brightness_active=False
        self.brightness_started=0.
        self.deadline=float('inf')

    @staticmethod
    def row(stage):
        if stage in BUTTON_STAGES:return 'buttons'
        if stage in CAPTURE_STAGES:return 'camera_wait'
        if stage in ('audio_wait','audio_ready'):return 'audio_record'
        return stage

    def reset_observation(self):
        self.observed_key=None;self.observed_frames=[]

    def pause(self):
        if not self.running:return
        self.paused=not self.paused
        self.reset_observation()
        if self.brightness_active:
            self.brightness=BrightnessMonitor(self.brightness.seconds,self.brightness.minimum)
            self.brightness_result=None;self.brightness_started=self.clock()
        if self.state.startswith('moving:'):self.deadline=self.clock()+240
        self.notify('Duraklatıldı; mevcut hareket tamamlanacak.' if self.paused else 'Ekrana göre çalışma devam ediyor.')

    def skip_current(self):
        if not self.running:raise ValueError('Önce Başlat kullanın.')
        if self.state.startswith('moving:'):raise ValueError('Hareket bitmeden sayfa atlanamaz.')
        if self.observed_key is None:raise ValueError('Henüz atlanacak bir sayfa tanınmadı.')
        self.blocked_key=self.observed_key
        self.muted_key=self.observed_key
        self.page_states[self.row(self.observed_key[0])]='Atlandı'
        self.results.setdefault('navigation',[]).append(dict(action='skip_visible_page',page=self.observed_key[0],quality_evaluated=False))
        self.brightness_active=False
        self.notify('Bu sayfa atlandı; başka bir ekran görüldüğünde işlem yapılacak.')

    def jump_to(self,stage,action='jump'):
        if not self.running:raise ValueError('Önce Başlat kullanın.')
        if self.state.startswith('moving:'):raise ValueError('Hareket bitmeden sayfa seçilemez.')
        if stage not in STEP_NAMES:raise ValueError('Geçersiz sayfa.')
        if self.blocked_key and self.row(self.blocked_key[0])==stage:self.blocked_key=None
        if self.muted_key and self.row(self.muted_key[0])==stage:self.muted_key=None
        if stage=='touch':self.touch_done=0
        self.retry_after=0;self.reset_observation();self.paused=False
        self.results.setdefault('navigation',[]).append(dict(action='allow_page_repeat',page=stage,quality_evaluated=False))
        self.notify('Yeniden işlem izni verildi: '+STEP_NAMES[stage]+' • Görünen ekran esas alınır.')

    def dispatch(self,choice,page,key,stamp):
        try:self.act(choice)
        except ProximitySetupMissing as exc:
            self.muted_key = key
            self.page_states[self.row(page)] = 'Elle geçilecek'
            self.results['proximity'] = dict(result='NOT_RUN', reason=str(exc))
            self.notify(str(exc))
            return False
        except (ValueError,KeyError) as exc:
            self.retry_after=self.clock()+2
            self.reset_observation()
            self.notify('Sayfa tanındı; hedef/ayar bekleniyor: '+str(exc))
            return False
        self.blocked_key=key
        self.pending_page=page
        self.pending_action=len(self.results['actions'])
        self.results['actions'].append(dict(page=page,action=choice,stamp=stamp,status='MOVING',quality_evaluated=False))
        self.state='moving:'+choice
        self.page_states[self.row(page)]='İşlemde'
        self.deadline=self.clock()+240
        self.reset_observation()
        self.notify('Görülen ekranda işlem: '+choice+' • Bitim ve X=0 görüntüsü bekleniyor.')
        return True

    def tick_detection(self,frame,stamp,detection,motion_busy,ready,control=1.):
        if not self.running or self.paused:return
        if self.state.startswith('moving:'):
            if self.clock()>self.deadline:
                self.stop('Hareket zaman aşımı; otomatik işlem durduruldu.');return
            if motion_busy or not ready:return
            self.results['actions'][self.pending_action]['status']='COMPLETED'
            self.page_states[self.row(self.pending_page)]='İşlendi'
            if self.pending_page=='camera_quality':
                self.results['camera']=[dict(row=i+1,batch_completed=True,quality_evaluated=False) for i in range(3)]
            self.state='watching';self.deadline=float('inf')
            self.retry_after=self.clock()+.75
            self.notify('İşlem tamamlandı; görünen ekran izleniyor.')
        if motion_busy or not ready:
            self.reset_observation();return
        if frame is None or stamp<=self.last_stamp:return
        self.last_stamp=stamp
        actual=detection.get('stage','unknown')
        # A brightness test deliberately becomes dark/white. Preserve only
        # this local measurement context; do not mistake its dim phase for a
        # new LCD test and tap it. Any other known page releases the context.
        if self.brightness_active:
            if actual in ('brightness','black','white','unknown'):
                if self.brightness_result is None:self.brightness_result=self.brightness.add(frame,stamp,control)
                if self.brightness_result is not None and actual=='brightness':
                    self.results['brightness']=self.brightness_result
                    self.brightness_active=False
                    self.dispatch('brightness_good' if self.brightness_result['changed'] else 'brightness_no',actual,('brightness',None),stamp)
                elif self.clock()-self.brightness_started>self.brightness.seconds+60:
                    self.brightness_active=False;self.blocked_key=('brightness',None)
                    self.notify('Parlaklık düğmeleri görünmedi; başka ekran izleniyor.')
                return
            self.brightness_active=False;self.brightness_result=None
        if actual=='unknown':
            self.reset_observation()
            return
        detail=detection.get('audio_cycle') if actual=='audio_ready' else None
        if actual=='camera_quality' and detection.get('camera_buttons') is not None:
            detail=tuple(detection['camera_buttons'])
        key=(actual,detail)
        if key!=self.observed_key:
            self.observed_key=key;self.observed_frames=[]
        self.observed_frames.append(frame.copy())
        self.observed_frames=self.observed_frames[-5:]
        if len(self.observed_frames)<5 or self.clock()<self.retry_after:return
        if key==self.muted_key:return
        if self.muted_key and key!=self.muted_key:self.muted_key=None
        row=self.row(actual)
        if self.active_step!=row:
            self.active_step=row
            self.state='watching'
            self.page_states.setdefault(row,'Görüldü')
            self.notify('Görülen ekran: '+STEP_NAMES.get(row,actual))
        if actual in BUTTON_STAGES or actual in CAPTURE_STAGES or actual=='audio_wait':
            if actual=='audio_wait':self.seen_audio_wait=True
            if self.blocked_key and self.blocked_key[0]!=actual:self.blocked_key=None
            self.page_states[row]='Bekleniyor'
            self.notify_once(('wait',actual),'Bu ekranda bekleniyor; butona basılmayacak.')
            return
        if actual=='camera_quality' and detail is not None and not any(detail):
            self.blocked_key=key;self.page_states[row]='İşlendi'
            self.notify_once(('all_camera_done',),'Kamera onayları verilmiş; yeni ekran bekleniyor.')
            return
        if self.blocked_key==key:
            if actual!='touch':
                self.notify_once(('blocked',key),'Aynı sayfada işlem zaten yapıldı; değişiklik bekleniyor. Gerekirse Görünen sayfayı yeniden işle kullanın.')
                return
            if self.touch_done>=self.touch_passes:
                self.notify_once(('touch_limit',self.touch_done),'Baloncuk tekrar sınırına ulaşıldı; başka ekran bekleniyor.');return
        elif actual=='touch':
            self.touch_done=0
        if actual=='brightness':
            self.brightness=BrightnessMonitor(self.brightness.seconds,self.brightness.minimum)
            self.brightness_result=None;self.brightness_active=True;self.brightness_started=self.clock()
            self.brightness.add(frame,stamp,control)
            self.notify('Görülen parlaklık ekranında artış/azalış izleniyor.')
            return
        choice=CHOICES.get(actual)
        if choice is None:return
        if actual in ('black','white'):
            self.capture(self.observed_frames,actual)
            self.results[actual]=dict(result='SKIPPED',reason='Kalite değerlendirmesi yapılmadı; ekran işlemi.')
        if self.dispatch(choice,actual,key,stamp):
            if actual=='touch':self.touch_done+=1
            if actual=='audio_ready':
                self.seen_audio_wait=False
                self.results.setdefault('audio',[]).append(dict(recording=len(self.results.get('audio',[]))+1,quality_evaluated=False))

    def notify_once(self,key,message):
        if getattr(self,'last_notice',None)!=key:
            self.last_notice=key;self.notify(message)
