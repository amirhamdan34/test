import copy
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'firmware'))
from controller import Controller, HEARTBEAT_MS, PROTOCOL

CONFIG = dict(pulse_rev=1600, mm_rev=8.0, max_rate=2000, min_mm=0,
              max_mm=10, soft_limits=False, invert_dir=False)


class Engine:
    def __init__(self):
        self.calls = []
        self.finished = False
        self.running = False

    def start(self, *args):
        self.calls.append(args)
        self.running = True
        self.finished = False

    def stop(self):
        self.running = False

    def done(self):
        return self.finished


class MotionTests(unittest.TestCase):
    def setUp(self):
        self.clock = 0
        self.engine = Engine()
        self.c = Controller(self.engine, lambda: self.clock)
        self.ident = 0
        self.session = 'test-session'
        self.assertTrue(self.send('hello', protocol=PROTOCOL)['ok'])
        for a in 'XYZ':
            self.assertTrue(self.send('config', axis=a, config=CONFIG.copy())['ok'])

    def send(self, cmd, **kw):
        self.ident += 1
        # Exercise actual JSON-compatible command and response types.
        return json.loads(json.dumps(self.c.handle(dict(cmd=cmd, id=self.ident, session=self.session, **kw))))

    def start(self):
        self.send('zero', axis='X')
        self.send('arm')

    def test_boot_never_moves_and_abs_requires_zero(self):
        self.assertEqual(self.engine.calls, [])
        self.assertEqual(self.send('jog', axis='X', distance=1, speed=1)['error'], 'DISARMED')
        self.send('arm')
        self.assertEqual(self.send('abs', axis='X', position=1, speed=1)['error'], 'ZERO_REQUIRED')

    def test_exact_turn_both_directions_and_completion(self):
        self.start()
        for direction in (1, -1):
            self.assertTrue(self.send('turn', axis='X', direction=direction, speed=1)['ok'])
            self.assertEqual(self.engine.calls[-1], ('X', 1600, 200.0, direction == 1, 150, 150))
            self.engine.finished = True
            event = self.c.tick()[0]
            self.assertEqual(event['event'], 'done')
        self.assertEqual(self.c.axes['X']['steps'], 0)

    def test_abs_quantization_and_noop(self):
        self.start()
        self.send('abs', axis='X', position=1.0025, speed=1)
        self.assertEqual(self.c.active['target_steps'], 201)
        self.engine.finished = True
        self.c.tick()
        self.assertEqual(self.c.state()['axes']['X']['mm'], 1.005)
        count = len(self.engine.calls)
        self.send('abs', axis='X', position=1.005, speed=1)
        self.assertEqual(count, len(self.engine.calls))
        self.assertIsNone(self.c.active)

    def test_busy_rejects_other_axis_config_and_zero(self):
        self.start()
        self.send('jog', axis='X', distance=2, speed=1)
        for cmd, kw in [('jog', dict(axis='Y', distance=1, speed=1)),
                        ('zero', dict(axis='X')), ('config', dict(axis='X', config=CONFIG))]:
            self.assertEqual(self.send(cmd, **kw)['error'], 'BUSY')
        self.assertEqual(len(self.engine.calls), 1)

    def test_stop_universal_disarms_invalidates_and_does_not_complete(self):
        self.start()
        self.send('jog', axis='X', distance=2, speed=1)
        self.assertTrue(self.c.handle({'cmd': 'stop'})['ok'])
        self.engine.finished = True
        self.assertEqual(self.c.tick(), [])
        self.assertFalse(self.c.axes['X']['homed'])
        self.assertFalse(self.c.armed)
        self.assertFalse(self.engine.running)
        self.send('arm')
        self.assertEqual(self.send('abs', axis='X', position=0, speed=1)['error'], 'ZERO_REQUIRED')

    def test_heartbeat_timeout_even_with_pending_completion(self):
        self.start()
        self.send('jog', axis='X', distance=2, speed=1)
        self.clock = HEARTBEAT_MS
        self.engine.finished = True
        self.assertEqual(self.c.tick()[0]['reason'], 'LINK_TIMEOUT')
        self.assertIsNone(self.c.session)
        self.assertFalse(self.c.axes['X']['homed'])
        self.assertEqual(self.send('arm')['error'], 'NO_SESSION')

    def test_late_heartbeat_cannot_revive_session(self):
        self.start()
        self.clock = HEARTBEAT_MS + 1
        self.assertEqual(self.send('ping')['error'], 'LINK_TIMEOUT')
        self.assertFalse(self.c.armed)
        self.assertIsNone(self.c.session)

    def test_keepalive_and_stale_id(self):
        self.start()
        for _ in range(5):
            self.clock += 200
            self.assertTrue(self.send('ping')['ok'])
            self.c.tick()
        self.assertTrue(self.c.armed)
        msg = dict(cmd='jog', axis='X', distance=1, speed=1, session=self.session, id=self.ident + 1)
        self.assertTrue(self.c.handle(msg)['ok'])
        self.assertEqual(self.c.handle(msg)['error'], 'STALE_ID')
        self.assertEqual(len(self.engine.calls), 1)

    def test_limits_cover_all_movement_modes(self):
        c = dict(CONFIG, soft_limits=True, min_mm=0, max_mm=1)
        self.send('config', axis='X', config=c)
        self.send('arm')
        self.assertEqual(self.send('turn', axis='X', direction=1, speed=1)['error'], 'ZERO_REQUIRED')
        self.send('zero', axis='X')
        for cmd, kw in [('abs', dict(position=1.0001)), ('jog', dict(distance=2)), ('turn', dict(direction=1))]:
            self.assertEqual(self.send(cmd, axis='X', speed=1, **kw)['error'], 'SOFT_LIMIT')
        self.assertEqual(self.engine.calls, [])
        self.assertTrue(self.send('abs', axis='X', position=1, speed=1)['ok'])

    def test_rounded_target_cannot_cross_limit(self):
        c = dict(CONFIG, soft_limits=True, max_mm=1.003)
        self.send('config', axis='X', config=c)
        self.start()
        self.assertEqual(self.send('abs', axis='X', position=1.0029, speed=1)['error'], 'SOFT_LIMIT')

    def test_direction_inversion_and_calibration_clears_zero(self):
        self.start()
        self.send('config', axis='X', config=dict(CONFIG, invert_dir=True))
        self.assertFalse(self.c.axes['X']['homed'])
        self.send('zero', axis='X')
        self.send('jog', axis='X', distance=1, speed=1)
        self.assertFalse(self.engine.calls[-1][3])

    def test_malformed_and_nonfinite_values_have_no_side_effect(self):
        self.start()
        for bad in (None, [], 'oops', True, float('nan'), float('inf'), -1, 0):
            result = self.send('jog', axis='X', distance=1, speed=bad)
            self.assertFalse(result['ok'], repr(bad))
        for bad in (None, [], 'oops'):
            self.assertFalse(self.send('config', axis='X', config=bad)['ok'])
        self.assertFalse(self.c.handle([])['ok'])
        self.assertEqual(self.engine.calls, [])

    def test_wrong_session_cannot_drive_or_renew(self):
        self.start()
        self.clock = 700
        self.assertEqual(self.c.handle(dict(cmd='ping', session='other-session', id=999))['error'], 'NO_SESSION')
        self.clock = 801
        self.c.tick()
        self.assertFalse(self.c.armed)

    def test_hello_stops_active_and_clears_all_origins(self):
        self.start()
        self.send('zero', axis='Y')
        self.send('jog', axis='X', distance=1, speed=1)
        self.session = 'new-session'
        self.send('hello', protocol=PROTOCOL)
        self.assertIsNone(self.c.active)
        self.assertFalse(self.c.armed)
        self.assertTrue(all(not a['homed'] for a in self.c.axes.values()))

    def test_config_validation_and_move_bound(self):
        self.start()
        before = copy.deepcopy(self.c.axes['X'])
        for bad in (dict(CONFIG, pulse_rev=1.5), dict(CONFIG, mm_rev=0),
                    dict(CONFIG, min_mm=11),
                    dict(CONFIG, invert_dir='true')):
            self.assertFalse(self.send('config', axis='X', config=bad)['ok'])
            self.assertEqual(self.c.axes['X'], before)
        self.send('config', axis='X', config=dict(CONFIG, pulse_rev=1000000, mm_rev=.01))
        self.send('zero', axis='X')
        self.assertEqual(self.send('jog', axis='X', distance=1, speed=1)['error'], 'MOVE_TOO_LARGE')

    def test_legacy_pulse_rate_limit_no_longer_rejects_speed(self):
        self.start()
        # Old saved max_rate=2000 must not affect execution.
        result = self.send('jog', axis='X', distance=1, speed=200)
        self.assertTrue(result['ok'])
        self.assertEqual(self.engine.calls[-1][2], 40000)
        self.assertNotIn('max_rate', self.c.axes['X']['config'])

    def test_any_positive_speed_is_accepted_with_actual_rate_reported(self):
        self.start()
        for speed in (0.0000000001, 0.001, 10, 1000, 10000000, 1e300):
            with self.subTest(speed=speed):
                result = self.send('jog', axis='X', distance=1, speed=speed)
                self.assertTrue(result['ok'], result)
                active = result['state']['active']
                self.assertEqual(active['requested_speed'], speed)
                self.assertGreater(active['actual_speed'], 0)
                self.assertLessEqual(active['rate'], 15000000)
                self.c.handle({'cmd': 'stop'})
                self.send('zero', axis='X')
                self.send('arm')

    def test_all_axes_and_all_motion_modes_above_old_ceilings(self):
        for axis in 'XYZ':
            for cmd, params in [('jog', {'distance': 1}), ('abs', {'position': 1}), ('turn', {'direction': 1})]:
                with self.subTest(axis=axis, cmd=cmd):
                    self.send('zero', axis=axis)
                    self.send('arm')
                    result = self.send(cmd, axis=axis, speed=1000, **params)
                    self.assertTrue(result['ok'], result)
                    self.assertEqual(self.engine.calls[-1][2], 200000)
                    self.assertEqual(result['state']['active']['actual_speed'], 1000)
                    self.c.handle({'cmd': 'stop'})

    def test_physical_endpoint_uses_board_clock_not_axis_limit(self):
        self.engine.clock_hz = 120000000
        self.start()
        result = self.send('jog', axis='X', distance=1, speed=1e300)
        self.assertTrue(result['ok'])
        self.assertEqual(result['state']['active']['rate'], 12000000)

    def test_v3_identity_and_old_protocol_rejected(self):
        self.assertEqual(self.c.state()['firmware'], 'PicoCamera-2.3-PATH')
        self.assertEqual(self.send('hello', protocol=1)['error'], 'PROTOCOL_MISMATCH')

    def test_machine_limits_cannot_be_disabled_or_extended(self):
        from controller import MACHINE_LIMITS
        for axis in 'XYZ':
            maximum = MACHINE_LIMITS[axis]
            self.assertTrue(self.send('config', axis=axis, config=dict(CONFIG, min_mm=0, max_mm=maximum, soft_limits=False))['ok'])
            self.assertTrue(self.c.axes[axis]['config']['soft_limits'])
            self.send('zero', axis=axis)
            self.send('arm')
            self.assertTrue(self.send('abs', axis=axis, position=maximum, speed=10)['ok'])
            self.engine.finished = True
            self.c.tick()
            self.assertEqual(self.send('abs', axis=axis, position=maximum + .1, speed=10)['error'], 'SOFT_LIMIT')
            self.assertEqual(self.send('abs', axis=axis, position=-.1, speed=10)['error'], 'SOFT_LIMIT')
            self.assertFalse(self.send('config', axis=axis, config=dict(CONFIG, min_mm=0, max_mm=maximum + 1))['ok'])

    def test_each_axis_receives_its_ramp_settings(self):
        for index, axis in enumerate('XYZ'):
            self.send('zero', axis=axis)
            self.send('arm')
            up, down = 80 + 10 * index, 120 + 20 * index
            result = self.send('jog', axis=axis, distance=1, speed=1, ramp_up_ms=up, ramp_down_ms=down)
            self.assertTrue(result['ok'], result)
            self.assertEqual(self.engine.calls[-1][4:], (up, down))
            self.assertEqual(self.c.active['ramp_up_ms'], up)
            self.assertEqual(self.c.axes[axis]['config']['ramp_up_ms'], 150,
                             'Per-move overrides must not replace normal defaults')
            self.c.handle({'cmd': 'stop'})

    def test_invalid_ramp_never_starts_motor(self):
        self.start()
        for value in (-10, 60001, float('inf'), '150'):
            self.assertFalse(self.send('jog', axis='X', distance=1, speed=1, ramp_up_ms=value)['ok'])
        self.assertEqual(self.engine.calls, [])


if __name__ == '__main__':
    unittest.main()
