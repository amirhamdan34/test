from pathlib import Path
import sys
import unittest
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'pc'))
from camera_geometry import SurfaceCorrection, FixtureProfile, interaction_job, fit_homography, transform, nominal_target, simplify_pointer_path
from camera_fixtures import fixture


class SurfaceTests(unittest.TestCase):
    def test_redundant_mouse_events_removed_without_losing_bends_or_loops(self):
        line = [(i, 0) for i in range(100)]
        self.assertEqual(simplify_pointer_path(line, .35), [(0, 0), (99, 0)])
        loop = [(0, 0), (5, 0), (10, 0), (10, 10), (0, 10), (0, 0)]
        self.assertEqual(simplify_pointer_path(loop, .35), [(0, 0), (10, 0), (10, 10), (0, 10), (0, 0)])

    def test_170mm_camera_and_8mm_screen_shrink_about_image_center(self):
        profile, pixels = fixture()
        profile.operation['height_enabled'] = True
        h = fit_homography(pixels, profile.machine)
        inverse = np.linalg.inv(h)
        center = transform(inverse, (140, 90))
        point = transform(inverse, (160, 110))
        expected = (140+20*170/178, 90+20*170/178)
        np.testing.assert_allclose(nominal_target(profile, h, point, center), expected, atol=1e-9)
        np.testing.assert_allclose(nominal_target(profile, h, center, center), (140, 90), atol=1e-9)
        _, commands = interaction_job(profile, pixels, h, point, image_center=center)
        self.assertEqual([c['position'] for c in commands if c.get('axis')=='Z'], [70, 100, 70])
        profile.operation['height_enabled'] = False
        np.testing.assert_allclose(nominal_target(profile, h, point, center), (160, 110), atol=1e-9)

    def test_changed_height_requires_reteaching_existing_fine_correction(self):
        profile, _ = fixture()
        profile.fine_points = [dict(nominal=p, actual=p) for p in ((100, 50), (160, 50), (140, 120))]
        profile.fine_basis = profile.height_basis()
        profile.operation['fine_enabled'] = True
        profile.operation['screen_height_mm'] = 10
        with self.assertRaises(ValueError):
            profile.corrected((140, 90))

    def test_affine_height_scale_corrects_edges_without_moving_center(self):
        center = np.array([140., 90.])
        points = [(140, 90), (110, 50), (170, 50), (110, 130), (170, 130)]
        samples = [dict(nominal=p, actual=(center+(np.array(p)-center)/1.1).tolist()) for p in points]
        correction = SurfaceCorrection(samples)
        for p in points + [(150, 100), (120, 70)]:
            np.testing.assert_allclose(correction.apply(p), center+(np.array(p)-center)/1.1, atol=1e-9)

    def test_local_nonlinear_samples_are_reproduced_and_persisted(self):
        profile, _ = fixture()
        for x in (115, 140, 165):
            for y in (50, 90, 130):
                dx, dy = x-140, y-90
                factor = 1-.00002*(dx*dx+dy*dy)
                profile.fine_points.append(dict(nominal=[x, y], actual=[140+dx*factor, 90+dy*factor]))
        profile.operation['fine_enabled'] = True
        loaded = FixtureProfile.from_dict(profile.to_dict())
        for sample in loaded.fine_points:
            np.testing.assert_allclose(loaded.corrected(sample['nominal']), sample['actual'], atol=1e-9)
        self.assertEqual(loaded.operation['camera_distance_mm'], 170)
        loaded.operation['fine_enabled'] = False
        self.assertEqual(loaded.corrected((160, 100)), (160, 100))

    def test_degenerate_measurements_do_not_create_a_correction(self):
        with self.assertRaises(ValueError):
            SurfaceCorrection([dict(nominal=p, actual=p) for p in ((10, 10), (20, 20), (30, 30))])

    def test_all_freehand_vertices_checked_before_creating_a_job(self):
        profile, pixels = fixture()
        h = fit_homography(pixels, profile.machine)
        inverse = np.linalg.inv(h)
        path = [transform(inverse, p) for p in ((140, 90), (500, 500), (130, 100))]
        with self.assertRaises(ValueError):
            interaction_job(profile, pixels, h, path[0], path=path)

    def test_closed_freehand_path_stays_down_until_all_vertices_finish(self):
        profile, pixels = fixture()
        h = fit_homography(pixels, profile.machine)
        inverse = np.linalg.inv(h)
        targets = [(140, 90), (135, 80), (125, 100), (140, 90)]
        path = [transform(inverse, p) for p in targets]
        _, commands = interaction_job(profile, pixels, h, path[0], path=path)
        np.testing.assert_allclose([(c['x'], c['y']) for c in commands if c['cmd']=='line'], targets, atol=1e-9)
        self.assertEqual([c['position'] for c in commands if c.get('axis')=='Z'], [70, 100, 70])
