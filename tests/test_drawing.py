from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'pc'))
from drawing import build_job, validate_paths, PlotJob, paper_to_machine


class DrawingTests(unittest.TestCase):
    def test_table_motion_and_paper_motion_are_distinct_and_invertible(self):
        self.assertEqual(paper_to_machine((0, 0)), (170, 0))
        self.assertEqual(paper_to_machine((155, 217)), (15, 217))
        self.assertEqual(paper_to_machine((20, 45)), (150, 45))
        for edge in (170, 180):
            for p in ((0, 0), (155, 217), (83.5, 45)):
                self.assertEqual(paper_to_machine(paper_to_machine(p, edge), edge), p)
        job = build_job([[(20, 45), (100, 45)]])
        xy = [c for c in job if c['cmd'] == 'line']
        self.assertEqual([c['x'] for c in xy], [150, 70])
        self.assertEqual([c['y'] for c in xy], [45, 45])

    def test_pen_is_up_before_every_xy_travel_and_after_every_stroke(self):
        commands = build_job([[(0, 0), (155, 217)], [(20, 30), (100, 50)]])
        z = None
        for command in commands:
            if command['cmd'] == 'abs':
                z = command['position']
            elif command['speed'] == 30:
                self.assertEqual(z, 70)
            else:
                self.assertEqual(z, 100)
        self.assertEqual(commands[-1]['position'], 70)

    def test_air_mode_never_lowers_to_the_surface(self):
        commands = build_job([[(10, 10), (20, 20)]], air=True)
        self.assertTrue(all(c['position'] == 70 for c in commands if c['cmd'] == 'abs'))

    def test_bounds_z_direction_and_bad_numbers_rejected_before_motion(self):
        for paths in ([[(156, 0), (0, 0)]], [[(0, 218), (0, 0)]], [[(-1, 0), (0, 0)]], [[(float('nan'), 0), (0, 0)]], [[(True, 0), (0, 0)]], []):
            with self.assertRaises(ValueError):
                validate_paths(paths)
        for kwargs in (dict(safe_z=101), dict(draw_z=111), dict(feed=0), dict(z_feed=-5), dict(paper_depth=180), dict(edge_x=236)):
            with self.assertRaises(ValueError):
                build_job([[(10, 10), (20, 20)]], **kwargs)

    def test_only_matching_completion_advances_and_cancel_discards_tail(self):
        sent = []
        def send(cmd, **kwargs):
            sent.append((cmd, kwargs))
            return len(sent)
        job = PlotJob(send, lambda _: None)
        job.start(build_job([[(10, 10), (20, 20)]]))
        self.assertEqual(len(sent), 1)
        job.receive({'id': 1, 'ok': True, 'state': {'active': {'id': 1}, 'reason': 'MOVING'}})
        job.receive({'event': 'done', 'move_id': 999})
        self.assertEqual(len(sent), 1)
        job.receive({'event': 'done', 'move_id': 1})
        self.assertEqual(len(sent), 2)
        job.cancel()
        job.receive({'event': 'done', 'move_id': 2})
        self.assertEqual(len(sent), 2)
        self.assertFalse(job.running)

    def test_zero_distance_and_rejection_do_not_hang_or_continue(self):
        sent = []
        def send(cmd, **kwargs):
            sent.append(cmd)
            return len(sent)
        job = PlotJob(send, lambda _: None)
        job.start(build_job([[(10, 10), (20, 20)]]))
        job.receive({'id': 1, 'ok': True, 'state': {'active': None, 'reason': 'DONE_ZERO_DISTANCE'}})
        self.assertEqual(len(sent), 2)
        job.receive({'id': 2, 'ok': False, 'error': 'SOFT_LIMIT'})
        job.receive({'event': 'done', 'move_id': 2})
        self.assertFalse(job.running)
        self.assertEqual(len(sent), 2)
