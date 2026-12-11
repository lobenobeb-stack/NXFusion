import unittest, struct, subprocess, tempfile, shutil, ctypes, os
from pathlib import Path
from fusioncore.aot import translate_region, KERNEL_SMOKE, TranslationError
from fusioncore.iosbuild import verify_arm64_object

def code(*w):return struct.pack('<'+'I'*len(w),*w)
RET=0xd65f03c0
class KernelTests(unittest.TestCase):
    def execute(self,raw,arg=39,budget=1000,kernel=True):
        cc=shutil.which('clang++') or shutil.which('g++')
        if not cc or os.name=='nt':self.skipTest('Unix host C++ test required')
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'a.cpp';p.write_text(translate_region(raw,kernel=kernel));lib=Path(d)/'a.so'
            subprocess.run([cc,'-std=c++17','-Wall','-Wextra','-Werror','-O2','-shared','-fPIC',str(p),'-o',str(lib)],check=True,capture_output=True,timeout=30)
            f=ctypes.CDLL(str(lib)).fusion_run;f.argtypes=[ctypes.c_uint64,ctypes.c_uint64,ctypes.POINTER(ctypes.c_uint64)];f.restype=ctypes.c_int
            out=ctypes.c_uint64(9999);status=f(arg,budget,ctypes.byref(out));return status,out.value
    def test_event_sequence(self):self.assertEqual(self.execute(KERNEL_SMOKE),(0,42))
    def test_event_budget(self):self.assertEqual(self.execute(KERNEL_SMOKE,budget=2),(1,9999))
    def test_unsupported_svc(self):
        with self.assertRaises(TranslationError):translate_region(code(0xd4000021,RET),kernel=True)
        with self.assertRaises(TranslationError):translate_region(KERNEL_SMOKE)
    def test_nonzero_wait(self):self.assertEqual(self.execute(code(0xd2800023,0xd4000301,RET)),(5,9999))
    def test_invalid_close(self):self.assertEqual(self.execute(code(0xd40002c1,RET)),(0,0xe401))
    def test_adr_indirect_branch(self):self.assertEqual(self.execute(code(0x10000062,0xd61f0040,0xd2800000,RET),kernel=False),(0,39))
    def test_logical_flags(self):self.assertEqual(self.execute(code(0xea00001f,0x54000040,0x91000400,RET),arg=0,kernel=False),(0,0))
    def test_kernel_ios_object(self):
        cc=shutil.which('clang++')
        if not cc:self.skipTest('Clang unavailable')
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'a.cpp';p.write_text(translate_region(KERNEL_SMOKE,kernel=True));obj=Path(d)/'a.o'
            subprocess.run([cc,'-target','arm64-apple-ios26.0','-ffreestanding','-std=c++17','-fno-exceptions','-fno-rtti','-O2','-c',str(p),'-o',str(obj)],check=True,capture_output=True,timeout=30);verify_arm64_object(obj)
