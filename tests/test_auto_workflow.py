from pathlib import Path
import sys
import unittest
from unittest.mock import patch
import cv2
import numpy as np
from PIL import Image

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'pc'))
from auto_flow import AutoFlow
from auto_vision import inspect_flat, screen_crop
from screen_reference import ScreenReferences, crop_to_raw
from drawing import PlotJob

ROOT=Path(__file__).resolve().parents[1]


class ReferenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls): cls.vision=ScreenReferences(ROOT/'assets'/'auto_references')

    def test_real_provided_pages_are_distinct_and_annotations_are_removed(self):
        for stage,rgb in self.vision.images.items():
            self.assertTrue(self.vision.matches(stage,rgb),stage)
            for other in ('begin','proximity','lcd','glass','black','white'):
                if other!=stage: self.assertFalse(self.vision.matches(other,rgb),(stage,other))
            red=(rgb[:,:,0]>160)&(rgb[:,:,1]<100)&(rgb[:,:,2]<100)
            self.assertLess(red.sum(),10)

    def test_actual_button_detection(self):
        for stage,kind,target in [('begin','begin',(370,339)),('lcd','good',(370,1318)),('lcd','no',(370,1451))]:
            np.testing.assert_allclose(self.vision.button(kind,self.vision.images[stage]),target,atol=3)
        with self.assertRaises(ValueError): self.vision.button('good',self.vision.images['proximity'])

    def test_real_black_white_screens_are_identified(self):
        for stage in ('black','white'):
            rgb=np.array(Image.open(ROOT/'assets'/'auto_references'/(stage+'.jpeg')).convert('RGB'))
            self.assertTrue(self.vision.matches(stage,rgb))
            self.assertFalse(self.vision.matches('white' if stage=='black' else 'black',rgb))

    def test_perspective_begin_localisation_and_raw_button_projection(self):
        cv2.setRNGSeed(1)
        source=self.vision.images['begin']; h,w=source.shape[:2]
        expected=np.float32([[320,80],[650,95],[685,805],[280,790]])
        matrix=cv2.getPerspectiveTransform(np.float32([[0,0],[w-1,0],[w-1,h-1],[0,h-1]]),expected)
        scene=cv2.warpPerspective(source,matrix,(1000,900),borderValue=(60,65,70))
        found=self.vision.locate(Image.fromarray(scene))
        self.assertLess(np.linalg.norm(np.array(found)-expected,axis=1).max(),8)
        crop=screen_crop(Image.fromarray(scene),found)
        self.assertTrue(self.vision.matches('begin',crop))
        raw=crop_to_raw(self.vision.button('begin',crop),found,crop.shape)
        actual=cv2.perspectiveTransform(np.float32([[[369.5,338.5]]]),matrix)[0,0]
        np.testing.assert_allclose(raw,actual,atol=5)

    def test_blank_frame_cannot_localise_a_phone(self):
        with self.assertRaises(ValueError): self.vision.locate(Image.new('RGB',(900,900),'white'))

    def test_flat_inspection_reports_visible_fault_and_uncertainty(self):
        for kind,level,fault in (('black',15,140),('white',225,80)):
            reference=np.full((500,250,3),level,dtype=np.uint8)
            self.assertEqual(inspect_flat([reference]*5,reference,kind)['result'],'GOOD')
            image=reference.copy(); image[220:225,100:105]=fault
            result=inspect_flat([image]*5,reference,kind)
            self.assertEqual(result['result'],'DEFECT')
            self.assertTrue(result['regions'])
            colored=reference.copy(); colored[220:225,100:105]=[level,level,140] if kind=='black' else [level,level,80]
            self.assertEqual(inspect_flat([colored]*5,reference,kind)['result'],'DEFECT')
        reference=np.full((200,100,3),15,dtype=np.uint8)
        frames=[np.full_like(reference,value) for value in (5,25,5,25,5)]
        self.assertEqual(inspect_flat(frames,reference,'black')['result'],'UNCERTAIN')


