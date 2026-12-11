from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'firmware'))
from controller import pulse_timing


class TimingTests(unittest.TestCase):
    def test_requested_rates_above_100khz_scale_pio_clock(self):
        for requested in (100001, 200000, 1000000, 8000000, 15000000):
            with self.subTest(rate=requested):
                clock, period = pulse_timing(requested)
                self.assertAlmostEqual(clock / period, requested, delta=0.05)
                self.assertGreaterEqual(period - 9, 1)
                self.assertLessEqual(clock, 150000000)

    def test_only_timer_representation_endpoints(self):
        self.assertEqual(pulse_timing(float('inf'), 150000000), (150000000, 10))
        self.assertEqual(pulse_timing(0), (1000000, 0xffffffff + 9))

    def test_controller_and_engine_replanning_agree(self):
        for requested in (0.0000001, 1, 199.93, 20000, 100001.43, 220001.7, 8000001, 1e300):
            clock, period = pulse_timing(requested)
            engine_clock, engine_period = pulse_timing(clock / period)
            self.assertEqual((clock, period), (engine_clock, engine_period))
