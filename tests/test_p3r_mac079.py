import tempfile
import unittest
import subprocess
from pathlib import Path
from fusioncore import p3r_mac079 as p, p3r_device079 as device

class P3RMacTests(unittest.TestCase):
    def profile(self): return {'builds': {p.VERSION: {'modules': {'main': p.BUILD}}}}
    def test_other_game_and_mac_unchanged(self):
        self.assertFalse(p.selected('ios','other','auto',{},'other',{}))
        self.assertFalse(p.selected('mac-app',p.TITLE,p.VERSION,self.profile(),p.PIN,{}))
    def test_exact_auto(self):
        self.assertTrue(p.selected('ios',p.TITLE,p.VERSION,self.profile(),p.PIN,{}))
    def test_wrong_version_pin(self):
        a=['ios',p.TITLE,p.VERSION,self.profile(),p.PIN]
        for i in (2,4):
            b=a.copy();b[i]='wrong'
            with self.assertRaises(ValueError):p.selected(*b,{})
    def test_wrong_build(self):
        a=self.profile();a['builds'][p.VERSION]['modules']['main']='0'*32
        with self.assertRaises(ValueError):p.selected('ios',p.TITLE,p.VERSION,a,p.PIN,{})
    def test_full_shader_configuration(self):
        env={'DM_EXEFS_PATCHES':'external','OTHER':'yes'};cmd=['python','builder']
        a,b=p.configure(cmd,env,True)
        self.assertEqual(a[-1],'--no-seen-shaders');self.assertNotIn('DM_EXEFS_PATCHES',b)
        self.assertIn('DM_EXEFS_PATCHES',env);self.assertEqual(p.configure(cmd,env,False),(cmd,env))
    def evidence(self,t,reg=1):
        root=Path(t)/('patched_'+p.VERSION);root.mkdir()
        (root/'main.fixups.tsv').write_text('# UE_REGION_RET\t0x1825f04\n')
        (root/'main.obs.tsv').write_text('# BUILD_ID\t'+p.BUILD+'\n0x1825ef0\t'+str(26+(reg<<8))+'\tf9000000\tregion\n')
        return root
    def test_verified_rewrite(self):
        with tempfile.TemporaryDirectory() as t:
            self.evidence(t);report={'p3r_compatibility':{'device_verified':False}}
            result=p.verify_rewrite(t,report)
            self.assertTrue(result['rewrite_verified']);self.assertFalse(result['device_verified'])
    def test_invalid_gate_register(self):
        for reg in (0,18,29):
            with tempfile.TemporaryDirectory() as t:
                self.evidence(t,reg)
                with self.assertRaises(ValueError):p.verify_rewrite(t,{'p3r_compatibility':{}})
    def test_missing_or_duplicate_gate(self):
        with tempfile.TemporaryDirectory() as t:
            with self.assertRaises(ValueError):p.verify_rewrite(t,{'p3r_compatibility':{}})
            root=self.evidence(t);f=root/'main.obs.tsv';raw=f.read_text()
            f.write_text(raw+raw.splitlines()[-1]+'\n')
            with self.assertRaises(ValueError):p.verify_rewrite(t,{'p3r_compatibility':{}})
    def test_wrong_build_or_return(self):
        with tempfile.TemporaryDirectory() as t:
            root=self.evidence(t);f=root/'main.fixups.tsv';f.write_text('# UE_REGION_RET\t0x1234\n')
            with self.assertRaises(ValueError):p.verify_rewrite(t,{'p3r_compatibility':{}})
            f.write_text('# UE_REGION_RET\t0x1825f04\n');f=root/'main.obs.tsv';f.write_text(f.read_text().replace(p.BUILD,'0'*32))
            with self.assertRaises(ValueError):p.verify_rewrite(t,{'p3r_compatibility':{}})
    def test_device_diagnostics(self):
        x=device.diagnose("[mem] Unreal's engine region: 62.00 GB asked, 4.00 GB of address space\nJetsam\nmissing shader")
        self.assertTrue(x['region_adjustment_observed']);self.assertTrue(x['memory_pressure_indicators']);self.assertTrue(x['shader_failure_indicators']);self.assertFalse(x['playable_verified'])
        self.assertFalse(device.diagnose('IPA built')['region_adjustment_observed'])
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
                self.assertFalse(report['p3r_compatibility']['device_verified'])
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
