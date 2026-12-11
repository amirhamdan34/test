from pathlib import Path
import sys
import tempfile
import unittest
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'pc'))
from camera_geometry import FixtureProfile, LABELS, BOUNDARY, fit_homography, transform, click_job
from camera_fixtures import fixture


class CameraGeometryTests(unittest.TestCase):
    def test_unequal_lengths_are_checked_without_inventing_a_rectangle(self):
        profile, _ = fixture()
        for actual, expected, error in profile.validate().values():
            self.assertAlmostEqual(actual, expected, places=9)
        self.assertNotEqual(profile.machine['B'][0], profile.machine['D'][0])

    def test_camera_angle_resolution_and_mirroring_preserve_machine_coordinates(self):
        profile, _ = fixture()
        cameras = [np.array([[3., .4, 100], [-.2, 4, 20], [.002, .001, 1]]),
                   np.array([[-8., 1., 3000], [.5, 6., 100], [.0004, -.0008, 1]])]
        for camera in cameras:
            pixels = {a: transform(camera, profile.machine[a][:2]) for a in LABELS}
            h = fit_homography(pixels, profile.machine)
            for point in ((130., 80.), (150., 110.), (110., 50.)):
                actual = transform(h, transform(camera, point))
                np.testing.assert_allclose(actual, point, atol=1e-8)

    def test_contact_job_uses_actual_motor_coordinates_without_double_x_inversion(self):
        profile, pixels = fixture()
        h = fit_homography(pixels, profile.machine)
        pixel = transform(np.linalg.inv(h), (140., 90.))
        xy, commands = click_job(profile, pixels, h, pixel)
        np.testing.assert_allclose(xy, (140, 90), atol=1e-8)
        self.assertEqual([c['position'] for c in commands if c['cmd']=='abs'], [70, 100, 70])
        self.assertAlmostEqual(commands[1]['x'], 140)
        self.assertNotAlmostEqual(commands[1]['x'], 170-140)
        _, air = click_job(profile, pixels, h, pixel, air=True)
        self.assertTrue(all(c['position']==70 for c in air if c['cmd']=='abs'))

    def test_extrapolation_is_explicit_and_machine_bounds_always_apply(self):
        profile, pixels = fixture()
        h = fit_homography(pixels, profile.machine)
        inverse = np.linalg.inv(h)
        outside = transform(inverse, (160., 25.))
        with self.assertRaises(ValueError):
            click_job(profile, pixels, h, outside)
        xy, _ = click_job(profile, pixels, h, outside, allow_outside=True)
        np.testing.assert_allclose(xy, (160, 25), atol=1e-8)
        with self.assertRaises(ValueError):
            click_job(profile, pixels, h, transform(inverse, (250., 25.)), allow_outside=True)

    def test_bad_references_and_label_crossings_are_rejected(self):
        profile, pixels = fixture()
        profile.machine['B'] = profile.machine['A'][:]
        with self.assertRaises(ValueError):
            fit_homography(pixels, profile.machine)
        profile, pixels = fixture()
        pixels['A'] = pixels['B']
        with self.assertRaises(ValueError):
            fit_homography(pixels, profile.machine)
        profile, pixels = fixture()
        pixels['B'], pixels['D'] = pixels['D'], pixels['B']
        with self.assertRaises(ValueError):
            fit_homography(pixels, profile.machine)

    def test_nominal_distance_difference_does_not_block_save_fit_or_motion(self):
        profile, pixels = fixture()
        for point in profile.machine.values():
            point[0] *= .5
            point[1] *= .5
        report = profile.validate()
        self.assertGreater(abs(report['AB'][2]), 20)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/'taught.json'
            profile.save(path)
            loaded = FixtureProfile.load(path)
        self.assertEqual(profile.machine, loaded.machine)
        h = fit_homography(pixels, loaded.machine)
        point = transform(np.linalg.inv(h), (70., 45.))
        xy, commands = click_job(loaded, pixels, h, point)
        np.testing.assert_allclose(xy, (70, 45), atol=1e-8)
        self.assertAlmostEqual(commands[1]['x'], 70)

    def test_old_profile_tolerance_is_ignored(self):
        profile, _ = fixture()
        data = profile.to_dict()
        data['tolerance'] = 0.00001
        loaded = FixtureProfile.from_dict(data)
        self.assertEqual(profile.machine, loaded.machine)
        self.assertNotIn('tolerance', loaded.to_dict())

    def test_profile_and_camera_z_settings_survive_restart(self):
        profile, _ = fixture({'example': 'signature'})
        profile.operation.update(camera_index=2, backend='MSMF', safe_z=65, touch_z=95)
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)/'fixture.json'
            profile.save(path)
            loaded = FixtureProfile.load(path)
            self.assertEqual(profile.to_dict(), loaded.to_dict())
            original = path.read_bytes()
            profile.machine.pop('D')
            with self.assertRaises(ValueError):
                profile.save(path)
            self.assertEqual(path.read_bytes(), original)

    def test_changed_motor_signature_cannot_mix_old_and_new_touch_points(self):
        profile, _ = fixture({'calibration': 1})
        with self.assertRaises(ValueError):
            profile.record('A', (170, 30, 100), {'calibration': 2})

    def test_invalid_z_speed_and_nonfinite_values_never_form_motion_jobs(self):
        profile, pixels = fixture()
        h = fit_homography(pixels, profile.machine)
        point = transform(np.linalg.inv(h), (140., 90.))
        for options in (dict(safe_z=101), dict(touch_z=111), dict(xy_speed=0), dict(z_speed=float('nan'))):
            with self.assertRaises(ValueError):
                click_job(profile, pixels, h, point, **options)
