import unittest, tempfile
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
from fusioncore import nvn_gpu_patch as p
from fusioncore.renderer_audit import blob_id
from fusioncore.build import BuildError
FIXTURE=(p.ANCHOR+'\nfor(unsigned zi=0;zi<z;zi++)\n'+p.CALL+'\n}\nvoid dynamic_copy(){bc_soft_decode(bcs,s,row,w,h,dst,dpitch);}\n').encode()
class GPUHook(unittest.TestCase):
    def test_guarded_callsite(self):
        with patch.dict(p.BLOBS,{p.REL:blob_id(FIXTURE)}):
            t=p.transform(FIXTURE).decode()
        self.assertIn('if (!fusion_gpu_bc_upload'+p.CALL[len('bc_soft_decode'):-1]+') '+p.CALL,t)
        self.assertIn('bc_soft_decode(bcs,s,row,w,h,dst,dpitch);',t)
        self.assertIn('DM_FUSION_GPU_ASTC',t);self.assertIn('flags[i]>8u',t)
        self.assertLess(t.index('flags[i]>8u'),t.index('memcpy(dst+y*dp'))
        self.assertIn('(2*x+y+1)/3',t)
    def test_changed_source_refused(self):
        with self.assertRaises(BuildError):p.transform(FIXTURE)
    def test_duplicate_refused(self):
        data=FIXTURE+p.CALL.encode()
        with patch.dict(p.BLOBS,{p.REL:blob_id(data)}):
            with self.assertRaises(BuildError):p.transform(data)
    def test_install_restore_and_edits(self):
        with tempfile.TemporaryDirectory() as d,patch.dict(p.BLOBS,{p.REL:blob_id(FIXTURE)}),patch('fusioncore.windows_build.status'),patch.object(p.subprocess,'run',return_value=SimpleNamespace(returncode=0,stdout=FIXTURE)):
            f=Path(d)/p.REL;f.parent.mkdir(parents=True);f.write_bytes(FIXTURE)
            self.assertEqual(p.install(d)['status'],'opt_in_gpu_hook_installed');self.assertEqual(f.read_bytes(),p.transform(FIXTURE))
            self.assertEqual(p.install(d,True)['status'],'original_restored');self.assertEqual(f.read_bytes(),FIXTURE)
            f.write_bytes(b'other');self.assertRaises(BuildError,p.install,d);self.assertEqual(f.read_bytes(),b'other')
    def test_audit_recognizes_exact_generated_hook(self):
        from fusioncore.renderer_audit import audit
        with tempfile.TemporaryDirectory() as d,patch.dict(p.BLOBS,{p.REL:blob_id(FIXTURE)},clear=True),patch.object(p.subprocess,'run',return_value=SimpleNamespace(returncode=0,stdout=FIXTURE)):
            f=Path(d)/p.REL;f.parent.mkdir(parents=True);f.write_bytes(p.transform(FIXTURE))
            result=audit(d);self.assertEqual(result['status'],'reviewed_gpu_hook_present');self.assertTrue(result['opt_in_gpu_hook_source_present']);self.assertFalse(result['gpu_astc_verified'])
            f.write_bytes(f.read_bytes()+b'\nother');self.assertEqual(audit(d)['status'],'source_unverified')
