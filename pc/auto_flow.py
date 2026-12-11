"""Ordered, single-phone workflow. No guessing, retries or hidden movement."""
class AutoFlow:
    def __init__(self, act, inspect, notify, clock):
        self.act, self.inspect, self.notify, self.clock = act, inspect, notify, clock
        self.running = False
        self.state = 'IDLE'

    def start(self, no_if_uncertain=False):
        if self.running:
            raise ValueError('Otomatik test zaten çalışıyor.')
        self.running, self.state = True, 'begin'
        self.results = {}
        self.no_if_uncertain = no_if_uncertain
        self.candidates = []
        self.last_stamp = -1
        self.deadline = self.clock()+90
        self.notify('Begin başlangıç ekranı bekleniyor.')

    def stop(self, reason):
        self.running = False
        self.state = 'STOPPED'
        self.notify(reason)

    def tick(self, frame, stamp, match, motion_busy, ready):
        if not self.running:
            return
        if self.clock() > self.deadline:
            self.stop('Sayfa/hareket zaman aşımı; otomatik test durdu.')
            return
        if self.state.startswith('moving:'):
            if motion_busy or not ready:
                return
            previous = self.state.split(':', 1)[1]
            stages = {'begin': 'proximity', 'proximity': 'black', 'black': 'white', 'white': 'lcd'}
            stages['lcd'] = 'glass'
            self.state = stages[previous]
            self.deadline = self.clock()+90
            self.candidates = []
            self.notify(self.state+' sayfası bekleniyor.')
        if not ready or motion_busy or frame is None or stamp <= self.last_stamp:
            return
        self.last_stamp = stamp
        if not match(self.state, frame):
            self.candidates = []
            return
        self.candidates.append(frame.copy())
        if len(self.candidates) < 5:
            return
        stage = self.state
        if stage == 'glass':
            self.running, self.state = False, 'DONE'
            self.notify('LCD sonucu girildi ve Glass sayfasına geçiş doğrulandı. Glass sonucu otomatik girilmedi.')
            return
        choice = stage
        if stage in ('black', 'white'):
            result = self.inspect(self.candidates[-5:], stage)
            self.results[stage] = result
            if result['result'] == 'UNCERTAIN' and not self.no_if_uncertain:
                self.stop('Görüntü belirsiz: '+result['reason']+' Sonuç düğmesine basılmadı.')
                return
        if stage == 'lcd':
            if set(self.results) != {'black', 'white'}:
                self.stop('Eksik test sonucu; LCD sonuç seçimi yapılmadı.')
                return
            choice = 'good' if all(r['result'] == 'GOOD' for r in self.results.values()) else 'no'
        try:
            self.act(choice)
        except (ValueError, KeyError) as exc:
            self.stop('Hareket başlamadı: '+str(exc))
            return
        self.state = 'moving:'+stage
        self.deadline = self.clock()+180
        self.candidates = []
        self.notify(f'{stage}: {choice} işlemi gönderildi; bitiş ve X=0 canlı görüntü bekleniyor.')
