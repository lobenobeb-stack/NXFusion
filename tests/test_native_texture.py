"""Cross-language regression tests; set FUSION_TEXTURE_EXE to a compiled helper."""
import os, random, subprocess, unittest
from pathlib import Path
from fusioncore.texture import decode, decode_native, FORMATS
EXE=os.environ.get('FUSION_TEXTURE_EXE')
@unittest.skipUnless(EXE and Path(EXE).is_file(),'Compile native helper and set FUSION_TEXTURE_EXE')
class NativeTexture(unittest.TestCase):
    def compare(self,fmt):
        rng=random.Random(48)
        for w,h in [(1,1),(4,4),(5,7),(11,3),(16,16),(32,20)]:
            for _ in range(5):
                data=bytes(rng.randrange(256) for _ in range(((w+3)//4)*((h+3)//4)*FORMATS[fmt]))
                self.assertEqual(decode_native(data,w,h,fmt,EXE),decode(data,w,h,fmt))
    def test_bc1(self):self.compare('bc1')
    def test_bc2(self):self.compare('bc2')
    def test_bc3(self):self.compare('bc3')
    def test_bc4(self):self.compare('bc4')
    def test_bc5(self):self.compare('bc5')
    def test_bad_sizes(self):
        for data in (b'',b'\0'*7,b'\0'*9):
            r=subprocess.run([EXE,'bc1','4','4'],input=data,capture_output=True)
            self.assertNotEqual(r.returncode,0);self.assertEqual(r.stdout,b'')
    def test_bad_dimensions_and_format(self):
        for args in [('bc7','4','4'),('bc1','0','4'),('bc1','4294967296','4'),('bc1','8192','8192'),('bc1','4x','4')]:
            r=subprocess.run([EXE,*args],input=b'',capture_output=True)
            self.assertNotEqual(r.returncode,0);self.assertEqual(r.stdout,b'')
    def test_adapter_rejects_bad_length(self):
        with self.assertRaises(ValueError):decode_native(b'\0'*9,4,4,'bc1',EXE)
