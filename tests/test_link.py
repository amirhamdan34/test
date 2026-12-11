"""Real pyserial loopback, no physical COM port is opened."""
import json
from pathlib import Path
import sys
import time
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'pc'))
from link import SerialLink
try:
    import serial
except ImportError:
    serial = None


@unittest.skipIf(serial is None, 'pyserial not installed')
class SerialTests(unittest.TestCase):
    def setUp(self):
        self.port = serial.serial_for_url('loop://', timeout=0.02, write_timeout=0.15)
        with patch('serial.Serial', return_value=self.port):
            self.link = SerialLink('TEST-ONLY')

    def tearDown(self):
        self.link.close()

    def collect(self, predicate):
        messages = []
        end = time.monotonic() + 1
        while time.monotonic() < end:
            messages.extend(self.link.poll())
            if predicate(messages):
                return messages
            time.sleep(0.01)
        self.fail('Serial response timeout: ' + repr(messages))

    def test_fragmented_lines_and_boot_noise(self):
        self.port.write(b'MicroPython boot\r\n{bad json}\n{"event":')
        self.port.write(b'"done","move_id":42}\r\n')
        out = self.collect(lambda items: any(m.get('move_id') == 42 for m in items))
        self.assertEqual(out, [{'event': 'done', 'move_id': 42}])

    def test_command_framing(self):
        command = dict(cmd='jog', id=4, axis='X', distance=-1.25, speed=1, session='test-session')
        self.link.send(command)
        out = self.collect(lambda items: bool(items))
        self.assertEqual(out[0], command)

    def test_read_failure_is_reported_and_write_fails(self):
        self.port.close()
        out = self.collect(lambda items: any('link_error' in m for m in items))
        self.assertTrue(any('link_error' in m for m in out))
        with self.assertRaises(OSError):
            self.link.send({'cmd': 'ping'})
