import os, shutil, struct, subprocess, tempfile, unittest
from pathlib import Path
from fusioncore.aot import translate_region
from fusioncore.a64 import TranslationError

RET=0xd65f03c0
# Original test encodings for integer LD/ST immediate (no game binaries).
def imm(size, opc, rn, rt, delta, mode=0):
    return 0x38000000 | (size<<30) | (opc<<22) | ((delta&0x1ff)<<12) | (mode<<10) | (rn<<5) | rt

def unsigned(size, opc, rn, rt, offset):
    return 0x39000000 | (size<<30) | (opc<<22) | (offset<<10) | (rn<<5) | rt

def mov(rd, val): return 0xd2800000 | (val<<5) | rd

def region(*words): return struct.pack('<'+'I'*len(words), *words)

class MemoryTranslationTests(unittest.TestCase):
    def test_signed_offset_and_writeback(self):
        source=translate_region(region(imm(3,0,1,0,-8,3),imm(3,1,1,0,8,1),RET))
        self.assertIn('s.single(0,1,-8,8,3,0)',source)
        self.assertIn('s.single(0,1,8,8,1,1)',source)
    def test_sign_extension(self):
        source=translate_region(region(unsigned(0,2,1,0,0),imm(1,3,1,0,-2),RET))
        self.assertIn('s.single(0,1,0,1,0,2)',source)
        self.assertIn('s.single(0,1,-2,2,0,3)',source)
    def test_refuses_unsupported_encodings(self):
        for word in (imm(3,2,1,0,0),imm(2,3,1,0,0),imm(3,0,1,1,8,3),imm(3,1,1,1,8,1),imm(3,1,1,0,0,2)):
            with self.subTest(word=hex(word)),self.assertRaises(TranslationError):
                translate_region(region(word,RET))

class MemoryExecutionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if os.name=='nt': raise unittest.SkipTest('Execution covered on Apple/Linux CI; Windows compiler setup varies')
        cls.compiler=shutil.which('clang++') or shutil.which('g++')
        if not cls.compiler: raise unittest.SkipTest('No C++ compiler available')
    def run_code(self, words, arg, status, value=None):
        source=translate_region(region(*words))
        expected=f' && out==UINT64_C({value})' if value is not None else ''
        source+='\nint main(){uint64_t out=0;return (fusion_run(UINT64_C('+str(arg)+'),100,&out)=='+str(status)+expected+')?0:1;}\n'
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp);(p/'test.cpp').write_text(source,encoding='utf-8')
            subprocess.run([self.compiler,'-std=c++17','-Wall','-Wextra','-Werror',str(p/'test.cpp'),'-o',str(p/'test')],check=True,capture_output=True,text=True,timeout=60)
            subprocess.run([str(p/'test')],check=True,timeout=5)
    def test_ldpsw_signed_pair(self):
        # STR X0,[X1] then LDPSW X0,X2,[X1]. Check each result independently.
        pair = 0x69400820
        words = [mov(1,16),unsigned(3,0,1,0,0),pair]
        self.run_code(words+[RET],0x80000000ffffffff,0,0xffffffffffffffff)
        self.run_code(words+[0xaa0203e0,RET],0x80000000ffffffff,0,0xffffffff80000000)
        self.run_code([mov(1,4092),pair,RET],0,2)
        with self.assertRaises(TranslationError):
            translate_region(region(pair & ~(1<<22),RET))

    def test_pre_post_roundtrip(self):
        self.run_code([mov(1,16),imm(3,0,1,0,-8,3),imm(3,1,1,0,8,1),RET],123456,0,123456)
    def test_negative_unscaled(self):
        self.run_code([mov(1,16),imm(3,0,1,0,-8),imm(3,1,1,0,-8),RET],77,0,77)
    def test_signed_byte_64(self):
        self.run_code([mov(1,16),unsigned(0,0,1,0,0),imm(0,2,1,0,0),RET],128,0,2**64-128)
    def test_signed_byte_32(self):
        self.run_code([mov(1,16),unsigned(0,0,1,0,0),unsigned(0,3,1,0,0),RET],128,0,2**32-128)
    def test_signed_word_64(self):
        self.run_code([mov(1,16),unsigned(2,0,1,0,0),unsigned(2,2,1,0,0),RET],2**31,0,2**64-2**31)
    def test_invalid_negative_and_range(self):
        self.run_code([mov(1,0),imm(3,1,1,0,-1),RET],0,2)
        self.run_code([mov(1,4095),imm(3,0,1,0,0),RET],0,2)
    def test_post_index_writeback(self):
        # mov x0,x1 via ORR alias; return updated base, not loaded value.
        self.run_code([mov(1,16),imm(3,0,1,0,8,1),0xaa0103e0,RET],9,0,24)
    def test_sp_alignment(self):
        # sub sp,sp,#1 makes an unaligned SP for a memory access.
        self.run_code([0xd10007ff,imm(0,1,31,0,0),RET],0,2)
