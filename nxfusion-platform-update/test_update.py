import ast
import unittest
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
import subprocess
import stability as u

FIXTURE = u.OLD_GUI + '\n\ndef main():\n' + u.OLD_VERSION + '\n    if True:\n' + u.OLD_LAUNCH + '\n\ntry:\n    pass\nexcept (OSError, subprocess.CalledProcessError, ValueError, RuntimeError) as e:\n    pass\n'

class UpdateTests(unittest.TestCase):
    def test_transform_and_reapply(self):
        updated = u.transform(FIXTURE)
        ast.parse(updated)
        self.assertEqual(updated, u.transform(updated))
        self.assertIn('prepare_gui()', updated)
    def test_refuse_wrong_source(self):
        with self.assertRaises(ValueError): u.transform('pass')
    def test_stable_version(self):
        ns = {}
        exec(u.NEW_GUI, ns)
        for level in ['alpha', 'beta', 'candidate']:
            self.assertFalse(ns['stable_python']((3,12,0,level,3)))
        self.assertTrue(ns['stable_python']((3,12,10,'final',0)))
        self.assertFalse(ns['stable_python']((3,13,0,'final',0)))
    def test_probe(self):
        ns = {'subprocess':subprocess}
        exec(u.NEW_GUI, ns)
        fake = SimpleNamespace(is_file=lambda: True, __str__=lambda: 'python')
        with patch('subprocess.run', return_value=SimpleNamespace(returncode=0)):
            self.assertTrue(ns['compatible_gui_python'](fake))
        with patch('subprocess.run', return_value=SimpleNamespace(returncode=-6)):
            self.assertFalse(ns['compatible_gui_python'](fake))
        with patch('subprocess.run', side_effect=subprocess.TimeoutExpired('python',30)):
            self.assertFalse(ns['compatible_gui_python'](fake))

if __name__ == '__main__': unittest.main()
