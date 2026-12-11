from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'pc'))
from ramps import apply_job_ramps
from camera_geometry import FixtureProfile
from camera_fixtures import fixture
from test_streaming import engine_class, step


class RampSwitchTests(unittest.TestCase):
    def test_shared_xy_profile_ignores_stationary_disabled_axis(self):
        ramps = {'X': dict(ramp_up_ms=0, ramp_down_ms=0),
                 'Y': dict(ramp_up_ms=150, ramp_down_ms=180),
                 'Z': dict(ramp_up_ms=150, ramp_down_ms=150)}
        commands = [dict(cmd='line', x=0, y=10), dict(cmd='line', x=10, y=20)]
        apply_job_ramps(commands, dict(X=0, Y=0, Z=0), ramps)
        self.assertEqual(commands[0]['ramp_up_ms'], 150)
        self.assertEqual(commands[0]['ramp_down_ms'], 180)
        self.assertEqual(commands[1]['ramp_up_ms'], 0)
        self.assertEqual(commands[1]['ramp_down_ms'], 0)

    def test_camera_switches_roundtrip_and_legacy_defaults(self):
        profile, _ = fixture()
        profile.operation['ramps']['X']['ramp_up_ms'] = False
        loaded = FixtureProfile.from_dict(profile.to_dict())
        self.assertFalse(loaded.operation['ramps']['X']['ramp_up_ms'])
        self.assertTrue(loaded.operation['ramps']['X']['ramp_down_ms'])
        data = profile.to_dict()
        data['operation'] = dict(data['operation'])
        data['operation'].pop('ramps')
        legacy = FixtureProfile.from_dict(data)
        self.assertTrue(all(v for axis in legacy.operation['ramps'].values() for v in axis.values()))

    def test_pio_exact_pulses_without_either_ramp(self):
        for up, down in ((0, 0), (0, 150), (150, 0)):
            engine = engine_class()()
            engine.start_vector({'X': 1600, 'Y': 937}, 20000,
                                {'X': True, 'Y': False}, up, down)
            for _ in range(1000):
                step(engine)
                if engine.done():
                    break
            else:
                self.fail('Motion did not finish')
            self.assertEqual(engine.sms['X'].edges, 1600)
            self.assertEqual(engine.sms['Y'].edges, 937)
