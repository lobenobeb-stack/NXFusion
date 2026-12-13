import ctypes, os, shutil, struct, subprocess, tempfile, unittest
from pathlib import Path
from fusioncore.a64 import TranslationError
from fusioncore.aot import translate_region, REGION_SMOKE
from fusioncore.aot_code_ranges import reachable_ranges
from fusioncore.aot_dynamic_next import translate_dynamic_reachable
from tests.test_aot_code_ranges import entry_fixture

def words(*v):return struct.pack('<'+'I'*len(v),*v)

class Reachable(unittest.TestCase):
    def test_skips_unreachable_data(self):
        code=words(0x14000002,0xffffffff,0x91000400,0xd65f03c0)
        self.assertEqual(reachable_ranges(code),((0,4),(8,16)))
        out=translate_region(code,code_ranges=reachable_ranges(code))
        # Match generated guest dispatch cases, not the helper runtime's switches.
        import re
        self.assertEqual([int(pc) for pc in re.findall(r'^case (\d+):\{',out,re.M)], [0,8,12])
        with self.assertRaises(TranslationError):translate_region(code)
    def test_branches_and_call_continuation(self):
        # BL to byte 12; caller's RET and callee's RET must be included.
        code=words(0x94000003,0xd65f03c0,0xffffffff,0xd65f03c0)
        self.assertEqual(reachable_ranges(code),((0,8),(12,16)))
        for cond in (0x54000040,0x34000040,0x36000040):
            self.assertEqual(reachable_ranges(words(cond,0xd65f03c0,0xd65f03c0)),((0,12),))
        self.assertEqual(reachable_ranges(REGION_SMOKE),((0,len(REGION_SMOKE)),))
        self.assertEqual(reachable_ranges(words(0x14000000)),((0,4),))
    def test_indirect_outside_metadata_and_unsupported(self):
        for code in (words(0xd61f0000),words(0xd63f0000,0xd65f03c0),
                     words(0x14000002),words(0xd503201f),words(0x17ffffff)):
            with self.subTest(code=code),self.assertRaises(TranslationError):reachable_ranges(code)
        with self.assertRaisesRegex(TranslationError,'metadata'):
            reachable_ranges(words(0x14000001,0xd65f03c0),forbidden=((4,8),))
        code=words(0xffffffff,0xd65f03c0)
        with self.assertRaises(TranslationError):translate_region(code,code_ranges=reachable_ranges(code))
    def test_exit_svc(self):
        self.assertEqual(reachable_ranges(words(0xd40000e1),kernel=True),((0,4),))
        with self.assertRaises(TranslationError):reachable_ranges(words(0xd40000e1))
    def test_dynamic_entry_auto(self):
        source=translate_dynamic_reachable('sdk',entry_fixture(0x14000002))
        self.assertIn('case 4096:',source)
        self.assertIn('case 4104:',source)
        self.assertNotIn('case 4100:',source)
        for w in (0x14000001,0xd503201f):
            with self.assertRaisesRegex(TranslationError,'metadata'):
                translate_dynamic_reachable('sdk',entry_fixture(w))
    def test_execute_generated_cpp(self):
        cc=shutil.which('clang++') or shutil.which('g++')
        if not cc or os.name=='nt':self.skipTest('Unix compiler required')
        code=words(0x14000002,0xffffffff,0x91000400,0xd65f03c0)
        for src,arg,expected in [
            (translate_region(code,code_ranges=reachable_ranges(code)),41,42),
            (translate_dynamic_reachable('sdk',entry_fixture(0x14000002)),42,42),
            (translate_dynamic_reachable('sdk',entry_fixture(0x14000002),fast_dispatch=True),42,42)]:
            with tempfile.TemporaryDirectory() as d:
                p=Path(d)/'fixture.cpp';p.write_text(src)
                so=Path(d)/'fixture.so'
                subprocess.run([cc,'-std=c++17','-O2','-shared','-fPIC',str(p),'-o',str(so)],check=True,capture_output=True,timeout=120)
                f=ctypes.CDLL(str(so)).fusion_run
                f.argtypes=[ctypes.c_uint64,ctypes.c_uint64,ctypes.POINTER(ctypes.c_uint64)]
                f.restype=ctypes.c_int
                out=ctypes.c_uint64(0)
                self.assertEqual(f(arg,100,ctypes.byref(out)),0)
                self.assertEqual(out.value,expected)
