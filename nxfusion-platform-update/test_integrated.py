import ast
import unittest
from types import SimpleNamespace
import apply_update as a
import stability
from test_update import FIXTURE

class Integrated(unittest.TestCase):
    def test_ui(self):
        src='class UI:\n    def _on_finished(self, ok, note):\n'+a.UI_ANCHOR+'\n'
        result=a.transform_desktop('frontend/ui.py',src)
        ns={};exec(result,ns); u=ns['UI'](); events=[]
        u._galaxy_flush_log=lambda:None;u._galaxy_stage_timer=SimpleNamespace(stop=lambda:None);u._refresh_stages=lambda:None
        u.log=SimpleNamespace(toPlainText=lambda:'[RED] provisional game profile\nshader failed\n[NXFusion Compatibility] provisional profile\n')
        u._append_log=events.append;u._on_finished(True,'')
        self.assertIn('provisional_profile=1',events[0]);self.assertIn('shader_or_pipeline=1',events[0]);self.assertIn('not a root-cause',events[0])
    def test_model(self):
        source='class Model:\n    def build(self, work_dir, has_work_dir, base_dir, folder, input_dir, tid_hex):\n'+a.MODEL_MARKER+'\n'
        ns={'Path':__import__('pathlib').Path};exec(a.transform_desktop('frontend/model.py',source),ns)
        m=ns['Model']();m.target='ios';m.bc_on_cpu=True;events=[];m.log=events.append
        m.build('/tmp/game',True,'',None,'','040091C0232EE000')
        self.assertIn('legacy BC/ASTC fallback',events[0]);self.assertIn('Persona 3 Reload',events[1]);m.bc_on_cpu=False;events.clear();m.build('/tmp/game',True,'',None,'','OTHER');self.assertIn('engine defaults',events[0]);self.assertEqual(len(events),1)
    def test_source_transform(self):
        # Minimal valid Python fixture for installer source anchors.
        source=a.PIN+'\n'+FIXTURE+'\n'+a.OLD_BRAND+'\n\ndef accepted():\n    if True:\n'+a.OLD_ACCEPT+'\n'
        patched=a.transform(source);ast.parse(patched);self.assertEqual(a.transform(patched),patched)
        self.assertIn('brand_orion_base(rel, original)',patched)
        self.assertIn('stable_python',patched)
    def test_missing_anchor(self):
        with self.assertRaises(ValueError):a.transform_desktop('frontend/ui.py','pass') # use actual path below
    def test_fixture_update(self):
        source='s = "'+a.FIXTURE_OLD+'"\n';updated=a.transform_tests(source);ast.parse(updated);self.assertEqual(a.transform_tests(updated),updated)

if __name__=='__main__':unittest.main()
