import ctypes,os,shutil,struct,subprocess,tempfile,unittest
from pathlib import Path
from fusioncore.a64 import translate_leaf,TranslationError
class ShiftedTests(unittest.TestCase):
    def test_ops(self):
        cc=shutil.which('clang') or shutil.which('gcc')
        if not cc or os.name=='nt':self.skipTest('POSIX compiler needed')
        # Build C from original instruction fixtures, compare unsigned arithmetic.
        cases=[(0x8b000400,lambda n:(n+(n<<1))&((1<<64)-1)), # add x0,x0,x0,lsl #1
               (0xca400400,lambda n:n^(n>>1)), # eor x0,x0,x0,lsr #1
               (0xaa800400,lambda n:n|(((n if n<2**63 else n-2**64)>>1)&(2**64-1))), # orr x0,x0,x0,asr #1
               (0x2ac00400,lambda n:(n&0xffffffff)|(((n&0xffffffff)>>1)|((n&1)<<31)))] # orr w0,w0,w0,ror #1
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)
            for i,(word,expect) in enumerate(cases):
                c=p/f'f{i}.c';lib=p/f'f{i}.so';c.write_text(translate_leaf(struct.pack('<II',word,0xd65f03c0)))
                subprocess.run([cc,'-shared','-fPIC','-O2',str(c),'-o',str(lib)],check=True)
                f=ctypes.CDLL(str(lib)).fusion_leaf;f.argtypes=[ctypes.c_uint64];f.restype=ctypes.c_uint64
                for n in (0,1,9,2**31,2**63,2**64-1):self.assertEqual(f(n),expect(n),(hex(word),n))
    def test_reject_invalid(self):
        for word in (0x2a008000,0x8bc00000,0xab000000):
            with self.assertRaises(TranslationError):translate_leaf(struct.pack('<II',word,0xd65f03c0))
