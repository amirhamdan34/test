from pathlib import Path
import sys
import unittest
import tempfile
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'pc'))
from camera_geometry import FixtureProfile, fit_homography, transform, reference_labels


def surface_data():
    profile = FixtureProfile()
    profile.operation['height_enabled'] = False
    # Labels intentionally don't form an ordered quadrilateral. D is interior.
    machine = dict(A=(80, 30), B=(175, 145), C=(160, 35), D=(140, 70))
    camera = np.array([[3., .3, 50], [-.2, 3., 20], [.001, .0006, 1.]])
    pixels = {}
    for a, xy in machine.items():
        profile.record(a, [*xy, 100], None)
        pixels[a] = transform(camera, xy)
    return profile, pixels, camera


class SurfaceReferenceTests(unittest.TestCase):
    def test_four_arbitrary_noncorner_marks_map_the_plane(self):
        profile, pixels, camera = surface_data()
        h = fit_homography(pixels, profile.machine)
        for point in ((140, 90), (120, 50), (170, 100)):
            np.testing.assert_allclose(transform(h, transform(camera, point)), point, atol=1e-8)

    def test_e_interior_reference_participates_and_survives_reload(self):
        profile, pixels, camera = surface_data()
        profile.record('E', [145, 95, 100], None)
        pixels['E'] = transform(camera, (145, 95))
        h = fit_homography(pixels, profile.machine)
        for label in profile.machine:
            np.testing.assert_allclose(transform(h, pixels[label]), profile.machine[label][:2], atol=1e-8)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/'five.json'
            profile.save(path)
            loaded = FixtureProfile.load(path)
        self.assertEqual(loaded.machine, profile.machine)
        self.assertEqual(reference_labels(pixels, loaded.machine), list('ABCDE'))
        changed = {a: list(xy) for a, xy in profile.machine.items()}
        changed['E'][0] += .5
        h2 = fit_homography(pixels, changed)
        self.assertGreater(np.linalg.norm(np.array(transform(h2, pixels['E']))-transform(h, pixels['E'])), .01)

    def test_e_must_have_both_a_picture_and_real_point(self):
        profile, pixels, camera = surface_data()
        profile.record('E', [145, 95, 100], None)
        with self.assertRaises(ValueError):
            fit_homography(pixels, profile.machine)
        profile.machine.pop('E')
        pixels['E'] = transform(camera, (145, 95))
        with self.assertRaises(ValueError):
            fit_homography(pixels, profile.machine)

    def test_collinear_marks_are_still_mathematically_degenerate(self):
        profile = FixtureProfile()
        pixels = {}
        for i, a in enumerate('ABCDE'):
            profile.record(a, [50+i*10, 50, 100], None)
            pixels[a] = (10+i*30, 20)
        with self.assertRaises(ValueError):
            fit_homography(pixels, profile.machine)
