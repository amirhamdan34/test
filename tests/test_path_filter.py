from pathlib import Path
import sys
import math
import unittest
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'pc'))
from path_filter import smooth_path,settings,segment_distance
from camera_geometry import fit_homography,transform,interaction_job,FixtureProfile,simplify_pointer_path
from camera_fixtures import fixture
from drawing import build_job


def deviation(points,polyline):
    return max(min(segment_distance(p,a,b) for a,b in zip(polyline,polyline[1:])) for p in points)


class PathFilterTests(unittest.TestCase):
    def test_noisy_dense_straight_line_is_reduced_without_changing_endpoints(self):
        points=[(i*.01,math.sin(i)*.02) for i in range(1001)]
        result=smooth_path(points)
        self.assertLessEqual(len(result),4)
        self.assertEqual((result[0],result[-1]),(points[0],points[-1]))
        self.assertLessEqual(deviation(points,result),.25)

    def test_dense_circle_stays_closed_and_within_tolerance(self):
        points=[(20+10*math.cos(i*math.pi/500),20+10*math.sin(i*math.pi/500)) for i in range(1001)]
        result=smooth_path(points)
        self.assertLess(len(result),60)
        self.assertLess(math.dist(result[0],result[-1]),1e-8)
        self.assertEqual(result[-1],points[-1])
        self.assertLessEqual(deviation(points,result),.25)

    def test_dense_corner_gets_bounded_radius_points(self):
        points=[(i*.05,0.) for i in range(101)]+[(5.,i*.05) for i in range(1,101)]
        result=smooth_path(points)
        self.assertTrue(any(x<5 and y>0 for x,y in result))
        self.assertNotIn((5.,0.),result)
        self.assertLessEqual(deviation(points,result),.25+1e-8)
        self.assertTrue(all(0<=x<=5 and 0<=y<=5 for x,y in result))

    def test_coarse_purposeful_corner_is_preserved(self):
        points=[(0.,0.),(20.,0.),(20.,20.)]
        self.assertEqual(smooth_path(points),points)

    def test_dense_collinear_out_and_back_does_not_disappear(self):
        points=[(i*.05,0.) for i in range(201)]+[(10-i*.05,0.) for i in range(1,201)]+[(i*.05,0.) for i in range(1,201)]
        self.assertEqual(smooth_path(points),[(0.,0.),(10.,0.),(0.,0.),(10.,0.)])
        self.assertEqual(simplify_pointer_path([(0,0),(100,0),(0,0),(100,0)],.35),[(0,0),(100,0),(0,0),(100,0)])

    def test_tiny_closed_stroke_is_not_erased(self):
        points=[(.02*math.cos(i*math.pi/20),.02*math.sin(i*math.pi/20)) for i in range(41)]
        result=smooth_path(points)
        self.assertGreaterEqual(len(result),3)
        self.assertEqual(result[0],points[0]);self.assertEqual(result[-1],points[-1])

    def test_disable_is_identity_and_invalid_values_are_rejected(self):
        points=[(0.,0.),(.01,.01),(.02,0.)]
        self.assertEqual(smooth_path(points,dict(enabled=False)),points)
        for value in (0,-1,float('nan'),float('inf'),True):
            with self.assertRaises(ValueError):settings(dict(tolerance_mm=value))
        with self.assertRaises(ValueError):smooth_path([(0,0),(float('nan'),1)])

    def test_mirrored_and_right_turn_paths_are_safe(self):
        base=[(i*.05,0.) for i in range(101)]+[(5.,i*.05) for i in range(1,101)]
        for sx,sy in ((-1,1),(1,-1),(-1,-1)):
            points=[(sx*x,sy*y) for x,y in base];result=smooth_path(points)
            self.assertLessEqual(deviation(points,result),.25+1e-8)
            self.assertEqual(result[0],points[0]);self.assertEqual(result[-1],points[-1])

    def test_swipe_filter_changes_only_xy_stroke_not_z_return_speed_or_endpoints(self):
        profile,pixels=fixture();h=fit_homography(pixels,profile.machine);inverse=np.linalg.inv(h)
        machine=[(130+i*.02,90+math.sin(i)*.005) for i in range(1001)]
        path=[transform(inverse,p) for p in machine]
        _,before=interaction_job(profile,pixels,h,path[0],path=path,swipe_speed=1000)
        _,after=interaction_job(profile,pixels,h,path[0],path=path,swipe_speed=1000,path_filter=settings())
        self.assertLess(len(after),len(before)/10)
        self.assertEqual([c for c in after if c['cmd']=='abs'],[c for c in before if c['cmd']=='abs'])
        self.assertEqual(after[1],before[1])
        self.assertEqual(after[-3]['speed'],1000)
        np.testing.assert_allclose((after[-3]['x'],after[-3]['y']),machine[-1],atol=1e-8)
        self.assertEqual(profile.last_path_filter['input_points'],1001)

    def test_drawing_filter_preserves_pen_lifts_and_final_destination(self):
        path=[(i*.02,20+math.sin(i)*.005) for i in range(1001)]
        before=build_job([path]);after=build_job([path],path_filter=settings())
        self.assertLess(len(after),len(before)/10)
        self.assertEqual([c for c in before if c['cmd']=='abs'],[c for c in after if c['cmd']=='abs'])
        self.assertEqual(before[-2],{k:v for k,v in after[-2].items() if k!='_stroke'})

    def test_old_profile_gets_defaults_and_new_filter_settings_roundtrip(self):
        profile,_=fixture();data=profile.to_dict();data['operation'].pop('path_filter')
        loaded=FixtureProfile.from_dict(data)
        self.assertTrue(loaded.operation['path_filter']['enabled'])
        loaded.operation['path_filter']=settings(dict(enabled=False,tolerance_mm=.4))
        self.assertEqual(FixtureProfile.from_dict(loaded.to_dict()).operation['path_filter'],loaded.operation['path_filter'])

    def test_difficult_long_zigzag_is_not_collapsed_to_a_wrong_straight_line(self):
        points=[(i*.02,1. if i%2 else -1.) for i in range(3001)]
        result=smooth_path(points)
        self.assertEqual(result[0],points[0]);self.assertEqual(result[-1],points[-1])
        self.assertEqual(result,points)
