import ctypes, json, os, shutil, struct, subprocess, tempfile, unittest
from pathlib import Path
from fusioncore.a64 import translate_leaf, SMOKE_CODE, TranslationError
from fusioncore.texture import decode, validate_astc
from fusioncore.shader import emit_msl
from fusioncore.iosbuild import verify_arm64_object, build_smoke
from fusioncore.build import BuildError

class EngineTests(unittest.TestCase):
    def test_leaf_native_result(self):
        cc=shutil.which('clang') or shutil.which('gcc')
        if not cc or os.name=='nt':self.skipTest('POSIX native shared-library compiler required')
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'leaf.c').write_text(translate_leaf(SMOKE_CODE));lib=d/'leaf.so';subprocess.run([cc,'-shared','-fPIC','-O2',str(d/'leaf.c'),'-o',str(lib)],check=True)
            fn=ctypes.CDLL(str(lib)).fusion_leaf;fn.argtypes=[ctypes.c_uint64];fn.restype=ctypes.c_uint64
            for n in (0,39,2**64-1):self.assertEqual(fn(n),(n+3)%(2**64))
    def test_leaf_ios_object(self):
        cc=shutil.which('clang')
        if not cc:self.skipTest('Clang needed')
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'leaf.c').write_text(translate_leaf(SMOKE_CODE));obj=d/'leaf.o'
            subprocess.run([cc,'-target','arm64-apple-ios26.0','-ffreestanding','-O2','-c',str(d/'leaf.c'),'-o',str(obj)],check=True)
            verify_arm64_object(obj)
    def test_leaf_unsupported(self):
        for words in ((0x14000000,0xd65f03c0),(0x910003e0,0xd65f03c0),(0xd280001e,0xd65f03c0),(0x91000020,0xd65f03c0),(0xd65f03c0,0xd503201f)):
            with self.assertRaises(TranslationError):translate_leaf(struct.pack('<'+'I'*len(words),*words))
    def test_bc1_red(self):
        raw=struct.pack('<HHI',0xf800,0,0);self.assertEqual(decode(raw,4,4,'bc1'),bytes([255,0,0,255])*16)
    def test_bc1_transparent_edge(self):
        raw=struct.pack('<HHI',0,0xf800,0xffffffff);self.assertEqual(decode(raw,3,2,'bc1'),b'\0'*24)
    def test_bc2_alpha(self):
        raw=bytes([0x88])*8+struct.pack('<HHI',0xf800,0,0);self.assertEqual(decode(raw,4,4,'bc2'),bytes([255,0,0,136])*16)
    def test_bc3_alpha(self):
        raw=bytes([200,10])+bytes(6)+struct.pack('<HHI',0xf800,0,0);self.assertEqual(decode(raw,4,4,'bc3'),bytes([255,0,0,200])*16)
    def test_bc4_bc5(self):
        r=bytes([32,0])+bytes(6);g=bytes([240,0])+bytes(6)
        self.assertEqual(decode(r,1,1,'bc4'),bytes([32,0,0,255]));self.assertEqual(decode(r+g,1,1,'bc5'),bytes([32,240,0,255]))
    def test_invalid_texture(self):
        for raw,w,h,fmt in [(b'',4,4,'bc1'),(bytes(16),4,4,'bc7'),(b'',0,4,'bc1')]:
            with self.assertRaises(ValueError):decode(raw,w,h,fmt)
    def test_astc_header(self):
        header=bytes.fromhex('13aba15c040401040000040000010000');validate_astc(header+bytes(16),4,4)
        with self.assertRaises(ValueError):validate_astc(header+bytes(15),4,4)
    def test_shader(self):
        ir={'ops':[{'id':'v1','op':'const','value':2},{'id':'v2','op':'mul','a':'input','b':'v1'}],'result':'v2'};msl=emit_msl(ir);self.assertIn('float v2 = input * v1;',msl);self.assertIn('dst[tid] = v2;',msl)
    def test_shader_refusal(self):
        for ir in ({'ops':[],'result':'foo'},{'ops':[{'id':'v1','op':'raw','value':'anything'}],'result':'v1'},{'ops':[{'id':'v1','op':'const','value':float('nan')}],'result':'v1'}):
            with self.assertRaises(ValueError):emit_msl(ir)
    def test_smoke_requires_sdk(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);(p/'clang').touch();(p/'ld').touch()
            with self.assertRaisesRegex(BuildError,'iPhoneOS SDK'):build_smoke(p/'clang',p/'ld',p,p/'out',lambda _:None)
