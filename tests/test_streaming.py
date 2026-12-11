"""Actual PIOEngine class with bounded FIFO/register stand-ins."""
import ast
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'firmware'))
from controller import Controller, PROTOCOL, AXES, SCurve, pulse_timing, coordinated_frame, MACHINE_LIMITS
from path_motion import PathStream


def engine_class():
    pool = {}
    class Pin:
        OUT = 1
        def __init__(self, *args, **kwargs): pass
        def init(self, *args, **kwargs): pass
        def value(self, *args): pass
    class SM:
        def __init__(self, ident):
            self.tx, self.rx, self.edges = [], [], 0
            self.enabled = False
            pool[ident] = self
        def init(self, *args, **kwargs): self.tx, self.rx = [], []
        def exec(self, instr): pass
        def put(self, value):
            assert len(self.tx) < 4, 'Blocking TX write'
            self.tx.append(value)
        def get(self): return self.rx.pop(0)
        def tx_fifo(self): return len(self.tx)
        def rx_fifo(self): return len(self.rx)
        def finish(self):
            assert self.enabled and len(self.tx) >= 4
            direction, count, delay, tail = self.tx[:4]
            del self.tx[:4]
            self.edges += count
            assert len(self.rx) < 4, 'Lost completion token'
            self.rx.append(0)
            return count * (delay + 9) + tail + 7
    class Mem(dict):
        def __getitem__(self, key): return self.get(key, 0)
        def __setitem__(self, key, value):
            super().__setitem__(key, value)
            if key == 0x50200000:
                for ident, sm in pool.items(): sm.enabled = bool(value & (1 << ident))
    source = Path(__file__).resolve().parents[1] / 'firmware' / 'main.py'
    tree = ast.parse(source.read_text(encoding='utf-8'))
    cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == 'PIOEngine')
    ns = dict(machine=SimpleNamespace(Pin=Pin, freq=lambda: 150000000, mem32=Mem()),
              rp2=SimpleNamespace(StateMachine=SM), time=SimpleNamespace(sleep_us=lambda _: None),
              PINS={'X': (2, 3), 'Y': (4, 5), 'Z': (6, 7)}, AXES=AXES,
              coordinated_steps=None, frame_barrier=None, pulse_timing=pulse_timing,
              SCurve=SCurve, coordinated_frame=coordinated_frame, PathStream=PathStream)
    exec(compile(ast.Module(body=[cls], type_ignores=[]), str(source), 'exec'), ns)
    return ns['PIOEngine']


def step(engine):
    durations = [sm.finish() for sm in engine.sms.values()]
    assert len(set(durations)) == 1, durations


class StreamingTests(unittest.TestCase):
    def test_exact_pulses_for_every_axis_and_direction(self):
        for axis in AXES:
            for positive in (False, True):
                engine = engine_class()()
                engine.start(axis, 1600, 40000, positive, 80, 120)
                for _ in range(1000):
                    step(engine)
                    if engine.done(): break
                else: self.fail('Unbounded move')
                self.assertEqual(engine.completed, 1600)
                self.assertEqual(engine.sms[axis].edges, 1600)
                self.assertTrue(all(engine.sms[a].edges == 0 for a in AXES if a != axis))

    def test_diagonal_counts_and_frame_times_are_exact(self):
        engine = engine_class()()
        engine.start_vector({'X': 1600, 'Y': 937}, 20000, {'X': True, 'Y': False})
        for _ in range(1000):
            step(engine)
            finished = engine.done()
            self.assertLessEqual(abs(engine.completed_axes['Y'] - engine.completed * 937 / 1600), .5)
            if finished: break
        self.assertEqual(engine.completed_axes, {'X': 1600, 'Y': 937, 'Z': 0})
        self.assertEqual([engine.sms[a].edges for a in AXES], [1600, 937, 0])

    def test_vector_soft_stop_updates_both_axes_and_stays_inside_line(self):
        engine = engine_class()()
        control = Controller(engine, lambda: 0)
        ident = 0
        def send(cmd, **kwargs):
            nonlocal ident
            ident += 1
            result = control.handle(dict(cmd=cmd, id=ident, session='stream-test', **kwargs))
            self.assertTrue(result['ok'], result)
            return result
        send('hello', protocol=PROTOCOL)
        for a in AXES:
            send('config', axis=a, config=dict(pulse_rev=1600, mm_rev=8, min_mm=0,
                 max_mm=MACHINE_LIMITS[a], soft_limits=True, invert_dir=False))
            send('zero', axis=a)
        send('arm')
        send('line', x=100, y=50, speed=50)
        for _ in range(45):
            step(engine)
            control.tick()
        send('soft_stop')
        events=[]
        for _ in range(300):
            step(engine)
            events.extend(control.tick())
            if not control.active: break
        self.assertIsNone(control.active)
        self.assertEqual(control.reason, 'SOFT_STOPPED')
        self.assertLess(engine.completed, 20000)
        for a in ('X', 'Y'):
            self.assertEqual(control.axes[a]['steps'], engine.sms[a].edges)
            self.assertTrue(control.axes[a]['homed'])
        self.assertLessEqual(abs(engine.completed_axes['X'] / 2 - engine.completed_axes['Y']), .5)
        self.assertFalse(control.armed)
        self.assertEqual(events[-1]['event'], 'stopped')

    def test_emergency_stop_disables_all_state_machines(self):
        engine = engine_class()()
        engine.start_vector({'X': 10000, 'Y': 4000}, 200000, {'X': True, 'Y': True})
        step(engine)
        engine.done()
        engine.soft_stop()
        engine.stop()
        self.assertTrue(all(not sm.enabled for sm in engine.sms.values()))
        self.assertEqual(engine.inflight, [])
