import unittest, tempfile
import shutil
import subprocess
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
from fusioncore import nvn_gpu_patch as p
from fusioncore.renderer_audit import blob_id
from fusioncore.build import BuildError
SCALER = '''    if (@available(macOS 27.0, iOS 27.0, *)) {} else if (nonzero) warn();
        if (@available(macOS 27.0, iOS 27.0, *)) {
            sc.colorContentOffsetX = x;
            sc.outputOffsetY = y;
        }
        sc.motionVectorScaleX = a.mv[0];
'''
FIXTURE = '\n'.join([p.ANCHOR, p.LEVEL_SIZE, p.SPARSE_ABORT, p.STAGING, p.KEEP_STAGING,
                     p.RAW_SIZE, p.RAW_ABORT, p.DESWIZZLE_FAILURE, 'for(unsigned zi=0;zi<z;zi++)',
                     p.CALL, p.DESWIZZLE_FAILURE, p.FINISH, '}', SCALER,
                     'void dynamic_copy(){bc_soft_decode(bcs,s,row,w,h,dst,dpitch);}', '']).encode()
class GPUHook(unittest.TestCase):
    @unittest.skipUnless(shutil.which('clang'), 'requires the Clang preprocessor')
    def test_scaler_offsets_require_sdk_and_runtime_support(self):
        for sdk in ('__MAC_OS_X_VERSION_MAX_ALLOWED', '__IPHONE_OS_VERSION_MAX_ALLOWED'):
            for version in (260500, 270000):
                code = subprocess.run(['clang', '-E', '-P', '-x', 'objective-c',
                                       f'-D{sdk}={version}', '-'], check=True, text=True,
                                      input=p.guard_metalfx_offsets(SCALER), capture_output=True).stdout
                self.assertEqual('sc.colorContentOffsetX' in code, version >= 270000)
                self.assertEqual('sc.outputOffsetY' in code, version >= 270000)
                self.assertEqual(code.count('@available'), 2 if version >= 270000 else 0)
                self.assertIn('if (nonzero) warn();', code)
                self.assertIn('sc.motionVectorScaleX', code)

    def test_guarded_callsite(self):
        with patch.dict(p.BLOBS,{p.REL:blob_id(FIXTURE)}):
            t=p.transform(FIXTURE).decode()
        self.assertIn('if (!fusion_gpu_bc_upload' + p.CALL[len('bc_soft_decode'):-2] +
                      ', pitch * rows, dpitch * drows) &&', t)
        self.assertIn(p.CALL[:-1] + ' != 0) goto fusion_upload_failed;', t)
        self.assertLess(t.index('stg.length < total'), t.index(p.KEEP_STAGING))
        self.assertIn('bc_soft_decode(bcs,s,row,w,h,dst,dpitch);',t)
        self.assertIn('DM_FUSION_GPU_ASTC',t);self.assertIn('fusion_nvn_bc7', t)
        self.assertIn('bc_soft_out_block', t)
        self.assertIn('4u * 1024u * 1024u', t)
        self.assertLess(t.index('[cmd waitUntilCompleted]'), t.index('cmd.status == MTLCommandBufferStatusCompleted'))
        self.assertLess(t.index('fusion_bc_completed(pending[slot])'), t.index('!fusion_bc_validate(flags'))
        self.assertLess(t.index('!fusion_bc_validate(flags'), t.index('publish(out, first, rows)'))
        self.assertIn('if (pending[slot]) [pending[slot] waitUntilCompleted]', t)
        self.assertIn('memcpy(dst + (first + y)', t)
        self.assertIn('(2*x+y+1)/3',t)
    def test_incomplete_upload_rolls_back_just_its_blits(self):
        with patch.dict(p.BLOBS, {p.REL: blob_id(FIXTURE)}):
            t = p.transform(FIXTURE).decode().split(p.ANCHOR)[1]
        self.assertNotIn('MDIE(', t)
        self.assertNotIn('break;', t)
        self.assertIn('fusion_upload_size(&total, row_bytes, row_count, z, layers)', t)
        self.assertIn('fusion_upload_size(&need, pitch, rows, z, 1)', t)
        self.assertLess(t.index('total <= g_dev.maxBufferLength'), t.index('newBufferWithLength:total'))
        self.assertLess(t.index('const int fusion_first_blit'), t.index('goto fusion_upload_failed;'))
        self.assertIn('if (off != total) goto fusion_upload_failed;', t)
        self.assertIn('fusion_upload_failed:\n    g_nup_blits = fusion_first_blit;\n'
                      '    free(raw);\n    free(part);\n    up_flush();', t)
        for anchor in (p.DESWIZZLE_FAILURE, p.RAW_SIZE, p.FINISH):
            altered = FIXTURE.replace(anchor.encode(), b'', 1)
            with patch.dict(p.BLOBS, {p.REL: blob_id(altered)}):
                self.assertRaises(BuildError, p.transform, altered)
    def test_migrate_only_exact_old_hook(self):
        import hashlib
        old = b'exact old fixture'
        with tempfile.TemporaryDirectory() as d, patch.dict(p.BLOBS, {p.REL: blob_id(FIXTURE)}), \
                patch('fusioncore.windows_build.status'), patch.object(p, 'LEGACY_SHA256', hashlib.sha256(old).hexdigest()), \
                patch.object(p.subprocess, 'run', return_value=SimpleNamespace(returncode=0, stdout=FIXTURE)):
            path = Path(d) / p.REL
            path.parent.mkdir(parents=True)
            path.write_bytes(old + b'changed')
            self.assertRaises(BuildError, p.install, d)
            self.assertEqual(path.read_bytes(), old + b'changed')
            path.write_bytes(old)
            p.install(d)
            self.assertEqual(path.read_bytes(), p.transform(FIXTURE))
            p.install(d, remove=True)
            self.assertEqual(path.read_bytes(), FIXTURE)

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
