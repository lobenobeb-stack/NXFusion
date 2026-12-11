import tempfile
import unittest
import subprocess
from pathlib import Path
from fusioncore import p3r_mac079 as p

class P3RMacTests(unittest.TestCase):
    def profile(self): return {'builds': {p.VERSION: {'modules': {'main': p.BUILD}}}}
    def test_default_off(self):
        self.assertFalse(p.selected('mac-app','other','auto',{},'other',{}))
    def test_exact(self):
        self.assertTrue(p.selected('ios',p.TITLE,p.VERSION,self.profile(),p.PIN,{'NXFUSION_P3R_EXPERIMENT':'true'}))
    def test_wrong_target_title_version_pin(self):
        a=['ios',p.TITLE,p.VERSION,self.profile(),p.PIN]
        for i in (0,1,2,4):
            b=a.copy();b[i]='wrong'
            with self.assertRaises(ValueError):p.selected(*b,{'NXFUSION_P3R_EXPERIMENT':'1'})
    def test_wrong_build(self):
        a=self.profile();a['builds'][p.VERSION]['modules']['main']='0'*32
        with self.assertRaises(ValueError):p.selected('ios',p.TITLE,p.VERSION,a,p.PIN,{'NXFUSION_P3R_EXPERIMENT':'1'})
    def test_invalid_setting(self):
        with self.assertRaises(ValueError):p.selected('ios',p.TITLE,p.VERSION,self.profile(),p.PIN,{'NXFUSION_P3R_EXPERIMENT':'yes'})
    def test_rewrite(self):
        raw=(p.ANCHOR+'\n').encode();new=p.rewrite(raw)
        self.assertIn(b'fusion_p3r_gate.find',new);self.assertIn(b'sys.exit',new)
        for bad in (b'',raw+raw,new):
            with self.assertRaises(ValueError):p.rewrite(bad)
    def test_overlay(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t)/'root';root.mkdir();job=Path(t)/'job';job.mkdir()
            def git(*a):return subprocess.check_output(['git','-C',str(root),*a],stderr=subprocess.STDOUT,text=True).strip()
            git('init');git('config','user.email','test@example.invalid');git('config','user.name','Test')
            raw=(p.ANCHOR+'\n').encode();f=root/p.REL;f.parent.mkdir(parents=True);f.write_bytes(raw)
            git('add','.');git('commit','-m','fixture');pin=git('rev-parse','HEAD')
            gate=Path(t)/'gate.py';gate.write_text('def find(*args): return None\n')
            report={}
            with p.engine(root,job,True,report,lambda *_:None,pin=pin,gate_file=gate) as cloned:
                self.assertNotEqual(root,cloned);self.assertEqual(f.read_bytes(),raw)
                self.assertIn(b'fusion_p3r_gate', (cloned/p.REL).read_bytes())
                self.assertTrue((cloned/p.GATE).is_file())
                self.assertFalse(report['p3r_experiment']['device_verified'])
            self.assertFalse(cloned.exists());self.assertEqual(git('status','--porcelain'),'')
            with p.engine(root,job,False,{},lambda *_:None) as unmodified:self.assertEqual(unmodified,root)
            f.write_bytes(b'changed')
            with self.assertRaises(ValueError):
                with p.engine(root,job,True,{},pin=pin,gate_file=gate):pass
    def test_overlay_cleanup_failure(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t)/'root';root.mkdir();job=Path(t)/'job';job.mkdir()
            def git(*a):return subprocess.check_output(['git','-C',str(root),*a],stderr=subprocess.STDOUT,text=True).strip()
            git('init');git('config','user.email','test@example.invalid');git('config','user.name','Test')
            f=root/p.REL;f.parent.mkdir(parents=True);f.write_text(p.ANCHOR+'\n');git('add','.');git('commit','-m','fixture');pin=git('rev-parse','HEAD')
            gate=Path(t)/'gate.py';gate.write_text('pass\n')
            with self.assertRaises(RuntimeError):
                with p.engine(root,job,True,{},lambda *_:None,pin=pin,gate_file=gate):raise RuntimeError('fake compile failure')
            self.assertEqual(list(job.iterdir()),[]);self.assertEqual(git('status','--porcelain'),'')

if __name__=='__main__':unittest.main()
