import faulthandler
import json
from pathlib import Path
import tempfile
import unittest
from fusioncore.diagnostics import run_studio


class Diagnostics(unittest.TestCase):
    def test_report(self):
        def fail():
            raise RuntimeError('sensitive message')
        with tempfile.TemporaryDirectory() as root:
            previous = faulthandler.is_enabled()
            self.assertEqual(run_studio(lambda: 17, root), 17)
            self.assertEqual(list(Path(root).iterdir()), [])
            with self.assertRaises(RuntimeError):
                run_studio(fail, root)
            report, = Path(root).glob('*.log')
            text = report.read_text()
            self.assertNotIn('sensitive message', text)
            self.assertEqual(json.loads(text)['frames'][-1]['function'], 'fail')
            self.assertEqual(faulthandler.is_enabled(), previous)

    def test_unavailable_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            blocked = Path(tmp)/'file'
            blocked.touch()
            self.assertEqual(run_studio(lambda: 42, blocked), 42)
