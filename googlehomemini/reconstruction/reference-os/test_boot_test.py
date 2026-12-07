import sys
import tempfile
import unittest
from pathlib import Path

from boot_test import observe


class ObserverTest(unittest.TestCase):
    def run_observer(self, code, timeout=2):
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "serial.log"
            observe([sys.executable, "-u", "-c", code], log, timeout)
            return log.read_bytes()

    def test_accepts_split_crlf_marker(self):
        output = self.run_observer(
            'import sys,time; sys.stdout.write("reference-init: PID "); '
            'sys.stdout.flush(); time.sleep(.05); '
            'sys.stdout.write("1 reached\\r\\n"); sys.stdout.flush(); time.sleep(5)')
        self.assertIn(b"reference-init: PID 1 reached\r\n", output)

    def test_exit_without_marker(self):
        with self.assertRaisesRegex(RuntimeError, "exited before"):
            self.run_observer('print("kernel starting")')

    def test_timeout(self):
        with self.assertRaises(TimeoutError):
            self.run_observer('import time; time.sleep(5)', timeout=.15)

    def test_userspace_marker_not_boot_marker(self):
        with self.assertRaises(RuntimeError):
            self.run_observer('print("reference-init: userspace smoke test OK")')


if __name__ == "__main__":
    unittest.main()
