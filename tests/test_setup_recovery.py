import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import Mock, patch

import bootstrap
from fusioncore.dependencies import ensure


class ToolRecovery(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.python = bootstrap.interpreter(self.root)
        self.python.parent.mkdir(parents=True)
        self.python.touch()
        self.stamp = self.root / 'dependencies.json'
        self.expected = {'pin':'approved','packages':['capstone>=5,<6','lz4']}
        self.stamp.write_text(json.dumps(self.expected))

    def test_studio_corrupt_stamp(self):
        stamp = self.root / 'studio-requirements.sha256'
        stamp.write_bytes(b'\xff')
        run = Mock()
        bootstrap.prepare(self.root,run)
        self.assertIn('pip',run.call_args_list[0].args[0])
        self.assertIn('cryptography',run.call_args.args[0][-1])
        self.assertEqual(stamp.read_text().strip(),hashlib.sha256((bootstrap.ROOT/'requirements.txt').read_bytes()).hexdigest())

    def test_studio_broken_import(self):
        run = Mock(return_value=Mock(returncode=1))
        bootstrap.prepare(self.root,run)
        run.reset_mock()
        bootstrap.prepare(self.root,run)
        self.assertIn('--force-reinstall',run.call_args_list[-2].args[0])

    @patch('fusioncore.dependencies.subprocess.run')
    def test_healthy_stamp_requires_working_tools(self, probe):
        command = Mock()
        probe.return_value.returncode = 0
        ensure(self.python,self.stamp,self.expected,{},command,Mock())
        command.assert_not_called()
        probe.return_value.returncode = 1
        ensure(self.python,self.stamp,self.expected,{},command,Mock())
        self.assertIn('--force-reinstall',command.call_args_list[1].args[0])
        self.assertEqual(command.call_args.args[0][-2:],['capstone','lz4'])
        self.assertEqual(json.loads(self.stamp.read_text()),self.expected)

    @patch('fusioncore.dependencies.subprocess.run', side_effect=subprocess.TimeoutExpired('check',60))
    def test_unusable_repair_does_not_publish(self, probe):
        command = Mock(side_effect=[None,None,RuntimeError('probe failed')])
        with self.assertRaises(RuntimeError):
            ensure(self.python,self.stamp,self.expected,{},command,Mock())
        self.assertFalse(self.stamp.exists())
