"""Portable motion rules; shared verbatim by Pico firmware and PC simulator."""
import math

AXES = ('X', 'Y', 'Z')
PROTOCOL = 5
FIRMWARE = 'PicoCamera-2.3-PATH'
MACHINE_LIMITS = {'X': 235.0, 'Y': 217.0, 'Z': 110.0}
HEARTBEAT_MS = 800
MAX_STEPS = 10000000


def pulse_timing(rate, system_hz=150000000):
    """No configured rate ceiling; choose PIO clock from the requested rate.

    Physical clock and 32-bit delay representation are the only endpoints.
    Above 100 kHz the clock increases, rather than clipping to 100 kHz.
    """
    base_hz = min(1000000, system_hz)
    if rate >= system_hz / 10:
        return system_hz, 10
    if rate > base_hz / 10:
        return int(rate * 10 + 0.5), 10
    max_period = 0xffffffff + 9
    if rate <= base_hz / max_period:
        return base_hz, max_period
    return base_hz, max(10, int(base_hz / rate + 0.5))


def number(value, low, high):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError('NUMBER_REQUIRED')
    if not math.isfinite(value) or not low <= value <= high:
        raise ValueError('NUMBER_RANGE')
    return value


def quantize(value):
    # Same tie rule on CPython and MicroPython; never Python banker's rounding.
    return int(value + 0.5) if value >= 0 else -int(-value + 0.5)


def smooth(u):
    return u * u * u * (10 + u * (-15 + 6 * u))


def smooth_integral(u):
    return u ** 4 * (2.5 + u * (-3 + u))


class PulseProfile:
    """Constant-memory, exact-count approximation to a continuous S curve."""
    def reset_segments(self):
        self.segment_time = 0.0
        self.segment_pulses = 0

    def next_block(self):
        if self.segment_pulses >= self.total:
            return None
        end = min(self.duration, self.segment_time + self.slice_seconds)
        pulses = min(self.total, int(self.position_at(end) + 1e-7))
        if pulses <= self.segment_pulses:
            # Jump over empty intervals analytically: low speeds cannot stall
            # the USB/watchdog loop by iterating thousands of empty slices.
            pulses = min(self.total, self.segment_pulses + 1)
            low, high = self.segment_time, self.duration
            for _ in range(32):
                mid = (low + high) / 2
                if self.position_at(mid) < pulses:
                    low = mid
                else:
                    high = mid
            end = high
        if pulses >= self.total or end >= self.duration - 1e-10:
            end = self.duration
            pulses = self.total
        count = pulses - self.segment_pulses
        interval = max(1e-12, end - self.segment_time)
        self.segment_time = end
        self.segment_pulses = pulses
        return {'count': count, 'rate': count / interval, 'end': end,
                'phase': self.phase_at(end)}

    def brake_at(self, t, remaining, stop_seconds):
        # Already in the smooth planned braking phase: finish that curve.
        if self.phase_at(t) in ('DECEL', 'BRAKING') or remaining <= 0:
            return None
        v, a, j = self.kinematics(t)
        # The soft-stop button still brakes when the planned stop ramp is off.
        stop_seconds = max(0.15, stop_seconds) if stop_seconds <= 0 else stop_seconds
        for _ in range(8):
            brake = BrakeCurve(v, a, j, stop_seconds, remaining)
            if brake.valid:
                return brake
            stop_seconds /= 2
        return None


