import unittest, tempfile, subprocess, shutil, struct, random
from pathlib import Path
from unittest.mock import patch
from fusioncore import runtime_patch as p
from fusioncore.build import BuildError
from fusioncore.renderer_audit import blob_id

# Minimal original test harness for the exact code insertion, not an upstream renderer copy.
FIXTURE='''#include <stdint.h>
#include <stdio.h>
void run(const uint8_t *px, int e[2][4], const uint8_t *W, int nl, int nc, uint8_t *wi) {
    for (int pass = 0; pass < 2; pass++) {
        for (int i=0; i<16; ++i) {
            int best=wi[i];
            wi[i] = (uint8_t)best;
        }
    }
}
'''
class PatchTests(unittest.TestCase):
    def test_transform(self):
        raw=FIXTURE.encode()
        with patch.dict(p.BLOBS,{p.REL:blob_id(raw)}):
            changed=p.transform(raw);self.assertIn(p.MARK.encode(),changed)
            with self.assertRaises(BuildError):p.transform(changed)
    def test_mismatch(self):
        with self.assertRaises(BuildError):p.transform(b'wrong')
    def test_duplicate_refused(self):
        raw=(FIXTURE+p.OLD).encode()
        with patch.dict(p.BLOBS,{p.REL:blob_id(raw)}):
            with self.assertRaisesRegex(BuildError,'not unique'):p.transform(raw)
    def test_native_selection(self):
        cc=shutil.which('cc') or shutil.which('clang')
        if not cc:self.skipTest('C compiler unavailable')
        import ctypes
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);src=root/'fixture.c';lib=root/'fixture.so';raw=FIXTURE.encode()
            with patch.dict(p.BLOBS,{p.REL:blob_id(raw)}):src.write_bytes(p.transform(raw))
            if __import__('sys').platform=='win32':self.skipTest('portable C harness uses Unix compiler flags')
            subprocess.run([cc,'-std=c11','-shared','-fPIC','-O2',str(src),'-o',str(lib)],check=True,capture_output=True)
            fn=ctypes.CDLL(str(lib)).run
            fn.argtypes=[ctypes.POINTER(ctypes.c_uint8),ctypes.POINTER(ctypes.c_int),ctypes.POINTER(ctypes.c_uint8),ctypes.c_int,ctypes.c_int,ctypes.POINTER(ctypes.c_uint8)];fn.restype=None
            rng=random.Random(58)
            for n in range(500):
                nc=3 if n%2 else 4;weights=[0,9,18,27,37,46,55,64] if nc==3 else [0,21,43,64]
                pixels=[rng.randrange(256) for _ in range(64)];e=[rng.randrange(256) for _ in range(8)];wi=[rng.randrange(len(weights)) for _ in range(16)];out=(ctypes.c_uint8*16)(*wi)
                fn((ctypes.c_uint8*64)(*pixels),(ctypes.c_int*8)(*e),(ctypes.c_uint8*len(weights))(*weights),len(weights),nc,out)
                for i in range(16):
                    def score(k):
                        w=weights[k];err=[abs(pixels[4*i+c]-(((64-w)*e[c]*257+w*e[4+c]*257+32)//64)//256) for c in range(nc)];return max(err),sum(x*x for x in err)
                    self.assertEqual(score(out[i]),min(score(k) for k in range(len(weights))))
                    self.assertLessEqual(score(out[i]),score(wi[i]))