class FlowTests(unittest.TestCase):
    def setUp(self):
        self.now=0.; self.stamp=0.; self.actions=[]; self.notes=[]; self.outcomes={}
        self.flow=AutoFlow(self.actions.append,lambda frames,s:self.outcomes.get(s,dict(result='GOOD')),self.notes.append,lambda:self.now)
        self.ids=dict(begin=1,proximity=2,black=3,white=4,lcd=5,glass=6)

    def feed(self,stage,count=5,busy=False,ready=True):
        for _ in range(count):
            self.stamp+=.2; self.now+=.2
            frame=np.full((3,3,3),self.ids[stage],dtype=np.uint8)
            self.flow.tick(frame,self.stamp,lambda s,f:int(f[0,0,0])==self.ids[s],busy,ready)

    def test_full_ordered_flow_and_glass_completion(self):
        self.flow.start()
        for s in ('begin','proximity','black','white','lcd','glass'): self.feed(s)
        self.assertEqual(self.actions,['begin','proximity','black','white','good'])
        self.assertEqual(self.flow.state,'DONE')
        self.assertFalse(self.flow.running)

    def test_fault_selects_no_and_uncertain_stops_without_tapping(self):
        self.outcomes['black']=dict(result='DEFECT')
        self.flow.start()
        for s in ('begin','proximity','black','white','lcd'): self.feed(s)
        self.assertEqual(self.actions[-1],'no')
        self.actions.clear(); self.flow.stop('reset')
        self.outcomes['black']=dict(result='UNCERTAIN',reason='blur')
        self.flow.start()
        for s in ('begin','proximity','black'): self.feed(s)
        self.assertEqual(self.actions,['begin','proximity'])
        self.assertFalse(self.flow.running)
        self.actions.clear(); self.flow.start(no_if_uncertain=True)
        for s in ('begin','proximity','black','white','lcd'): self.feed(s)
        self.assertEqual(self.actions[-1],'no')

    def test_busy_wrong_page_stale_frames_and_stop_cannot_advance(self):
        self.flow.start(); self.feed('lcd'); self.feed('begin',busy=True)
        self.assertEqual(self.actions,[])
        frame=np.ones((3,3,3),dtype=np.uint8)
        for _ in range(10): self.flow.tick(frame,1,lambda s,f:True,False,True)
        self.assertEqual(self.actions,[])
        self.flow.stop('stop'); self.feed('begin')
        self.assertEqual(self.actions,[])

    def test_timeout_never_retries_begin(self):
        self.flow.start(); self.now=91; self.feed('begin',1)
        self.assertFalse(self.flow.running); self.assertEqual(self.actions,[])


class WaitTests(unittest.TestCase):
    def test_stop_event_during_dwell_cancels_immediately(self):
        sent=[]
        job=PlotJob(lambda cmd,**args:sent.append(cmd) or len(sent),lambda note:None)
        with patch('drawing.time.monotonic',return_value=10):
            job.start([dict(cmd='wait',seconds=1),dict(cmd='abs',axis='Z',position=70)])
            job.receive(dict(event='stopped',reason='LINK_TIMEOUT'))
        self.assertFalse(job.running)
        with patch('drawing.time.monotonic',return_value=20): job.tick()
        self.assertEqual(sent,[])

    def test_wait_is_nonblocking_and_cancel_drops_tail(self):
        sent=[]
        def send(cmd,**args): sent.append(cmd); return len(sent)
        job=PlotJob(send,lambda note:None)
        with patch('drawing.time.monotonic',return_value=10):
            job.start([dict(cmd='abs',axis='Z',position=95),dict(cmd='wait',seconds=1),dict(cmd='abs',axis='Z',position=70)])
            job.receive(dict(event='done',move_id=1))
        self.assertEqual(sent,['abs'])
        with patch('drawing.time.monotonic',return_value=10.5): job.tick()
        self.assertEqual(sent,['abs'])
        job.cancel()
        with patch('drawing.time.monotonic',return_value=20): job.tick()
        self.assertEqual(sent,['abs'])