class SCurve(PulseProfile):
    def __init__(self, count, rate, up_seconds=0.15, down_seconds=0.15):
        self.total = count
        ramp_distance = rate * (up_seconds + down_seconds) / 2
        factor = min(1.0, (count / ramp_distance) ** (1 / 3)) if ramp_distance else 1.0
        # Short moves reduce both peak speed and ramp times, preserving the
        # jerk scale instead of forcing a full-speed start in a short distance.
        self.up = up_seconds * factor
        self.down = down_seconds * factor
        self.peak = rate * factor * factor
        self.cruise = max(0.0, count / self.peak - (self.up + self.down) / 2)
        self.duration = self.up + self.cruise + self.down
        self.slice_seconds = 0.005
        self.reset_segments()

    def phase_at(self, t):
        if t < self.up:
            return 'ACCEL'
        return 'CRUISE' if t < self.up + self.cruise else 'DECEL'

    def position_at(self, t):
        if t <= 0:
            return 0.0
        if t >= self.duration:
            return float(self.total)
        if t < self.up:
            return self.peak * self.up * smooth_integral(t / self.up)
        start = self.peak * self.up / 2
        if t < self.up + self.cruise:
            return start + self.peak * (t - self.up)
        u = (t - self.up - self.cruise) / self.down
        return start + self.peak * self.cruise + self.peak * self.down * (u - smooth_integral(u))

    def kinematics(self, t):
        if t <= 0 or t >= self.duration:
            return 0.0, 0.0, 0.0
        if t < self.up:
            u, span, sign = t / self.up, self.up, 1
        elif t < self.up + self.cruise:
            return self.peak, 0.0, 0.0
        else:
            u, span, sign = (t - self.up - self.cruise) / self.down, self.down, -1
        v = self.peak * (smooth(u) if sign > 0 else 1 - smooth(u))
        a = sign * self.peak * 30 * u * u * (1 - u) ** 2 / span
        j = sign * self.peak * 60 * u * (1 - u) * (1 - 2 * u) / (span * span)
        return v, a, j


class BrakeCurve(PulseProfile):
    def __init__(self, v, a, j, seconds, remaining):
        self.duration = seconds
        self.slice_seconds = 0.005
        A, B = a * seconds, j * seconds * seconds / 2
        self.coeffs = (v, A, B, -10*v - 6*A - 3*B,
                       15*v + 8*A + 3*B, -6*v - 3*A - B)
        self.raw_distance = seconds * sum(c / (k + 1) for k, c in enumerate(self.coeffs))
        # If an early stop cannot stay inside the original travel envelope,
        # continue the original bounded S-curve instead of overshooting it.
        self.valid = self.raw_distance > 0 and self.raw_distance <= remaining
        for k in range(33):
            u = k / 32
            if sum(c * u ** n for n, c in enumerate(self.coeffs)) < -1e-6:
                self.valid = False
        self.total = min(remaining, max(1, quantize(self.raw_distance)))
        self.reset_segments()

    def phase_at(self, t):
        return 'BRAKING'

    def position_at(self, t):
        if t >= self.duration:
            return float(self.total)
        u = max(0.0, t / self.duration)
        raw = self.duration * sum(c * u ** (k + 1) / (k + 1) for k, c in enumerate(self.coeffs))
        return max(0.0, min(float(self.total), raw * self.total / self.raw_distance))


