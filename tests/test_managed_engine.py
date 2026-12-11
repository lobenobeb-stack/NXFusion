import shutil, subprocess, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from fusioncore import engine

@unittest.skipUnless(shutil.which('git'),'Git required')
class EngineTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name);self.source=self.root/'reference';self.source.mkdir()
        def git(*args):return subprocess.check_output(['git','-C',str(self.source),*args],stderr=subprocess.STDOUT,text=True).strip()
        git('init');git('config','user.name','Fixture');git('config','user.email','fixture@example.invalid')
        (self.source/'scripts').mkdir();(self.source/'scripts/build_ipa_from_nsp.py').write_text('# synthetic fixture\n')
        (self.source/'dm/host').mkdir(parents=True);(self.source/'dm/host/main.c').write_text('/* fixture */')
        profile=self.source/'dm/games/040091C0232EE000';profile.mkdir(parents=True);(profile/'game.tsv').write_text('title_id\t040091C0232EE000\nname\tPersona 3 Reload\nbuild\tv262144\tv262144\tmain=fixture\npackage\tv262144\n')
        (self.source/'LICENSE').write_text('Synthetic fixture license')
        git('add','.');git('commit','-m','fixture');self.pin=git('rev-parse','HEAD')
        self.patch=patch.object(engine,'PIN',self.pin);self.patch.start();self.addCleanup(self.patch.stop)
    def test_setup_and_catalog(self):
        target=self.root/'runtime';info=engine.setup(target,self.source,log=lambda s:None)
        self.assertEqual(info['head'],self.pin);self.assertEqual(info['branch'],engine.BRANCH);self.assertTrue(info['contains_base_pin']);self.assertFalse(info['dirty']);self.assertFalse(info['nx2apple_required'])
        self.assertEqual(engine.status(self.source)['head'],self.pin)
        c=engine.catalog(target);self.assertEqual(c['profile_count'],1);self.assertEqual(c['profiles'][0]['name'],'Persona 3 Reload');self.assertEqual(c['profiles'][0]['compatibility'],'profile_present_device_untested')
    def test_no_overwrite(self):
        target=self.root/'runtime';target.mkdir();(target/'keep').write_text('private')
        with self.assertRaisesRegex(engine.EngineError,'exists'):engine.setup(target,self.source,log=lambda s:None)
        self.assertEqual((target/'keep').read_text(),'private')
    def test_dirty(self):
        (self.source/'change.txt').write_text('local change')
        self.assertTrue(engine.status(self.source)['dirty'])
    def test_bad_checkout(self):
        with self.assertRaisesRegex(engine.EngineError,'Not a local'):engine.status(self.root)
    def test_wrong_pin(self):
        with patch.object(engine,'PIN','1'*40):
            with self.assertRaises(engine.EngineError):engine.setup(self.root/'wrong',self.source,log=lambda s:None)
        self.assertFalse((self.root/'wrong').exists())

if __name__=='__main__':unittest.main()
