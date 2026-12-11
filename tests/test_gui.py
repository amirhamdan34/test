"""Tk callbacks and simulator integration, with an isolated settings file."""
from pathlib import Path
import sys
import tempfile
import time
import tkinter as tk
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'pc'))
import app


class GuiTests(unittest.TestCase):
    def test_demo_zero_jog_abs_turn_stop_and_disconnect(self):
        with tempfile.TemporaryDirectory() as tmp:
            old = app.SETTINGS
            old_legacy = app.LEGACY_SETTINGS
            app.SETTINGS = Path(tmp) / 'settings.json'
            app.LEGACY_SETTINGS = Path(tmp) / 'legacy.json'
            root = tk.Tk()
            root.withdraw()
            try:
                ui = app.App(root)
                ui.port.set('SIMÜLATÖR')
                ui.connect()

                def drain():
                    for _ in range(5):
                        for msg in ui.link.poll():
                            ui.receive(msg)
                    ui.render()

                drain()
                self.assertTrue(ui.ready)
                self.assertTrue(all(ui.state['axes'][a]['config'] for a in 'XYZ'))
                ui.send('zero', axis='X')
                ui.send('arm')
                drain()
                ui.controls['X']['speed'].set('10')
                ui.jog('X', 1)
                drain()
                self.assertIsNotNone(ui.state['active'])
                time.sleep(0.30)
                drain()
                self.assertEqual(ui.state['axes']['X']['mm'], 1)
                ui.controls['X']['target'].set('0,0')
                ui.absolute('X')
                drain()
                time.sleep(0.30)
                drain()
                self.assertEqual(ui.state['axes']['X']['mm'], 0)
                ui.turn('X', 1)
                drain()
                self.assertEqual(ui.state['active']['target_steps'], 200)
                ui.stop()
                drain()
                self.assertFalse(ui.state['armed'])
                self.assertFalse(ui.state['axes']['X']['homed'])
                self.assertFalse(app.SETTINGS.exists(), 'Demo must not overwrite real calibration')
                # An old board must be identified instead of showing its raw error.
                legacy_state = dict(ui.state, protocol=1)
                legacy_state.pop('firmware', None)
                ui.receive({'ok': False, 'error': 'SPEED_RANGE', 'state': legacy_state})
                self.assertIn('2.3 firmware gerekli', ui.feedback.get())
                self.assertFalse(ui.ready)
                self.assertIsNone(ui.state)
                self.assertFalse(ui.pending)
            finally:
                root.destroy()
                app.SETTINGS = old
                app.LEGACY_SETTINGS = old_legacy
