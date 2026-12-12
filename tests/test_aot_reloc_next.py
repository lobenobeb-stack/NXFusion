import struct
import unittest
from fusioncore.a64 import TranslationError
from fusioncore.aot_image import parse_nso
from fusioncore.aot_reloc import relocate, translate_relocated_nso, RELA, ABS64, GLOB_DAT, JUMP_SLOT, RELATIVE
from tests.test_aot_image_next import fixture, RET


def record(offset=8192, typ=RELATIVE, sym=0, addend=4096):
    return RELA.pack(offset, (sym << 32) | typ, addend)


class RelocationTests(unittest.TestCase):
    def setUp(self): self.image = parse_nso(fixture())
    def value(self, image, at=0): return struct.unpack_from('<Q', image.segments[2].data, at)[0]
    def test_relative(self):
        r=relocate(self.image,record());self.assertEqual(self.value(r),8192);self.assertEqual(self.image.segments[2].data,b'\x11'*8)
    def test_bss(self):
        r=relocate(self.image,record(offset=8200,addend=0));self.assertEqual(self.value(r,8),4096);self.assertEqual(r.segments[2].size,16);self.assertEqual(r.segments[2].bss,0)
    def test_symbol_types(self):
        for t in (ABS64,GLOB_DAT,JUMP_SLOT):
            with self.subTest(t=t):self.assertEqual(self.value(relocate(self.image,record(typ=t,sym=1,addend=4),{1:0})),4100)
    def test_empty(self): self.assertIs(relocate(self.image,b''),self.image)
    def test_two(self):
        r=relocate(self.image,record()+record(offset=8200,addend=0));self.assertEqual((self.value(r),self.value(r,8)),(8192,4096))
    def test_invalid(self):
        for rec in (b'x',record()*1025,record(offset=0),record(offset=4096),record(offset=8193),record(offset=8208),record(typ=999),record(sym=1),record(typ=ABS64,sym=3),record(addend=-4097),record(addend=32768),record()*2,record(typ=JUMP_SLOT,sym=1,addend=1),record(typ=JUMP_SLOT,sym=2,addend=0)):
            with self.subTest(rec=rec[:24]),self.assertRaises(TranslationError):relocate(self.image,rec,{1:0,2:4096})
    def test_invalid_symbol(self):
        for sym in ({0:0},{1:-1},{True:0},{1:32768},{1:'bad'},{1:True},[]):
            with self.subTest(sym=sym),self.assertRaises(TranslationError):relocate(self.image,b'',sym)
    def test_failed_second_record_leaves_input_unchanged(self):
        before=self.image.segments[2].data
        with self.assertRaises(TranslationError):relocate(self.image,record()+record(offset=0))
        self.assertEqual(self.image.segments[2].data,before)

class RelocatedTranslationTests(unittest.TestCase):
    def test_generated_relocated_image(self):
        # ADRP x1, data; LDR x1,[x1]; LDR x0,[x1]; RET
        import ctypes, os, shutil, subprocess, tempfile
        from pathlib import Path
        cc=shutil.which('clang++') or shutil.which('g++')
        if not cc or os.name=='nt': self.skipTest('Unix host C++ compiler required')
        code=translate_relocated_nso(fixture((0xd0000001,0xf9400021,0xf9400020,RET)),record())
        with tempfile.TemporaryDirectory() as d:
            src=Path(d)/'r.cpp';src.write_text(code);lib=Path(d)/'r.so'
            subprocess.run([cc,'-std=c++17','-O2','-Wall','-Wextra','-Werror','-shared','-fPIC',str(src),'-o',str(lib)],check=True,timeout=120,capture_output=True)
            f=ctypes.CDLL(str(lib)).fusion_run;f.argtypes=[ctypes.c_uint64,ctypes.c_uint64,ctypes.POINTER(ctypes.c_uint64)];f.restype=ctypes.c_int
            value=ctypes.c_uint64(1234);self.assertEqual(f(0,100,ctypes.byref(value)),0);self.assertEqual(value.value,42)
