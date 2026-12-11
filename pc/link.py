"""Serial reader never drives motion or generates heartbeats."""
import json
import queue
import threading
import time
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'firmware'))
from controller import Controller, SCurve


class SerialLink:
    def __init__(self, port):
        import serial
        self.port = serial.Serial(port, 115200, timeout=0.05, write_timeout=0.15)
        self.port.reset_input_buffer()
        self.messages = queue.Queue(maxsize=500)
        self.closed = threading.Event()
        self.thread = threading.Thread(target=self._read, daemon=True)
        self.thread.start()

    def _put(self, item):
        try:
            self.messages.put_nowait(item)
        except queue.Full:
            self.closed.set()  # UI will detect a stopped reader and cease heartbeat

    def _read(self):
        buf = bytearray()
        try:
            while not self.closed.is_set():
                block = self.port.read(max(1, min(self.port.in_waiting, 4096)))
                for b in block:
                    if b == 10:
                        try:
                            obj = json.loads(buf.decode('utf-8'))
                            if isinstance(obj, dict):
                                self._put(obj)
                        except (ValueError, UnicodeError):
                            pass  # ignore boot/REPL text, bounded below
                        buf.clear()
                    elif len(buf) < 16384:
                        buf.append(b)
                    else:
                        raise OSError('Seri yanıt çok uzun')
        except Exception as exc:
            if not self.closed.is_set():
                self._put({'link_error': str(exc)})
        finally:
            self.closed.set()

    def send(self, msg):
        data = (json.dumps(msg, separators=(',', ':'), allow_nan=False) + '\n').encode('ascii')
        if self.closed.is_set() or self.port.write(data) != len(data):
            raise OSError('Seri bağlantıya yazılamadı')

    def poll(self):
        out = []
        for _ in range(100):
            try:
                out.append(self.messages.get_nowait())
            except queue.Empty:
                break
        if self.closed.is_set() and not any('link_error' in m for m in out):
            out.append({'link_error': 'Seri okuyucu durdu'})
        return out

    def close(self):
        self.closed.set()
        self.thread.join(timeout=0.2)
        self.port.close()


class SimEngine:
    def __init__(self, clock=None):
        self.clock = clock or time.monotonic
        self.ends = None
        self.profile = None
        self.completed = 0
        self.offset = 0
        self.phase = 'IDLE'

    def start(self, axis, count, rate, positive, up_ms=150, down_ms=150):
        self.start_vector({axis: count}, rate, {axis: positive}, up_ms, down_ms)

    def start_vector(self, counts, rate, positives, up_ms=150, down_ms=150):
        self.path_stream = None
        self.vector_counts = {a: counts.get(a, 0) for a in ('X', 'Y', 'Z')}
        self.vector_total = max(self.vector_counts.values())
        self.completed_axes = {a: 0 for a in self.vector_counts}
        self.profile = SCurve(self.vector_total, rate, up_ms / 1000, down_ms / 1000)
        self.stop_seconds = down_ms / 1000
        self.started = self.clock()
        self.ends = self.started + self.profile.duration
        self.completed = self.offset = 0
        self.phase = 'ACCEL'

    def soft_stop(self):
        if getattr(self,'path_stream',None):
            self.path_stream.soft_stop()
            return
        if self.ends is None:
            return
        elapsed = min(self.profile.duration, self.clock() - self.started)
        count = min(self.profile.total, int(self.profile.position_at(elapsed)))
        brake = self.profile.brake_at(elapsed, self.profile.total - count, self.stop_seconds)
        if brake is not None:
            self.offset += count
            self.profile = brake
            self.started = self.clock()
            self.ends = self.started + brake.duration
            self.phase = 'BRAKING'

    def stop(self):
        self.ends = None
        self.path_stream = None
        self.phase = 'IDLE'

    def done(self):
        if getattr(self,'path_stream',None):
            for _ in range(128):
                if self.clock() < self.path_deadline: return False
                block = self.path_block
                if block is not None:
                    self.completed += block['count']
                    for a in self.completed_axes:
                        self.completed_axes[a] += block['axes'][a]*block['signs'].get(a,1)
                self.path_block = self.path_stream.next_block()
                if self.path_block is None:
                    self.path_stream = None
                    self.ends = None
                    self.phase = 'IDLE'
                    return True
                self.path_deadline += self.path_block['count']/self.path_block['rate']
                self.phase = self.path_block['phase']
            return False
        if self.ends is not None and self.clock() >= self.ends:
            self.completed = self.offset + self.profile.total
            self.completed_axes = {a: (self.completed * n + self.vector_total // 2) // self.vector_total for a, n in self.vector_counts.items()}
            self.ends = None
            self.phase = 'IDLE'
            return True
        if self.ends is not None:
            self.phase = self.profile.phase_at(self.clock() - self.started)
        return False

    def start_path(self, plan, inversions):
        from path_motion import PathStream
        self.path_stream = PathStream(plan)
        self.path_block = None
        self.path_deadline = self.clock()
        self.completed = 0
        self.completed_axes = {a:0 for a in ('X','Y','Z')}
        self.phase = 'ACCEL'
        self.ends = self.clock()+plan.duration


class DemoLink:
    def __init__(self, clock=None):
        clock = clock or time.monotonic
        self.control = Controller(SimEngine(clock), lambda: int(clock() * 1000))
        self.messages = []

    def send(self, msg):
        for event in self.control.tick():
            event['state'] = self.control.state()
            self.messages.append(event)
        self.messages.append(self.control.handle(json.loads(json.dumps(msg, allow_nan=False))))

    def poll(self):
        for event in self.control.tick():
            event['state'] = self.control.state()
            self.messages.append(event)
        out, self.messages = self.messages, []
        return out

    def close(self):
        self.control.stop('DISCONNECTED')
