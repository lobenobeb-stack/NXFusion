import ctypes, os, random, shutil, struct, subprocess, tempfile, unittest
from pathlib import Path
from fusioncore.aot_simd_next import emit_simd
from fusioncore.a64 import TranslationError

ROOT=Path(__file__).resolve().parents[1]
RET=0xd65f03c0

def compile_lib(source,root,cc):
    path=root/'simd.cpp';path.write_text(source);lib=root/'simd.so'
    subprocess.run([cc,'-std=c++17','-O2','-Wall','-Wextra','-Werror','-shared','-fPIC','-I',str(ROOT/'native'),str(path),'-o',str(lib)],check=True,capture_output=True,timeout=120)
    return ctypes.CDLL(str(lib))

class Decode(unittest.TestCase):
    def test_encodings(self):
        words=[0x1e270000,0x1e260000,0x9e670021,0x9e660021,0x1e204020,0x1e604020,0x1e20c020,0x1e614020,0x4e221c20,0x0ea21c20,0x6e221c20,0x4e228420,0x4ea28420,0x6ee28420,0x2e628420,0x3dc00420,0x3d800420,0xfd400420,0xbd000420,0x1e222820,0x1e223820,0x1e220820,0x1e221820,0x1e622820]
        for w in words:
            with self.subTest(word=hex(w)):self.assertIsNotNone(emit_simd(w))
        for w in [RET,0x1e202000,0x91000400,0x0e201c00|0x00400000]:
            self.assertIsNone(emit_simd(w))
        with self.assertRaises(TranslationError):emit_simd(0x0ee08400)

class Portable(unittest.TestCase):
    def test_runtime(self):
        if os.name=='nt':self.skipTest('Unix shared-library fixture')
        cc=shutil.which('clang++') or shutil.which('g++')
        if not cc:self.skipTest('C++ compiler required')
        with tempfile.TemporaryDirectory() as d:
            lib=compile_lib(r'''
#include "a64_simd_next.hpp"
extern "C" void lanes(const uint8_t* a,const uint8_t* b,uint8_t* out,unsigned size,unsigned lane,unsigned op,unsigned alias){
 fusion_simd::File f;f.load(0,a,16);f.load(1,b,16);f.integer(alias?0:2,0,1,size,lane,op);f.store(alias?0:2,out,16);
}
extern "C" int fp(uint64_t a,uint64_t b,unsigned n,unsigned op,uint64_t* out){
 fusion_simd::File f;f.scalar(0,n,a);f.scalar(1,n,b);if(!fusion_simd::floating(f,0,0,1,n,op))return 0;*out=f.get(0,n);return 1;
}
''',Path(d),cc)
            P=ctypes.POINTER(ctypes.c_uint8);lib.lanes.argtypes=[P,P,P]+[ctypes.c_uint]*4;lib.lanes.restype=None
            rng=random.Random(387);Buf=ctypes.c_uint8*16
            for size in (8,16):
                for lane in (1,2,4,8):
                    if lane==size==8:continue
                    for op in range(5):
                        for _ in range(80):
                            a=rng.randbytes(16);b=rng.randbytes(16);expected=bytearray(16)
                            for i in range(0,size,lane):
                                x=int.from_bytes(a[i:i+lane],'little');y=int.from_bytes(b[i:i+lane],'little')
                                z=(x&y,x|y,x^y,x+y,x-y)[op];expected[i:i+lane]=(z%(1<<(8*lane))).to_bytes(lane,'little')
                            out=Buf();lib.lanes(Buf.from_buffer_copy(a),Buf.from_buffer_copy(b),out,size,lane,op,rng.randrange(2));self.assertEqual(bytes(out),expected)
            lib.fp.argtypes=[ctypes.c_uint64,ctypes.c_uint64,ctypes.c_uint,ctypes.c_uint,ctypes.POINTER(ctypes.c_uint64)];lib.fp.restype=ctypes.c_int
            for n,fmt in [(4,'<f'),(8,'<d')]:
                def bits(x):return int.from_bytes(struct.pack(fmt,x),'little')
                for op in range(4):
                    for _ in range(250):
                        a=rng.randrange(-1000,1000)/8;b=(rng.randrange(1,1000))/8
                        expect=(a+b,a-b,a*b,a/b)[op];out=ctypes.c_uint64()
                        self.assertEqual(lib.fp(bits(a),bits(b),n,op,ctypes.byref(out)),1);self.assertEqual(out.value,bits(expect))
                for a,b,op in [(float('inf'),1,0),(float('nan'),1,0),(1,0,3)]:
                    out=ctypes.c_uint64(123);self.assertEqual(lib.fp(bits(a),bits(b),n,op,ctypes.byref(out)),0);self.assertEqual(out.value,123)
                out=ctypes.c_uint64(123);self.assertEqual(lib.fp(1,bits(1),n,0,ctypes.byref(out)),0)

class Integrated(unittest.TestCase):
    def run_code(self,words,arg,expected):
        if os.name=='nt':self.skipTest('Unix shared-library fixture')
        cc=shutil.which('clang++') or shutil.which('g++')
        if not cc:self.skipTest('C++ compiler required')
        from fusioncore.aot import translate_region
        raw=struct.pack('<'+'I'*len(words),*words)
        with tempfile.TemporaryDirectory() as d:
            lib=compile_lib(translate_region(raw),Path(d),cc);f=lib.fusion_run;f.argtypes=[ctypes.c_uint64,ctypes.c_uint64,ctypes.POINTER(ctypes.c_uint64)];f.restype=ctypes.c_int
            result=ctypes.c_uint64(1234);self.assertEqual((f(arg,100,ctypes.byref(result)),result.value),expected)
    def test_fadd(self):self.run_code((0x1e270000,0x1e270001,0x1e212800,0x1e260000,RET),0x3fc00000,(0,0x40400000))
    def test_fneg(self):self.run_code((0x9e670000,0x1e614000,0x9e660000,RET),0x3ff0000000000000,(0,0xbff0000000000000))
    def test_neon(self):self.run_code((0x9e670000,0x9e670001,0x4ee18400,0x9e660000,RET),0xffffffffffffffff,(0,0xfffffffffffffffe))
    def test_vector_memory(self):self.run_code((0xd10043ff,0x9e670000,0x3d8003e0,0x3dc003e1,0x9e660020,0x910043ff,RET),42,(0,42))
    def test_oob(self):self.run_code((0x3dc00000,RET),4090,(2,1234))
    def test_special(self):self.run_code((0x1e270000,0x1e270001,0x1e212800,0x1e260000,RET),0x7f800000,(6,1234))

if __name__=='__main__':unittest.main()
