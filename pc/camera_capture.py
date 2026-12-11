"""Camera acquisition stays off the Tk/serial heartbeat thread."""
import threading
import time


class CameraCapture:
    def __init__(self, index=0, backend='DSHOW', *, exposure=None, previous=None, settings=None):
        self.index, self.backend = index, backend
        self.stopped = threading.Event()
        self.lock = threading.Lock()
        self.frame = None
        self.timestamp = 0
        self.error = ''
        self.exposure_error = ''
        self.exposure = None
        self.camera_controls = {}
        self.controls_generation = 0
        self.controls_applied = 0
        self.control_request = dict(settings or {})
        if exposure is not None:
            self.control_request['ExposureTime'] = exposure
        self.previous = previous
        self.thread = threading.Thread(target=self.run, daemon=True)
        self.thread.start()

    def run(self):
        cap = None
        try:
            if self.previous is not None:
                self.previous.thread.join()
                self.previous = None
            if self.stopped.is_set():
                return
            if self.backend == 'HIKROBOT':
                self.run_hikrobot()
                return
            import cv2
            from PIL import Image
            backend = cv2.CAP_DSHOW if self.backend == 'DSHOW' else cv2.CAP_MSMF
            cap = cv2.VideoCapture(self.index, backend)
            if not cap.isOpened():
                raise OSError('Kamera açılamadı. DroidCam istemcisini başlatın; başka kamera numarası veya MSMF deneyin.')
            failures = 0
            while not self.stopped.is_set():
                ok, frame = cap.read()
                if not ok:
                    failures += 1
                    if failures >= 20:
                        raise OSError('Kameradan görüntü alınamıyor.')
                    self.stopped.wait(.05)
                    continue
                failures = 0
                rgb = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
                with self.lock:
                    self.frame, self.timestamp = rgb, time.monotonic()
                self.stopped.wait(.02)
        except Exception as exc:
            self.error = str(exc)
        finally:
            if cap is not None:
                cap.release()

    def run_hikrobot(self):
        from hikrobot_camera import HikrobotCamera

        device = HikrobotCamera()
        try:
            controls = {'ExposureTime': device.open(self.index)}
            for node in ('Gain', 'AcquisitionFrameRate'):
                try:
                    controls[node] = device.float_control(node)
                except OSError:
                    pass
            controls = self.apply_camera_controls(device, controls)
            device.start()
            last_frame = time.monotonic()
            while not self.stopped.is_set():
                controls = self.apply_camera_controls(device, controls)
                frame = device.read()
                now = time.monotonic()
                if frame is None:
                    # At long exposures, several SDK read timeouts can occur between frames.
                    if now - last_frame > max(5, 2 * controls['ExposureTime'][2] / 1_000_000 + 1):
                        raise OSError('Hikrobot kameradan görüntü alınamıyor.')
                    continue
                last_frame = now
                with self.lock:
                    self.frame, self.timestamp = frame, now
                self.stopped.wait(.02)
        finally:
            device.close()

    def apply_camera_controls(self, device, controls):
        with self.lock:
            requested, self.control_request = self.control_request, {}
            generation = self.controls_generation
        if requested:
            controls = controls.copy()
            errors = []
            for node, value in requested.items():
                if node not in controls:
                    errors.append(f'{node}: Kamera bu ayarı sunmuyor.')
                    continue
                low, high, current = controls[node]
                value = min(max(value, low), high)
                if abs(value - current) < .0001:
                    continue
                try:
                    controls[node] = device.set_float_control(node, value)
                except OSError as exc:
                    errors.append(str(exc))
            self.exposure_error = ' • '.join(errors)
        self.exposure = controls['ExposureTime']
        self.camera_controls = controls
        self.controls_applied = generation
        return controls

    def set_camera_controls(self, settings):
        with self.lock:
            self.controls_generation += 1
            self.control_request.update(settings)
            return self.controls_generation

    def latest(self):
        with self.lock:
            return (self.frame.copy() if self.frame is not None else None), self.timestamp

    def close(self):
        self.stopped.set()
        self.thread.join(timeout=.3)
