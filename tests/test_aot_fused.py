"""Fused scalar and AdvSIMD regression tests. Unicorn is optional and test-only."""
import ctypes
import os
import random
import shutil
import struct
import tempfile
import unittest
from pathlib import Path

from fusioncore.aot import translate_region, TranslationError
from fusioncore.aot_simd_next import emit_simd
from tests.test_aot_simd_next import compile_lib

try:
    from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM
    from unicorn.arm64_const import UC_ARM64_REG_Q0 as Q0
except ImportError:
    Uc = None

SCALAR = [0x1f020c20 | width | flags for width in (0, 1 << 22)
          for flags in (0, 1 << 15, 1 << 21, (1 << 15) | (1 << 21))]
VECTOR = [base | sub for base in (0x0e22cc20, 0x4e22cc20, 0x4e62cc20) for sub in (0, 1 << 23)]


class Fused(unittest.TestCase):
    def test_decode(self):
        for w in SCALAR + VECTOR:
            self.assertIn("fusion_simd::fused", translate_region(struct.pack("<II", w, 0xd65f03c0)))
        for w in (0x0e62cc20, 0x0ee2cc20, 0x1fc20c20, 0x1f820c20):
            with self.assertRaises(TranslationError):
                translate_region(struct.pack("<II", w, 0xd65f03c0))

    @classmethod
    def setUpClass(cls):
        cc = shutil.which("clang++") or shutil.which("g++")
        if os.name == "nt" or not cc:
            return
        work = tempfile.TemporaryDirectory()
        cls.addClassCleanup(work.cleanup)
        cases = "".join(f"case {w}u:{{{emit_simd(w)}break;}}" for w in SCALAR + VECTOR)
        cpp = '''
#include "a64_simd_next.hpp"
extern "C" int run(unsigned code, const uint8_t *regs, uint8_t *out) {
    struct { fusion_simd::File vec; } s;
    for(unsigned i=0;i<4;++i) s.vec.load(i, regs+16*i, 16);
    switch(code) {''' + cases + '''
    default: return 1;
    }
    s.vec.store(0,out,16);return 0;
}'''
        cls.lib = compile_lib(cpp, Path(work.name), cc)
        cls.lib.run.argtypes = [ctypes.c_uint, ctypes.c_char_p, ctypes.c_void_p]

    def run_word(self, word, regs, status=0):
        if not hasattr(self, 'lib'):
            self.skipTest("Unix C++ fixture")
        out = ctypes.create_string_buffer(16)
        self.assertEqual(self.lib.run(word, regs, out), status)
        return out.raw

    def test_single_rounding(self):
        for fmt, i, precision in [('f',0,23),('d',4,52)]:
            def reg(x):
                return struct.pack('<'+fmt, x).ljust(16, b'\0')
            # A separately rounded product would incorrectly give zero.
            regs = reg(0) + reg(1+2**-precision) + reg(1-2**-precision) + reg(-1)
            self.assertEqual(self.run_word(SCALAR[i], regs), reg(-2.0**(-2*precision)))
            self.run_word(SCALAR[i], reg(0)+reg(float('inf'))+reg(1)+reg(1), 6)
        self.run_word(VECTOR[2], struct.pack('<16f', *([0.0]*11+[float("nan")]+[0.0]*4)), 6)

    @unittest.skipUnless(Uc, "Install Unicorn 2.1.4 to compare with independent ARM64 execution")
    def test_differential(self):
        rng = random.Random(813)
        for word in SCALAR + VECTOR:
            emulator = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
            emulator.mem_map(0x1000, 4096)
            emulator.mem_write(0x1000, struct.pack("<I", word))
            fmt, count = ("d",8) if word & (1 << 22) else ("f",16)
            for _ in range(128):
                regs = struct.pack("<" + fmt*count, *(rng.uniform(-32,32) for _ in range(count)))
                for index in range(4):
                    emulator.reg_write(Q0+index, int.from_bytes(regs[index*16:index*16+16],"little"))
                emulator.emu_start(0x1000, 0x1004, count=1)
                self.assertEqual(self.run_word(word, regs), emulator.reg_read(Q0).to_bytes(16,"little"), hex(word))
