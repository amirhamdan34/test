from pathlib import Path
import sys
import tempfile
import unittest
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'pc'))
from screen_flow import ScreenFlow
from settings_migration import migrate_settings


class ScreenFlowTests(unittest.TestCase):
    def setUp(self):
        self.now=0.;self.stamp=0.;self.actions=[];self.captures=[];self.notes=[]
        self.f=ScreenFlow(self.actions.append,lambda frames,stage:self.captures.append(stage),self.notes.append,lambda:self.now)
        self.f.start(brightness_seconds=3,touch_passes=3)

    def feed(self,stage,count=5,level=150,busy=False,ready=True,**data):
        for _ in range(count):
            self.now+=.3;self.stamp+=.3
            self.f.tick_detection(np.full((100,60,3),level,np.uint8),self.stamp,dict(stage=stage,**data),busy,ready,100)

    def finish(self):
        self.f.tick_detection(None,-1,dict(stage='unknown'),False,True)
        self.now+=1

    def test_starts_on_lcd_and_follows_arbitrary_order(self):
        for stage in ('lcd','flash','glass','white','begin','audio_earpiece'):
            self.feed(stage)
        self.assertEqual(self.actions,['lcd_good','flash_yes','glass_good','white','begin','audio_yes'])
        self.assertTrue(self.f.running)
        self.assertEqual(self.f.results['mode'],'screen_driven')

    def test_same_page_is_not_tapped_repeatedly_but_can_be_revisited(self):
        self.feed('lcd',40)
        self.assertEqual(self.actions,['lcd_good'])
        self.feed('white');self.feed('lcd')
        self.assertEqual(self.actions,['lcd_good','white','lcd_good'])

    def test_unknown_page_has_no_global_flow_timeout(self):
        self.now=10000;self.feed('unknown',30)
        self.assertTrue(self.f.running)
        self.assertEqual(self.actions,[])
        self.feed('vibration')
        self.assertEqual(self.actions,['vibration_yes'])

    def test_wait_pages_never_tap(self):
        for stage in ('buttons_power','buttons_back','camera_rear','camera_front','audio_wait'):self.feed(stage,10)
        self.assertEqual(self.actions,[])
        self.feed('audio_ready',audio_cycle='BGR')
        self.assertEqual(self.actions,['audio_good'])

    def test_audio_ready_can_repeat_after_wait_without_ending_service(self):
        for _ in range(5):
            self.feed('audio_wait');self.feed('audio_ready',audio_cycle='BGR')
        self.assertEqual(self.actions,['audio_good']*5)
        self.feed('audio_ready',20,audio_cycle='BGR')
        self.assertEqual(len(self.actions),5)
        self.assertTrue(self.f.running)

    def test_touch_retries_are_bounded_and_other_pages_still_work(self):
        self.feed('touch',60)
        self.assertEqual(self.actions,['touch']*3)
        self.assertTrue(self.f.running)
        self.feed('audio_earpiece');self.feed('touch')
        self.assertEqual(self.actions[-2:],['audio_yes','touch'])

    def test_brightness_dim_phases_do_not_become_black_white_taps(self):
        self.feed('brightness')
        self.feed('black',8,level=15);self.feed('white',8,level=220)
        self.assertEqual(self.actions,[])
        self.feed('brightness')
        self.assertEqual(len(self.actions),1)
        self.assertTrue(self.actions[0].startswith('brightness_'))

    def test_another_known_page_can_interrupt_brightness_observation(self):
        self.feed('brightness');self.feed('lcd')
        self.assertEqual(self.actions,['lcd_good'])

    def test_stale_busy_unready_frames_cannot_trigger_action(self):
        self.feed('lcd',4)
        frame=np.ones((100,60,3),np.uint8)
        for _ in range(20):self.f.tick_detection(frame,self.stamp,dict(stage='lcd'),False,True)
        self.assertEqual(self.actions,[])
        self.feed('lcd',10,busy=True)
        self.feed('lcd',4)
        self.assertEqual(self.actions,[])
        self.feed('lcd',1)
        self.assertEqual(self.actions,['lcd_good'])

    def test_motion_timeout_and_stop_are_retained(self):
        self.feed('lcd');self.now+=241
        self.f.tick_detection(None,-1,dict(stage='unknown'),True,False)
        self.assertFalse(self.f.running)
        self.feed('white',20)
        self.assertEqual(self.actions,['lcd_good'])

    def test_failed_target_waits_then_processes_another_page(self):
        def act(choice):
            if choice=='lcd_good':raise ValueError('button not found')
            self.actions.append(choice)
        self.f.act=act
        self.feed('lcd');self.assertTrue(self.f.running)
        self.now+=3;self.feed('white')
        self.assertEqual(self.actions,['white'])

    def test_manual_repeat_and_skip_of_visible_touch_page(self):
        self.feed('lcd');self.finish();self.feed('lcd')
        self.f.jump_to('lcd');self.feed('lcd')
        self.assertEqual(self.actions,['lcd_good','lcd_good'])
        self.finish();self.feed('touch');self.finish();self.feed('touch',4)
        self.f.skip_current();self.feed('touch',30)
        self.assertEqual(self.actions.count('touch'),1)

    def test_camera_buttons_change_allows_remaining_approvals(self):
        self.feed('camera_quality',camera_buttons=[True,True,True]);self.finish()
        self.feed('camera_quality',10,camera_buttons=[True,True,True])
        self.assertEqual(self.actions,['camera_good_all'])
        self.feed('camera_quality',camera_buttons=[False,True,True]);self.finish()
        self.feed('camera_quality',camera_buttons=[False,False,False])
        self.assertEqual(self.actions,['camera_good_all']*2)

    def test_pause_and_long_pause_do_not_duplicate_completed_action(self):
        self.feed('lcd');self.f.pause();self.now+=1000
        self.feed('white',20);self.f.pause();self.finish();self.feed('lcd',20)
        self.assertEqual(self.actions,['lcd_good'])
        self.assertTrue(self.f.running)


class MigrationTests(unittest.TestCase):
    def test_copy_does_not_change_original_or_overwrite_new_settings(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);old=root/'PicoCameraAuto_V2';old.mkdir()
            (old/'settings.json').write_text('old')
            self.assertEqual(migrate_settings(root),['settings.json'])
            new=root/'PicoCameraAuto_2_8'/'settings.json'
            new.write_text('new')
            migrate_settings(root)
            self.assertEqual(new.read_text(),'new')
            self.assertEqual((old/'settings.json').read_text(),'old')
