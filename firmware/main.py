"""Copy main.py, controller.py, path_motion.py to Pico 2. No boot movement."""
import sys
import time
import machine
import micropython
import rp2
import select
import ujson as json
from controller import Controller, pulse_timing, SCurve, AXES, coordinated_frame
from path_motion import PathStream

PINS = {'X': (2, 3), 'Y': (4, 5), 'Z': (6, 7)}


@rp2.asm_pio(sideset_init=rp2.PIO.OUT_LOW, out_init=rp2.PIO.OUT_LOW,
             out_shiftdir=rp2.PIO.SHIFT_RIGHT)
def coordinated_steps():
    wrap_target()
    label('again')
    pull(block)                    # direction bit + DIR setup delay
    out(pins, 1)                   # separate DIR pin; STEP uses side-set
    out(x, 31)
    label('setup')
    jmp(x_dec, 'setup')
    pull(block)                    # pulse count, including zero
    mov(x, osr)
    pull(block)                    # per-pulse low delay
    mov(isr, osr)
    pull(block)                    # equal-duration frame tail in OSR
    irq(block, rel(0))             # SM0/1/2 announces ready
    wait(0, irq, 3)                # common hardware release barrier
    jmp(not_x, 'idle')
    jmp(x_dec, 'pulse')            # N -> N-1
    label('pulse')
    mov(y, isr)
    label('low')
    jmp(y_dec, 'low')
    nop().side(1) [4]
    nop().side(0)
    jmp(x_dec, 'pulse')
    mov(y, osr)
    label('tail')
    jmp(y_dec, 'tail')
    mov(isr, null)
    push(noblock)
    jmp('again')
    label('idle')
    mov(y, osr)
    jmp('tail')
    wrap()


@rp2.asm_pio()
def frame_barrier():
    # SM3: clear each ready flag, let all three arrive at wait(0,irq,3),
    # then release them together. No Python scheduling between axis starts.
    wrap_target()
    irq(3)
    wait(1, irq, 0)
    wait(1, irq, 1)
    wait(1, irq, 2)
    nop() [2]
    irq(clear, 3)
    wrap()


