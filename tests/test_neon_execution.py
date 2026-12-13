"""Verify actual A64 encodings with Capstone and run the generated C++."""
import ctypes
import os
from pathlib import Path
import random
import shutil
import struct
import subprocess
import tempfile
import unittest

from capstone import Cs, CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN
from fusioncore.a64 import TranslationError
from fusioncore.aot import translate_region
from fusioncore.iosbuild import verify_arm64_object
from fusioncore.aot_simd_next import emit_simd, _LANES, _SELECT, _VECTOR_FP, _PERMUTE
from tests.test_aot_simd_next import compile_lib

DECODER = Cs(CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN)
CC = shutil.which(os.environ.get('FUSION_TEST_CXX', 'clang++')) or shutil.which('g++')


def cases():
    for base, name in {**_LANES, **_SELECT, **dict(zip(_VECTOR_FP, ('fadd','fsub','fmul','fdiv')))}.items():
        for q in (0, 1):
            for size in (range(4) if base in _LANES else range(2) if base in _VECTOR_FP else [0]):
                for dest in (0, 1, 2):
                    word = base | q << 30 | size << 22 | 2 << 16 | 1 << 5 | dest
                    yield word, name, 8 << q, (4 if base in _VECTOR_FP else 1) << size, dest


class Neon(unittest.TestCase):
    @unittest.skipUnless(shutil.which('clang++'), 'AArch64 cross-compiler required')
    def test_region_to_ios_object(self):
        # One 128-bit form of each operation, through the full region emitter.
        words = [0x9e670001, 0x9e670002]
        words.extend(op | 0x40020020 for op in (*_LANES, *_SELECT, *_VECTOR_FP, *_PERMUTE, 0x2e003800))
        words.extend((0x9e660000, 0xd65f03c0))
        region = translate_region(struct.pack('<'+'I'*len(words), *words))
        with tempfile.TemporaryDirectory() as d:
            obj = Path(d)/'neon.o'
            subprocess.run(['clang++','-target','arm64-apple-ios26.0','-ffreestanding',
                            '-std=c++17','-fno-exceptions','-fno-rtti','-O2','-x','c++',
                            '-c','-','-o',obj], input=region, text=True, check=True, timeout=60)
            verify_arm64_object(obj)

    def test_encodings_and_reserved_forms(self):
        for word, name, width, lane, dest in cases():
            decoded = next(DECODER.disasm(struct.pack('<I', word), 0), None)
            if not decoded:
                with self.assertRaises(TranslationError):
                    emit_simd(word)
                continue
            self.assertEqual(decoded.mnemonic, name)
            self.assertEqual(decoded.op_str.split(',')[0], f'v{dest}.{width//lane}{"bhsd"[lane.bit_length()-1]}')
            self.assertIsNotNone(emit_simd(word))

    @unittest.skipUnless(CC and os.name != 'nt', 'Unix shared library test')
    def test_permutations_and_extract(self):
        code = ['#include "a64_simd_next.hpp"', '''
extern "C" void run(unsigned op, unsigned char* p) {
    struct { fusion_simd::File vec; } s;
    s.vec.load(1,p,16); s.vec.load(2,p+16,16);
    switch (op) {''']
        results = []
        for q in range(2):
            width = 8 << q
            for base, name in {**_PERMUTE, 0x2e000000:'ext'}.items():
                for index in range(16 if name=='ext' else 4):
                    for dest in (0, 1, 2):
                        word = base | q<<30 | 2<<16 | 1<<5 | dest | index<<(11 if name=='ext' else 22)
                        ins = next(DECODER.disasm(struct.pack('<I',word), 0), None)
                        if not ins:
                            with self.assertRaises(TranslationError):
                                emit_simd(word)
                            continue
                        self.assertEqual(ins.mnemonic, name)
                        if name == 'ext':
                            data = bytes(range(width))+bytes(range(16,16+width))
                            expected = data[index:index+width]
                        else:
                            size = 1<<index
                            a,b = [[bytes(range(j+i,j+i+size)) for i in range(0,width,size)] for j in (0,16)]
                            half = len(a)//2
                            odd = int(name[-1])-1
                            if name.startswith('uzp'):
                                expected = b''.join((a+b)[odd::2])
                            else:
                                if name.startswith('trn'):
                                    a,b = a[odd::2],b[odd::2]
                                else:
                                    a,b = a[odd*half:][:half],b[odd*half:][:half]
                                expected = b''.join(x+y for x,y in zip(a,b))
                        code.append(f'case {len(results)}: {emit_simd(word)} s.vec.store({dest},p,16); break;')
                        results.append(expected.ljust(16, b'\0'))
        self.assertEqual(len(results), 198)
        with tempfile.TemporaryDirectory() as d:
            lib = compile_lib('\n'.join(code+['}}']), Path(d), CC)
            lib.run.argtypes = [ctypes.c_uint, ctypes.POINTER(ctypes.c_ubyte)]
            lib.run.restype = None
            for op, expected in enumerate(results):
                data = (ctypes.c_ubyte*32)(*range(32))
                lib.run(op, data)
                self.assertEqual(bytes(data[:16]), expected)

    @unittest.skipUnless(CC and os.name != 'nt', 'Unix shared library test')
    def test_random_lanes_aliases_and_rejected_fp(self):
        valid = []
        code = ['#include "a64_simd_next.hpp"', '''
extern "C" int execute(unsigned op, unsigned char *data) {
    struct { fusion_simd::File vec; } s;
    for (unsigned i=0; i<3; ++i) s.vec.load(i, data+i*16, 16);
    switch(op) {''']
        for word, name, width, lane, dest in cases():
            if not list(DECODER.disasm(struct.pack('<I', word), 0)):
                continue
            valid.append((name, width, lane, dest))
            code.append(f'case {len(valid)}: {emit_simd(word)} s.vec.store({dest},data,16); break;')
        code.append('default: return 99; } return 0; }')
        rng = random.Random(7135)
        with tempfile.TemporaryDirectory() as d:
            lib = compile_lib('\n'.join(code), Path(d), CC)
            buf = ctypes.c_ubyte * 48
            lib.execute.argtypes = [ctypes.c_uint, ctypes.POINTER(ctypes.c_ubyte)]
            lib.execute.restype = ctypes.c_int
            for op, (name, width, lane, dest) in enumerate(valid, 1):
                mask = (1 << (8*lane)) - 1
                sign = (mask + 1) // 2
                for trial in range(12):
                    data = bytearray(rng.randbytes(48))
                    expected = bytearray(16)
                    for i in range(0, width, lane):
                        if name.startswith('f'):
                            fmt = '<f' if lane == 4 else '<d'
                            x, y = rng.randint(-500, 500)/8, rng.randint(1, 500)/8
                            struct.pack_into(fmt, data, 16+i, x)
                            struct.pack_into(fmt, data, 32+i, y)
                            v = dict(fadd=x+y, fsub=x-y, fmul=x*y, fdiv=x/y)[name]
                            struct.pack_into(fmt, expected, i, v)
                            continue
                        if trial == 0:
                            data[32+i:32+i+lane] = data[16+i:16+i+lane]
                        raw = [int.from_bytes(data[j+i:j+i+lane], 'little') for j in (0,16,32)]
                        x, y, old = raw[1], raw[2], raw[dest]
                        a, b = (v if v < sign else v-mask-1 for v in (x,y))
                        res = dict(mul=x*y, mla=old+x*y, mls=old-x*y, smin=min(a,b), smax=max(a,b),
                                   umin=min(x,y), umax=max(x,y), cmgt=-int(a>b), cmge=-int(a>=b),
                                   cmhi=-int(x>y), cmhs=-int(x>=y), cmeq=-int(x==y), cmtst=-bool(x&y),
                                   bsl=(old&x)|(~old&y), bit=(old&~y)|(x&y), bif=(old&y)|(x&~y))[name]
                        expected[i:i+lane] = (res & mask).to_bytes(lane, 'little')
                    memory = buf.from_buffer_copy(data)
                    self.assertEqual(lib.execute(op, memory), 0)
                    self.assertEqual(bytes(memory[:16]), expected, (name, width, lane, dest, trial))
                    if name.startswith('f'):
                        struct.pack_into(fmt, data, 16+width-lane, float('nan'))
                        memory = buf.from_buffer_copy(data)
                        self.assertEqual(lib.execute(op, memory), 6)
                        self.assertEqual(bytes(memory), data)
