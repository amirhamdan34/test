import json
import math
from pathlib import Path
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'firmware'))
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'pc'))
from path_motion import PathPlan, PathStream
from controller import Controller, AXES, PROTOCOL, MACHINE_LIMITS
from link import SimEngine, DemoLink
from drawing import PlotJob
from path_commands import compile_paths
from test_streaming import engine_class, step


class PlannerTests(unittest.TestCase):
    def test_dense_straight_has_nonzero_internal_speeds_and_only_endpoint_ramps(self):
        p=PathPlan([(k*200,0) for k in range(101)],(200,200),30)
        self.assertEqual(p.speeds[0],0)
        self.assertEqual(p.speeds[-1],0)
        self.assertTrue(all(v>0 for v in p.speeds[1:-1]))
        self.assertTrue(all(abs(v-30)<1e-6 for v in p.speeds[4:-4]))
        self.assertLess(p.duration,4)
        for i in range(len(p.segments)-1):
            a,b=p.curve(i),p.curve(i+1)
            self.assertAlmostEqual(a.exit/a.scale,b.entry/b.scale)

    def test_reversal_stops_and_corner_slows(self):
        p=PathPlan([(0,0),(200,0),(200,200),(200,0)],(200,200),100)
        self.assertGreater(p.speeds[1],0)
        self.assertLess(p.speeds[1],100)
        self.assertEqual(p.speeds[2],0)

    def test_curves_monotone_exact_with_bounded_acceleration(self):
        p=PathPlan([(0,0),(100,17),(101,19),(200,400),(0,0)],(100,200),40)
        for i in range(len(p.segments)):
            c=p.curve(i)
            positions=[c.position_at(c.duration*k/100) for k in range(101)]
            self.assertEqual(positions[0],0)
            self.assertEqual(positions[-1],c.total)
            self.assertTrue(all(a<=b+1e-7 for a,b in zip(positions,positions[1:])))
            self.assertTrue(all(abs(c.kinematics(c.duration*k/100)[1]/c.scale)<=p.acceleration+1e-5 for k in range(101)))

    def test_signed_exact_frames_unequal_calibration_and_closed_path(self):
        p=PathPlan([(500,700),(700,701),(699,1100),(200,100),(500,700)],(160,333),40)
        s=PathStream(p)
        counts=dict(X=0,Y=0,Z=0)
        for _ in range(10000):
            b=s.next_block()
            if b is None:break
            for a in counts:counts[a]+=b['axes'][a]*b['signs'].get(a,1)
        else:self.fail('Unbounded path')
        self.assertEqual(counts,dict(X=0,Y=0,Z=0))

    def test_disabled_endpoint_ramps_and_high_requested_feed(self):
        p=PathPlan([(0,0),(200,0),(400,0)],(200,200),10000,0,0)
        self.assertEqual(p.feed,10000)
        self.assertEqual(p.curve(0).up,0)
        self.assertEqual(p.curve(1).down,0)

    def test_actual_engine_signed_direction_frames_and_stop(self):
        p=PathPlan([(400,400),(800,500),(700,900),(0,0)],(200,200),50)
        e=engine_class()()
        e.start_path(p,{'X':False,'Y':True})
        expected=dict(X=0,Y=0,Z=0)
        for _ in range(10000):
            for a,sm in e.sms.items():
                header,count,_,_=sm.tx
                if a in 'XY':
                    sign=1 if bool(header&1)!=(a=='Y') else -1
                    expected[a]+=count*sign
            step(e)
            if e.done():break
        else:self.fail('Path did not end')
        self.assertEqual(expected,dict(X=-400,Y=-400,Z=0))
        self.assertEqual(e.completed_axes,expected)

    def test_soft_stop_discards_future_turns_and_keeps_signed_steps(self):
        p=PathPlan([(1000,1000),(0,800),(900,100),(800,900)],(200,200),30)
        e=engine_class()()
        e.start_path(p,{})
        for _ in range(12):step(e);e.done()
        e.soft_stop()
        for _ in range(200):
            step(e)
            if e.done():break
        else:self.fail('Soft stop did not finish')
        self.assertEqual(e.path_stream.index,0)
        self.assertTrue(-1000<=e.completed_axes['X']<0)
        self.assertTrue(-200<=e.completed_axes['Y']<=0)
        self.assertEqual(e.completed_axes['X'],-e.sms['X'].edges)
        self.assertEqual(e.completed_axes['Y'],-e.sms['Y'].edges)