class PIOEngine:
    def __init__(self):
        self.clock_hz = machine.freq()
        self.steps = {a: machine.Pin(p[0], machine.Pin.OUT, value=0) for a, p in PINS.items()}
        self.dirs = {a: machine.Pin(p[1], machine.Pin.OUT, value=0) for a, p in PINS.items()}
        self.sms = {a: rp2.StateMachine(i) for i, a in enumerate(AXES)}
        self.barrier = rp2.StateMachine(3)
        self.axis = None
        self.profile = None
        self.inflight = []
        self.completed = 0
        self.completed_axes = {a: 0 for a in AXES}
        self.phase = 'IDLE'
        self.started = False

    def start(self, axis, count, rate, positive, up_ms=150, down_ms=150):
        self.start_vector({axis: count}, rate, {axis: positive}, up_ms, down_ms)
        self.axis = axis

    def start_vector(self, counts, rate, positives, up_ms=150, down_ms=150):
        self.stop()
        self.axis = 'XY'
        self.counts = {a: counts.get(a, 0) for a in AXES}
        self.total = max(self.counts.values())
        self.master_sent = 0
        self.axes_sent = {a: 0 for a in AXES}
        self.completed = 0
        self.completed_axes = {a: 0 for a in AXES}
        self.phase = 'ACCEL'
        self.stop_seconds = down_ms / 1000
        self.profile = SCurve(self.total, rate, up_ms / 1000, self.stop_seconds)
        self.path_stream = None
        self.positives = positives
        self.pio_clock, _ = pulse_timing(self.profile.peak, self.clock_hz)
        for a in AXES:
            self.dirs[a].value(1 if positives.get(a, False) else 0)
            self.sms[a].init(coordinated_steps, freq=self.pio_clock, sideset_base=self.steps[a], out_base=self.dirs[a])
        self.barrier.init(frame_barrier, freq=self.pio_clock)
        # PIO0 IRQ write-one-to-clear. SM0..3 are exclusively owned by V3.
        machine.mem32[0x50200030] = 15
        self.fill()
        time.sleep_us(20)
        # RP2350 PIO0 CTRL: enable four SMs and restart dividers atomically.
        machine.mem32[0x50200000] = (machine.mem32[0x50200000] & ~15) | 15 | (15 << 8)
        self.started = True

    def start_path(self, plan, inversions):
        # Initialise the same shared PIO programs used for normal movement.
        # The first payload must come from PathStream, not the dummy vector.
        self.stop()
        self.axis = 'XY'
        self.path_stream = PathStream(plan)
        self.inversions = inversions
        self.completed = 0
        self.completed_axes = {a:0 for a in AXES}
        self.phase = 'ACCEL'
        peak_rate = max(plan.feed*s[1]/s[2] for s in plan.segments)
        self.pio_clock = pulse_timing(peak_rate,self.clock_hz)[0]
        for a in AXES:
            self.sms[a].init(coordinated_steps,freq=self.pio_clock,sideset_base=self.steps[a],out_base=self.dirs[a])
        self.barrier.init(frame_barrier,freq=self.pio_clock)
        machine.mem32[0x50200030] = 15
        self.fill()
        machine.mem32[0x50200000] = (machine.mem32[0x50200000] & ~15) | 15 | (15 << 8)
        self.started = True

    def fill(self):
        for _ in range(2):
            if len(self.inflight) >= 2 or any(sm.tx_fifo() > 0 for sm in self.sms.values()):
                break
            block = self.path_stream.next_block() if self.path_stream else self.profile.next_block()
            if block is None:
                break
            if self.path_stream:
                counts = block['axes']
                positives = {a:(block['signs'].get(a,1)>0) != self.inversions.get(a,False) for a in AXES}
            else:
                positives = self.positives
                self.master_sent += block['count']
                counts = {}
                for a in AXES:
                    end = (self.master_sent * self.counts[a] + self.total // 2) // self.total
                    counts[a] = end - self.axes_sent[a]
                    self.axes_sent[a] = end
            payloads, ticks = coordinated_frame(counts, self.pio_clock, block['count'] / block['rate'])
            block['axes'] = counts
            block['ticks'] = ticks
            for a in AXES:
                # DIR changes in PIO only after the prior frame has ended.
                # At least 20 us setup, including at the fastest PIO clock.
                self.sms[a].put((int(self.pio_clock*.000020)+1)*2 + int(positives.get(a,False)))
                for word in payloads[a]:
                    self.sms[a].put(word)
            self.inflight.append(block)

    def soft_stop(self):
        if self.path_stream:
            self.path_stream.soft_stop()
            return
        remaining = self.profile.total - self.profile.segment_pulses
        brake = self.profile.brake_at(self.profile.segment_time, remaining, self.stop_seconds)
        if brake is not None:
            self.profile = brake

    def done(self):
        while self.inflight and all(sm.rx_fifo() for sm in self.sms.values()):
            for sm in self.sms.values():
                sm.get()
            block = self.inflight.pop(0)
            self.completed += block['count']
            for a in AXES:
                self.completed_axes[a] += block['axes'][a] * (block.get('signs',{}).get(a,1) if self.path_stream else 1)
            self.phase = block['phase']
        self.fill()
        if not self.inflight:
            machine.mem32[0x50200000] = machine.mem32[0x50200000] & ~15
            self.phase = 'IDLE'
            return True
        return False

    def stop(self):
        machine.mem32[0x50200000] = machine.mem32[0x50200000] & ~15
        self.inflight = []
        self.profile = None
        self.path_stream = None
        self.phase = 'IDLE'
        if self.started:
            for a, sm in self.sms.items():
                self.steps[a].init(machine.Pin.OUT, value=0)
            time.sleep_us(20)
        self.started = False
        self.axis = None


def run():
    micropython.kbd_intr(-1)    # Ctrl-C bytes cannot interrupt a moving controller
    engine = PIOEngine()
    control = Controller(engine, time.ticks_ms, time.ticks_diff)
    poll = select.poll()
    poll.register(sys.stdin, select.POLLIN)
    wdt = machine.WDT(timeout=2000)
    buf = bytearray()
    discard = False

    def emit(obj):
        # USB stdout can block if host stops reading. WDT then resets within 2s.
        sys.stdout.write(json.dumps(obj) + '\n')

    def service():
        for event in control.tick():
            event['state'] = control.state()
            emit(event)

    try:
        while True:
            wdt.feed()
            service()
            # Bounded work per loop prevents serial floods starving heartbeat.
            for _ in range(128):
                if not poll.poll(0):
                    break
                char = sys.stdin.read(1)
                if not char:
                    break
                if char == '\n':
                    if not discard and buf:
                        try:
                            request = json.loads(buf.decode())
                        except (ValueError, UnicodeError):
                            emit({'ok': False, 'error': 'BAD_JSON'})
                        else:
                            # Check deadline before processing commands.
                            service()
                            emit(control.handle(request))
                    buf = bytearray()
                    discard = False
                elif not discard:
                    if len(buf) >= 1024:
                        buf = bytearray()
                        discard = True
                    else:
                        buf.extend(char.encode())
            time.sleep_ms(1)
    finally:
        engine.stop()


# Optional maintenance strap: GP15 (physical pin 20) to GND at power-on.
# No WDT or motion loop runs in this mode; Thonny/REPL can update files.
if machine.Pin(15, machine.Pin.IN, machine.Pin.PULL_UP).value():
    run()
else:
    for step, direction in PINS.values():
        machine.Pin(step, machine.Pin.OUT, value=0)
        machine.Pin(direction, machine.Pin.OUT, value=0)
    print('PicoXYZ maintenance mode: remove GP15-GND strap and reset to run.')
