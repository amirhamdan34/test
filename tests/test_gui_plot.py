from pathlib import Path
import sys
import tempfile
import tkinter as tk
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'pc'))
import app
from link import DemoLink
from controller import PROTOCOL


class GuiPlotTests(unittest.TestCase):
    def test_draw_panel_runs_air_path_with_offsets_and_ramps(self):
        with tempfile.TemporaryDirectory() as folder:
            old, legacy = app.SETTINGS, app.LEGACY_SETTINGS
            app.SETTINGS = Path(folder) / 'settings.json'
            app.LEGACY_SETTINGS = Path(folder) / 'legacy.json'
            root = tk.Tk()
            root.withdraw()
            ui = None
            try:
                now = [0.0]
                ui = app.App(root)
                ui.link = DemoLink(lambda: now[0])
                ui.session = 'gui-plot-test'
                ui.send('hello', protocol=PROTOCOL)
                def drain():
                    for _ in range(10):
                        items = ui.link.poll()
                        for msg in items:
                            ui.receive(msg)
                        if not items:
                            break
                    ui.render()
                drain()
                for axis in 'XYZ':
                    ui.send('zero', axis=axis)
                ui.send('arm')
                drain()
                ui.drawing.paths = [[(10, 20), (30, 40)]]
                for key in ('feed', 'travel_feed', 'z_feed'):
                    ui.drawing.values[key].set('1000')
                ui.controls['X']['ramp_up_ms'].set('80')
                ui.controls['Y']['ramp_up_ms'].set('120')
                ui.drawing.start(True)
                self.assertTrue(ui.drawing.job.running)
                for i in range(1000):
                    now[0] += .02
                    if i % 10 == 0:
                        ui.send('ping')
                    drain()
                    if not ui.drawing.job.running:
                        break
                else:
                    self.fail('GUI drawing job did not finish')
                self.assertEqual(ui.state['axes']['X']['mm'], 140)
                self.assertEqual(ui.state['axes']['Y']['mm'], 40)
                self.assertEqual(ui.state['axes']['Z']['mm'], 70)
                self.assertIsNone(ui.state['active'])
                self.assertIn('tamamlandı', ui.feedback.get())
            finally:
                if ui:
                    ui.disconnect()
                root.destroy()
                app.SETTINGS, app.LEGACY_SETTINGS = old, legacy
