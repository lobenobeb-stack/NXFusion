"""Synthetic tests of ARM64 RBIT, REV16/32/64, CLZ and CLS."""
import os, random, shutil, struct, subprocess, tempfile, unittest
from pathlib import Path
from fusioncore.aot import translate_region, TranslationError
RET=0xd65f03c0

def code(op,bits):return struct.pack('<II',0x5ac00000|(op<<10)|(0x80000000 if bits==64 else 0),RET)

def reference(x,bits,op):
    x&=(1<<bits)-1
    if op==0:return int(f'{x:0{bits}b}'[::-1],2)
    if op==4:return bits-x.bit_length()
    if op==5:return bits-1-(x if x>>(bits-1)==0 else x^((1<<bits)-1)).bit_length()
    group=1<<op;raw=x.to_bytes(bits//8,'little')
    return int.from_bytes(b''.join(raw[i:i+group][::-1] for i in range(0,len(raw),group)),'little')

class UnaryTests(unittest.TestCase):
    def test_reserved(self):
        for blob in (code(3,32),code(6,64)):
            with self.assertRaises(TranslationError):translate_region(blob)
    def test_decoder(self):
        for bits in (32,64):
            for op in (0,1,2,3,4,5):
                if bits==32 and op==3:continue
                self.assertIn(f'State::bit_unary(s.read(0),{bits},{op})',translate_region(code(op,bits)))
    def test_execution(self):
        cc=shutil.which(os.environ.get('FUSION_TEST_CXX','clang++')) or shutil.which('g++')
        if not cc or os.name=='nt':self.skipTest('Generated C++ execution on macOS/Linux; decoder tests on Windows')
        rng=random.Random(86)
        values=[0,1,0xffffffff,0xffffffffffffffff,0x80000000,0x8000000000000000,0x0123456789abcdef]+[rng.getrandbits(64) for _ in range(64)]
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);src=p/'unary.cpp';exe=p/'unary'
            for bits in (32,64):
                for op in (0,1,2,3,4,5):
                    if bits==32 and op==3:continue
                    with self.subTest(bits=bits,op=op):
                        source=translate_region(code(op,bits))+'\nint main(){uint64_t out=0;\n'
                        for x in values:source+=f'if(fusion_run(UINT64_C({x}),4,&out)||out!=UINT64_C({reference(x,bits,op)}))return 1;\n'
                        src.write_text(source+'return 0;}\n',encoding='utf-8')
                        subprocess.run([cc,'-std=c++17','-Wall','-Wextra','-Werror','-O2',str(src),'-o',str(exe)],check=True,capture_output=True,timeout=60)
                        subprocess.run([str(exe)],check=True,timeout=5)
