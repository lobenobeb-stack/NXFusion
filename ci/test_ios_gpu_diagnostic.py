import plistlib
import tempfile
import unittest
from pathlib import Path
import zipfile
from ci.ios_gpu_diagnostic import pack

class PackTests(unittest.TestCase):
    def setUp(self):
        self.t=tempfile.TemporaryDirectory(); self.addCleanup(self.t.cleanup)
        self.root=Path(self.t.name);self.app=self.root/'FusionGPU.app';self.app.mkdir()
        (self.app/'FusionGPU').write_bytes(b'synthetic executable')
        (self.app/'astc_fast.metal').write_text('synthetic shader')
    def test_pack(self):
        dest=self.root/'test.ipa';pack(self.app,dest,'a'*40)
        with zipfile.ZipFile(dest) as z:
            self.assertIsNone(z.testzip());self.assertEqual(len(z.namelist()),3)
            p=plistlib.loads(z.read('Payload/FusionGPU.app/Info.plist'))
            self.assertTrue(p['UIFileSharingEnabled']);self.assertEqual(p['FusionSourceCommit'],'a'*40)
            self.assertEqual(z.getinfo('Payload/FusionGPU.app/FusionGPU').external_attr>>16,0o100755)
    def test_wrong_commit(self):
        with self.assertRaises(ValueError):pack(self.app,self.root/'test.ipa','bad')
    def test_missing_shader(self):
        (self.app/'astc_fast.metal').unlink()
        with self.assertRaises(ValueError):pack(self.app,self.root/'test.ipa','a'*40)
    def test_no_overwrite(self):
        dest=self.root/'test.ipa';dest.write_bytes(b'old')
        with self.assertRaises(FileExistsError):pack(self.app,dest,'a'*40)
        self.assertEqual(dest.read_bytes(),b'old')
    def test_symlink(self):
        p=self.app/'astc_fast.metal';p.unlink();p.symlink_to(self.app/'FusionGPU')
        with self.assertRaises(ValueError):pack(self.app,self.root/'test.ipa','a'*40)
