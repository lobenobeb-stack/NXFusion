import ctypes,os,shutil,struct,subprocess,tempfile,unittest
from pathlib import Path
from fusioncore.aot import translate_region,REGION_SMOKE,TranslationError
from fusioncore.iosbuild import verify_arm64_object

RET=0xd65f03c0

def code(*words):return struct.pack('<'+'I'*len(words),*words)

class RegionCompilerTests(unittest.TestCase):
    def setUp(self):
        self.cc=shutil.which('clang++') or shutil.which('g++')
        self.d=tempfile.TemporaryDirectory();self.addCleanup(self.d.cleanup);self.root=Path(self.d.name);self.i=0
    def compile(self,raw):
        if not self.cc or os.name=='nt':self.skipTest('Host C++ shared-library test needs a supported Unix C++ compiler')
        self.i+=1;p=self.root/f'{self.i}.cpp';p.write_text(translate_region(raw));lib=self.root/f'{self.i}.so'
        subprocess.run([self.cc,'-std=c++17','-Wall','-Wextra','-Werror','-O2','-shared','-fPIC',str(p),'-o',str(lib)],check=True,capture_output=True,timeout=30)
        f=ctypes.CDLL(str(lib)).fusion_run;f.argtypes=[ctypes.c_uint64,ctypes.c_uint64,ctypes.POINTER(ctypes.c_uint64)];f.restype=ctypes.c_int
        def run(arg,budget=1000):
            out=ctypes.c_uint64(1234);status=f(arg,budget,ctypes.byref(out));return status,out.value
        return run
    def test_loop_stack_wrap(self):
        f=self.compile(REGION_SMOKE)
        for n in [0,39,100,(1<<64)-1,(1<<64)-3]:self.assertEqual(f(n),(0,(n+3)&((1<<64)-1)))
        self.assertEqual(f(39,2),(1,1234))
    def test_zero_branch(self):
        # cbz x0, +8; add x0,x0,#1; ret
        f=self.compile(code(0xb4000040,0x91000400,RET));self.assertEqual(f(0),(0,0));self.assertEqual(f(7),(0,8))
    def test_bit_branch(self):
        # tbnz x0,#0,+8; add x0,x0,#1; ret
        f=self.compile(code(0x37000040,0x91000400,RET));self.assertEqual(f(4),(0,5));self.assertEqual(f(7),(0,7))
    def test_signed_flags(self):
        # cmp x0,#1; b.lt +8; add x0,x0,#1; ret
        f=self.compile(code(0xf100041f,0x5400004b,0x91000400,RET))
        self.assertEqual(f(0),(0,0));self.assertEqual(f(1),(0,2));self.assertEqual(f(1<<63),(0,1<<63))
    def test_32bit_flags(self):
        # adds w0,w0,#1; b.cs +8; add w0,w0,#1; ret
        f=self.compile(code(0x31000400,0x54000042,0x11000400,RET))
        self.assertEqual(f(0xffffffff),(0,0));self.assertEqual(f(1<<32),(0,2))
    def test_internal_call(self):
        # save x30 to x2; bl +12; restore x30; ret; add x0,x0,#7; ret
        f=self.compile(code(0xaa1e03e2,0x94000003,0xaa0203fe,RET,0x91001c00,RET));self.assertEqual(f(35),(0,42))
    def test_memory_oob(self):
        # ldr x0,[x0]; ret. No host memory is exposed.
        f=self.compile(code(0xf9400000,RET));self.assertEqual(f(4090),(2,1234));self.assertEqual(f((1<<64)-1),(2,1234));self.assertEqual(f(4088),(0,0))
    def test_byte_roundtrip(self):
        # movz x1,#0; strb w0,[x1]; ldrb w0,[x1]; ret
        f=self.compile(code(0xd2800001,0x39000020,0x39400020,RET));self.assertEqual(f(0x12345678),(0,0x78))
    def test_invalid_pc(self):
        f=self.compile(code(0xd280003e,RET));self.assertEqual(f(0),(3,1234))
    def test_misaligned_sp(self):
        f=self.compile(code(0xd10007ff,0xf90003e0,RET));self.assertEqual(f(0),(2,1234))
    def test_reject_unsupported(self):
        for raw in [b'',b'x',code(0x14000001),code(0xd4000001,RET),code(0x1e202000,RET),code(0xf9800000,RET)]:
            with self.subTest(raw=raw),self.assertRaises(TranslationError):translate_region(raw)
    def test_pair_stack_64(self):
        f=self.compile(code(0xd28000e1,0xa9bf07e0,0xa8c103e1,RET));self.assertEqual(f(123),(0,7))
    def test_pair_stack_32(self):
        f=self.compile(code(0xd28000e1,0x29be07e0,0x28c203e1,RET));self.assertEqual(f(123),(0,7))
    def test_pair_oob(self):
        f=self.compile(code(0xa90007e0,RET));self.assertEqual(f(0),(2,1234))
    def test_conditional_select(self):
        f=self.compile(code(0xd28000e1,0xf100001f,0x9a811000,RET));self.assertEqual(f(0),(0,7));self.assertEqual(f(13),(0,13))
    def test_native_ios_object(self):
        cc=shutil.which('clang++')
        if not cc:self.skipTest('Clang not installed')
        p=self.root/'aot.cpp';p.write_text(translate_region(REGION_SMOKE));obj=self.root/'aot.o'
        subprocess.run([cc,'-target','arm64-apple-ios26.0','-ffreestanding','-std=c++17','-fno-exceptions','-fno-rtti','-O2','-c',str(p),'-o',str(obj)],check=True,capture_output=True,timeout=30);verify_arm64_object(obj)
