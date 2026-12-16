import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest

from ci.aot_device_candidate import fixture_inputs
from fusioncore.run_aot import execute


class DesktopExecution(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.main = self.root/'main'

    def test_link_and_run(self):
        for name, data in fixture_inputs():
            (self.root/name).write_bytes(data)
        cmd = [sys.executable, '-m', 'fusioncore', 'aot-run', self.main,
               '--provider', self.root/'sdk', '--argument', '35']
        run = subprocess.run(cmd, capture_output=True, text=True)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(json.loads(run.stdout), dict(guest_x0=42, gameplay_verified=False))
        failed = subprocess.run(cmd+['--budget','4'], capture_output=True, text=True)
        self.assertNotEqual(failed.returncode, 0)
        self.assertIn('budget exhausted', failed.stderr)
        self.assertFalse(failed.stdout)

    def test_raw_and_faults(self):
        self.main.write_bytes(struct.pack('<II',0x91000400,0xd65f03c0))
        self.assertEqual(execute(self.main, raw=True, argument=2**64-1), 0)
        self.main.write_bytes(struct.pack('<II',0xf9400000,0xd65f03c0))
        with self.assertRaisesRegex(RuntimeError,'guest memory'):
            execute(self.main,raw=True,argument=4096)

    def test_reject_invalid_inputs(self):
        for kwargs in [dict(argument=-1),dict(budget=0),dict(raw=True,provider=self.main)]:
            with self.assertRaises(ValueError):
                execute(self.main, **kwargs)
        self.main.write_bytes(bytes(16385))
        with self.assertRaisesRegex(ValueError,'exceeds'):
            execute(self.main,raw=True)
