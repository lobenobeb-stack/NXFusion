import json,struct,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from fusioncore.independent import inspect_input,prepare_input
from fusioncore.build import BuildError
from tests.test_build import module
from tests import test_game_compat066

class IndependentTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);self.root=Path(t.name).resolve();self.tid='040091C0232EE000';self.source=self.root/'dump';self.ver='v262144'
        for dest in (self.source/'base',self.source/'updates/262144'):
            e=dest/'exefs';e.mkdir(parents=True);(dest/'romfs').mkdir();h=bytearray(0x98);h[:4]=b'META';struct.pack_into('<II',h,0x70,0x80,24);h[0x80:0x84]=b'ACI0';struct.pack_into('<Q',h,0x90,int(self.tid,16));(e/'main.npdm').write_bytes(h);(e/'main').write_bytes(module()[0])
    def test_dump_prepare_without_backend(self):
        with patch('fusioncore.windows_build.status',side_effect=AssertionError('external backend called')):
            result,root=inspect_input(self.source,self.tid,self.ver);self.assertTrue(result['identity_verified']);self.assertEqual(root,self.source/'updates/262144/exefs');self.assertFalse(result['game_ipa_supported'])
            job=prepare_input(self.source,self.tid,self.ver,self.root/'out',lambda _:None)
        self.assertEqual(json.loads((job/'input-audit.json').read_text())['backend'],'nxfusion_independent');self.assertFalse(json.loads((job/'build-report.json').read_text())['native_ipa'])
    def test_missing_update(self):
        with self.assertRaisesRegex(BuildError,'does not exist'):inspect_input(self.source,self.tid,'v65536')
    def test_wrong_id(self):
        with self.assertRaisesRegex(BuildError,'program ID'):inspect_input(self.source,'0100000000001000',self.ver)
    def test_header_without_npdm(self):
        p=self.root/'exefs';p.mkdir();(p/'main').write_bytes(module()[0]);r,_=inspect_input(p,self.tid,'v0');self.assertFalse(r['identity_verified']);self.assertIn('No NPDM',r['warnings'][0])
    def test_unimplemented_package(self):
        p=self.root/'game.nsp';p.touch()
        with self.assertRaisesRegex(BuildError,'not implemented'):inspect_input(p,self.tid,'v0')
    def test_nup_metadata_only(self):
        p=test_game_compat066.GameCompat.nup(self)
        with self.assertRaisesRegex(BuildError,'main.npdm'):inspect_input(p,self.tid,self.ver)
