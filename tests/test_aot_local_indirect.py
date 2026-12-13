"""Independent local ADR indirect resolution and guarded execution."""
import ctypes, hashlib, os, shutil, struct, subprocess, tempfile, unittest
from pathlib import Path
from fusioncore.a64 import TranslationError
from fusioncore.aot import translate_region
from fusioncore.aot_code_ranges import reachable_ranges
from fusioncore.aot_dynamic_next import translate_dynamic_reachable
from tests.test_aot_dynamic_next import fixture

def words(*v):return struct.pack('<'+'I'*len(v),*v)
RET=0xd65f03c0
JUMP=words(0x10000061,0xd61f0020,0xffffffff,0x91000400,RET)
CALL=words(0xaa1e03e2,0x10000081,0xd63f0020,0xaa0203fe,RET,0x91000400,RET)
# Alternate incoming edge bypasses ADR, with x0=0. Guard must reject it.
BYPASS=words(0xb4000040,0x10000060,0xd61f0000,0xffffffff,RET)

def dynamic_fixture():
    old=fixture(True)
    # Original MOD0 pointer remains at +4; entry skips it.
    # At +8 ADR x1,+12; at +12 BR x1; +16 unreachable; +20 add; +24 RET.
    code=words(0x14000002,4096,0x10000061,0xd61f0020,0xffffffff,0x91000400,RET)
    h=bytearray(old[:256]);body=bytearray()
    for j in range(3):
        off,mem,n=struct.unpack_from('<III',old,0x10+16*j)
        data=code if j==0 else old[off:off+n]
        struct.pack_into('<III',h,0x10+16*j,256+len(body),mem,len(data))
        struct.pack_into('<I',h,0x60+4*j,len(data))
        h[0xa0+32*j:0xc0+32*j]=hashlib.sha256(data).digest()
        body.extend(data)
    return bytes(h+body)

class LocalIndirect(unittest.TestCase):
    def test_ranges_and_guard(self):
        with self.assertRaises(TranslationError):reachable_ranges(JUMP)
        self.assertEqual(reachable_ranges(JUMP,local_indirect=True),((0,8),(12,20)))
        self.assertEqual(reachable_ranges(CALL,local_indirect=True),((0,28),))
        src=translate_region(JUMP,code_ranges=reachable_ranges(JUMP,local_indirect=True),local_indirect=True)
        self.assertIn('if(pc!=12)return 3;',src)
    def test_valid_indirect_self_loop(self):
        raw=words(0x10000021,0xd61f0020,RET) # ADR x1,+4; BR x1
        ranges=reachable_ranges(raw,local_indirect=True)
        self.assertEqual(ranges,((0,8),))
        for fast in (False,True):
            source=translate_region(raw,code_ranges=ranges,local_indirect=True,fast_dispatch=fast)
            self.assertIn('if(pc!=4)return 3;',source)
    def test_invalid(self):
        for code in (words(0xd61f0020),words(0x10000060,0xd61f0020,RET),
                     words(0x30000001,0xd61f0020,RET), # ADR x1,+1 is unaligned
                     words(0x10000101,0xd61f0020,RET),
                     words(0x14000002,0x10000041,0xd61f0020,RET)):
            with self.subTest(code=code),self.assertRaises(TranslationError):
                reachable_ranges(code,local_indirect=True)
        with self.assertRaises(TranslationError):
            reachable_ranges(JUMP,local_indirect=True,forbidden=((12,16),))
        with self.assertRaises(TranslationError):
            translate_region(JUMP,code_ranges=((0,8),),local_indirect=True)
    def test_execute(self):
        cc=shutil.which('clang++') or shutil.which('g++')
        if not cc or os.name=='nt':self.skipTest('Unix host compiler required')
        with tempfile.TemporaryDirectory() as tmp:
            for fast in (False,True):
                cases=[]
                for code in (JUMP,CALL,BYPASS):
                    ranges=reachable_ranges(code,local_indirect=True)
                    cases.append(translate_region(code,code_ranges=ranges,local_indirect=True,fast_dispatch=fast))
                cases.append(translate_dynamic_reachable('main',dynamic_fixture(),fast_dispatch=fast))
                for i,source in enumerate(cases):
                    p=Path(tmp)/f'{fast}-{i}.cpp';p.write_text(source)
                    so=p.with_suffix('.so')
                    subprocess.run([cc,'-std=c++17','-O2','-Wall','-Wextra','-Werror','-shared','-fPIC',str(p),'-o',str(so)],check=True,capture_output=True,timeout=120)
                    f=ctypes.CDLL(str(so)).fusion_run
                    f.argtypes=[ctypes.c_uint64,ctypes.c_uint64,ctypes.POINTER(ctypes.c_uint64)]
                    f.restype=ctypes.c_int
                    out=ctypes.c_uint64(1234)
                    self.assertEqual(f(41,100,ctypes.byref(out)),0)
                    self.assertEqual(out.value,16 if i==2 else 42)
                    out.value=1234
                    self.assertEqual(f(41,1,ctypes.byref(out)),1)
                    self.assertEqual(out.value,1234)
                    if i==2:
                        self.assertEqual(f(0,100,ctypes.byref(out)),3)
                        self.assertEqual(out.value,1234)
