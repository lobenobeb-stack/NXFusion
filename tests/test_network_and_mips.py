import os,subprocess,unittest,tempfile
from pathlib import Path
from fusioncore.network import lan_documented,export_lan
from fusioncore.texture import decode
class NetworkTests(unittest.TestCase):
    def test_unsupported(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t);self.assertFalse(lan_documented(p))
            with self.assertRaises(ValueError):export_lan(p,p/'env.txt',True)
    def test_supported_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t);(p/'docs').mkdir();(p/'docs/settings.md').write_text('| LAN play | `DM_NETWORK` | `lan`, `off` |')
            self.assertTrue(lan_documented(p));dest=export_lan(p,p/'env.txt',True);self.assertEqual(dest.read_text(),'DM_NETWORK=lan\n')
            with self.assertRaises(FileExistsError):export_lan(p,dest,False)
            self.assertEqual(dest.read_text(),'DM_NETWORK=lan\n')
            with self.assertRaises(ValueError):export_lan(p,p/'other.txt',False)
    def test_off(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t);(p/'docs').mkdir();(p/'docs/settings.md').write_text('| LAN play | `DM_NETWORK` | `lan`, `off` |')
            self.assertEqual(export_lan(p,p/'env.txt',False).read_text(),'DM_NETWORK=off\n')
@unittest.skipUnless(os.environ.get('FUSION_TEXTURE_EXE'),'Compile native helper first')
class MipTests(unittest.TestCase):
    def test_chain(self):
        import random
        rng=random.Random(49)
        for fmt,b in [('bc1',8),('bc2',16),('bc3',16),('bc4',8),('bc5',16)]:
            levels=[(5,7),(2,3),(1,1)];chunks=[bytes(rng.randrange(256) for _ in range(((w+3)//4)*((h+3)//4)*b)) for w,h in levels]
            expected=b''.join(decode(d,w,h,fmt) for d,(w,h) in zip(chunks,levels))
            r=subprocess.run([os.environ['FUSION_TEXTURE_EXE'],fmt,'5','7','3',str(len(expected))],input=b''.join(chunks),capture_output=True)
            self.assertEqual(r.returncode,0,r.stderr);self.assertEqual(r.stdout,expected)
    def test_budget_reject(self):
        r=subprocess.run([os.environ['FUSION_TEXTURE_EXE'],'bc1','5','7','3','167'],input=b'\0'*48,capture_output=True)
        self.assertNotEqual(r.returncode,0);self.assertFalse(r.stdout)
class BudgetTests(unittest.TestCase):
    def test_p3r(self):
        from fusioncore.memory_budget import p3r_documented_budget
        d=p3r_documented_budget();self.assertEqual(d['upper_bound_bytes'],0x118000000);self.assertFalse(d['fits_upper_bound']);self.assertFalse(d['automatic_patch'])
    def test_headroom(self):
        from fusioncore.memory_budget import region_budget
        self.assertEqual(region_budget(65536,4096,4000,4000)['upper_bound_bytes'],57344)
        self.assertFalse(region_budget(4096,4096,4096)['fits_upper_bound'])
        with self.assertRaises(ValueError):region_budget(4096,4096,alignment=3)
