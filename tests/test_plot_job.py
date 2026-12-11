from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'pc'))
from drawing import PlotJob, build_job
from link import DemoLink
from controller import PROTOCOL, MACHINE_LIMITS


class PlotIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.now = 0.0
        self.link = DemoLink(lambda: self.now)
        self.ident = 0
        self.sent = []
        self.send('hello', protocol=PROTOCOL)
        for axis in 'XYZ':
            self.send('config', axis=axis, config=dict(pulse_rev=1600, mm_rev=8, min_mm=0,
                      max_mm=MACHINE_LIMITS[axis], soft_limits=True, invert_dir=False))
            self.send('zero', axis=axis)
        self.send('arm')
        self.link.poll()
        self.sent = []
        self.job = PlotJob(self.send, lambda _: None)

    def send(self, cmd, **kwargs):
        self.ident += 1
        self.sent.append(dict(cmd=cmd, **kwargs))
        self.link.send(dict(cmd=cmd, id=self.ident, session='plot-test', **kwargs))
        return self.ident

    def tick(self, heartbeat=True):
        self.now += .02
        if heartbeat:
            self.send('ping')
        for msg in self.link.poll():
            self.assertTrue(msg.get('ok', True), msg)
            self.job.receive(msg)

    def test_full_drawing_runs_transformed_xy_and_ends_pen_up(self):
        commands = build_job([[(10, 10), (30, 30)], [(50, 10), (80, 20)]],
                             feed=1000, travel_feed=1000, z_feed=1000)
        self.job.start(commands)
        for _ in range(1000):
            self.tick()
            if not self.job.running:
                break
        else:
            self.fail('Plot completion lost')
        self.assertEqual([c for c in self.sent if c['cmd'] != 'ping'], commands)
        state = self.link.control.state()
        self.assertEqual(state['axes']['X']['mm'], 90)
        self.assertEqual(state['axes']['Y']['mm'], 20)
        self.assertEqual(state['axes']['Z']['mm'], 70)
        self.assertTrue(all(a['homed'] for a in state['axes'].values()))

    def test_cancel_and_soft_stop_never_send_the_next_job_command(self):
        self.job.start(build_job([[(10, 10), (30, 30)]]))
        self.tick()
        self.job.cancel()
        self.send('soft_stop')
        for _ in range(30):
            self.tick()
        self.assertFalse(self.job.running)
        self.assertEqual(len([c for c in self.sent if c['cmd'] in ('abs', 'line')]), 1)

    def test_heartbeat_loss_cancels_the_drawing_tail(self):
        self.job.start(build_job([[(10, 10), (30, 30)]]))
        self.now = 1.0
        for msg in self.link.poll():
            self.job.receive(msg)
        self.assertFalse(self.job.running)
        self.assertIsNone(self.link.control.active)
        self.assertFalse(self.link.control.armed)
        self.assertEqual(len(self.sent), 1)