class ProtocolTests(unittest.TestCase):
    def setUp(self):
        self.now=0
        self.c=Controller(SimEngine(lambda:self.now/1000),lambda:self.now)
        self.ident=0
        self.send('hello',protocol=PROTOCOL)
        for a in AXES:
            self.send('config',axis=a,config=dict(pulse_rev=1600,mm_rev=8,min_mm=0,max_mm=MACHINE_LIMITS[a],invert_dir=False))
            self.send('zero',axis=a)
        self.send('arm')

    def send(self,cmd,**kw):
        self.ident+=1
        return self.c.handle(dict(cmd=cmd,id=self.ident,session='path-test',**kw))

    def upload(self,points):
        self.assertTrue(self.send('path_begin',count=len(points),speed=30)['ok'])
        for i in range(0,len(points),8):
            self.assertTrue(self.send('path_chunk',points=points[i:i+8])['ok'])

    def test_no_motion_until_complete_validated_path_run(self):
        self.upload([[1,2],[3,4]])
        self.assertIsNone(self.c.active)
        r=self.send('path_run')
        self.assertTrue(r['ok'],r)
        self.assertTrue(self.c.active['path'])
        for _ in range(2000):
            self.now+=10;self.send('ping');events=self.c.tick()
            if events:break
        self.assertEqual(events[-1]['event'],'done')
        self.assertEqual(self.c.axes['X']['steps'],600)
        self.assertEqual(self.c.axes['Y']['steps'],800)

    def test_invalid_or_incomplete_upload_is_discarded(self):
        self.send('path_begin',count=2,speed=30)
        self.assertFalse(self.send('path_chunk',points=[[1,2],[999,3]])['ok'])
        self.assertIsNone(self.c.path_upload)
        self.assertFalse(self.send('path_run')['ok'])
        self.send('path_begin',count=2,speed=30)
        self.send('path_chunk',points=[[1,2]])
        self.assertFalse(self.send('path_run')['ok'])
        self.assertIsNone(self.c.active)

    def test_stop_and_disconnect_clear_upload_and_disable_motion(self):
        self.upload([[100,100]])
        self.send('stop')
        self.assertIsNone(self.c.path_upload)
        self.assertFalse(self.send('path_run')['ok'])
        self.send('arm');self.upload([[100,100]]);self.send('path_run')
        self.now=801
        events=self.c.tick()
        self.assertEqual(events[-1]['reason'],'LINK_TIMEOUT')
        self.assertIsNone(self.c.active)
        self.assertFalse(self.c.armed)

    def test_finite_capacity_and_short_json_chunks(self):
        self.assertFalse(self.send('path_begin',count=513,speed=30)['ok'])
        commands=compile_paths([dict(cmd='line',x=235.123456789123,y=217.123456789123,speed=30,_stroke=True)]*513)
        self.assertEqual(sum(c['cmd']=='path_run' for c in commands),2)
        for c in commands:
            self.assertLess(len(json.dumps(dict(c,id=123456,session='a'*64))),1024)

    def test_no_arbitrary_speed_ceiling_even_for_extreme_request(self):
        self.assertTrue(self.send('path_begin',count=2,speed=1e300)['ok'])
        self.send('path_chunk',points=[[1,1],[2,1]])
        r=self.send('path_run')
        self.assertTrue(r['ok'],r)
        self.assertEqual(self.c.active['requested_speed'],1e300)
        self.assertLessEqual(self.c.engine.path_stream.plan.feed,15000000/200)

    def test_plot_job_ack_upload_then_wait_motion_and_preserve_z_boundaries(self):
        messages=[]
        def send(cmd,**kw):
            r=self.send(cmd,**kw);messages.append(r);return self.ident
        job=PlotJob(send,lambda s:None)
        cmds=[dict(cmd='line',x=i,y=i/2,speed=30,_stroke=True) for i in range(1,25)]
        cmds.append(dict(cmd='abs',axis='Z',position=1,speed=20))
        job.start(cmds)
        for _ in range(3000):
            self.now+=10;self.send('ping')
            current=messages[:];messages.clear()
            for r in current:job.receive(r)
            for r in self.c.tick():job.receive(r)
            if not job.running:break
        self.assertFalse(job.running)
        self.assertEqual(self.c.axes['X']['steps'],4800)
        self.assertEqual(self.c.axes['Z']['steps'],200)
