import time
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'pc'))
from camera_capture import CameraCapture


class CaptureTests(unittest.TestCase):
    def test_capture_runs_off_ui_thread_converts_color_and_releases_camera(self):
        class Device:
            released = False
            def isOpened(self): return True
            def read(self):
                return True, np.full((20, 30, 3), (255, 0, 0), dtype=np.uint8)
            def release(self): self.released = True
        device = Device()
        with patch('cv2.VideoCapture', return_value=device):
            capture = CameraCapture(1)
            try:
                image = None
                for _ in range(100):
                    image, stamp = capture.latest()
                    if image is not None:
                        break
                    time.sleep(.01)
                self.assertIsNotNone(image)
                self.assertEqual(image.getpixel((0, 0)), (0, 0, 255))
                self.assertGreater(stamp, 0)
            finally:
                capture.close()
        self.assertTrue(device.released)
        self.assertFalse(capture.thread.is_alive())

    def test_camera_open_failure_is_reported_without_any_frame(self):
        class Device:
            def isOpened(self): return False
            def release(self): pass
        with patch('cv2.VideoCapture', return_value=Device()):
            capture = CameraCapture()
            capture.thread.join(timeout=1)
            self.assertIn('Kamera açılamadı', capture.error)
            self.assertIsNone(capture.latest()[0])
            capture.close()
