from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'firmware'))
from controller import SCurve


class ProfileTests(unittest.TestCase):
    def test_disabled_and_one_sided_ramps_keep_exact_distance(self):
        for up, down in ((0, 0), (0, .15), (.15, 0)):
            p = SCurve(2000, 1000, up, down)
            self.assertEqual(p.up, up)
            self.assertEqual(p.down, down)
            previous = 0
            for i in range(101):
                position = p.position_at(p.duration*i/100)
                self.assertGreaterEqual(position, previous)
                self.assertTrue(all(abs(x) < float('inf') for x in p.kinematics(p.duration*i/100)))
                previous = position
            blocks = []
            while True:
                block = p.next_block()
                if block is None:
                    break
                blocks.append(block)
            self.assertEqual(sum(b['count'] for b in blocks), 2000)
            self.assertAlmostEqual(sum(b['count']/b['rate'] for b in blocks), p.duration)
            if up == down == 0:
                self.assertEqual(p.duration, 2)
                self.assertEqual(p.position_at(.5), 500)
                self.assertEqual(p.phase_at(.5), 'CRUISE')

    def test_soft_stop_still_brakes_with_planned_stop_ramp_disabled(self):
        p = SCurve(10000, 1000, 0, 0)
        brake = p.brake_at(1, 9000, 0)
        self.assertIsNotNone(brake)
        self.assertGreater(brake.duration, 0)
        self.assertTrue(brake.valid)

    def test_s_curve_velocity_acceleration_and_jerk_join_smoothly(self):
        p = SCurve(20000, 20000, .12, .18)
        for boundary in (0, p.up, p.up + p.cruise, p.duration):
            before = p.kinematics(max(0, boundary - 1e-9))
            after = p.kinematics(min(p.duration, boundary + 1e-9))
            for k, (a, b) in enumerate(zip(before, after)):
                self.assertAlmostEqual(a, b, delta=p.peak / min(p.up, p.down) ** k * 1e-6)
        self.assertEqual(p.kinematics(0), (0, 0, 0))
        self.assertEqual(p.kinematics(p.duration), (0, 0, 0))

    def test_short_moves_reduce_peak_and_duration(self):
        p = SCurve(10, 100000, .15, .15)
        self.assertLess(p.peak, 100000)
        self.assertLess(p.duration, .3)
        self.assertAlmostEqual(p.cruise, 0, places=9)
        self.assertAlmostEqual(p.position_at(p.duration), 10)

    def test_blocks_keep_exact_count_and_elapsed_time(self):
        for count, rate in ((1, 200), (7, 150000), (1600, 200), (9000, 200000), (1000000, 1000000), (2, .001)):
            with self.subTest(count=count, rate=rate):
                p = SCurve(count, rate)
                total, duration, rates = 0, 0.0, []
                for _ in range(10000):
                    block = p.next_block()
                    if block is None:
                        break
                    self.assertGreater(block['count'], 0)
                    self.assertGreater(block['rate'], 0)
                    total += block['count']
                    duration += block['count'] / block['rate']
                    rates.append(block['rate'])
                else:
                    self.fail('Unbounded profile generation')
                self.assertEqual(total, count)
                self.assertAlmostEqual(duration, p.duration, places=6)
                self.assertLessEqual(max(rates), p.peak * 1.01 + 1)
                if count >= 1600 and rate >= 200:
                    self.assertLess(rates[0], max(rates))
                    self.assertLess(rates[-1], max(rates))

    def test_brake_curve_matches_current_velocity_acceleration_and_jerk(self):
        p = SCurve(100000, 10000)
        for t in (.05, .12, .5):
            v, a, j = p.kinematics(t)
            brake = p.brake_at(t, 90000, .15)
            self.assertIsNotNone(brake)
            c = brake.coeffs
            self.assertAlmostEqual(c[0], v)
            self.assertAlmostEqual(c[1] / .15, a)
            self.assertAlmostEqual(2 * c[2] / .15 ** 2, j)
            self.assertAlmostEqual(sum(c), 0, places=7)
            self.assertAlmostEqual(sum(k * c[k] for k in range(1, 6)), 0, places=7)
            self.assertLessEqual(brake.total, 90000)

    def test_brake_never_extends_original_travel(self):
        p = SCurve(1000, 1000)
        brake = p.brake_at(.5, 1, .15)
        self.assertTrue(brake is None or brake.total <= 1)
        self.assertIsNone(p.brake_at(p.duration - .01, 10, .15))
