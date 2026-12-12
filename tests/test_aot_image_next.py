import ctypes
import hashlib
import os
import shutil
import struct
import subprocess
import tempfile
import unittest
from pathlib import Path
from fusioncore.aot_image import parse_nso, translate_nso, emit_pc_relative, lz4_block, image_runtime, OLD_MAP
from fusioncore.a64 import TranslationError

RET=0xd65f03c0

def fixture(words=(0xb0000001,0xf9400020,RET),rodata=struct.pack('<Q',42),data=b'\x11'*8,bss=8,compressed=False):
    h=bytearray(256);h[:4]=b'NSO0';struct.pack_into('<I',h,12,0x38|(1 if compressed else 0));struct.pack_into('<I',h,0x3c,bss)
    text=struct.pack('<'+'I'*len(words),*words);body=bytearray()
    for j,raw in enumerate((text,rodata,data)):
        packed=(bytes([len(raw)<<4])+raw) if j==0 and compressed and len(raw)<15 else raw
        if j==0 and compressed and len(raw)>=15:raise ValueError('fixture only supports short literal block')
        struct.pack_into('<III',h,0x10+16*j,256+len(body),4096*j,len(raw));struct.pack_into('<I',h,0x60+4*j,len(packed));h[0xa0+32*j:0xc0+32*j]=hashlib.sha256(raw).digest();body.extend(packed)
    return bytes(h+body)

def mutate(raw,offset,value):
    raw=bytearray(raw);struct.pack_into('<I',raw,offset,value);return bytes(raw)

class LoaderTests(unittest.TestCase):
    def test_image(self):
        img=parse_nso(fixture());self.assertEqual(img.base,4096);self.assertEqual([x.at for x in img.segments],[4096,8192,12288]);self.assertEqual(img.segments[2].size,16);self.assertTrue(img.contains(12296,8));self.assertFalse(img.contains(12296,9))
    def test_compressed(self):self.assertEqual(parse_nso(fixture(compressed=True)),parse_nso(fixture()))
    def test_lz4_match(self):self.assertEqual(lz4_block(b'\x40abcd\x04\x00\x10e',9),b'abcdabcde')
    def test_invalid_lz4(self):
        for raw,n in [(b'',1),(b'\xf0',1),(b'\x00\x00\x00',4),(b'\x10a\x01\x00',5),(b'\x10a',2),(b'\x10a\x01\x00\x00',4)]:
            with self.subTest(raw=raw),self.assertRaises(TranslationError):lz4_block(raw,n)
    def test_hash_rejection(self):
        r=bytearray(fixture());r[-1]^=1
        with self.assertRaisesRegex(TranslationError,'hash'):parse_nso(bytes(r))
    def test_reject_invalid_headers(self):
        raw=fixture()
        for off,value in [(4,1),(12,0x80),(0x10,0),(0x14,4096),(0x18,3),(0x24,0),(0x20,256),(0x34,0xfffff000),(0x3c,0xffffffff),(0x90,1),(0x60,0)]:
            with self.subTest(off=off,value=value),self.assertRaises(TranslationError):parse_nso(mutate(raw,off,value))
    def test_truncated(self):
        for n in (0,255,len(fixture())-1):
            with self.assertRaises(TranslationError):parse_nso(fixture()[:n])
    def test_emit(self):
        i=parse_nso(fixture());self.assertEqual(emit_pc_relative(0xb0000001,4096,i),'s.write(1,UINT64_C(8192),64);');self.assertIn('8192,8',emit_pc_relative(0x58008000,4096,i));self.assertIn('sign_extend',emit_pc_relative(0x98008000,4096,i));self.assertIsNone(emit_pc_relative(RET,4096,i))
        for w in (0x58ffffe0,0xd8008000,0xf0000001):
            with self.subTest(w=hex(w)),self.assertRaises(TranslationError):emit_pc_relative(w,4096,i)
    def test_runtime_mapping(self):
        r=image_runtime(OLD_MAP+'\n    uint64_t pc=0;',parse_nso(fixture()));self.assertIn('vm.protect(4096,4096,read_access)',r);self.assertIn('vm.protect(8192,4096,read_access)',r);self.assertNotIn('vm.protect(12288',r);self.assertIn('uint64_t pc=4096;',r);self.assertIn('vm.map(mem,36864,28672,read_write)',r)

class IntegratedTests(unittest.TestCase):
    def run_image(self,words,expected,rodata=struct.pack('<Q',42)):
        cc=shutil.which('clang++') or shutil.which('g++')
        if not cc or os.name=='nt':self.skipTest('Unix host compiler required')
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'image.cpp';p.write_text(translate_nso(fixture(words,rodata)));so=Path(d)/'image.so'
            subprocess.run([cc,'-std=c++17','-O2','-Wall','-Wextra','-Werror','-shared','-fPIC',str(p),'-o',str(so)],check=True,capture_output=True,timeout=120)
            f=ctypes.CDLL(str(so)).fusion_run;f.argtypes=[ctypes.c_uint64,ctypes.c_uint64,ctypes.POINTER(ctypes.c_uint64)];f.restype=ctypes.c_int
            out=ctypes.c_uint64(1234);status=f(0,100,ctypes.byref(out));self.assertEqual((status,out.value),expected)
    def test_adrp_rodata(self):self.run_image((0xb0000001,0xf9400020,RET),(0,42))
    def test_ldr_literal(self):self.run_image((0x58008000,RET),(0,42))
    def test_ldrsw_literal(self):self.run_image((0x98008000,RET),(0,0xfffffffffffffffe),struct.pack('<q',-2))
    def test_readonly_protection(self):self.run_image((0xb0000001,0xf9000020,RET),(2,1234))
    def test_bss_zero(self):self.run_image((0xd0000001,0xf9400420,RET),(0,0))
    def test_data_write(self):self.run_image((0xd0000001,0xd2800540,0xf9000020,0xf9400020,RET),(0,42))
    def test_internal_branch(self):self.run_image((0x14000002,0xd2800000,0xd2800540,RET),(0,42))
    def test_branch_reject(self):
        with self.assertRaises(TranslationError):translate_nso(fixture((0x14000002,RET)))

if __name__=='__main__':unittest.main()
