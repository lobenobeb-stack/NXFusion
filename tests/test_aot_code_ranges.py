import ctypes,hashlib,os,shutil,struct,subprocess,tempfile,unittest
from pathlib import Path
from fusioncore.a64 import TranslationError
from fusioncore.aot_code_ranges import code_offsets,check_dynamic_ranges
from fusioncore.aot_dynamic_next import discover,translate_dynamic
from fusioncore.aot_image import parse_nso
from tests.test_aot_dynamic_next import fixture

class RangeTests(unittest.TestCase):
    def test_dense(self):self.assertEqual(code_offsets(16),(0,4,8,12))
    def test_sparse(self):self.assertEqual(code_offsets(16,[(0,4),(8,16)]),(0,8,12))
    def test_invalid(self):
        for ranges in ([],[(4,8)],[(0,5)],[(0,20)],[(0,8),(4,12)],[(0,4),(0,4)],[(False,4)],[(0,0)],[(0,)],'all'):
            with self.subTest(ranges=ranges),self.assertRaises(TranslationError):code_offsets(16,ranges)
    def test_invalid_size(self):
        for n in (0,3,16388,True):
            with self.assertRaises(TranslationError):code_offsets(n)
    def test_dynamic_pointer(self):
        raw=fixture(True);m=discover('sdk',raw);i=parse_nso(raw,_allow_dynamic=True)
        self.assertEqual(check_dynamic_ranges(m,i,[(0,4),(8,12)]),(0,8))
        for ranges in (None,[(0,12)]):
            with self.assertRaises(TranslationError):check_dynamic_ranges(m,i,ranges)

# Modify the original fixture's entry from NOP to an unconditional branch that skips
# the inline pointer. Recompute its text digest; no commercial inputs are used.
def entry_fixture(word):
    raw=bytearray(fixture(True));off,_,size=struct.unpack_from('<III',raw,0x10)
    struct.pack_into('<I',raw,off,word)
    raw[0xa0:0xc0]=hashlib.sha256(raw[off:off+size]).digest()
    return bytes(raw)

class IntegratedTests(unittest.TestCase):
    def test_dispatch(self):
        source=translate_dynamic([('sdk',entry_fixture(0x14000002))],[[(0,4),(8,12)]])
        self.assertIn('case 4096:',source);self.assertIn('case 4104:',source);self.assertNotIn('case 4100:',source)
    def test_direct_branch_to_metadata_rejected(self):
        with self.assertRaises(TranslationError):translate_dynamic([('sdk',entry_fixture(0x14000001))],[[(0,4),(8,12)]])
    def test_execute_and_reject_fallthrough(self):
        cc=shutil.which('clang++') or shutil.which('g++')
        if not cc or os.name=='nt':self.skipTest('Unix host compiler required')
        for word,status in ((0x14000002,0),(0xd503201f,3)):
            source=translate_dynamic([('sdk',entry_fixture(word))],[[(0,4),(8,12)]])
            with tempfile.TemporaryDirectory() as d:
                p=Path(d)/'range.cpp';p.write_text(source);so=Path(d)/'range.so'
                subprocess.run([cc,'-std=c++17','-O2','-shared','-fPIC',str(p),'-o',str(so)],check=True,capture_output=True,timeout=120)
                f=ctypes.CDLL(str(so)).fusion_run;f.argtypes=[ctypes.c_uint64,ctypes.c_uint64,ctypes.POINTER(ctypes.c_uint64)];f.restype=ctypes.c_int
                out=ctypes.c_uint64(1234);self.assertEqual(f(42,100,ctypes.byref(out)),status);self.assertEqual(out.value,42 if status==0 else 1234)
if __name__=='__main__':unittest.main()
