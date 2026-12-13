"""Original SIMD memory fixtures: decode, execute, reject partial transfers."""
import ctypes, os, shutil, struct, subprocess, tempfile, unittest
from pathlib import Path
from fusioncore.aot import translate_region, TranslationError
from fusioncore.aot_simd_next import emit_simd
from fusioncore.aot_image import translate_nso, parse_nso, emit_pc_relative
from tests.test_aot_image_next import fixture

RET=0xd65f03c0
def words(*v):return struct.pack('<'+'I'*len(v),*v)

class VectorMemory(unittest.TestCase):
    def test_known_encodings(self):
        for word in (0xadbf07e0,0xacc10fe2,0x6dbf07e0,0x6cc10fe2,
                     0x2dbe07e0,0x2cc20fe2,0x3c9f0000,0x3cdf0001,
                     0xfc1f0fe0,0xfc4107e1,0x3d000420,0x3d400421,
                     0x7d000420,0x7d400421,0x3ce27801):
            self.assertIsNotNone(emit_simd(word),hex(word))
        for word in (0xedbf07e0,0xacc10be2,0x2c0007e0,0x7d800420,0x3ce20801):
            with self.subTest(word=hex(word)),self.assertRaises(TranslationError):emit_simd(word)
    def test_literal_bounds(self):
        image=parse_nso(fixture(rodata=struct.pack('<QQ',42,43)))
        for word in (0x1c008000,0x5c008000,0x9c008000):
            self.assertIn('s.vec.load(0,s.mem+8192,',emit_pc_relative(word,4096,image))
        for word in (0xdc008000,0x9c008020,0x9c7fffe0):
            with self.assertRaises(TranslationError):emit_pc_relative(word,4096,image)
    def test_generated_cpp(self):
        cc=shutil.which('clang++') or shutil.which('g++')
        if not cc or os.name=='nt':self.skipTest('Unix C++ compiler required')
        # FMOV D0,X0; STP Q0,Q1,[SP,#-32]!; LDP Q2,Q3,[SP],#32;
        # FMOV X0,D2; RET. Same shape for D and S pairs.
        cases=[
            (words(0x9e670000,0xadbf07e0,0xacc10fe2,0x9e660040,RET),42,42),
            (words(0x9e670000,0x6dbf07e0,0x6cc10fe2,0x9e660040,RET),99,99),
            (words(0x1e270000,0x2dbe07e0,0x2cc20fe2,0x1e260040,RET),0xabcdef12,0xabcdef12),
            (words(0x9e670000,0xfc1f0fe0,0xfc4107e1,0x9e660020,RET),77,77)]
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)
            for fast in (False,True):
                for n,(raw,arg,expected) in enumerate(cases):
                    self.run_source(cc,p,f'{fast}-{n}',translate_region(raw,fast_dispatch=fast),arg,(0,expected))
            source=translate_nso(fixture((0x9c008000,0x9e660000,RET),rodata=struct.pack('<QQ',91,92)))
            self.run_source(cc,p,'literal',source,0,(0,91))
            # Direct State assertions also cover atomic rejection, complete
            # cross-page validation, writeback and register zero-extension.
            src=translate_region(words(RET),paged_memory=True)+r'''
int main(){
    State s;
    s.r[1]=4096; s.vec.scalar(0,8,42); s.vec.scalar(1,8,99);
    if(s.vector_mem(0,1,1,0,16,2,false,true))return 1;
    s.r[1]=32752;
    if(s.vector_mem(0,1,1,0,16,3,false,true)||s.r[1]!=32752||s.mem[32752]!=0)return 2;
    if(s.vector_mem(0,1,1,0,16,3,true,true)||s.vec.get(0,8)!=42||s.vec.get(1,8)!=99)return 3;
    s.r[1]=8192; s.r[2]=2;
    if(!s.vector_index(0,1,2,3,4,16,false)||s.mem[8224]!=42)return 4;
    s.vec.v[3].b[15]=255;
    if(!s.vector_index(3,1,2,3,4,4,true)||s.vec.get(3,8)!=42||s.vec.v[3].b[15]!=0)return 5;
    s.r[1]=8224;s.r[2]=UINT64_MAX;
    if(!s.vector_index(0,1,2,7,4,16,true)||s.vec.get(0,8)!=0)return 6;
    if(s.vector_mem(0,1,31,-1,16,3,true,true)||s.sp!=65536)return 7;
    return 0;
}
'''
            cpp=p/'state.cpp';cpp.write_text(src);exe=p/'state'
            subprocess.run([cc,'-std=c++17','-O2','-Wall','-Wextra','-Werror',str(cpp),'-o',str(exe)],check=True,capture_output=True,timeout=60)
            subprocess.run([str(exe)],check=True,timeout=5)
    def run_source(self,cc,p,name,src,arg,expected):
        cpp=p/(name+'.cpp');cpp.write_text(src);so=p/(name+'.so')
        subprocess.run([cc,'-std=c++17','-O2','-Wall','-Wextra','-Werror','-shared','-fPIC',str(cpp),'-o',str(so)],check=True,capture_output=True,timeout=60)
        f=ctypes.CDLL(str(so)).fusion_run
        f.argtypes=[ctypes.c_uint64,ctypes.c_uint64,ctypes.POINTER(ctypes.c_uint64)];f.restype=ctypes.c_int
        out=ctypes.c_uint64(1234);self.assertEqual((f(arg,100,ctypes.byref(out)),out.value),expected)
