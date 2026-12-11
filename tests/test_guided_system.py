from pathlib import Path
import sys
import unittest
import cv2
import numpy as np
from PIL import Image

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'pc'))
from system_vision import SystemVision,BrightnessMonitor,BUTTON_STAGES,CAPTURE_STAGES
from guided_flow import GuidedFlow
from auto_vision import screen_crop
from screen_reference import crop_to_raw

FOLDER=Path(__file__).resolve().parents[1]/'assets/system_references'


class SystemVisionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.v=SystemVision(FOLDER)

    def test_all_21_provided_real_frames_have_the_expected_page(self):
        for stage,image in self.v.images.items():
            self.assertEqual(self.v.classify(image)['stage'],stage,stage)

    def test_locating_the_actual_landscape_phone_preserves_orientation(self):
        image=Image.open(FOLDER/'1_Start.png').convert('RGB')
        corners=self.v.locate(image)
        self.assertGreater(corners[0][0],corners[3][0])
        self.assertGreater(corners[1][1],corners[0][1])
        cropped=screen_crop(image,corners)
        self.assertEqual(self.v.classify(cropped)['stage'],'begin')
        target=crop_to_raw(self.v.button('begin',cropped),corners,cropped.shape)
        self.assertTrue(780<target[0]<880,target)
        self.assertTrue(270<target[1]<430,target)

    def test_white_screen_and_notch_are_found_in_live_regression(self):
        image=Image.open(FOLDER/'screen_notch_live_regression.png').convert('RGB')
        d=self.v.locate_details(image)
        self.assertEqual(d['method'],'bright_rectangle_notch')
        p=np.asarray(d['corners'])
        self.assertTrue(210<p[:,0].min()<245)
        self.assertTrue(1020<p[:,0].max()<1070)
        for x,y in d['sensor_line']:
            self.assertTrue(1010<x<1045)
            self.assertTrue(285<y<485)
        rgb=screen_crop(image,d['corners'])
        self.assertEqual(self.v.classify(rgb)['stage'],'begin')
        x,y=crop_to_raw(self.v.button('begin',rgb),d['corners'],rgb.shape)
        self.assertTrue(835<x<915)
        self.assertTrue(285<y<540)

    def test_notch_is_not_invented_on_plain_white_paper(self):
        from screen_geometry import bright_candidates,valid_footprint
        image=np.zeros((500,900,3),np.uint8);cv2.rectangle(image,(100,100),(750,400),(220,220,220),-1)
        self.assertEqual(bright_candidates(Image.fromarray(image)),[])
        self.assertFalse(valid_footprint([[700,100],[720,100],[725,145],[695,145]],(900,500)))

    def test_begin_live_with_old_green_outline_is_reframed_and_recognised(self):
        image=Image.open(FOLDER/'begin_dark_live_regression.png').convert('RGB')
        details=self.v.locate_details(image)
        rgb=screen_crop(image,details['corners'])
        d=self.v.classify(rgb)
        self.assertEqual(d['stage'],'begin',d)
        self.assertGreater(d['score'],.8)
        self.assertEqual(len(details['sensor_line']),2)
        x,y=crop_to_raw(self.v.button('begin',rgb),details['corners'],rgb.shape)
        self.assertTrue(795<x<865)
        self.assertTrue(220<y<555)

    def test_dim_brightness_button_can_be_found_without_changing_raw_frame(self):
        original = self.v.images['brightness']
        raw = (original * .18).astype(np.uint8)
        measurement = raw.copy()
        corrected, detection = self.v.correct_blue_view(raw, 'brightness', begin_level=85)
        self.assertEqual(detection['stage'], 'brightness')
        np.testing.assert_array_equal(raw, measurement)
        np.testing.assert_allclose(self.v.button('brightness_good', corrected),
                                   self.v.button('brightness_good', original), atol=2)
        glass = (self.v.images['glass'] * .35).astype(np.uint8)
        self.assertIsNone(self.v.correct_blue_view(glass, 'brightness', 85)[1])

    def test_all_actionable_buttons_are_detected_on_the_correct_real_page(self):
        cases=[('begin','begin'),('lcd_good','lcd'),('glass_good','glass'),('brightness_good','brightness'),
               ('brightness_no','brightness'),('vibration_yes','vibration'),('flash_yes','flash'),
               ('audio_yes','audio_earpiece'),('audio_good','audio_ready')]
        cases += [(f'camera_good_{i}','camera_quality') for i in range(3)]
        for kind,stage in cases:
            image=self.v.images[stage];x,y=self.v.button(kind,image)
            self.assertTrue(0<x<image.shape[1] and 0<y<image.shape[0],kind)
        rows=[self.v.button(f'camera_good_{i}',self.v.images['camera_quality']) for i in range(3)]
        self.assertTrue(rows[0][1]<rows[1][1]<rows[2][1])
        self.assertTrue(all(160<x<255 for x,y in rows))

    def test_please_wait_never_yields_an_audio_confirmation(self):
        with self.assertRaises(ValueError):self.v.button('audio_good',self.v.images['audio_wait'])

    def add_moving_watermark(self,image,x):
        result=cv2.resize(image,self.v.size).copy()
        strip=np.zeros((35,700,3),np.uint8)
        cv2.putText(strip,'using droidcam.app',(5,25),cv2.FONT_HERSHEY_SIMPLEX,.9,(225,225,225),1,cv2.LINE_AA)
        strip=cv2.rotate(strip,cv2.ROTATE_90_CLOCKWISE)
        result[40:740,x:x+35]=np.maximum(result[40:740,x:x+35],strip)
        return result

    def test_live_dark_result_regression_is_not_a_bubble_path(self):
        image=np.array(Image.open(FOLDER/'glass_live_regression.png').convert('RGB'))
        d=self.v.classify(image)
        self.assertEqual(d['stage'],'glass',d)
        self.assertNotIn('bubbles',d)
        good=self.v.button('glass_good',image);no=self.v.button('glass_no',image)
        self.assertLess(good[1],no[1])
        self.assertTrue(image.shape[0]*.76<good[1]<image.shape[0]*.87)

    def test_droidcam_text_at_different_columns_does_not_change_dark_results(self):
        for x in (100,180,260):
            image=self.add_moving_watermark(self.v.images['glass'],x)
            self.assertEqual(self.v.classify(image)['stage'],'glass',x)
            self.assertTrue(self.v.button('glass_good',image)[1]<image.shape[0]*.9)

    def test_text_on_flat_black_is_not_a_touch_pattern(self):
        for x in (75,165,255):
            image=self.add_moving_watermark(np.full((800,369,3),15,np.uint8),x)
            self.assertEqual(self.v.classify(image)['stage'],'black',x)

    def test_real_touch_pattern_survives_watermark_and_text_column_is_rejected(self):
        image=self.add_moving_watermark(self.v.images['touch'],180)
        self.assertEqual(self.v.classify(image)['stage'],'touch')
        self.assertFalse(self.v.touch_pattern([(180,k*25) for k in range(30)],(800,369,3)))

    def test_camera_batch_finds_all_buttons_and_pale_remaining_buttons(self):
        targets=self.v.camera_targets(self.v.images['camera_quality'])
        self.assertEqual([t['active'] for t in targets],[True,True,True])
        live=np.array(Image.open(FOLDER/'camera_quality_live_regression.png').convert('RGB'))
        targets=self.v.camera_targets(live)
        self.assertEqual([t['active'] for t in targets],[False,True,True])
        self.assertTrue(targets[0]['point'][1]<targets[1]['point'][1]<targets[2]['point'][1])
        bright=np.array(Image.open(FOLDER/'camera_quality_bright_regression.png').convert('RGB'))
        self.assertEqual([t['active'] for t in self.v.camera_targets(bright)],[False,True,True])

    def test_camera_batch_accepts_brightness_changes_and_rejects_other_pages(self):
        for factor in (.55,.8,1.15):
            image=np.clip(self.v.images['camera_quality'].astype(float)*factor,0,255).astype(np.uint8)
            self.assertEqual([t['active'] for t in self.v.camera_targets(image)],[True]*3)
        with self.assertRaises(ValueError):self.v.camera_targets(self.v.images['lcd'])

    def test_begin_wrong_corner_rotation_is_corrected_and_target_maps_back(self):
        row=self.v.manifest['begin'];image=Image.open(FOLDER/row['source']).convert('RGB')
        for shift in range(4):
            wrong=np.roll(np.asarray(row['corners']),shift,axis=0).tolist()
            corners,rgb,d=self.v.orient_screen(image,wrong)
            self.assertEqual(d['stage'],'begin',shift)
            self.assertTrue(d['orientation_verified'])
            target=crop_to_raw(self.v.button('begin',rgb),corners,rgb.shape)
            self.assertTrue(780<target[0]<880,target)
            self.assertTrue(270<target[1]<430,target)

    def test_rotated_begin_menu_is_never_a_flat_white_test(self):
        row=self.v.manifest['begin'];image=Image.open(FOLDER/row['source']).convert('RGB')
        for shift in range(1,4):
            corners=np.roll(np.asarray(row['corners']),shift,axis=0).tolist()
            self.assertNotEqual(self.v.classify(screen_crop(image,corners))['stage'],'white')

    def test_all_pages_survive_camera_resolution_and_exposure_changes(self):
        for stage,row in self.v.manifest.items():
            raw=Image.open(FOLDER/row['source']).convert('RGB');w,h=raw.size
            small=raw.resize((640,round(h*640/w)))
            corners=(np.asarray(row['corners'])*(640/w)).tolist()
            rgb=screen_crop(small,corners)
            rgb=np.clip(rgb.astype(float)*.8,0,255).astype(np.uint8)
            self.assertEqual(self.v.classify(rgb)['stage'],stage,stage)

    def test_brightness_page_is_recognised_at_different_exposures(self):
        image=self.v.images['brightness']
        for factor in (.55,.75,1.1):
            dim=np.clip(image.astype(float)*factor,0,255).astype(np.uint8)
            self.assertEqual(self.v.classify(dim)['stage'],'brightness')

    def test_proximity_hand_can_move_left_right_and_down(self):
        original=self.v.images['proximity'];hand=original[94:237,202:308].copy()
        for x,y in ((45,120),(130,200),(215,390)):
            image=original.copy();image[94:237,202:308]=(15,20,30)
            image[y:y+hand.shape[0],x:x+hand.shape[1]]=hand
            self.assertEqual(self.v.classify(image)['stage'],'proximity',(x,y))
        live=np.array(Image.open(FOLDER/'proximity_moving_hand_live.png').convert('RGB'))
        d=self.v.classify(live)
        self.assertEqual(d['stage'],'proximity',d)
        self.assertGreater(d['score'],.85)

    def test_proximity_needs_both_the_title_and_hand_evidence(self):
        image=self.v.images['proximity'].copy();image[94:237,202:308]=(15,20,30)
        self.assertNotEqual(self.v.classify(image)['stage'],'proximity')
        image=self.v.images['proximity'].copy();image[45:90,120:280]=(160,170,190)
        self.assertNotEqual(self.v.classify(image)['stage'],'proximity')

    def test_touch_pattern_is_one_continuous_frame_and_diagonal_path(self):
        image=self.v.images['touch'];points=self.v.bubbles(image)
        self.assertGreater(len(points),75)
        path=self.v.touch_path(image,points)
        np.testing.assert_allclose(path[0],((image.shape[1]-1)/2,(image.shape[0]-1)/2))
        self.assertLess(np.linalg.norm(np.array(path[1])-path[0]),50)
        self.assertGreater(len(path),75)
        h,w=image.shape[:2]
        self.assertTrue(all(0<x<w and 0<y<h for x,y in path))
        for x,y in [(35,35),(335,35),(35,765),(335,765),(185,400)]:
            self.assertLess(min(np.linalg.norm(np.array(p)-(x,y)) for p in path),55)

    def test_residual_touch_route_visits_nearest_centre_bubble_first(self):
        image=np.zeros((800,369,3),np.uint8)
        points=[(10,10),(350,780),(195,410)]
        path=self.v.touch_path(image,points)
        self.assertEqual(path[0],(184.,399.5))
        self.assertEqual(path[1],(195,410))
        self.assertTrue(all(p in path for p in points))

    def test_notch_band_has_a_rectangle_then_a_slightly_lower_rectangle(self):
        image=np.zeros((800,369,3),np.uint8)
        points=[(100,48),(150,55),(220,68),(270,85)]
        sweeps=self.v.notch_rectangles(image)
        self.assertEqual(len(sweeps),2)
        self.assertGreater(sweeps[1][0][1],sweeps[0][0][1])
        for sweep in sweeps:
            self.assertEqual(len(sweep),5)
            self.assertEqual(sweep[0],sweep[-1])
            self.assertEqual(len(set(x for x,y in sweep)),2)
            self.assertEqual(len(set(y for x,y in sweep)),2)
            self.assertTrue(all(0<x<369 and 40<=y<=136 for x,y in sweep))
        path=self.v.touch_path(image,points)
        self.assertEqual(path[0],(184.,399.5))
        for point in points:self.assertIn(point,path)

    def test_full_pattern_keeps_centre_start_and_ends_at_lower_rectangle(self):
        image=self.v.images['touch'];points=self.v.bubbles(image)
        path=self.v.touch_path(image,points)
        sweeps=self.v.notch_rectangles(image)
        extra=[p for sweep in sweeps for p in sweep]
        self.assertEqual(path[-len(extra):],extra)
        self.assertNotEqual(path[0],path[-1])


