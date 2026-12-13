import errno
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from fusioncore import mac_reliability as r

class MacReliabilityTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory(); self.addCleanup(t.cleanup)
        self.root=Path(t.name); self.identity='a'*64; self.logs=[]
    def begin(self): return r.begin_cache(self.root,self.identity,self.logs.append)
    def test_first_build(self):
        p=self.begin(); self.assertTrue(p.is_dir()); self.assertFalse((p/r.MARKER).exists())
    def test_failed_cache_is_preserved_and_not_reused(self):
        p=self.begin(); (p/'partial').write_text('partial')
        self.assertEqual(self.begin(),p); self.assertFalse((p/'partial').exists())
        old=list(self.root.glob('*.incomplete-*')); self.assertEqual(len(old),1)
        self.assertEqual((old[0]/'partial').read_text(),'partial')
    def test_success_cache_reused_but_invalidated_before_compile(self):
        p=self.begin(); (p/'good').touch(); r.finish_cache(p,self.identity)
        self.assertEqual(self.begin(),p); self.assertTrue((p/'good').exists()); self.assertFalse((p/r.MARKER).exists())
    def test_artifact_integrity(self):
        for mutation in ('edit','remove','inject'):
            p=self.begin()
            artifact=p/'shader.metallib'
            artifact.write_bytes(b'1234')
            manifest=r.finish_cache(p,self.identity,self.logs.append)
            self.assertEqual((manifest['file_count'],manifest['bytes']),(1,4))
            if mutation=='edit':artifact.write_bytes(b'4321')
            elif mutation=='remove':artifact.unlink()
            else:(p/'untracked').touch()
            before=len(list(self.root.glob('*.incomplete-*')))
            self.assertEqual(list(self.begin().iterdir()),[])
            self.assertEqual(len(list(self.root.glob('*.incomplete-*'))),before+1)

    def test_legacy_marker_is_insufficient(self):
        p=self.begin()
        r._atomic_json(p/r.MARKER,dict(identity=self.identity,validated=True))
        (p/'tampered').touch()
        self.assertFalse((self.begin()/'tampered').exists())

    def test_corrupt_marker_not_reused(self):
        p=self.begin(); (p/r.MARKER).write_text('{bad json'); (p/'bad').touch()
        self.begin(); self.assertFalse((p/'bad').exists())
    def test_wrong_identity_rejected(self):
        with self.assertRaises(ValueError): r.begin_cache(self.root,'../bad')
    def test_symlink_rejected(self):
        target=self.root/'target';target.mkdir()
        try: (self.root/self.identity).symlink_to(target,target_is_directory=True)
        except OSError: self.skipTest('symlink unavailable')
        with self.assertRaises(ValueError): self.begin()
    def test_low_storage(self):
        with self.assertRaises(OSError) as e:r.storage_check(self.root,1,self.logs.append,disk_usage=lambda _:SimpleNamespace(free=0))
        self.assertEqual(e.exception.errno,errno.ENOSPC)
    def test_advisory_not_hard_limit(self):
        result=r.storage_check(self.root,20*r.GIB,self.logs.append,disk_usage=lambda _:SimpleNamespace(free=2*r.GIB))
        self.assertEqual(result['advisory_bytes'],30*r.GIB);self.assertTrue(any('[Warning]' in l for l in self.logs))
    def test_redacted_report(self):
        key=self.root/'private.keys';d=r.failure_report({},RuntimeError(f'failed {key}'),'compile',time.monotonic(),key)
        self.assertEqual(d['status'],'failed');self.assertEqual(d['failure_kind'],'compiler_or_runtime');self.assertNotIn(str(key),d['error'])
    def test_memory_kind(self):self.assertEqual(r.failure_kind(RuntimeError('out of memory'),'compile'),'memory')
    def test_disk_kind(self):self.assertEqual(r.failure_kind(OSError(errno.ENOSPC,'full'),'compile'),'storage')
    def test_toolchain_kind(self):self.assertEqual(r.failure_kind(RuntimeError('SDK missing'),'toolchain'),'toolchain')

if __name__=='__main__':unittest.main()
