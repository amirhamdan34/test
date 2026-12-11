"""Bounded XY lookahead. Portable MicroPython/CPython; no hardware imports.

Distances and velocities are in millimetres. Segment boundaries retain speed;
only the path endpoints and deliberate reversals require a full stop.
"""
import math
from controller import PulseProfile, smooth, smooth_integral, AXES

MAX_PATH_POINTS = 512


class BlendCurve(PulseProfile):
    def __init__(self, count, length, feed, entry, exit, acceleration,
                 instant_up=False, instant_down=False):
        self.total = count
        self.scale = count / length
        self.entry, self.exit = entry * self.scale, exit * self.scale
        # Quintic velocity blend: max acceleration = 1.875 * dv / time.
        def times(peak):
            up = 0 if instant_up else 1.875 * (peak-entry) / acceleration
            down = 0 if instant_down else 1.875 * (peak-exit) / acceleration
            return up, down
        lo, hi = max(entry, exit), feed
        for _ in range(28):
            mid = (lo+hi)/2
            up, down = times(mid)
            if (entry+mid)*up/2 + (exit+mid)*down/2 > length:
                hi = mid
            else:
                lo = mid
        peak = lo
        self.up, self.down = times(peak)
        self.peak = peak*self.scale
        self.cruise = max(0.0, (length-(entry+peak)*self.up/2-(exit+peak)*self.down/2)/peak)
        self.duration = self.up+self.cruise+self.down
        self.slice_seconds = .005
        self.reset_segments()

    def phase_at(self, t):
        return 'ACCEL' if t < self.up else ('CRUISE' if t < self.up+self.cruise else 'DECEL')

    def position_at(self, t):
        if t <= 0: return 0.0
        if t >= self.duration: return float(self.total)
        if t < self.up:
            return self.entry*t+(self.peak-self.entry)*self.up*smooth_integral(t/self.up)
        start = (self.entry+self.peak)*self.up/2
        if t < self.up+self.cruise: return start+self.peak*(t-self.up)
        dt = t-self.up-self.cruise
        return start+self.peak*self.cruise+self.peak*dt+(self.exit-self.peak)*self.down*smooth_integral(dt/self.down)

    def kinematics(self, t):
        if t < self.up:
            u, span, v, dv = max(0,t)/self.up, self.up, self.entry, self.peak-self.entry
        elif t < self.up+self.cruise:
            return self.peak, 0.0, 0.0
        elif self.down and t < self.duration:
            u, span, v, dv = (t-self.up-self.cruise)/self.down, self.down, self.peak, self.exit-self.peak
        else: return self.exit, 0.0, 0.0
        return (v+dv*smooth(u), dv*30*u*u*(1-u)**2/span,
                dv*60*u*(1-u)*(1-2*u)/(span*span))


class PathPlan:
    def __init__(self, points, scales, feed, up_ms=150, down_ms=150, max_rate=None):
        # Integer absolute step targets; retain signs and exact endpoints.
        self.segments = []
        for p, q in zip(points, points[1:]):
            delta = tuple(q[k]-p[k] for k in range(2))
            n = max(abs(v) for v in delta)
            if not n: continue
            vector = tuple(delta[k]/scales[k] for k in range(2))
            length = math.sqrt(sum(v*v for v in vector))
            self.segments.append((delta, n, length, vector))
        self.requested_feed = feed
        if max_rate is not None and self.segments:
            # The PIO/system-clock endpoint, as for normal line moves. Clamp
            # before squaring speeds, so even 1e300 cannot overflow lookahead.
            feed = min(feed,min(max_rate*s[2]/s[1] for s in self.segments))
        self.feed = feed
        # Same acceleration scale as the selected ramp; corner planning stays
        # active when endpoint ramps are disabled. This is not a speed ceiling.
        self.acceleration = 1.875*feed/max(.15, up_ms/1000, down_ms/1000)
        self.up_ms, self.down_ms = up_ms, down_ms
        seg = self.segments
        self.speeds = [feed]*(len(seg)+1)
        if not seg:
            return
        self.speeds[0] = feed if up_ms == 0 else 0.0
        self.speeds[-1] = feed if down_ms == 0 else 0.0
        for i in range(1,len(seg)):
            a, b = seg[i-1], seg[i]
            cosine = max(-1.0,min(1.0,sum(a[3][k]*b[3][k] for k in range(2))/(a[2]*b[2])))
            half = math.sqrt(max(0.0,(1-cosine)/2))
            if cosine < -.999:
                self.speeds[i] = 0.0
            elif half > 1e-9:
                radius = min(a[2],b[2])/(2*half)
                self.speeds[i] = min(feed, math.sqrt(self.acceleration*radius)*math.sqrt(max(0,(1+cosine)/2)))
        # Forward/backward reachability, including the full quintic transition
        # distance (1.875 times the constant-acceleration distance).
        effective = self.acceleration/1.875
        for i,s in enumerate(seg):
            self.speeds[i+1] = min(self.speeds[i+1],math.sqrt(self.speeds[i]**2+2*effective*s[2]))
        for i in range(len(seg)-1,-1,-1):
            self.speeds[i] = min(self.speeds[i],math.sqrt(self.speeds[i+1]**2+2*effective*seg[i][2]))

    @property
    def duration(self):
        # Used by the PC simulator only. Do not synchronously construct every
        # curve on the Pico and delay its heartbeat/watchdog service.
        return sum(self.curve(i).duration for i in range(len(self.segments)))

    def curve(self, i):
        d,n,length,_ = self.segments[i]
        return BlendCurve(n,length,self.feed,self.speeds[i],self.speeds[i+1],self.acceleration,
                          i==0 and self.up_ms==0, i==len(self.segments)-1 and self.down_ms==0)


class PathStream:
    """Generate signed axis frames, preserving DDA precision within each line.

Soft stop discards future vertices and brakes inside the current line. If too
short for a bounded brake, finish that line at reduced speed; never continue
the remainder of the queued gesture.
"""
    def __init__(self, plan):
        self.plan = plan
        self.index = -1
        self.profile = None
        self.sent = 0
        self.axis_sent = (0,0)
        self.stopping = False

    def next_block(self):
        while True:
            block = self.profile.next_block() if self.profile else None
            if block is not None:
                delta,n,_,_ = self.plan.segments[self.index]
                self.sent += block['count']
                end = tuple((self.sent*abs(d)+n//2)//n for d in delta)
                block['axes'] = {a:end[k]-self.axis_sent[k] for k,a in enumerate(AXES[:2])}
                block['axes']['Z'] = 0
                block['signs'] = {a:1 if delta[k]>=0 else -1 for k,a in enumerate(AXES[:2])}
                self.axis_sent = end
                return block
            if self.stopping: return None
            self.index += 1
            if self.index >= len(self.plan.segments): return None
            self.profile = self.plan.curve(self.index)
            self.sent = 0
            self.axis_sent = (0,0)

    def soft_stop(self):
        self.stopping = True
        if self.profile is None: return
        remaining = self.plan.segments[self.index][1]-self.sent
        if remaining <= 0: return
        v,a,j = self.profile.kinematics(self.profile.segment_time)
        from controller import BrakeCurve
        # Respect the original line envelope even for a very short segment.
        seconds = max(.001, min(max(.15,self.plan.down_ms/1000), 2*remaining/max(v,1e-9)))
        for _ in range(12):
            brake = BrakeCurve(v,a,j,seconds,remaining)
            if brake.valid:
                self.profile = brake
                return
            seconds /= 2
        # An emergency bounded fallback: no further pulse is scheduled.
        self.profile = None