class Controller:
    def __init__(self, engine, now_ms, elapsed_ms=None):
        self.engine = engine
        self.now = now_ms
        self.elapsed = elapsed_ms or (lambda a, b: a - b)
        self.session = None
        self.last_id = 0
        self.last_seen = now_ms()
        self.armed = False
        self.active = None
        self.path_upload = None
        self.reason = 'BOOT'
        self.axes = {a: {'steps': 0, 'homed': False, 'config': None} for a in AXES}

    def state(self):
        axes = {}
        for name in AXES:
            a = self.axes[name]
            c = a['config']
            axes[name] = {'steps': a['steps'], 'homed': a['homed'],
                          'mm': a['steps'] * c['mm_rev'] / c['pulse_rev'] if c else None,
                          'config': c}
        return {'protocol': PROTOCOL, 'firmware': FIRMWARE, 'armed': self.armed, 'reason': self.reason,
                'session': self.session, 'active': self.active, 'axes': axes}

    def stop(self, reason):
        self.path_upload = None
        self.engine.stop()
        if self.active:
            for name in self.active.get('axes', (self.active['axis'],)):
                a = self.axes[name]
                a['homed'] = False
                a['steps'] = 0
        self.active = None
        self.armed = False
        self.reason = reason

    def tick(self):
        events = []
        if self.session and self.elapsed(self.now(), self.last_seen) >= HEARTBEAT_MS:
            self.stop('LINK_TIMEOUT')
            for a in self.axes.values():
                a['homed'] = False
            self.session = None
            events.append({'event': 'stopped', 'reason': self.reason})
        elif self.active and self.engine.done():
            move = self.active
            if move.get('path'):
                for axis in move['axes']:
                    self.axes[axis]['steps'] = (move['starts'][axis] + self.engine.completed_axes[axis]
                                                if move.get('stopping') else move['targets'][axis])
                self.reason = 'SOFT_STOPPED' if move.get('stopping') else 'DONE'
                if move.get('stopping'): self.armed = False
            elif move.get('vector'):
                for axis in move['axes']:
                    if move.get('stopping'):
                        self.axes[axis]['steps'] = move['starts'][axis] + move['signs'][axis] * self.engine.completed_axes[axis]
                    else:
                        self.axes[axis]['steps'] = move['targets'][axis]
                self.reason = 'SOFT_STOPPED' if move.get('stopping') else 'DONE'
                if move.get('stopping'):
                    self.armed = False
            elif move.get('stopping'):
                completed = self.engine.completed
                self.axes[move['axis']]['steps'] = move['start_steps'] + move['sign'] * completed
                self.armed = False
                self.reason = 'SOFT_STOPPED'
            else:
                self.axes[move['axis']]['steps'] = move['target_steps']
                self.reason = 'DONE'
            self.active = None
            events.append({'event': 'stopped' if move.get('stopping') else 'done',
                           'reason': self.reason, 'move_id': move['id'], 'axis': move['axis']})
        if self.active:
            self.active['phase'] = getattr(self.engine, 'phase', 'ACCEL')
        return events

    def handle(self, msg):
        ident = msg.get('id') if isinstance(msg, dict) else None
        try:
            if not isinstance(msg, dict):
                raise ValueError('OBJECT_REQUIRED')
            cmd = msg.get('cmd')
            # STOP is intentionally accepted without a valid session or sequence.
            if cmd == 'stop':
                self.stop('STOP')
            elif cmd == 'hello':
                token = msg.get('session')
                if not isinstance(token, str) or not 8 <= len(token) <= 64:
                    raise ValueError('SESSION_REQUIRED')
                if msg.get('protocol') != PROTOCOL:
                    raise ValueError('PROTOCOL_MISMATCH')
                self.stop('CONNECTED')
                for a in self.axes.values():
                    a['homed'] = False
                self.session = token
                self.last_id = 0
                self.last_seen = self.now()
            else:
                if self.session is None or msg.get('session') != self.session:
                    raise ValueError('NO_SESSION')
                if isinstance(ident, bool) or not isinstance(ident, int) or ident <= self.last_id:
                    raise ValueError('STALE_ID')
                self.last_id = ident  # rejected commands cannot later be replayed
                if self.elapsed(self.now(), self.last_seen) >= HEARTBEAT_MS:
                    self.tick()
                    raise ValueError('LINK_TIMEOUT')
                self.last_seen = self.now()
                if cmd in ('ping', 'status'):
                    pass
                elif cmd == 'arm':
                    if self.active:
                        raise ValueError('BUSY')
                    self.armed = True
                    self.reason = 'READY'
                elif cmd == 'soft_stop':
                    self.path_upload = None
                    if self.active and not self.active.get('stopping'):
                        self.engine.soft_stop()
                        self.active['stopping'] = True
                        self.reason = 'SOFT_STOPPING'
                    elif not self.active:
                        self.armed = False
                        self.reason = 'SOFT_STOPPED'
                elif cmd == 'line':
                    self.path_upload = None
                    self.line(msg)
                elif cmd in ('path_begin', 'path_chunk', 'path_run'):
                    self.path_command(cmd, msg)
                else:
                    self.path_upload = None
                    if self.active:
                        raise ValueError('BUSY')
                    axis = msg.get('axis')
                    if axis not in AXES:
                        raise ValueError('AXIS_REQUIRED')
                    a = self.axes[axis]
                    if cmd == 'config':
                        c = msg.get('config', {})
                        if not isinstance(c, dict):
                            raise ValueError('CONFIG_OBJECT_REQUIRED')
                        pr = number(c.get('pulse_rev'), 1, 1000000)
                        if int(pr) != pr:
                            raise ValueError('INTEGER_PULSE_REV')
                        mr = number(c.get('mm_rev'), 0.000001, 1000000)
                        lo = number(c.get('min_mm'), -1000000, 1000000)
                        hi = number(c.get('max_mm'), -1000000, 1000000)
                        up = number(c.get('ramp_up_ms', 150), 0, 60000)
                        down = number(c.get('ramp_down_ms', 150), 0, 60000)
                        if lo >= hi or lo < 0 or hi > MACHINE_LIMITS[axis] or type(c.get('invert_dir')) is not bool:
                            raise ValueError('CONFIG_RANGE')
                        a['config'] = {'pulse_rev': int(pr), 'mm_rev': mr,
                                       'min_mm': lo, 'max_mm': hi, 'soft_limits': True,
                                       'invert_dir': c['invert_dir'], 'ramp_up_ms': up, 'ramp_down_ms': down}
                        a['steps'] = 0
                        a['homed'] = False
                    elif cmd == 'zero':
                        if not a['config']:
                            raise ValueError('NOT_CONFIGURED')
                        if a['config']['soft_limits'] and not a['config']['min_mm'] <= 0 <= a['config']['max_mm']:
                            raise ValueError('ZERO_OUTSIDE_LIMITS')
                        a['steps'] = 0
                        a['homed'] = True
                    elif cmd in ('jog', 'abs', 'turn'):
                        self.move(cmd, msg, axis, a)
                    else:
                        raise ValueError('UNKNOWN_COMMAND')
            return {'id': ident, 'ok': True, 'state': self.state()}
        except (ValueError, TypeError, KeyError, OverflowError) as exc:
            self.path_upload = None
            return {'id': ident, 'ok': False, 'error': str(exc), 'state': self.state()}

    def path_command(self, cmd, msg):
        from path_motion import MAX_PATH_POINTS, PathPlan
        if self.active: raise ValueError('BUSY')
        if not self.armed: raise ValueError('DISARMED')
        if any(not a['homed'] or not a['config'] for a in self.axes.values()):
            raise ValueError('ZERO_REQUIRED')
        if cmd == 'path_begin':
            count = number(msg.get('count'), 1, MAX_PATH_POINTS)
            if int(count) != count: raise ValueError('INTEGER_POINT_COUNT')
            feed = number(msg.get('speed'), 0, float('inf'))
            if feed <= 0: raise ValueError('POSITIVE_SPEED_REQUIRED')
            up = number(msg.get('ramp_up_ms',150),0,60000)
            down = number(msg.get('ramp_down_ms',150),0,60000)
            self.path_upload = dict(count=int(count), points=[], feed=feed, up=up, down=down)
            self.reason = 'PATH_LOADING'
            return
        upload = self.path_upload
        if upload is None: raise ValueError('PATH_BEGIN_REQUIRED')
        if cmd == 'path_chunk':
            points = msg.get('points')
            if not isinstance(points,list) or not 1 <= len(points) <= 8:
                raise ValueError('PATH_CHUNK_SIZE')
            if len(upload['points'])+len(points)>upload['count']: raise ValueError('PATH_POINT_COUNT')
            checked = []
            for point in points:
                if not isinstance(point,(list,tuple)) or len(point)!=2: raise ValueError('PATH_POINT')
                target = []
                for k,axis in enumerate(('X','Y')):
                    c = self.axes[axis]['config']
                    value = number(point[k],c['min_mm'],c['max_mm'])
                    scale = c['pulse_rev']/c['mm_rev']
                    step = min(max(quantize(value*scale),math.ceil(c['min_mm']*scale)),math.floor(c['max_mm']*scale))
                    target.append(step)
                checked.append(tuple(target))
            upload['points'].extend(checked)
            return
        if len(upload['points'])!=upload['count']: raise ValueError('PATH_INCOMPLETE')
        starts = {a:self.axes[a]['steps'] for a in ('X','Y')}
        for a in ('X','Y'):
            c = self.axes[a]['config']
            if not c['min_mm'] <= starts[a]*c['mm_rev']/c['pulse_rev'] <= c['max_mm']:
                raise ValueError('SOFT_LIMIT')
        points = [tuple(starts[a] for a in ('X','Y'))]+upload['points']
        if any(max(abs(q[k]-p[k]) for k in range(2))>MAX_STEPS for p,q in zip(points,points[1:])):
            raise ValueError('MOVE_TOO_LARGE')
        scales = tuple(self.axes[a]['config']['pulse_rev']/self.axes[a]['config']['mm_rev'] for a in ('X','Y'))
        plan = PathPlan(points,scales,upload['feed'],upload['up'],upload['down'],
                        getattr(self.engine,'clock_hz',150000000)/10)
        self.path_upload = None
        if not plan.segments:
            self.reason = 'DONE_ZERO_DISTANCE'
            return
        targets = dict(zip(('X','Y'),points[-1]))
        inversions = {a:self.axes[a]['config']['invert_dir'] for a in ('X','Y')}
        self.engine.start_path(plan,inversions)
        self.active = dict(axis='XY',axes=('X','Y'),path=True,id=msg['id'],starts=starts,
                           targets=targets,requested_speed=upload['feed'],phase='ACCEL',
                           target_x=targets['X']/scales[0],target_y=targets['Y']/scales[1])
        self.reason = 'MOVING'

    def move(self, cmd, msg, axis, a):
        if not self.armed:
            raise ValueError('DISARMED')
        c = a['config']
        if not c:
            raise ValueError('NOT_CONFIGURED')
        if not a['homed']:
            raise ValueError('ZERO_REQUIRED')
        scale = c['pulse_rev'] / c['mm_rev']
        speed = number(msg.get('speed'), 0, float('inf'))
        if speed <= 0:
            raise ValueError('POSITIVE_SPEED_REQUIRED')
        requested_rate = speed * scale
        clock_hz, period = pulse_timing(requested_rate, getattr(self.engine, 'clock_hz', 150000000))
        rate = clock_hz / period
        if cmd == 'abs':
            if not a['homed']:
                raise ValueError('ZERO_REQUIRED')
            target = quantize(number(msg.get('position'), -1000000, 1000000) * scale)
        elif cmd == 'turn':
            direction = number(msg.get('direction'), -1, 1)
            if direction not in (-1, 1):
                raise ValueError('DIRECTION_REQUIRED')
            target = a['steps'] + int(direction) * c['pulse_rev']
        else:
            target = a['steps'] + quantize(number(msg.get('distance'), -1000000, 1000000) * scale)
        target_mm = target / scale
        if c['soft_limits']:
            if not a['homed']:
                raise ValueError('ZERO_REQUIRED')
            start_mm = a['steps'] / scale
            if not c['min_mm'] <= target_mm <= c['max_mm'] or not c['min_mm'] <= start_mm <= c['max_mm']:
                raise ValueError('SOFT_LIMIT')
            if cmd == 'abs' and not c['min_mm'] <= msg['position'] <= c['max_mm']:
                raise ValueError('SOFT_LIMIT')
        delta = target - a['steps']
        if abs(delta) > MAX_STEPS or abs(target) > 1000000000:
            raise ValueError('MOVE_TOO_LARGE')
        if not delta:
            self.reason = 'DONE_ZERO_DISTANCE'
            return
        physical_positive = (delta > 0) != c['invert_dir']
        up = number(msg.get('ramp_up_ms', c['ramp_up_ms']), 0, 60000)
        down = number(msg.get('ramp_down_ms', c['ramp_down_ms']), 0, 60000)
        self.engine.start(axis, abs(delta), rate, physical_positive, up, down)
        peak = getattr(getattr(self.engine, 'profile', None), 'peak', rate)
        self.active = {'axis': axis, 'id': msg['id'], 'target_steps': target,
                       'target_mm': target_mm, 'rate': rate,
                       'requested_speed': speed, 'actual_speed': rate / scale,
                       'pio_clock_hz': clock_hz, 'start_steps': a['steps'],
                       'sign': 1 if delta > 0 else -1, 'phase': 'ACCEL',
                       'ramp_up_ms': up, 'ramp_down_ms': down}
        self.active['peak_speed'] = peak / scale
        self.active['pio_clock_hz'] = getattr(self.engine, 'pio_clock', clock_hz)
        self.reason = 'MOVING'

    def line(self, msg):
        if self.active:
            raise ValueError('BUSY')
        if not self.armed:
            raise ValueError('DISARMED')
        if any(not self.axes[a]['homed'] or not self.axes[a]['config'] for a in AXES):
            raise ValueError('ZERO_REQUIRED')
        targets, starts, counts, positives, signs = {}, {}, {}, {}, {}
        distance_squared = 0.0
        up = down = 1
        for axis, key in (('X', 'x'), ('Y', 'y')):
            a, value = self.axes[axis], number(msg.get(key), 0, MACHINE_LIMITS[axis])
            c = a['config']
            scale = c['pulse_rev'] / c['mm_rev']
            start_mm = a['steps'] / scale
            if not c['min_mm'] <= value <= c['max_mm']:
                raise ValueError('SOFT_LIMIT')
            target = quantize(value * scale)
            target = min(max(target, math.ceil(c['min_mm'] * scale)), math.floor(c['max_mm'] * scale))
            actual_mm = target / scale
            if not c['min_mm'] <= value <= c['max_mm'] or not c['min_mm'] <= actual_mm <= c['max_mm'] or not c['min_mm'] <= start_mm <= c['max_mm']:
                raise ValueError('SOFT_LIMIT')
            delta = target - a['steps']
            if abs(delta) > MAX_STEPS:
                raise ValueError('MOVE_TOO_LARGE')
            targets[axis], starts[axis], counts[axis] = target, a['steps'], abs(delta)
            signs[axis] = 1 if delta >= 0 else -1
            positives[axis] = (delta >= 0) != c['invert_dir']
            distance_squared += (actual_mm - start_mm) ** 2
            up, down = max(up, c['ramp_up_ms']), max(down, c['ramp_down_ms'])
        feed = number(msg.get('speed'), 0, float('inf'))
        if feed <= 0:
            raise ValueError('POSITIVE_SPEED_REQUIRED')
        total = max(counts.values())
        if not total:
            self.reason = 'DONE_ZERO_DISTANCE'
            return
        requested_rate = feed * total / math.sqrt(distance_squared)
        hz, period = pulse_timing(requested_rate, getattr(self.engine, 'clock_hz', 150000000))
        rate = hz / period
        up = number(msg.get('ramp_up_ms', up), 0, 60000)
        down = number(msg.get('ramp_down_ms', down), 0, 60000)
        self.engine.start_vector(counts, rate, positives, up, down)
        self.active = {'axis': 'XY', 'axes': ('X', 'Y'), 'vector': True,
                       'id': msg['id'], 'targets': targets, 'starts': starts, 'signs': signs,
                       'target_x': targets['X'] * self.axes['X']['config']['mm_rev'] / self.axes['X']['config']['pulse_rev'],
                       'target_y': targets['Y'] * self.axes['Y']['config']['mm_rev'] / self.axes['Y']['config']['pulse_rev'],
                       'requested_speed': feed, 'phase': 'ACCEL'}
        self.reason = 'MOVING'


def coordinated_frame(counts, clock_hz, duration):
    """All SMs spend exactly the same cycles in a frame, including idle axes.

    Seven dispatch/tail/completion cycles are in addition to N periods.
    A shared PIO barrier releases every frame only after all payloads arrive.
    """
    ticks = max(10 * max(counts.values()) + 7, int(clock_hz * duration + .5))
    ticks = min(0xffffffff + 7, ticks)
    payloads = {}
    for axis in AXES:
        count = counts.get(axis, 0)
        if count:
            period = max(10, (ticks - 7) // count)
            payloads[axis] = (count, period - 9, ticks - 7 - count * period)
        else:
            payloads[axis] = (0, 0, ticks - 7)
    return payloads, ticks
