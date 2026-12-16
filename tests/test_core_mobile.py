import os
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile
import unittest

from capstone import Cs, CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN
from fusioncore.a64 import TranslationError
from fusioncore.aot_simd_next import emit_simd
from fusioncore.iosbuild import verify_arm64_object
from fusioncore.mobile_core import source


class CoreMobile(unittest.TestCase):
    def test_pair_encodings(self):
        decoder = Cs(CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN)
        for base, op, sizes in ((0x0e20bc00, 'addp', 4), (0x2e20d400, 'faddp', 2)):
            for q in range(2):
                for size in range(sizes):
                    word = base | q << 30 | size << 22 | 0x20021
                    decoded = next(decoder.disasm(struct.pack('<I', word), 0), None)
                    if decoded:
                        self.assertEqual(decoded.mnemonic, op)
                        self.assertIn('add_pairs', emit_simd(word))
                    else:
                        with self.assertRaises(TranslationError):
                            emit_simd(word)

    def test_generated_runtime(self):
        cc = shutil.which('clang++') or shutil.which('g++')
        self.assertTrue(cc, 'C++ compiler required')
        with tempfile.TemporaryDirectory() as d:
            cpp = Path(d)/'probe.cpp'
            cpp.write_text(source() + '''
struct TestState { fusion_simd::File vec; };
int main() {
    for(unsigned i=0;i<65536;++i) if(nxfusion_core_check(i)) return 1;
    TestState s{};
    for(unsigned i=0;i<16;++i) {
        s.vec.v[1].b[i] = 255;
        s.vec.v[2].b[i] = i;
    }
    ''' + emit_simd(0x0e22bc21) + '''
    if(s.vec.v[1].get(0,8)!=0x0d090501fefefefeULL || s.vec.v[1].get(8,8)) return 2;
    for(unsigned i=0;i<4;++i){
        s.vec.v[1].put(i*4,4,0x3f800000);
        s.vec.v[2].put(i*4,4,0x40000000);
    }
    ''' + emit_simd(0x6e22d421) + '''
    if(s.vec.v[1].get(0,8)!=0x4000000040000000ULL ||
       s.vec.v[1].get(8,8)!=0x4080000040800000ULL) return 3;
    s.vec.v[2].put(12,4,0x7fc00000);
    if(fusion_simd::add_pairs<16,4,float,uint32_t,true>(s.vec,1,1,2))return 4;
    if(s.vec.v[1].get(0,8)!=0x4000000040000000ULL)return 5;
}
''')
            exe = Path(d)/('probe.exe' if os.name == 'nt' else 'probe')
            subprocess.run([cc,'-std=c++17','-O2',cpp,'-o',exe],check=True)
            subprocess.run([exe],check=True,timeout=30)

    def test_device_object(self):
        with tempfile.TemporaryDirectory() as d:
            obj = Path(d)/'probe.o'
            subprocess.run(['clang++','-target','arm64-apple-ios26.0','-ffreestanding',
                            '-std=c++17','-fno-exceptions','-fno-rtti','-O2','-x','c++',
                            '-c','-','-o',obj], input=source(), text=True, check=True)
            verify_arm64_object(obj)
