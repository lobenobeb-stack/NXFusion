import struct,tempfile,unittest,shutil,subprocess
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from fusioncore import p3r_gate,p3r_patch
from fusioncore.astc_solid import encode_block,transcode_solid,VOID_EXTENT
from fusioncore.toolprobe import verify_executable,probe
from fusioncore.build import BuildError

class GateTests(unittest.TestCase):
    def setUp(self):
        self.pin=patch.object(p3r_gate,'SITE',128);self.pin.start();self.addCleanup(self.pin.stop)
        self.img=bytearray(256);struct.pack_into('<I',self.img,128,0x94000008)
        self.match=SimpleNamespace(ALLOCATE='allocation',plt_stubs=lambda *args:{160},size_store=lambda *args:((120,1,None),None))
        self.md=SimpleNamespace(disasm=lambda *args:[SimpleNamespace(mnemonic='str')])
    def run_match(self,bid=p3r_gate.BUILD):return p3r_gate.match(self.img,192,192,224,bid,self.match,self.md)
    def test_valid(self):self.assertEqual(self.run_match()[:4],(120,1,None,128))
    def test_wrong_build(self):self.assertIn('build ID mismatch',self.run_match('0'*32)[4])
    def test_wrong_import(self):self.match.plt_stubs=lambda *a:{164};self.assertIsNone(self.run_match()[0])
    def test_ambiguous(self):struct.pack_into('<I',self.img,124,0x94000009);self.assertIsNone(self.run_match()[0])
    def test_wrong_store(self):self.match.size_store=lambda *a:((120,8,None),None);self.assertIsNone(self.run_match()[0])
    def test_no_store(self):self.match.size_store=lambda *a:(None,'unknown');self.assertIsNone(self.run_match()[0])
    def test_gate_reg18(self):self.match.size_store=lambda *a:((120,18,124),None);self.assertIsNone(self.run_match()[0])
    def test_rewrite(self):
        raw=('import sys\n'+p3r_patch.OLD+'\n').encode();new=p3r_patch.rewrite(raw);compile(new,'fixture','exec');self.assertIn(b'fusion_p3r_gate',new)
        with self.assertRaises(RuntimeError):p3r_patch.rewrite(new)
    def test_rewrite_wrong_source(self):
        with self.assertRaises(RuntimeError):p3r_patch.rewrite(b'other source')

class AstcTests(unittest.TestCase):
    def test_red(self):
        raw=transcode_solid(struct.pack('<HHI',0xf800,0,0),4,4,'bc1')
        self.assertEqual(len(raw),32);self.assertEqual(raw[16:],VOID_EXTENT+struct.pack('<4H',65535,0,0,65535))
    def test_alpha(self):self.assertEqual(encode_block([(0,32,255,128)]*16)[8:],struct.pack('<4H',0,8224,65535,32896))
    def test_nonconstant(self):
        with self.assertRaisesRegex(ValueError,'Nonconstant'):transcode_solid(struct.pack('<HHI',0xf800,0,1),4,4,'bc1')
    def test_bad_size(self):
        with self.assertRaises(ValueError):transcode_solid(b'',4,4,'bc1')

class ToolTests(unittest.TestCase):
    def check_file(self,platform):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'exe';cmds=struct.pack('<6I',0x32,24,platform,0,0,0)+struct.pack('<IIQQ',0x80000028,24,0,0);p.write_bytes(struct.pack('<8I',0xfeedfacf,0x100000c,0,2,2,len(cmds),0,0)+cmds)
            return verify_executable(p)
    def test_ios(self):self.assertTrue(self.check_file(2))
    def test_simulator(self):
        with self.assertRaises(BuildError):self.check_file(7)
    @unittest.skipUnless(shutil.which('clang') and shutil.which('ld64.lld'),'requires Clang and Mach-O LLD')
    def test_real_toolchain(self):
        with tempfile.TemporaryDirectory() as d:
            job,r=probe(shutil.which('clang'),shutil.which('ld64.lld'),d,log=lambda s:None)
            self.assertEqual(r['compile'],'passed');self.assertIn(r['link'],('passed','failed'));self.assertEqual(r['status'],'blocked' if r['link']=='failed' else 'passed_requested_probes');self.assertTrue((job/'toolchain-report.json').is_file())
