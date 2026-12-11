from pathlib import Path
import sys
import tempfile
import tkinter as tk
from tkinter import ttk
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'pc'))
import app
import camera_panel
from camera_geometry import transform
from link import DemoLink
from controller import PROTOCOL


class CameraPanelTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.old = app.SETTINGS, app.LEGACY_SETTINGS, camera_panel.PROFILE_PATH
        folder = Path(self.temp.name)
        app.SETTINGS, app.LEGACY_SETTINGS = folder/'motor.json', folder/'legacy.json'
        camera_panel.PROFILE_PATH = folder/'fixture.json'
        self.root = tk.Tk()
        self.root.withdraw()
        self.now = 0.0
        self.ui = app.App(self.root)
        self.ui.auto.execution_mode.set('Sıralı (2.7)')
        self.link = DemoLink(lambda: self.now)
        self.ui.link = self.link
        self.ui.session = 'camera-gui-test'
        self.ui.send('hello', protocol=PROTOCOL)
        self.drain()
        for axis in 'XYZ':
            self.ui.send('zero', axis=axis)
        self.ui.send('arm')
        self.drain()
        self.panel = self.ui.camera
        self.panel.demo()
        # Baseline geometry tests exercise the legacy exact-point path.
        self.ui.path_filter_enabled.set(False)
        self.assertIsNotNone(self.panel.mapping, self.panel.status.get())

    def tearDown(self):
        self.root.update_idletasks()
        self.ui.link = self.link
        self.ui.close()
        app.SETTINGS, app.LEGACY_SETTINGS, camera_panel.PROFILE_PATH = self.old
        self.temp.cleanup()

    def drain(self):
        for _ in range(10):
            items = self.link.poll()
            for msg in items:
                self.ui.receive(msg)
            if not items:
                break
        self.ui.render()

    def event(self, point):
        return SimpleNamespace(x=self.panel.fit_left+point[0]*self.panel.fit_scale,
                               y=self.panel.fit_top+point[1]*self.panel.fit_scale)

    def test_camera_x_ramp_override_does_not_change_return_or_normal_motion(self):
        p = self.panel
        p.ramp_flags['X']['ramp_up_ms'].set(False)
        p.ramp_flags['X']['ramp_down_ms'].set(False)
        p.target = transform(np.linalg.inv(p.mapping), (140, 90))
        _, commands = p.target_job(False)
        with patch.object(p.job, 'start') as start:
            p.start_commands(commands, 'touch')
        sent = start.call_args[0][0]
        approach = next(c for c in sent if c['cmd'] == 'line')
        self.assertEqual((approach['ramp_up_ms'], approach['ramp_down_ms']), (0, 0))
        self.assertEqual(sent[-1]['axis'], 'X')
        self.assertEqual(sent[-1]['ramp_up_ms'], 150)
        self.assertEqual(self.ui.motion_args('X')['ramp_up_ms'], 150)
        self.assertEqual(sent[0]['ramp_up_ms'], 150, 'Z remains smooth')

    def test_normal_ramps_toggle_independently_and_keep_duration(self):
        c = self.ui.controls['X']
        c['ramp_up_ms'].set('240')
        c['ramp_up_enabled'].set(False)
        self.assertEqual(self.ui.motion_args('X')['ramp_up_ms'], 0)
        self.assertEqual(self.ui.motion_args('X')['ramp_down_ms'], 150)
        self.assertEqual(c['ramp_up_ms'].get(), '240')
        c['ramp_up_enabled'].set(True)
        self.assertEqual(self.ui.motion_args('X')['ramp_up_ms'], 240)

    def test_click_moves_xy_then_touches_and_retracts_once(self):
        p = self.panel
        p.values['xy_speed'].set('1000')
        p.values['z_speed'].set('1000')
        p.mode.set('Otomatik dokun / kaydır')
        pixel = transform(np.linalg.inv(p.mapping), (140, 90))
        p.click(self.event(pixel))
        self.assertFalse(p.job.running, 'A press alone must not move the machine')
        p.release_swipe(self.event(pixel))
        self.assertTrue(p.job.running, p.status.get())
        ident = self.ui.ident
        p.click(self.event((400, 200)))
        self.assertEqual(ident, self.ui.ident, 'Busy click must not queue another action')
        for i in range(1000):
            self.now += .02
            if i % 10 == 0:
                self.ui.send('ping')
            self.drain()
            if not p.job.running:
                break
        self.assertFalse(p.job.running)
        self.assertEqual(self.ui.state['axes']['X']['mm'], 0)
        self.assertEqual(self.ui.state['axes']['Y']['mm'], 90)
        self.assertEqual(self.ui.state['axes']['Z']['mm'], 70)
        self.assertIn('İşlem tamamlandı', self.ui.feedback.get())

    def test_stop_cancels_tail_and_never_sends_xy_or_downward_touch(self):
        sent=[]
        original=self.link.send
        def record(msg):
            sent.append(dict(msg))
            original(msg)
        self.link.send=record
        self.panel.target=transform(np.linalg.inv(self.panel.mapping), (140, 90))
        self.panel.run_target(False)
        self.ui.stop()
        self.drain()
        for _ in range(20):
            self.now += .02
            self.ui.send('ping')
            self.drain()
        self.assertFalse(self.panel.job.running)
        self.assertFalse(any(m['cmd']=='line' for m in sent))
        self.assertFalse(any(m.get('position')==100 for m in sent))
        self.assertFalse(self.ui.state['armed'])

    def test_live_button_without_a_camera_keeps_photo_and_reference_model(self):
        model=self.panel.profile.to_dict()
        self.panel.go_live()
        self.assertIsNotNone(self.panel.mapping)
        self.assertTrue(self.panel.pixels)
        self.assertIn('Kamerayı aç', self.panel.status.get())
        self.assertEqual(self.panel.profile.to_dict(),model)
        self.panel.run_target(False)
        self.assertFalse(self.panel.job.running)

    def test_demo_cannot_overwrite_calibration_or_run_on_real_link(self):
        self.panel.save_profile()
        self.assertFalse(camera_panel.PROFILE_PATH.exists())
        class RealLinkStandIn:
            def send(self, msg):
                raise AssertionError('Demo reference reached physical link')
        self.ui.link=RealLinkStandIn()
        self.panel.target=transform(np.linalg.inv(self.panel.mapping),(140,90))
        self.panel.run_target(False)
        self.assertIn('Demo referansları gerçek motorda kullanılamaz', self.panel.status.get())
        self.assertFalse(self.panel.job.running)

    def test_references_taught_in_simulator_remain_demo_only(self):
        self.panel.new_profile()
        self.panel.record_machine('A')
        self.assertTrue(self.panel.demo_only)
        self.assertIn('A', self.panel.profile.machine)

    def test_four_taught_points_are_accepted_despite_large_distance_difference(self):
        for point in self.panel.profile.machine.values():
            point[0] *= .5
            point[1] *= .5
        self.panel.apply_mapping()
        self.assertIsNotNone(self.panel.mapping, self.panel.status.get())
        self.assertIn('kabul edildi', self.panel.status.get())
        self.assertNotIn('tolerance', self.panel.values)

    def test_new_photo_keeps_taught_coordinates_but_requires_fresh_image_marks(self):
        coordinates = dict(self.panel.profile.machine)
        with patch('camera_panel.filedialog.LoadFileDialog') as dialog:
            dialog.return_value.go.return_value = str(camera_panel.ASSETS/'ornek_fikstur.png')
            self.panel.open_photo()
        self.assertTrue(self.panel.frozen)
        self.assertIsNone(self.panel.mapping)
        self.assertEqual(self.panel.pixels, {})
        self.assertEqual(self.panel.profile.machine, coordinates)

    def live_fixture(self, stale=False):
        panel = self.panel
        owner = self
        image = panel.image.copy()
        class Capture:
            error = ''
            def latest(self):
                return image.copy(), 0.0 if stale else owner.now
            def close(self): pass
        panel.capture = Capture()
        panel.clock = lambda: self.now
        panel.image_pose_x = 0.0
        panel.image_source = panel.capture
        panel.apply_mapping()
        panel.values['frame_wait_ms'].set('100')
        panel.values['xy_speed'].set('1000')
        panel.values['z_speed'].set('1000')
        panel.values['swipe_speed'].set('1000')
        self.assertIsNotNone(panel.home_cache)

    def finish_motion(self):
        for i in range(1500):
            self.now += .02
            if i % 10 == 0:
                self.ui.send('ping')
            self.drain()
            if not self.panel.job.running:
                return
        self.fail('Gesture did not finish')

    def test_touch_returns_to_x0_then_waits_for_a_new_frame_and_reuses_home_mapping(self):
        self.live_fixture()
        p = self.panel
        p.target = transform(np.linalg.inv(p.mapping), (140, 90))
        p.run_target()
        self.finish_motion()
        self.assertEqual(self.ui.state['axes']['X']['mm'], 0)
        self.assertEqual(self.ui.state['axes']['Z']['mm'], 70)
        self.assertTrue(p.refreshing)
        self.assertIsNone(p.mapping)
        p.poll_camera()
        self.assertTrue(p.refreshing, 'A pre-settle frame must not be accepted')
        self.now += .2
        self.ui.send('ping')
        self.drain()
        p.poll_camera()
        self.assertFalse(p.refreshing)
        self.assertFalse(p.needs_new_frame)
        self.assertIsNotNone(p.mapping)
        self.assertIsNone(p.target)
        self.assertIn('YENİ EKRAN ALINDI', p.status.get())

    def test_return_continues_showing_later_frames_without_another_trigger(self):
        self.live_fixture()
        p = self.panel
        p.return_to_camera()
        self.finish_motion()
        for color in ((10, 20, 30), (40, 50, 60), (70, 80, 90)):
            self.now += .2
            image = p.image.copy()
            image.putpixel((0, 0), color)
            p.capture.latest = lambda img=image: (img.copy(), self.now)
            p.poll_camera()
            self.assertEqual(p.image.getpixel((0, 0)), color)
            self.assertFalse(p.refreshing)
            self.assertTrue(p.preview_live)
            self.assertFalse(p.frozen)
            self.assertIsNotNone(p.mapping)
            self.assertFalse(p.needs_new_frame)

    def test_live_video_updates_away_from_x0_but_targeting_waits_for_return(self):
        self.live_fixture()
        p = self.panel
        cache = p.home_cache
        self.link.control.axes['X']['steps'] = 20*25
        self.ui.send('status')
        self.drain()
        self.now += .2
        image = p.image.copy()
        image.putpixel((0, 0), (100, 120, 140))
        p.capture.latest = lambda: (image.copy(), self.now)
        p.poll_camera()
        self.assertEqual(p.image.getpixel((0, 0)), (100, 120, 140))
        self.assertIsNone(p.mapping)
        self.assertIs(p.home_cache, cache)
        ident = self.ui.ident
        p.click(self.event((300, 200)))
        self.assertEqual(ident, self.ui.ident)
        self.assertFalse(p.pointer_down)
        self.link.control.axes['X']['steps'] = 0
        self.ui.send('status')
        self.drain()
        self.now += .2
        p.poll_camera()
        self.assertIsNotNone(p.mapping)
        self.assertFalse(p.needs_new_frame)

    def test_live_button_during_motion_keeps_the_existing_job(self):
        self.live_fixture()
        p = self.panel
        p.target = transform(np.linalg.inv(p.mapping), (140, 90))
        p.run_target()
        commands = [dict(c) for c in p.job.commands]
        waiting = p.job.waiting
        p.go_live()
        self.now += .02
        image = p.image.copy()
        image.putpixel((0, 0), (200, 210, 220))
        p.capture.latest = lambda: (image.copy(), self.now)
        p.poll_camera()
        self.assertEqual(p.image.getpixel((0, 0)), (200, 210, 220))
        self.assertTrue(p.job.running)
        self.assertEqual(p.job.commands, commands)
        self.assertEqual(p.job.waiting, waiting)
        self.assertIsNone(p.mapping)

    def test_pointer_selection_holds_one_frame_then_motion_resumes_live_video(self):
        self.live_fixture()
        p = self.panel
        pixel = transform(np.linalg.inv(p.mapping), (140, 90))
        p.click(self.event(pixel))
        self.assertFalse(p.preview_live)
        old_color = p.image.getpixel((0, 0))
        image = p.image.copy()
        image.putpixel((0, 0), (15, 25, 35))
        p.capture.latest = lambda: (image.copy(), self.now)
        self.now += .2
        p.poll_camera()
        self.assertEqual(p.image.getpixel((0, 0)), old_color)
        p.release_swipe(self.event(pixel))
        self.assertTrue(p.job.running, p.status.get())
        self.assertTrue(p.preview_live)
        p.poll_camera()
        self.assertEqual(p.image.getpixel((0, 0)), (15, 25, 35))

    def test_pause_and_resume_live_view_preserve_references(self):
        self.live_fixture()
        p = self.panel
        cache = p.home_cache
        p.freeze()
        self.assertTrue(p.frozen)
        self.assertFalse(p.preview_live)
        self.assertIs(p.home_cache, cache)
        p.go_live()
        self.now += .2
        p.poll_camera()
        self.assertTrue(p.preview_live)
        self.assertIs(p.home_cache, cache)
        self.assertIsNotNone(p.mapping)

    def test_zero_change_invalidates_cached_mapping_even_during_live_motion(self):
        self.live_fixture()
        p = self.panel
        p.mapping = None
        self.assertIsNotNone(p.home_cache)
        p.coordinates_changed()
        self.assertIsNone(p.home_cache)

    def test_live_video_does_not_require_a_motor_connection(self):
        self.live_fixture()
        p = self.panel
        self.ui.disconnect()
        p.go_live()
        image = p.image.copy()
        image.putpixel((0, 0), (22, 44, 66))
        self.now += .2
        p.capture.latest = lambda: (image.copy(), self.now)
        p.poll_camera()
        self.assertEqual(p.image.getpixel((0, 0)), (22, 44, 66))
        self.assertTrue(p.preview_live)
        self.assertIsNone(p.mapping)

    def test_live_resolution_change_requires_new_image_references(self):
        self.live_fixture()
        p = self.panel
        image = p.image.resize((640, 360))
        self.now += .2
        p.capture.latest = lambda: (image.copy(), self.now)
        p.poll_camera()
        self.assertEqual(p.image.size, (640, 360))
        self.assertIsNone(p.home_cache)
        self.assertIsNone(p.mapping)
        self.assertTrue(p.needs_new_frame)

    def test_large_view_keeps_pixel_to_machine_mapping_and_restores_canvas(self):
        p = self.panel
        mapping = p.mapping.copy()
        normal = p.canvas
        with patch.object(tk.Toplevel, 'deiconify'):
            p.toggle_large_view()
        self.assertIsNot(p.canvas, normal)
        self.assertIsNotNone(p.view_window)
        pixel = transform(np.linalg.inv(mapping), (140, 90))
        with patch.object(p.canvas, 'winfo_width', return_value=1800), patch.object(p.canvas, 'winfo_height', return_value=950):
            p.redraw()
            event = self.event(pixel)
            np.testing.assert_allclose(p.image_point(event), pixel, atol=1e-9)
            p.target = p.image_point(event)
            xy, _ = p.target_job(True)
            np.testing.assert_allclose(xy, (140, 90), atol=1e-8)
        p.close_large_view()
        self.assertIs(p.canvas, self.ui.auto.canvas if self.ui.auto.is_selected() else normal)
        self.assertIsNone(p.view_window)
        np.testing.assert_allclose(p.mapping, mapping)

    def test_layout_buttons_do_not_send_motor_commands_or_complete_partial_drag(self):
        p = self.panel
        pixel = transform(np.linalg.inv(p.mapping), (140, 90))
        p.click(self.event(pixel))
        self.assertTrue(p.pointer_down)
        ident = self.ui.ident
        p.toggle_sidebar()
        self.assertFalse(p.sidebar_visible)
        p.toggle_sidebar()
        self.assertTrue(p.sidebar_visible)
        with patch.object(tk.Toplevel, 'deiconify'):
            p.toggle_large_view()
        self.assertFalse(p.pointer_down)
        p.release_swipe(self.event(pixel))
        self.assertFalse(p.job.running)
        self.assertEqual(self.ui.ident, ident)
        p.close_large_view()

    def test_auto_start_explains_invalid_sensor_z_without_sending_motion(self):
        auto=self.ui.auto;p=self.panel
        auto.sensor_line=[[1,1],[2,2]]
        auto.near_z.set('-1');p.values['safe_z'].set('30')
        ident=self.ui.ident
        with patch.object(auto,'fresh',return_value=(p.image,0)),patch.object(auto,'validate_geometry'):
            auto.start()
        self.assertFalse(auto.flow.running)
        self.assertEqual(self.ui.ident,ident)
        self.assertIn('Test başlatılamadı',self.ui.feedback.get())
        self.assertIn('Sensör Z (mm) 0–110',auto.status.get())
        self.assertEqual(auto.near_z.get(),'-1')
        self.assertIn('Ayar kontrolü',auto.step_title.get())
        self.assertLess(auto.frame.pack_slaves().index(auto.start_status_label),
                        next(i for i,w in enumerate(auto.frame.pack_slaves()) if isinstance(w,ttk.Panedwindow)))

    def test_auto_start_camera_failure_is_logged_visibly(self):
        auto=self.ui.auto
        with patch.object(auto,'fresh',side_effect=ValueError('Güncel kamera karesi yok.')):
            auto.start()
        self.assertFalse(auto.flow.running)
        self.assertIn('Güncel kamera karesi yok',self.ui.feedback.get())
        self.assertEqual(auto.status.get(),self.ui.feedback.get())

    def test_screen_mode_starts_without_irrelevant_sensor_setup_and_handles_lcd(self):
        from screen_flow import ScreenFlow
        auto=self.ui.auto;p=self.panel
        auto.execution_mode.set('Ekrana göre');auto.sensor_line=[];auto.near_z.set('')
        ident=self.ui.ident
        with patch.object(auto,'fresh',return_value=(p.image,0)),patch.object(auto,'validate_geometry'),patch.object(p,'go_live'):
            auto.start()
        self.assertIsInstance(auto.flow,ScreenFlow)
        self.assertTrue(auto.flow.running,auto.status.get())
        actions=[];auto.flow.act=actions.append
        auto.flow.clock=lambda:self.now
        for i in range(5):
            self.now+=.3
            auto.flow.tick_detection(np.ones((80,40,3),np.uint8),self.now,dict(stage='lcd'),False,True)
        self.assertEqual(actions,['lcd_good'])
        self.assertEqual(auto.step_list.item('begin','values')[0],'Görülmedi')
        self.assertEqual(auto.step_list.item('lcd','values')[0],'İşlemde')
        self.assertEqual(ident,self.ui.ident)

    def test_screen_mode_missing_sensor_raises_only_for_proximity_action(self):
        from screen_flow import ScreenFlow
        auto=self.ui.auto;p=self.panel;auto.flow=ScreenFlow(auto.act,auto.inspect,auto.note,lambda:self.now)
        auto.flow.start();auto.sensor_line=[];auto.run_near=None
        with self.assertRaises(ValueError):auto.build_commands('proximity',auto.vision.images['proximity'])
        self.assertTrue(auto.flow.running)

    def test_screen_mode_report_status_and_repeat_button(self):
        from screen_flow import ScreenFlow
        auto=self.ui.auto;actions=[]
        auto.flow=ScreenFlow(actions.append,lambda f,s:None,auto.note,lambda:self.now);auto.flow.start()
        for _ in range(5):
            self.now+=.3;auto.flow.tick_detection(np.ones((80,40,3),np.uint8),self.now,dict(stage='lcd'),False,True)
        auto.flow.tick_detection(None,-1,dict(stage='unknown'),False,True)
        self.now+=1
        for _ in range(5):
            self.now+=.3;auto.flow.tick_detection(np.ones((80,40,3),np.uint8),self.now,dict(stage='lcd'),False,True)
        self.assertEqual(actions,['lcd_good'])
        auto.repeat_visible_page()
        for _ in range(5):
            self.now+=.3;auto.flow.tick_detection(np.ones((80,40,3),np.uint8),self.now,dict(stage='lcd'),False,True)
        self.assertEqual(actions,['lcd_good','lcd_good'])

    def test_screen_mode_actual_demo_job_returns_then_handles_flash_after_lcd(self):
        auto=self.ui.auto;p=self.panel;self.live_fixture()
        p.values['xy_speed'].set('1000');p.values['z_speed'].set('1000')
        inverse=np.linalg.inv(p.mapping)
        auto.corners=[transform(inverse,q) for q in ((145,70),(145,110),(125,110),(125,70))]
        auto.execution_mode.set('Ekrana göre');auto.near_z.set('');auto.sensor_line=[]
        with patch.object(auto,'fresh',return_value=(p.image,0)),patch.object(auto,'validate_geometry'),patch.object(p,'go_live'):
            auto.start()
        auto.flow.clock=lambda:self.now
        auto.last_frame=auto.vision.images['lcd']
        for _ in range(5):
            self.now+=.3;self.ui.send('ping');self.drain()
            auto.flow.tick_detection(auto.last_frame,self.now,dict(stage='lcd'),False,True)
        self.assertTrue(p.job.running)

        for i in range(1500):
            self.now+=.02
            if i%10==0:self.ui.send('ping')
            p.job.tick();self.drain();p.poll_camera()
            if not p.job.running and not p.refreshing:break
        else:self.fail('LCD return did not complete')
        auto.flow.tick_detection(None,-1,dict(stage='unknown'),False,True)
        for _ in range(3):
            self.now+=.3;self.ui.send('ping');self.drain()
        auto.last_frame=auto.vision.images['flash']
        for _ in range(5):
            self.now+=.3;self.ui.send('ping');self.drain()
            auto.flow.tick_detection(auto.last_frame,self.now,dict(stage='flash'),False,True)
        self.assertEqual([r['action'] for r in auto.flow.results['actions']],['lcd_good','flash_yes'])
        self.assertEqual(auto.flow.results['actions'][0]['status'],'COMPLETED')
        self.assertTrue(p.job.running)

    def test_screen_camera_metadata_failure_does_not_become_processing_failure(self):
        from screen_flow import ScreenFlow
        auto=self.ui.auto;p=self.panel
        auto.flow=ScreenFlow(lambda a:None,lambda f,s:None,auto.note,lambda:self.now)
        auto.flow.start();auto.orientation_verified=True
        auto.corners=[[100,100],[300,100],[300,450],[100,450]]
        with patch.object(auto.vision,'classify',return_value=dict(stage='camera_quality',score=.99)),\
             patch.object(auto.vision,'camera_targets',side_effect=ValueError('pale button')):
            auto.submit_analysis(p.image,0);auto.analysis_thread.join(timeout=3)
        item=auto.analysis_queue.get_nowait()
        self.assertIsNone(item[-1])
        self.assertEqual(item[3]['stage'],'camera_quality')
        self.assertIn('target_warning',item[3])

    def test_located_screen_sets_notch_line_but_preserves_z_and_motor_points(self):
        auto=self.ui.auto;p=self.panel
        self.live_fixture();near=auto.near_z.get();original=dict(p.profile.machine)
        anchor=auto.fingerprint();details=dict(corners=[[10,10],[100,10],[100,200],[10,200]],
                                  sensor_line=[[80,30],[80,80]],method='bright_rectangle_notch')
        auto.queue.put((details,anchor,list(p.image.size),None,auto.analysis_token,p.capture))
        with patch.object(auto,'fresh',side_effect=ValueError('test')):auto.tick()
        self.assertEqual(auto.sensor_line,details['sensor_line'])
        self.assertEqual(auto.corners,details['corners'])
        self.assertEqual(auto.near_z.get(),near)
        self.assertEqual(p.profile.machine,original)

    def test_invalid_screen_area_requests_automatic_search_without_motion(self):
        auto=self.ui.auto;p=self.panel;ident=self.ui.ident
        with patch.object(auto,'fresh',return_value=(p.image,0)),\
             patch.object(auto,'validate_geometry',side_effect=ValueError('bad area')),\
             patch.object(auto,'request_locate') as locate:
            auto.tick()
        locate.assert_called_once()
        self.assertEqual(self.ui.ident,ident)

    def test_old_screen_search_result_is_discarded(self):
        auto=self.ui.auto;p=self.panel;before=list(auto.corners)
        auto.queue.put((dict(corners=[],sensor_line=[],method='bright_rectangle_notch'),None,
                        list(p.image.size),None,auto.analysis_token-1,p.capture))
        auto.tick()
        self.assertEqual(auto.corners,before)

    def test_unknown_page_does_not_show_low_confidence_camera_guess(self):
        import time
        auto=self.ui.auto;p=self.panel;stamp=time.monotonic();ident=self.ui.ident
        auto.analysis_queue.put((auto.analysis_token,np.zeros((80,40,3),np.uint8),stamp,
                                dict(stage='unknown',score=.22,template_stage='camera_quality',template_score=.22),1.,None))
        auto.analysis_thread=SimpleNamespace(is_alive=lambda:True)
        with patch.object(auto,'fresh',return_value=(p.image,stamp)),\
             patch.object(auto,'validate_geometry'),patch.object(auto,'request_locate') as locate:
            auto.tick()
        self.assertIn('Tanınmadı',auto.detected_text.get())
        self.assertNotIn('kamera onayı',auto.detected_text.get())
        self.assertNotIn('%22',auto.detected_text.get())
        locate.assert_called_once()
        self.assertEqual(ident,self.ui.ident)

    def test_end_flow_while_waiting_cancels_analysis_and_never_sends_motor_command(self):
        auto=self.ui.auto;auto.flow.start();token=auto.analysis_token;ident=self.ui.ident
        auto.end_button.invoke()
        self.assertFalse(auto.flow.running)
        self.assertGreater(auto.analysis_token,token)
        self.assertEqual(self.ui.ident,ident)
        self.assertIn('sonlandırıldı',auto.status.get())
        self.assertTrue(self.ui.state['armed'])

    def test_skip_button_updates_flow_and_marks_row_without_motor_command(self):
        auto=self.ui.auto;auto.flow.start();ident=self.ui.ident;token=auto.analysis_token
        auto.skip_button.invoke()
        self.assertEqual(auto.flow.state,'proximity')
        self.assertEqual(auto.step_list.item('begin','values')[0],'Atlandı')
        self.assertGreater(auto.analysis_token,token)
        self.assertEqual(self.ui.ident,ident)

    def test_context_jump_uses_the_clicked_row_and_does_not_blindly_tap(self):
        auto=self.ui.auto;auto.flow.start();ident=self.ui.ident
        auto.step_list.selection_set('begin');auto.menu_stage='black'
        auto.stage_menu.invoke(0)
        self.assertEqual(auto.flow.state,'black')
        self.assertEqual(self.ui.ident,ident)
        self.assertEqual(auto.step_list.item('proximity','values')[0],'Atlandı')
        auto.menu_stage=None

    def test_context_jump_starts_a_valid_idle_run_at_requested_stage(self):
        auto=self.ui.auto
        def start():auto.flow.start()
        auto.step_list.selection_set('flash')
        with patch.object(auto,'start',side_effect=start) as begin:
            auto.jump_selected_stage()
        begin.assert_called_once()
        self.assertEqual(auto.flow.state,'flash')

    def test_skip_refuses_live_camera_job_and_preserves_queue(self):
        auto=self.ui.auto;p=self.panel;auto.flow.start()
        p.start_commands([dict(cmd='abs',axis='Z',position=70,speed=5)],'auto',allow_auto=True)
        before=list(p.job.commands);ident=self.ui.ident
        auto.skip_stage()
        self.assertEqual(auto.flow.state,'begin')
        self.assertEqual(p.job.commands,before)
        self.assertEqual(self.ui.ident,ident)

    def test_end_flow_while_moving_soft_stops_and_drops_all_future_commands(self):
        auto=self.ui.auto;p=self.panel
        auto.flow.start()
        p.start_commands([dict(cmd='abs',axis='Z',position=70,speed=5),
                          dict(cmd='line',x=100,y=100,speed=30)],'auto',allow_auto=True)
        self.drain();self.assertTrue(p.job.running)
        auto.end_flow();self.drain()
        self.assertFalse(auto.flow.running)
        self.assertFalse(p.job.running)
        self.assertEqual(p.job.commands,[])
        self.assertEqual(self.link.control.reason,'SOFT_STOPPING')

    def test_ended_automatic_flow_does_not_cancel_later_manual_camera_work(self):
        auto=self.ui.auto;p=self.panel
        auto.flow.start();auto.end_flow();auto.report_saved=True
        p.start_commands([dict(cmd='abs',axis='Z',position=70,speed=5)],'touch')
        self.assertTrue(p.job.running)
        auto.tick()
        self.assertTrue(p.job.running)
        self.assertEqual(p.workflow,'touch')

    def test_analysis_reorders_phone_corners_without_changing_motor_references(self):
        auto=self.ui.auto;p=self.panel;corners=[[10,10],[60,10],[60,40],[10,40]]
        auto.corners=corners;auto.orientation_verified=False
        fixed=corners[1:]+corners[:1];original=dict(p.profile.machine)
        rgb=np.zeros((80,40,3),np.uint8)
        with patch.object(auto.vision,'orient_screen',return_value=(fixed,rgb,dict(stage='begin',score=.99,orientation_verified=True))):
            auto.submit_analysis(p.image,0)
            auto.analysis_thread.join(timeout=3)
        item=auto.analysis_queue.get_nowait()
        self.assertIsNone(item[-1])
        self.assertEqual(item[3]['screen_corners'],fixed)
        self.assertEqual(item[3]['input_corners'],corners)
        self.assertEqual(p.profile.machine,original)

    def test_auto_valid_start_enters_flow_without_immediate_motor_movement(self):
        auto=self.ui.auto;p=self.panel
        inverse=np.linalg.inv(p.mapping)
        auto.corners=[transform(inverse,q) for q in ((145,70),(145,110),(125,110),(125,70))]
        auto.sensor_line=[[1,1],[2,2]];auto.near_z.set('50')
        p.values['safe_z'].set('30');ident=self.ui.ident
        with patch.object(auto,'fresh',return_value=(p.image,0)),patch.object(auto,'validate_geometry'),\
             patch.object(auto,'build_commands'),patch.object(p,'go_live') as live:
            auto.start()
        self.assertTrue(auto.flow.running,auto.status.get())
        self.assertEqual(auto.run_near,50)
        self.assertEqual(self.ui.ident,ident)
        live.assert_called_once()

    def test_auto_proximity_validates_hold_and_returns_to_x0(self):
        auto=self.ui.auto; p=self.panel
        inverse=np.linalg.inv(p.mapping)
        auto.corners=[transform(inverse,q) for q in ((145,70),(145,110),(125,110),(125,70))]
        auto.sensor=transform(inverse,(145,90))
        auto.near_z.set('95'); auto.hold.set('1.25')
        rgb=auto.vision.images['begin']
        commands=auto.build_commands('proximity',rgb)
        self.assertEqual(commands[2]['position'],95)
        self.assertEqual(commands[3],dict(cmd='wait',seconds=1.25))
        self.assertEqual(commands[-2]['axis'],'Z')
        self.assertEqual(commands[-1]['axis'],'X')
        self.assertEqual(commands[-1]['position'],0)
        auto.flow.start(); auto.run_near=95; auto.run_hold=1.25; auto.last_frame=rgb
        auto.act('proximity')
        self.assertTrue(p.job.running)
        self.assertIn(dict(cmd='wait',seconds=1.25),p.job.commands)
        self.ui.stop()
        self.assertFalse(auto.flow.running)
        self.assertFalse(p.job.running)

    def test_auto_begin_uses_detected_button_projected_through_motor_mapping(self):
        auto=self.ui.auto; p=self.panel
        inverse=np.linalg.inv(p.mapping)
        auto.corners=[transform(inverse,q) for q in ((145,70),(145,110),(125,110),(125,70))]
        commands=auto.build_commands('begin',auto.vision.images['begin'])
        self.assertTrue(125<=commands[1]['x']<=145)
        self.assertTrue(70<=commands[1]['y']<=110)
        self.assertEqual(commands[2]['axis'],'Z')
        self.assertEqual(commands[2]['position'],100)

    def test_auto_timeout_cancels_already_running_camera_job(self):
        import time
        auto=self.ui.auto; p=self.panel
        inverse=np.linalg.inv(p.mapping)
        auto.corners=[transform(inverse,q) for q in ((145,70),(145,110),(125,110),(125,70))]
        auto.last_frame=auto.vision.images['begin']
        auto.flow.start()
        auto.act('begin')
        auto.flow.state='moving:begin'
        auto.flow.deadline=time.monotonic()-1
        self.assertTrue(p.job.running)
        with patch('auto_panel.FOLDER',Path(self.temp.name)/'auto'):
            auto.tick()
        self.assertFalse(auto.flow.running)
        self.assertFalse(p.job.running)
        self.drain()
        self.assertFalse(self.ui.state['armed'])

    def test_auto_tab_contains_live_canvas_and_phone_zoom_preserves_targets(self):
        auto=self.ui.auto;p=self.panel
        self.assertEqual(len(auto.step_list.get_children()),15)
        self.assertTrue(auto.step_list.exists('audio_record'))
        self.root.update_idletasks()
        auto.tab_changed()
        self.assertIs(p.canvas,auto.canvas)
        inverse=np.linalg.inv(p.mapping)
        auto.corners=[transform(inverse,q) for q in ((145,70),(145,110),(125,110),(125,70))]
        auto.frame_size=list(p.image.size);auto.zoom_phone.set(True)
        pixel=transform(inverse,(140,90))
        with patch.object(p.canvas,'winfo_width',return_value=1300),patch.object(p.canvas,'winfo_height',return_value=700):
            p.redraw();np.testing.assert_allclose(p.image_point(self.event(pixel)),pixel,atol=1e-8)
        self.assertLess(p.display_bounds[2]-p.display_bounds[0],p.image.width)
        p.target=pixel;xy,_=p.target_job(True)
        np.testing.assert_allclose(xy,(140,90),atol=1e-8)

    def test_auto_teaching_clicks_record_line_without_motor_motion(self):
        auto=self.ui.auto;p=self.panel
        points=[transform(np.linalg.inv(p.mapping),q) for q in ((140,85),(140,95))]
        auto.teach_pending=dict(kind='sensor',points=[])
        ident=self.ui.ident
        with patch.object(auto,'fresh',return_value=(p.image,0)):
            p.click(self.event(points[0]));p.click(self.event(points[1]))
        self.assertEqual(len(auto.sensor_line),2)
        np.testing.assert_allclose(auto.sensor_line,points,atol=1e-8)
        self.assertEqual(ident,self.ui.ident)
        self.assertFalse(p.job.running)

    def test_proximity_can_sweep_above_or_at_normal_travel_z(self):
        auto, panel = self.ui.auto, self.panel
        inverse = np.linalg.inv(panel.mapping)
        auto.sensor_line = [transform(inverse, q) for q in ((145, 85), (145, 95))]
        panel.values['safe_z'].set('45')
        for near in ('40', '45'):
            auto.near_z.set(near)
            commands = auto.build_commands('proximity', auto.vision.images['proximity'])
            self.assertEqual(commands[0]['axis'], 'Z')
            self.assertTrue(all(c['position'] == float(near) for c in commands if c.get('axis') == 'Z'))
            self.assertEqual(commands[-1]['axis'], 'X')
            self.assertEqual(commands[-1]['position'], 0)

    def test_proximity_line_and_touch_pattern_use_continuous_pen_down_paths(self):
        auto=self.ui.auto;p=self.panel;inverse=np.linalg.inv(p.mapping)
        auto.corners=[transform(inverse,q) for q in ((145,70),(145,110),(125,110),(125,70))]
        auto.sensor_line=[transform(inverse,q) for q in ((145,85),(145,95))]
        auto.near_z.set('95');auto.hold.set('1')
        commands=auto.build_commands('proximity',auto.vision.images['proximity'])
        self.assertEqual([c['position'] for c in commands if c.get('axis')=='Z'],[70,95,70])
        self.assertEqual(len([c for c in commands if c['cmd']=='line']),2)
        auto.last_detection={}
        commands=auto.build_commands('touch',auto.vision.images['touch'])
        self.assertEqual([c['position'] for c in commands if c.get('axis')=='Z'],[70,100,70])
        self.assertGreater(len([c for c in commands if c['cmd']=='line']),75)
        self.assertEqual(commands[-1]['axis'],'X')
        self.ui.path_filter_enabled.set(True)
        filtered=auto.build_commands('touch',auto.vision.images['touch'])
        # Rounded zigzag corners can add arc samples even while removing
        # redundant points. Verify contact/endpoints rather than point count.
        self.assertEqual(filtered[1],commands[1])
        self.assertEqual(filtered[-1],commands[-1])
        self.assertEqual([c for c in filtered if c['cmd']=='abs'],[c for c in commands if c['cmd']=='abs'])

    def test_camera_batch_three_taps_one_return_and_completes_in_demo(self):
        auto=self.ui.auto;p=self.panel;inverse=np.linalg.inv(p.mapping)
        p.values['xy_speed'].set('1000');p.values['z_speed'].set('1000')
        auto.corners=[transform(inverse,q) for q in ((145,70),(145,110),(125,110),(125,70))]
        cmds=auto.build_commands('camera_good_all',auto.vision.images['camera_quality'])
        self.assertEqual(len([c for c in cmds if c.get('axis')=='X']),1)
        self.assertEqual(len([c for c in cmds if c.get('axis')=='Z' and c.get('position')==100]),3)
        self.assertEqual(len([c for c in cmds if c['cmd']=='line']),3)
        self.assertEqual(cmds[-1]['position'],0)
        auto.flow.start()
        with patch('drawing.time.monotonic',side_effect=lambda:self.now):
            p.start_commands(cmds,'auto',allow_auto=True)
            for i in range(2000):
                self.now+=.02
                if i%10==0:self.ui.send('ping')
                p.job.tick();self.drain()
                if not p.job.running:break
            else:self.fail('Batch did not complete')
        self.assertEqual(self.ui.state['axes']['X']['mm'],0)
        self.assertEqual(self.ui.state['axes']['Z']['mm'],70)
        self.assertEqual(p.completed_jobs,1)

    def test_touch_and_residual_pass_start_at_exact_screen_centre(self):
        auto=self.ui.auto;p=self.panel;inverse=np.linalg.inv(p.mapping)
        auto.corners=[transform(inverse,q) for q in ((145,70),(145,110),(125,110),(125,70))]
        rgb=auto.vision.images['touch']
        for path in (None,[(20,20),(40,40)]):
            auto.last_detection={} if path is None else dict(path=path)
            cmds=auto.build_commands('touch',rgb)
            from screen_reference import crop_to_raw
            center=crop_to_raw(((rgb.shape[1]-1)/2,(rgb.shape[0]-1)/2),auto.corners,rgb.shape)
            np.testing.assert_allclose(auto.path_preview[0],center)
            from camera_geometry import click_job
            expected,_=click_job(p.profile,p.pixels,p.mapping,center,allow_outside=True,**{k:v for k,v in p.gesture_options().items() if k not in ('path_filter','swipe_speed')})
            np.testing.assert_allclose((cmds[1]['x'],cmds[1]['y']),expected)
            self.assertEqual(cmds[2]['axis'],'Z');self.assertEqual(cmds[2]['position'],100)
            self.assertEqual(cmds[3],dict(cmd='wait',seconds=.4))
            self.assertEqual(cmds[4]['cmd'],'line')

    def test_invalid_third_camera_target_prevents_the_entire_batch(self):
        auto=self.ui.auto;p=self.panel;inverse=np.linalg.inv(p.mapping)
        auto.corners=[transform(inverse,q) for q in ((145,70),(145,110),(125,110),(125,70))]
        rgb=auto.vision.images['camera_quality'];ident=self.ui.ident
        targets=[dict(row=i+1,active=True,point=q) for i,q in enumerate([(200,210),(210,430),(99999,99999)])]
        with patch.object(auto.vision,'camera_targets',return_value=targets):
            with self.assertRaises(ValueError):auto.build_commands('camera_good_all',rgb)
        self.assertFalse(p.job.running)
        self.assertEqual(self.ui.ident,ident)

    def test_touch_with_notch_rectangles_lifts_in_place_then_returns_in_demo(self):
        auto=self.ui.auto;p=self.panel;inverse=np.linalg.inv(p.mapping)
        self.ui.path_filter_enabled.set(True)
        auto.corners=[transform(inverse,q) for q in ((145,70),(145,110),(125,110),(125,70))]
        for key in ('xy_speed','z_speed','swipe_speed'):p.values[key].set('1000')
        commands=auto.build_commands('touch',auto.vision.images['touch'])
        self.assertEqual(commands[-3]['cmd'],'line')
        self.assertEqual(commands[-2],dict(cmd='abs',axis='Z',position=70,speed=1000))
        self.assertEqual(commands[-1],dict(cmd='abs',axis='X',position=0,speed=1000))
        self.assertNotEqual((commands[-3]['x'],commands[-3]['y']),(commands[1]['x'],commands[1]['y']))
        self.assertEqual(len([c for c in commands if c.get('axis')=='Z' and c.get('position')==100]),1)
        auto.flow.start()
        with patch('drawing.time.monotonic',side_effect=lambda:self.now):
            p.start_commands(commands,'auto',allow_auto=True)
            for i in range(3000):
                self.now+=.02
                if i%10==0:self.ui.send('ping')
                p.job.tick();self.drain()
                if not p.job.running:break
            else:self.fail('Notch rectangles did not complete')
        self.assertEqual(self.ui.state['axes']['X']['mm'],0)
        self.assertEqual(self.ui.state['axes']['Z']['mm'],70)
        self.assertEqual(p.completed_jobs,1)

    def test_auto_settings_save_shared_camera_fields_and_sensor_line(self):
        auto=self.ui.auto;p=self.panel
        auto.sensor_line=[[300.,200.],[330.,200.]];auto.near_z.set('95')
        p.values['xy_speed'].set('80');p.camera_index.set('2');p.backend.set('MSMF')
        p.ramp_flags['X']['ramp_up_ms'].set(False)
        p.demo_only=False;self.ui.link=object()
        auto.save()
        p.values['xy_speed'].set('1');p.camera_index.set('0');p.backend.set('DSHOW')
        p.ramp_flags['X']['ramp_up_ms'].set(True);auto.sensor_line=[]
        auto.load()
        self.assertEqual(auto.sensor_line,[[300.,200.],[330.,200.]])
        self.assertEqual(p.values['xy_speed'].get(),'80')
        self.assertEqual(p.camera_index.get(),'2');self.assertEqual(p.backend.get(),'MSMF')
        self.assertFalse(p.ramp_flags['X']['ramp_up_ms'].get())
        self.ui.link=self.link;p.demo_only=True

    def test_active_run_keeps_its_starting_z_and_speed_values(self):
        auto=self.ui.auto;p=self.panel;inverse=np.linalg.inv(p.mapping)
        auto.corners=[transform(inverse,q) for q in ((145,70),(145,110),(125,110),(125,70))]
        auto.sensor_line=[transform(inverse,q) for q in ((145,85),(145,95))]
        auto.run_options=p.gesture_options();auto.run_near=95;auto.run_hold=1
        auto.flow.start();p.values['touch_z'].set('110');auto.near_z.set('')
        commands=auto.build_commands('begin',auto.vision.images['begin'])
        self.assertEqual([c['position'] for c in commands if c.get('axis')=='Z'],[70,100,70])
        commands=auto.build_commands('proximity',auto.vision.images['proximity'])
        self.assertEqual([c['position'] for c in commands if c.get('axis')=='Z'],[70,95,70])

    def test_auto_preview_click_does_not_start_a_manual_touch(self):
        auto=self.ui.auto;p=self.panel
        pixel=transform(np.linalg.inv(p.mapping),(140,90));ident=self.ui.ident
        auto.on_canvas_press(self.event(pixel));p.release_swipe(self.event(pixel))
        self.assertFalse(p.job.running)
        self.assertEqual(self.ui.ident,ident)
        self.assertEqual(p.mode.get(),'Hedef önizleme')
        np.testing.assert_allclose(p.target,pixel,atol=1e-8)

    def test_pc_path_filter_reduces_manual_swipe_and_keeps_ramp_switches(self):
        p=self.panel;inverse=np.linalg.inv(p.mapping)
        self.ui.path_filter_enabled.set(True)
        p.gesture_path=[transform(inverse,(130+i*.05,90+np.sin(i)*.005)) for i in range(301)]
        p.swipe_start=p.gesture_path[0];p.swipe_end=p.gesture_path[-1]
        p.ramp_flags['X']['ramp_up_ms'].set(False);p.ramp_flags['X']['ramp_down_ms'].set(False)
        _,commands=p.swipe_job(False)
        self.assertLess(len(commands),15)
        with patch.object(p.job,'start') as start:p.start_commands(commands,'swipe')
        self.assertEqual(start.call_args[0][0][3]['ramp_up_ms'],0)
        self.assertEqual(start.call_args[0][0][-1]['ramp_up_ms'],150)

    def test_drag_runs_swipe_and_returns_to_camera(self):
        self.live_fixture()
        p = self.panel
        p.mode.set('Otomatik dokun / kaydır')
        start = transform(np.linalg.inv(p.mapping), (140, 90))
        end = transform(np.linalg.inv(p.mapping), (125, 120))
        p.click(self.event(start))
        p.drag_swipe(self.event(end))
        self.assertFalse(p.job.running)
        p.release_swipe(self.event(end))
        self.assertTrue(p.job.running, p.status.get())
        self.finish_motion()
        self.assertEqual(self.ui.state['axes']['X']['mm'], 0)
        self.assertEqual(self.ui.state['axes']['Y']['mm'], 120)
        self.assertEqual(self.ui.state['axes']['Z']['mm'], 70)

    def test_freehand_keeps_bends_and_closed_loop_in_automatic_mode(self):
        p = self.panel
        inverse = np.linalg.inv(p.mapping)
        machine = [(140, 90), (135, 80), (125, 100), (140, 90)]
        points = [transform(inverse, q) for q in machine]
        p.mode.set('Otomatik dokun / kaydır')
        p.click(self.event(points[0]))
        for point in points[1:]:
            p.drag_swipe(self.event(point))
        with patch.object(p, 'start_commands') as start:
            p.release_swipe(self.event(points[-1]))
        self.assertTrue(start.called, p.status.get())
        commands = start.call_args[0][0]
        lines = [(c['x'], c['y']) for c in commands if c['cmd'] == 'line']
        np.testing.assert_allclose(lines, machine, atol=1e-8)
        self.assertEqual(start.call_args[0][1], 'swipe')

    def test_e_can_be_taught_matched_and_removed_without_losing_abcd(self):
        p = self.panel
        original = {a: xyz[:] for a, xyz in p.profile.machine.items()}
        point = transform(np.linalg.inv(p.mapping), (140, 90))
        self.link.control.axes['X']['steps'] = 140*25
        self.link.control.axes['Y']['steps'] = 90*25
        self.ui.send('status')
        self.drain()
        p.record_machine('E')
        self.assertIn('E', p.profile.machine)
        p.mode.set('E merkezi')
        p.click(self.event(point))
        p.apply_mapping()
        self.assertIsNotNone(p.mapping, p.status.get())
        self.assertIn('5 yüzey referansı', p.status.get())
        p.remove_e()
        self.assertEqual(original, p.profile.machine)
        self.assertNotIn('E', p.pixels)
        p.apply_mapping()
        self.assertIsNotNone(p.mapping, p.status.get())

    def test_reference_marks_do_not_limit_camera_targets(self):
        p = self.panel
        self.assertTrue(p.outside.get())
        p.target = transform(np.linalg.inv(p.mapping), (180, 160))
        xy, _ = p.target_job(True)
        np.testing.assert_allclose(xy, (180, 160), atol=1e-8)

    def test_small_pointer_jitter_is_a_tap_not_a_swipe(self):
        p = self.panel
        point = transform(np.linalg.inv(p.mapping), (140, 90))
        p.click(self.event(point))
        nearby = (point[0]+2/p.fit_scale, point[1])
        p.drag_swipe(self.event(nearby))
        with patch.object(p, 'start_commands') as start:
            p.release_swipe(self.event(nearby))
        self.assertEqual(start.call_args[0][1], 'touch')
        self.assertEqual(len([c for c in start.call_args[0][0] if c['cmd']=='line']), 1)

    def test_path_leaving_image_never_moves_even_when_reentering(self):
        p = self.panel
        point = transform(np.linalg.inv(p.mapping), (140, 90))
        p.click(self.event(point))
        p.drag_swipe(self.event((-1, -1)))
        with patch.object(p, 'start_commands') as start:
            p.release_swipe(self.event(point))
        start.assert_not_called()

    def test_screen_fine_teaching_records_nominal_and_actual_separately(self):
        p = self.panel
        p.mode.set('İnce ayar noktası')
        inverse = np.linalg.inv(p.mapping)
        for nominal, actual in [((140, 90), (140, 90)), ((160, 90), (158, 90)), ((140, 110), (140, 108))]:
            p.click(self.event(transform(inverse, nominal)))
            self.link.control.axes['X']['steps'] = round(actual[0]*25)
            self.link.control.axes['Y']['steps'] = round(actual[1]*25)
            self.ui.send('status')
            self.drain()
            p.record_fine()
        self.assertEqual(len(p.profile.fine_points), 3, p.status.get())
        self.assertTrue(p.fine_enabled.get())
        p.target = transform(inverse, (150, 100))
        xy, _ = p.target_job(True)
        np.testing.assert_allclose(xy, (149, 99), atol=1e-7)

    def test_stale_camera_frame_times_out_without_reenabling_old_targets(self):
        self.live_fixture(stale=True)
        p = self.panel
        p.target = transform(np.linalg.inv(p.mapping), (140, 90))
        p.run_target()
        self.finish_motion()
        for _ in range(30):
            self.now += .2
            self.ui.send('ping')
            self.drain()
            p.poll_camera()
        self.assertFalse(p.refreshing)
        self.assertTrue(p.needs_new_frame)
        self.assertIsNone(p.mapping)

    def test_stop_during_return_cancels_remaining_motion_and_refresh(self):
        self.live_fixture()
        p = self.panel
        p.return_to_camera()
        self.ui.stop()
        self.drain()
        self.assertFalse(p.job.running)
        self.assertFalse(p.refreshing)
        self.assertTrue(p.needs_new_frame)

    def test_nonhome_calibration_is_not_reused_on_x0_image(self):
        self.live_fixture()
        p = self.panel
        p.image_pose_x = 50
        p.apply_mapping()
        self.assertIsNone(p.home_cache)
        p.return_to_camera()
        self.finish_motion()
        self.now += .2
        self.ui.send('ping')
        self.drain()
        p.poll_camera()
        self.assertIsNone(p.mapping)
        self.assertEqual(p.mode.get(), 'A merkezi')
        self.assertEqual(set(p.profile.machine), {'A', 'B', 'C', 'D'})
