"""Differential tests for the optional fast dispatch path."""
import ctypes, os, shutil, struct, subprocess, tempfile, unittest
from pathlib import Path
from fusioncore.aot import translate_region, REGION_SMOKE, KERNEL_SMOKE
from fusioncore.iosbuild import verify_arm64_object

RET=0xd65f03c0
def code(*w):return struct.pack('<'+'I'*len(w),*w)

class FastDispatchTests(unittest.TestCase):
    def test_source_retains_dispatch_entries(self):
        raw=code(0x91000400,0x91000400,RET)
        src=translate_region(raw,fast_dispatch=True)
        self.assertEqual(src.count('[[fallthrough]];'),2)
        self.assertIn('case 4:{if(!budget--)return 1;',src)
        self.assertNotIn('[[fallthrough]];',translate_region(raw))
        # A sparse range never falls through into its next nonadjacent case.
        sparse=translate_region(code(0xd503201f,0xffffffff,RET),
                                code_ranges=((0,4),(8,12)),fast_dispatch=True)
        self.assertNotIn('[[fallthrough]];',sparse)
    def test_execution_and_budget_equivalence(self):
        cc=shutil.which('clang++') or shutil.which('g++')
        if not cc or os.name=='nt':self.skipTest('Unix host compiler needed')
        fixtures=[
            (REGION_SMOKE,False,None),
            (KERNEL_SMOKE,True,None),
            (code(0xb4000040,0x91000400,RET),False,None),
            (code(0xaa1e03e2,0x94000003,0xaa0203fe,RET,0x91001c00,RET),False,None),
            (code(0xf9400000,RET),False,None),
            (code(0xd280003e,RET),False,None),
            (code(0xd503201f,0xffffffff,RET),False,((0,4),(8,12))),
            (code(0x14000000),False,None)]
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            for i,(raw,kernel,ranges) in enumerate(fixtures):
                funcs=[]
                for fast in (False,True):
                    p=root/f'{i}-{fast}.cpp';p.write_text(translate_region(raw,kernel=kernel,code_ranges=ranges,fast_dispatch=fast))
                    so=p.with_suffix('.so')
                    subprocess.run([cc,'-std=c++17','-Wall','-Wextra','-Werror','-O2','-shared','-fPIC',str(p),'-o',str(so)],check=True,capture_output=True,timeout=60)
                    f=ctypes.CDLL(str(so)).fusion_run
                    f.argtypes=[ctypes.c_uint64,ctypes.c_uint64,ctypes.POINTER(ctypes.c_uint64)]
                    f.restype=ctypes.c_int;funcs.append(f)
                for arg in (0,1,42,4088,4090,2**64-1):
                    for budget in range(41):
                        results=[]
                        for f in funcs:
                            out=ctypes.c_uint64(1234)
                            results.append((f(arg,budget,ctypes.byref(out)),out.value))
                        self.assertEqual(*results,msg=f'fixture={i}, arg={arg}, budget={budget}')
    def test_ios_object(self):
        cc=shutil.which('clang++')
        if not cc:self.skipTest('Clang needed')
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'fast.cpp';p.write_text(translate_region(REGION_SMOKE,fast_dispatch=True))
            obj=p.with_suffix('.o')
            subprocess.run([cc,'-target','arm64-apple-ios26.0','-ffreestanding','-std=c++17','-fno-exceptions','-fno-rtti','-O2','-c',str(p),'-o',str(obj)],check=True,capture_output=True,timeout=30)
            verify_arm64_object(obj)
