import ctypes,os,shutil,struct,subprocess,tempfile,unittest
from pathlib import Path
from fusioncore.a64 import translate_leaf,TranslationError

class Arithmetic(unittest.TestCase):
    def test_native_arithmetic(self):
        cc=shutil.which('clang') or shutil.which('gcc')
        if not cc or os.name=='nt':self.skipTest('POSIX compiler needed')
        mask=(1<<64)-1
        # Independent machine-code fixtures: madd x0,x0,x0,x0; msub; mul; udiv; 32-bit variants.
        cases=[(0x9b000000,lambda n:(n+n*n)&mask),(0x9b008000,lambda n:(n-n*n)&mask),
               (0x9b007c00,lambda n:n*n&mask),(0x9ac00800,lambda n:int(bool(n))),
               (0x1b000000,lambda n:(n+n*n)&0xffffffff),(0x1ac00800,lambda n:int(bool(n&0xffffffff))),
               (0x9adf0800,lambda n:0)] # udiv x0,x0,xzr
        with tempfile.TemporaryDirectory() as d:
            for i,(word,expected) in enumerate(cases):
                c=Path(d)/f'f{i}.c';lib=Path(d)/f'f{i}.so'
                c.write_text(translate_leaf(struct.pack('<II',word,0xd65f03c0)))
                subprocess.run([cc,'-shared','-fPIC','-O2','-Wall','-Wextra','-Werror',str(c),'-o',str(lib)],check=True)
                f=ctypes.CDLL(str(lib)).fusion_leaf;f.argtypes=[ctypes.c_uint64];f.restype=ctypes.c_uint64
                for n in (0,1,3,0xffffffff,2**32,2**63,mask):self.assertEqual(f(n),expected(n),(hex(word),n))
    def test_reject_unsupported_division(self):
        with self.assertRaises(TranslationError):translate_leaf(struct.pack('<II',0x9ac00c00,0xd65f03c0)) # SDIV