class BrightnessTests(unittest.TestCase):
    def test_requires_both_a_rise_and_a_fall(self):
        for values,expected in [([100]*15,False),([80,80,90,110,130,150,160,160,170,180,190,190,195,195,195],False),
                                ([100,100,130,150,180,180,160,140,110,100,100,100,100,100,100],True)]:
            monitor=BrightnessMonitor(14,.15); result=None
            for stamp,value in enumerate(values):result=monitor.add(np.full((200,100,3),value,np.uint8),stamp,100)
            self.assertEqual(result['changed'],expected)

    def test_fixture_reference_cancels_common_camera_exposure_changes(self):
        monitor=BrightnessMonitor(6,.15); result=None
        for stamp,value in enumerate((100,110,130,140,130,110,100)):
            result=monitor.add(np.full((200,100,3),value,np.uint8),stamp,value)
        self.assertFalse(result['changed'])


class GuidedFlowTests(unittest.TestCase):
    def setUp(self):
        self.now=0.;self.stamp=0.;self.actions=[];self.captures=[]
        self.f=GuidedFlow(self.actions.append,lambda frames,s:self.captures.append(s),lambda note:None,lambda:self.now)
        self.f.start(brightness_seconds=3,audio_count=3)

    def feed(self,stage,count=5,level=180,**data):
        for _ in range(count):
            self.now+=.25;self.stamp+=.25
            self.f.tick_detection(np.full((100,60,3),level,np.uint8),self.stamp,dict(stage=stage,**data),False,True,100)

    def prefix(self):
        for s in ('begin','proximity','black','white','lcd','glass'):self.feed(s)

    def test_begin_then_black_auto_advances_proximity_without_sensor_action(self):
        self.feed('begin');self.feed('black')
        self.assertEqual(self.actions,['begin','black'])
        self.assertEqual(self.f.state,'moving:black')
        self.assertEqual(self.f.results['proximity']['result'],'AUTO_ADVANCED')
        self.assertFalse(self.f.results['proximity']['quality_evaluated'])
        self.assertEqual(self.captures,['black'])

    def test_auto_black_requires_fresh_consecutive_frames_and_not_begin_state(self):
        self.feed('black',10)
        self.assertEqual(self.actions,[])
        self.feed('begin');self.feed('black',4)
        self.assertEqual(self.actions,['begin'])
        frame=np.zeros((100,60,3),np.uint8)
        for _ in range(10):self.f.tick_detection(frame,self.stamp,dict(stage='black'),False,True)
        self.assertEqual(self.actions,['begin'])
        self.feed('unknown',1);self.feed('black',4)
        self.assertEqual(self.actions,['begin'])
        self.feed('black',1)
        self.assertEqual(self.actions,['begin','black'])

    def test_pause_clears_pending_auto_black_transition(self):
        self.feed('begin');self.feed('black',4)
        self.f.pause();self.feed('black',10);self.f.pause()
        self.feed('black',4)
        self.assertEqual(self.actions,['begin'])
        self.feed('black',1)
        self.assertEqual(self.actions,['begin','black'])

    def test_black_frame_interrupts_pending_proximity_confirmation(self):
        self.feed('begin');self.feed('proximity',4);self.feed('black',1);self.feed('proximity',1)
        self.assertEqual(self.actions,['begin'])

    def test_complete_table_never_grades_quality_and_waits_where_requested(self):
        self.prefix()
        self.feed('brightness',count=20)
        self.assertEqual(self.actions[-1],'brightness_no')
        for stage in BUTTON_STAGES:self.feed(stage)
        self.assertNotIn('buttons',self.actions)
        self.feed('vibration')
        for stage in CAPTURE_STAGES:self.feed(stage)
        self.assertEqual(self.actions[-1],'vibration_yes')
        for _ in range(3):self.feed('camera_quality')
        self.feed('flash');self.feed('touch',bubbles=[(10,10)]*80)
        self.feed('audio_earpiece')
        for i in range(3):
            self.feed('audio_wait');self.feed('audio_ready',audio_cycle=str(i))
        self.feed('unknown',count=1)
        self.assertEqual(self.f.state,'DONE')
        self.assertEqual(self.actions,['begin','proximity','black','white','lcd_good','glass_good','brightness_no','vibration_yes',
          'camera_good_all','flash_yes','touch','audio_yes','audio_good','audio_good','audio_good'])
        self.assertEqual(self.captures,['black','white'])
        self.assertEqual(self.f.results['black']['result'],'SKIPPED')
        self.assertFalse(self.f.results['lcd']['quality_evaluated'])

    def test_brightness_change_selects_good(self):
        self.prefix()
        for value in (100,100,130,150,180,180,170,150,120,100,100,100,100,100,100,100):self.feed('brightness',1,level=value)
        self.assertEqual(self.actions[-1],'brightness_good')

    def test_brightness_records_dark_phases_but_waits_for_visible_buttons(self):
        self.prefix()
        for value in (180,180,140,100,60,30,30,60,100,140,180,180,180,180):
            self.feed('black' if value<75 else 'brightness',1,level=value)
        self.assertEqual(self.actions[-1],'brightness_good')

    def test_busy_stale_and_unready_frames_cannot_dispatch(self):
        self.feed('begin',4)
        frame=np.ones((100,60,3),np.uint8)
        for _ in range(10):self.f.tick_detection(frame,self.stamp,dict(stage='begin'),False,True)
        self.assertEqual(self.actions,[])
        for busy,ready in ((True,True),(False,False)):
            self.stamp+=1
            self.f.tick_detection(frame,self.stamp,dict(stage='begin'),busy,ready)
        self.assertEqual(self.actions,[])
        self.feed('unknown',1);self.feed('begin',5)
        self.assertEqual(self.actions,['begin'])

    def test_same_audio_page_cannot_be_clicked_repeatedly(self):
        self.f.enter('audio_record');self.feed('audio_ready',audio_cycle='BGR')
        self.feed('audio_ready',20,audio_cycle='BGR')
        self.assertEqual(self.actions,['audio_good'])
        self.feed('audio_wait');self.feed('audio_ready',audio_cycle='BGR')
        self.assertEqual(self.actions,['audio_good','audio_good'])

    def test_skip_records_omitted_stage_without_any_action(self):
        self.f.skip_current()
        self.assertEqual(self.f.state,'proximity')
        self.assertEqual(self.actions,[])
        self.assertIn('begin',self.f.skipped_steps)
        self.assertEqual(self.f.results['navigation'][-1]['action'],'skip')

    def test_jump_waits_for_correct_page_and_resets_repeat_counts(self):
        self.f.camera_index=2;self.f.audio_done=2
        self.f.jump_to('camera_quality')
        self.assertEqual(self.f.camera_index,0)
        self.assertEqual(self.f.audio_done,0)
        self.feed('begin')
        self.assertEqual(self.actions,[])
        self.feed('camera_quality')
        self.assertEqual(self.actions,['camera_good_all'])

    def test_backward_jump_repeats_stage_and_skip_last_finishes_without_motion(self):
        self.f.jump_to('flash');self.f.jump_to('black')
        self.assertNotIn('black',self.f.skipped_steps)
        self.feed('black')
        self.assertEqual(self.actions,['black'])
        self.f.tick_detection(None,-1,dict(stage='unknown'),False,True)
        self.f.jump_to('audio_record');self.f.skip_current()
        self.assertFalse(self.f.running)
        self.assertEqual(self.f.state,'DONE')
        self.assertIn('audio_record',self.f.skipped_steps)

    def test_navigation_cannot_interrupt_a_running_move(self):
        self.feed('begin')
        with self.assertRaises(ValueError):self.f.skip_current()
        with self.assertRaises(ValueError):self.f.jump_to('flash')
        self.assertEqual(self.f.state,'moving:begin')

    def test_camera_approvals_are_one_job_then_wait_for_return_before_flash(self):
        self.f.enter('camera_quality');self.feed('camera_quality')
        self.assertEqual(self.actions,['camera_good_all'])
        self.assertEqual(self.f.state,'moving:camera_good_all')
        self.f.tick_detection(None,-1,dict(stage='unknown'),True,False)
        self.assertEqual(self.f.state,'moving:camera_good_all')
        self.assertNotIn('camera',self.f.results)
        self.f.tick_detection(None,-1,dict(stage='unknown'),False,True)
        self.assertEqual(self.f.state,'flash')
        self.assertEqual(len(self.f.results['camera']),3)

    def test_skip_touch_followup_leaves_pattern_and_clears_pending_frames(self):
        self.f.enter('touch_followup');self.f.candidates=[np.ones((2,2,3))]
        self.f.skip_current()
        self.assertEqual(self.f.state,'audio_earpiece')
        self.assertEqual(self.f.candidates,[])
        self.assertIn('touch',self.f.skipped_steps)

    def test_pause_unknown_page_and_stop_never_send_a_motion(self):
        self.feed('begin',4);self.f.pause();self.feed('begin',20)
        self.assertEqual(self.actions,[])
        self.f.pause();self.feed('unknown',20);self.feed('begin',4)
        self.assertEqual(self.actions,[])
        self.f.stop('stop');self.feed('begin',20)
        self.assertEqual(self.actions,[])

    def test_touch_retries_are_bounded_and_wait_for_audio(self):
        self.f.enter('touch')
        for i in range(3):self.feed('touch',bubbles=[(10,10)]*20)
        self.feed('touch',bubbles=[(10,10)]*20)
        self.assertEqual(self.actions,['touch']*3)
        self.assertEqual(self.f.state,'STOPPED')
