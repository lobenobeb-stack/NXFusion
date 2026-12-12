import ctypes, os, random, shutil, struct, subprocess, tempfile, unittest
from pathlib import Path
from fusioncore.aot import translate_region
from fusioncore.aot_wide import emit_wide

MASK=(1<<64)-1
RET=0xd65f03c0
MOV_X1_X0=0xaa0003e1
MOV_X2_7=0xd28000e2

def signed(x,b):
    x&=(1<<b)-1
    return x-(1<<b) if x>>(b-1) else x

class WideAotTests(unittest.TestCase):
    def test_reserved_patterns(self):
        for w in (0x1bc17c00,0x9bc17c20|0x8000,0x9b017c00,0xfa410010,0xfa410400,0xda410000):
            self.assertIsNone(emit_wide(w),hex(w))
    def test_full_translation(self):
        cc=shutil.which('clang++') or shutil.which('g++')
        if not cc or os.name=='nt':self.skipTest('Unix C++ shared library fixture required')
        # Actual encodings checked with clang's AArch64 assembler and llvm-objdump.
        ops=[(0x9bc17c00,lambda a:(a*a)>>64),(0x9b417c00,lambda a:(signed(a,64)**2)>>64),
             (0x9ba10800,lambda a:7+(a&0xffffffff)**2),(0x9ba18800,lambda a:7-(a&0xffffffff)**2),
             (0x9b210800,lambda a:7+signed(a,32)**2),(0x9b218800,lambda a:7-signed(a,32)**2)]
        rng=random.Random(451);args=[0,1,7,MASK,1<<63,1<<31,0xffffffff,0x12345678abcdef01]+[rng.getrandbits(64) for _ in range(128)]
        # cmp x0,#0; ccmp x0,#7,#4,ne; cset x0,eq; ret
        programs=[([MOV_X1_X0,MOV_X2_7,w,RET],ref) for w,ref in ops]
        programs.append(([0xf100001f,0xfa471804,0x9a9f17e0,RET],lambda a:int(a in (0,7))))
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)
            for i,(words,ref) in enumerate(programs):
                src=p/f'{i}.cpp';lib=p/f'{i}.so'
                src.write_text(translate_region(struct.pack('<'+'I'*len(words),*words)),encoding='utf-8')
                subprocess.run([cc,'-std=c++17','-O2','-shared','-fPIC',str(src),'-o',str(lib)],check=True,capture_output=True,timeout=120)
                fn=ctypes.CDLL(str(lib)).fusion_run;fn.argtypes=[ctypes.c_uint64,ctypes.c_uint64,ctypes.POINTER(ctypes.c_uint64)];fn.restype=ctypes.c_int
                for a in args:
                    out=ctypes.c_uint64();self.assertEqual(fn(a,100,ctypes.byref(out)),0);self.assertEqual(out.value,ref(a)&MASK,(i,a))

if __name__=='__main__':unittest.main()
