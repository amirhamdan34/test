from pathlib import Path
import sys
import unittest
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'pc'))
from camera_geometry import interaction_job, fit_homography, transform, FixtureProfile
from camera_fixtures import fixture


class GestureTests(unittest.TestCase):
    def setUp(self):
        self.profile, self.pixels = fixture()
        self.h = fit_homography(self.pixels, self.profile.machine)
        inverse = np.linalg.inv(self.h)
        self.start = transform(inverse, (140, 90))
        self.end = transform(inverse, (125, 120))

    def test_tap_retracts_before_returning_x_to_camera(self):
        _, commands = interaction_job(self.profile, self.pixels, self.h, self.start)
        self.assertEqual([c['cmd'] for c in commands], ['abs', 'line', 'abs', 'abs', 'abs'])
        self.assertEqual((commands[-2]['axis'], commands[-2]['position']), ('Z', 70))
        self.assertEqual((commands[-1]['axis'], commands[-1]['position']), ('X', 0))

    def test_swipe_stays_down_until_the_end_then_retracts_and_returns(self):
        targets, commands = interaction_job(self.profile, self.pixels, self.h, self.start, self.end, swipe_speed=45)
        np.testing.assert_allclose(targets, ((140, 90), (125, 120)), atol=1e-8)
        self.assertEqual([c['cmd'] for c in commands], ['abs', 'line', 'abs', 'line', 'abs', 'abs'])
        self.assertEqual(commands[2]['position'], 100)
        self.assertEqual(commands[3]['speed'], 45)
        self.assertEqual(commands[4]['position'], 70)
        self.assertEqual(commands[5]['axis'], 'X')

    def test_dry_swipe_never_touches(self):
        _, commands = interaction_job(self.profile, self.pixels, self.h, self.start, self.end, air=True)
        self.assertTrue(all(c['position'] == 70 for c in commands if c.get('axis') == 'Z'))
        self.assertEqual(commands[-1]['position'], 0)

    def test_entire_swipe_is_validated_before_motion_can_be_formed(self):
        for end, kwargs in ((self.start, {}), ((0, 0), {}), (self.end, {'swipe_speed': 0})):
            with self.assertRaises(ValueError):
                interaction_job(self.profile, self.pixels, self.h, self.start, end, **kwargs)

    def test_legacy_profiles_receive_new_operation_defaults(self):
        data = self.profile.to_dict()
        data['operation'].pop('swipe_speed')
        data['operation'].pop('frame_wait_ms')
        loaded = FixtureProfile.from_dict(data)
        self.assertEqual(loaded.operation['swipe_speed'], 30)
        self.assertEqual(loaded.operation['frame_wait_ms'], 500)
