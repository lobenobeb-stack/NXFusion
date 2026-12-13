import ctypes, os, shutil, struct, subprocess, tempfile, unittest
from pathlib import Path
from fusioncore.a64 import TranslationError
from fusioncore.aot_link_next import Module, link, translate_linked
from fusioncore.aot_reloc import RELA, JUMP_SLOT, RELATIVE, ABS64
from tests.test_aot_image_next import fixture, RET

# Save LR, load relocated pointer from data, BLR, restore LR, return.
MAIN=(0xaa1e03e2,0xd0000001,0xf9400021,0xd63f0020,0xaa0203fe,RET)
CALLEE=(0x91001c00,RET) # add x0,x0,#7; ret

def record(offset, typ, symbol=0, addend=0):return RELA.pack(offset,(symbol<<32)|typ,addend)
def pair(rec=None,imports=None,exports=None):
    return (Module('main',fixture(MAIN),record(8192,JUMP_SLOT,1) if rec is None else rec,imports={'bad':1} if imports is False else ({1:'increment'} if imports is None else imports)),Module('sdk',fixture(CALLEE),exports={'increment':0} if exports is None else exports))

class LinkTests(unittest.TestCase):
    def test_cross_module(self):
        result=link(pair());self.assertEqual([i.base for i in result.images],[4096,16384]);self.assertEqual(dict(result.symbols),{'increment':16384});self.assertEqual(struct.unpack('<Q',result.images[0].segments[2].data[:8])[0],16384)
        self.assertEqual(len(result.view(0).segments),6);self.assertEqual(result.view(1).base,16384);self.assertTrue(result.view(1).contains(8192,8))
    def test_relative_is_local(self):
        result=link(pair(record(8192,RELATIVE,0,4096),{}));self.assertEqual(struct.unpack('<Q',result.images[0].segments[2].data[:8])[0],8192)
    def test_external_data(self):
        result=link(pair(record(8192,ABS64,1),exports={'increment':4096}));self.assertEqual(struct.unpack('<Q',result.images[0].segments[2].data[:8])[0],20480)
    def test_bss(self):
        result=link(pair(record(8200,JUMP_SLOT,1)));self.assertEqual(result.images[0].segments[2].bss,0);self.assertEqual(struct.unpack_from('<Q',result.images[0].segments[2].data,8)[0],16384)
    def test_unresolved(self):
        for imports in ({1:'absent'}, {}, {0:'increment'}, {True:'increment'}):
            with self.subTest(imports=imports),self.assertRaises(TranslationError):link(pair(imports=imports))
    def test_bad_relocations(self):
        for r in (record(0,JUMP_SLOT,1),record(8193,JUMP_SLOT,1),record(8192,999,1),record(8192,JUMP_SLOT,1,1),record(8192,JUMP_SLOT,1,4096),record(8192,RELATIVE,1,0),record(8192,RELATIVE,0,12288),record(8192,JUMP_SLOT,1)*2,b'x'):
            with self.subTest(record=r),self.assertRaises(TranslationError):link(pair(r))
    def test_duplicate(self):
        with self.assertRaises(TranslationError):link((Module('a',fixture(),exports={'x':0}),Module('b',fixture(),exports={'x':0})))
        with self.assertRaises(TranslationError):link((Module('a',fixture()),Module('a',fixture())))
    def test_bounds(self):
        with self.assertRaises(TranslationError):link(pair(exports={'increment':0xffffffff}))
        with self.assertRaises(TranslationError):link((Module('a',fixture(data=b'a'*8192)),Module('b',fixture())))
        with self.assertRaises(TranslationError):link(())
    def test_original_unchanged(self):
        ms=pair();raw=ms[0].raw;link(ms);self.assertEqual(ms[0].raw,raw);self.assertEqual(link(ms),link(ms))

class IntegratedTests(unittest.TestCase):
    def test_fast_linked_matches_original(self):
        cc=shutil.which('clang++') or shutil.which('g++')
        if not cc or os.name=='nt':self.skipTest('Unix host C++ compiler required')
        with tempfile.TemporaryDirectory() as tmp:
            funcs=[]
            for fast in (False,True):
                source=translate_linked(pair(),fast_dispatch=fast)
                if fast:self.assertIn('[[fallthrough]];',source)
                p=Path(tmp)/f'linked-{fast}.cpp';p.write_text(source);so=p.with_suffix('.so')
                subprocess.run([cc,'-std=c++17','-O2','-Wall','-Wextra','-Werror','-shared','-fPIC',str(p),'-o',str(so)],check=True,capture_output=True,timeout=120)
                f=ctypes.CDLL(str(so)).fusion_run;f.argtypes=[ctypes.c_uint64,ctypes.c_uint64,ctypes.POINTER(ctypes.c_uint64)];f.restype=ctypes.c_int
                funcs.append(f)
            for arg in (0,35,2**64-1):
                for budget in range(25):
                    results=[]
                    for f in funcs:
                        out=ctypes.c_uint64(1234);results.append((f(arg,budget,ctypes.byref(out)),out.value))
                    self.assertEqual(*results,msg=f'arg={arg}, budget={budget}')
    def test_cross_module_execution(self):
        cc=shutil.which('clang++') or shutil.which('g++')
        if not cc or os.name=='nt':self.skipTest('Unix host C++ compiler required')
        source=translate_linked(pair())
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'linked.cpp';p.write_text(source);so=Path(d)/'linked.so'
            subprocess.run([cc,'-std=c++17','-O2','-Wall','-Wextra','-Werror','-shared','-fPIC',str(p),'-o',str(so)],check=True,capture_output=True,timeout=120)
            f=ctypes.CDLL(str(so)).fusion_run;f.argtypes=[ctypes.c_uint64,ctypes.c_uint64,ctypes.POINTER(ctypes.c_uint64)];f.restype=ctypes.c_int
            for arg in (0,35,2**64-1):
                out=ctypes.c_uint64(1234);self.assertEqual(f(arg,100,ctypes.byref(out)),0);self.assertEqual(out.value,(arg+7)%(2**64))
            out=ctypes.c_uint64(1234);self.assertEqual(f(35,4,ctypes.byref(out)),1);self.assertEqual(out.value,1234)

if __name__=='__main__':unittest.main()
