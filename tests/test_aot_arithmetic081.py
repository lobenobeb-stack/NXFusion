"""Synthetic ARM64 arithmetic and bit manipulation regression tests."""
import os, shutil, struct, subprocess, tempfile, unittest
from pathlib import Path
from fusioncore.aot import translate_region, decode_masks, TranslationError
RET=0xd65f03c0
MASK=(1<<64)-1

def code(*words): return struct.pack('<'+'I'*len(words),*words)
def mov(rd,val): return 0xd2800000|(val<<5)|rd

def movn(rd,val): return 0x92800000|(val<<5)|rd

class ArithmeticDecoderTests(unittest.TestCase):
    def test_known_masks(self):
        self.assertEqual(decode_masks(0,39,8,64,logical=True)[0],0xff00ff00ff00ff00)
        self.assertEqual(decode_masks(0,1,1,32,logical=True)[0],0x80000001)
        self.assertEqual(decode_masks(1,15,8,64,logical=False),(0xff000000000000ff,0xff))
    def test_reserved(self):
        for word in (0x12400000,0x927ffc00,0x9340fc00|0x20000000|0x40000000,0x13808000,0x8b21d400):
            with self.subTest(word=hex(word)),self.assertRaises(TranslationError):translate_region(code(word,RET))
    def test_all_valid_logical_masks(self):
        # Every accepted mask must be nonzero, not all ones and within width.
        for bits in (32,64):
            for n in range(1 if bits==32 else 2):
                for s in range(64):
                    for r in range(64):
                        try:m,_=decode_masks(n,s,r,bits,logical=True)
                        except TranslationError:continue
                        self.assertTrue(0<m<(1<<bits)-1)

class ArithmeticExecutionTests(unittest.TestCase):
    def test_generated_cpp(self):
        cc=shutil.which(os.environ.get('FUSION_TEST_CXX','clang++')) or shutil.which('g++')
        if not cc or os.name=='nt':self.skipTest('Generated host executable regression uses Unix C++; Windows CI still runs decoder tests')
        # (initial x0, expected x0, instruction sequence).  Encodings assembled
        # and checked against AArch64 instructions, no commercial game binary.
        cases=[
            (MASK,0xff00ff00ff00ff00,[0x92089c00]),
            (0,0x80000001,[0x32010400]),
            (0,0x5555555555555555,[0xd200f000]),
            (0xabcdef,0xcd,[0xd3483c00]),
            (0x80,MASK-127,[0x93401c00]),
            (0x12345678,0x1234ab78,[mov(1,0xab),0xb3781c20]),
            (1,0x1000000000000001,[mov(1,16),0x93c11000]), # EXTR x0,x0,x1,#4
            (100,96,[movn(1,0),0x8b21c800]),
            (MASK,0,[mov(1,0),0xeb00001f,0x9a010000]),
            (7,6,[mov(1,1),0xeb00001f,0xda010000]),
            (1,2,[mov(1,65),0x9ac12000]),
            (0xffffffff,0x7fffffff,[mov(1,33),0x1ac12400]),
            (1<<63,0xc000000000000000,[mov(1,1),0x9ac12800]),
            (1,1<<63,[mov(1,1),0x9ac12c00]),
            (MASK-8,MASK-2,[mov(1,3),0x9ac10c00]),
            (1<<63,1<<63,[movn(1,0),0x9ac10c00]),
            (7,0,[mov(1,0),0x9ac10c00]),
            (0x80000000,0x80000000,[movn(1,0),0x1ac10c00]),
            (0xffffffff,0,[mov(1,0),0x6b00001f,0x3a010000]),
            (7,5,[mov(1,1),0xf100201f,0xda010000]),
            (0xabcdefff,0xff,[0x53001c00]),
            (0x00000001,0xffffffff,[0x13001c00,0x0b000000,0x51000c00]),
            # ANDS followed by EQ: if the mask gives zero, skip add.
            (0x100,0x100,[0xf2401c1f,0x54000040,0x91000400]),
            (0x101,0x102,[0xf2401c1f,0x54000040,0x91000400]),
            # ADCS sets carry on wrapping; branch CS skips add.
            (MASK,0,[mov(1,0),0xeb00001f,0xba010000,0x54000042,0x91000400]),
            # ADCS signed overflow from maximum positive plus carry.
            (0x7fffffffffffffff,1<<63,[mov(1,0),0xeb00001f,0xba010000,0x54000046,0x91000400]),
        ]
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)
            for i,(arg,expected,words) in enumerate(cases):
                with self.subTest(case=i):
                    src=translate_region(code(*words,RET))
                    src+=f'\nint main(){{uint64_t out=0;return fusion_run(UINT64_C({arg}),100,&out)==0 && out==UINT64_C({expected})?0:1;}}\n'
                    (p/'test.cpp').write_text(src,encoding='utf-8')
                    subprocess.run([cc,'-std=c++17','-Wall','-Wextra','-Werror','-O2',str(p/'test.cpp'),'-o',str(p/'test')],check=True,capture_output=True,timeout=45)
                    subprocess.run([str(p/'test')],check=True,timeout=5)
    def test_ios_arm64_object(self):
        cc=shutil.which('clang++')
        if not cc:self.skipTest('Clang unavailable')
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);src=p/'a.cpp';obj=p/'a.o'
            src.write_text(translate_region(code(0x92089c00,0xd3483c00,0x9ac10c00,RET)),encoding='utf-8')
            subprocess.run([cc,'-target','arm64-apple-ios26.0','-ffreestanding','-std=c++17','-fno-exceptions','-fno-rtti','-O2','-c',str(src),'-o',str(obj)],check=True,capture_output=True,timeout=30)
            self.assertEqual(obj.read_bytes()[:8],bytes.fromhex('cffaedfe0c000001'))
