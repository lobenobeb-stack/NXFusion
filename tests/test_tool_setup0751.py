import json
import tempfile
import unittest
from contextlib import nullcontext
from pathlib import Path
from unittest.mock import patch, Mock
import bootstrap
from fusioncore import tool_setup as t
from fusioncore.build import BuildError

class SetupTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.sdk=self.root/'iPhoneOS27.sdk';self.sdk.mkdir();(self.sdk/'SDKSettings.json').write_text('{}')
        self.metal=self.root/'metal';(self.metal/'ios/bin').mkdir(parents=True)
        for f in ('metal.exe','metallib.exe'):(self.metal/'ios/bin'/f).touch()
    def test_valid_tools(self):
        self.assertEqual(t.verify_folder('ios_sdk',self.sdk),self.sdk.resolve())
        self.assertEqual(t.verify_folder('metal_dir',self.metal),self.metal.resolve())
    def test_incomplete_tools(self):
        for key in ('ios_sdk','metal_dir','other'):
            with self.assertRaises(BuildError):t.verify_folder(key,self.root)
    def test_atomic_config(self):
        cfg=self.root/'toolchain.json';cfg.write_text('{"existing":true}')
        t.save_config(self.root,{'ios_sdk':self.sdk,'metal_dir':self.metal})
        before=cfg.read_bytes();self.assertTrue(json.loads(before)['existing'])
        with self.assertRaises(BuildError):t.save_config(self.root,{'metal_dir':self.root})
        self.assertEqual(cfg.read_bytes(),before)
    def test_invalid_json_preserved(self):
        cfg=self.root/'toolchain.json';cfg.write_text('[]')
        with self.assertRaises(BuildError):t.save_config(self.root,{'ios_sdk':self.sdk})
        self.assertEqual(cfg.read_text(),'[]')
    def test_import_metal(self):
        path=self.root/'Official.zip';path.touch()
        def fake(cmd,cwd,env,log):
            dst=Path(cmd[-1]);dst.mkdir();(dst/'bin').mkdir()
            for name in ('metal.exe','metallib.exe'):(dst/'bin'/name).touch()
        with patch.object(t.n,'checked',side_effect=fake) as c:
            p1=t.import_metal(self.root,self.root,'python',{},path,print)
            p2=t.import_metal(self.root,self.root,'python',{},path,print)
        self.assertNotEqual(p1,p2);self.assertTrue(p1.is_dir());self.assertEqual(c.call_count,2)
        compile(t.IMPORT_METAL,'metal-import','exec')
    def test_setup_probes(self):
        slot=self.root/'slot';slot.mkdir();rows=[{'id':'probe_metal','state':'ok'}]
        with patch.object(t.sys,'platform','win32'),patch.object(t.shutil,'which',return_value='git'),patch.object(t.n,'locations',return_value=(slot,None,None)),patch.object(t.n,'lock',return_value=nullcontext()),patch.object(t.n,'prepare',return_value=(slot,slot,'python',slot,{})),patch.object(t.n,'preflight',return_value=rows):
            job=t.setup(self.root,sdk=self.sdk,log=lambda x:None)
        report=json.loads((job/'setup-report.json').read_text());self.assertEqual(report['status'],'toolchain_preflight_passed');self.assertFalse(report['gameplay_verified']);self.assertFalse(report['apple_tools_bundled'])
    def test_setup_failure(self):
        slot=self.root/'slot';slot.mkdir()
        with patch.object(t.sys,'platform','win32'),patch.object(t.shutil,'which',return_value='git'),patch.object(t.n,'locations',return_value=(slot,None,None)),patch.object(t.n,'lock',return_value=nullcontext()),patch.object(t.n,'prepare',return_value=(slot,slot,'python',slot,{})),patch.object(t.n,'preflight',side_effect=BuildError('missing Metal')):
            with self.assertRaises(BuildError):t.setup(self.root,log=lambda x:None)
        report=json.loads(next((self.root/'tool-setup-history').glob('*/setup-report.json')).read_text());self.assertEqual(report['status'],'failed')
    def test_bootstrap(self):
        def fake(cmd,**kwargs):
            if cmd[1:3]==['-m','venv']:
                p=bootstrap.interpreter(self.root);p.parent.mkdir(parents=True);p.touch()
            return Mock(returncode=0)
        run=Mock(side_effect=fake)
        p,env=bootstrap.prepare(self.root,run=run);self.assertTrue(p.is_file());self.assertEqual(run.call_count,3)
        bootstrap.prepare(self.root,run=run);self.assertEqual(run.call_count,4)

if __name__=='__main__': unittest.main()
