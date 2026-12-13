"""Decode checks and execution of translated scalar floating-point instructions."""
import ctypes
import math
import os
import random
import shutil
import struct
import tempfile
import unittest
from pathlib import Path

from fusioncore.aot import translate_region, TranslationError
from tests.test_aot_simd_next import compile_lib, RET


def source(*words):
    return translate_region(struct.pack('<' + 'I' * (len(words) + 1), *words, RET))


class ScalarFP(unittest.TestCase):
    def test_decode(self):
        for width in (0, 1 << 22):
            for word in (0x1e21c3ff, 0x1e202000, 0x1e3f23e0, 0x1e202008, 0x1e210c02):
                self.assertIn('s.vec', source(word | width))
        # FCMPE, half precision, reserved low bits, nonzero Rm in the zero form.
        for word in (0x1e202010, 0x1e602018, 0x1ee1c000, 0x1e202001, 0x1e212008):
            with self.assertRaises(TranslationError):
                source(word)

    def execute(self, code, cases):
        cc = shutil.which(os.environ.get('FUSION_TEST_CXX', 'clang++')) or shutil.which('g++')
        if not cc or os.name == 'nt':
            self.skipTest('Unix native execution fixture')
        with tempfile.TemporaryDirectory() as work:
            lib = compile_lib(code, Path(work), cc)
            run = lib.fusion_run
            run.argtypes = [ctypes.c_uint64, ctypes.c_uint64, ctypes.POINTER(ctypes.c_uint64)]
            run.restype = ctypes.c_int
            for arg, status, expected in cases:
                out = ctypes.c_uint64(1234)
                self.assertEqual((run(arg, 64, ctypes.byref(out)), out.value), (status, expected), hex(arg))

    def test_sqrt(self):
        rng = random.Random(123)
        for fmt, move_in, sqrt, move_out, fraction, exponent in (
                ('f', 0x1e270000, 0x1e21c000, 0x1e260000, 23, 8),
                ('d', 0x9e670000, 0x1e61c000, 0x9e660000, 52, 11)):
            width = struct.calcsize(fmt)
            inf = ((1 << exponent) - 1) << fraction
            sign = 1 << (width * 8 - 1)
            cases = [(0, 0, 0), (sign, 0, sign)]
            cases += [(x, 6, 1234) for x in (1, inf, inf + 1, sign | (1 << fraction))]
            for raw in [1 << fraction, inf - 1] + [rng.randrange(1 << fraction, inf) for _ in range(1024)]:
                value, = struct.unpack('<' + fmt, raw.to_bytes(width, 'little'))
                cases.append((raw, 0, int.from_bytes(struct.pack('<' + fmt, math.sqrt(value)), 'little')))
            self.execute(source(move_in, sqrt, move_out), cases)

    def test_compare_and_select(self):
        # fmov d0,x0; fneg d1,d0; fcmp d0,d1; fcsel d2,d0,d1,gt; fmov x0,d2
        code = source(0x9e670000, 0x1e614001, 0x1e612000, 0x1e61cc02, 0x9e660040)
        pos = 0x4000000000000000
        self.execute(code, [(pos, 0, pos), (pos | (1 << 63), 0, pos),
                            (0, 0, 1 << 63), (1 << 63, 0, 0), (0x7ff8000000000000, 6, 1234)])
        # fcmp s0,#0.0 followed by CSET for each condition flag.
        for condition, results in [(4, (1, 0, 0)), (0, (0, 1, 0)), (2, (0, 1, 1)), (6, (0, 0, 0))]:
            cset = 0x9a9f07e0 | ((condition ^ 1) << 12)
            self.execute(source(0x1e270000, 0x1e202008, cset),
                         [(x, 0, value) for x, value in zip((0xbf800000, 0x80000000, 0x3f800000), results)])
