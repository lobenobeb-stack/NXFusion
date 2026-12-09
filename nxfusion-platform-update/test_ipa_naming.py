import tempfile
import unittest
from pathlib import Path
import ipa_naming as n

class NamingTests(unittest.TestCase):
    def test_ios_and_mac_paths(self):
        src = 'def output_path(root, platform):\n    '+n.OLD_OUTPUT+'\n    return output\n'
        patched=n.build(src); ns={}; exec(patched,ns)
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            self.assertEqual(ns['output_path'](root,'ios'),root/'output'/'NXFusion.ipa')
            self.assertEqual(ns['output_path'](root,'mac-app'),root/'output'/'NXFusionGame.app')
        self.assertEqual(n.build(patched),patched)
    def test_test_anchor(self):
        src='def test(self,out):\n    '+n.OLD_TEST+'\n'
        patched=n.tests(src); self.assertIn(n.NEW_TEST,patched); self.assertEqual(n.tests(patched),patched)
    def test_workflow(self):
        src='with:\n  '+n.OLD_ARTIFACT+'\n  path: ${{ env.ORION_WORK }}/output/\n'
        patched=n.workflow(src); self.assertIn(n.NEW_ARTIFACT,patched)
        self.assertIn('path: ${{ env.ORION_WORK }}/output/',patched)
        self.assertEqual(n.workflow(patched),patched)
        try:
            import yaml
        except ImportError:
            return
        self.assertEqual(yaml.safe_load(patched)['with']['name'],n.NEW_ARTIFACT.removeprefix('name: '))
    def test_missing_or_duplicate_anchor(self):
        for src in ('pass',n.OLD_OUTPUT+'\n'+n.OLD_OUTPUT):
            with self.assertRaises(ValueError): n.build(src)

if __name__=='__main__': unittest.main()
