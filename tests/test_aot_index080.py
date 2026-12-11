"""Integer register-offset loads/stores; generated instructions, not game code."""
import os, shutil, struct, subprocess, tempfile, unittest
from pathlib import Path
from fusioncore.aot import translate_region, TranslationError
RET=0xd65f03c0
def op(size,opc,rn,rt,rm,option=3,scale=False):
    return 0x38200800|(size<<30)|(opc<<22)|(rm<<16)|(option<<13)|(int(scale)<<12)|(rn<<5)|rt
def mov(r,v):return 0xd2800000|(v<<5)|r
def region(*words):return struct.pack('<'+'I'*len(words),*words)
class IndexedDecoderTests(unittest.TestCase):
    def test_indexed(self):
        self.assertIn('s.indexed(0,1,2,3,3,8,0)',translate_region(region(op(3,0,1,0,2,3,True),RET)))
        self.assertIn('s.indexed(0,1,2,6,0,1,2)',translate_region(region(op(0,2,1,0,2,6),RET)))
    def test_reserved(self):
        for w in (op(3,2,1,0,2),op(2,3,1,0,2),op(3,0,1,0,2,0),op(3,0,1,0,2,5)):
            with self.subTest(word=hex(w)),self.assertRaises(TranslationError):translate_region(region(w,RET))
class IndexedExecutionTests(unittest.TestCase):
    def execute(self, words, arg=123, status=0, value=123, paged=False):
        cc=shutil.which('clang++') or shutil.which('g++')
        if not cc or os.name=='nt':self.skipTest('POSIX generated C++ execution; Windows native CMake tests remain enabled')
        source=translate_region(region(*words),paged_memory=paged)
        expected='' if value is None else f' && out==UINT64_C({value})'
        source+=f'\nint main(){{uint64_t out=0;return (fusion_run(UINT64_C({arg}),100,&out)=={status}{expected})?0:1;}}\n'
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);(p/'test.cpp').write_text(source,encoding='utf-8')
            subprocess.run([cc,'-std=c++17','-Wall','-Wextra','-Werror',str(p/'test.cpp'),'-o',str(p/'test')],check=True,capture_output=True,timeout=60)
            subprocess.run([str(p/'test')],check=True,timeout=10)
    def test_scaled(self):
        self.execute([mov(1,16),mov(2,3),op(3,0,1,0,2,3,True),op(3,1,1,0,2,3,True),RET])
    def test_signed_negative(self):
        # MOVN X2,#0 gives -1; SXTX with scale 8 selects 16-8.
        self.execute([mov(1,16),0x92800002,op(3,0,1,0,2,7,True),op(3,1,1,0,2,7,True),RET])
    def test_sxtw(self):
        self.execute([mov(1,16),0x12800002,op(3,0,1,0,2,6,True),op(3,1,1,0,2,6,True),RET])
    def test_uxtw_discards_high(self):
        self.execute([mov(1,16),0xd2c00022,op(3,0,1,0,2,2,True),op(3,1,1,0,2,2,True),RET])
    def test_overflow(self):
        self.execute([mov(1,16),0x92800002,op(3,0,1,0,2,3,True),RET],status=2,value=None)
    def test_guard(self):
        self.execute([mov(1,8192),0x92800002,op(3,0,1,0,2,7,True),RET],status=2,value=None,paged=True)
    def test_sign_extension(self):
        self.execute([mov(1,16),mov(2,1),op(0,0,1,0,2),op(0,2,1,0,2),RET],arg=255,value=2**64-1)
