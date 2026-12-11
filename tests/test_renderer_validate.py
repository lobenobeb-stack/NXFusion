import tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from fusioncore import renderer_validate as v
from fusioncore.build import BuildError

class RendererValidation(unittest.TestCase):
    def setUp(self):
        self.raw=bytes(len(v.FORMATS)*v.COUNT*v.RECORD)
    def alter(self,pf,idx,offset,value=1):
        raw=bytearray(self.raw); raw[(v.FORMATS.index(pf)*v.COUNT+idx)*v.RECORD+offset]=value;return bytes(raw)
    def test_no_decoder_not_approved(self):
        r=v.compare_corpus(self.raw,self.raw)
        self.assertEqual(r['status'],'cpu_corpus_passed_decoder_required')
        self.assertFalse(r['gameplay_verified'])
    def test_raw_regression(self):
        self.assertEqual(v.compare_corpus(self.raw,self.alter(140,5,0))['status'],'failed')
    def test_other_output_regression(self):
        self.assertEqual(v.compare_corpus(self.raw,self.alter(150,3,128))['status'],'failed')
    def test_srgb_regression(self):
        self.assertEqual(v.compare_corpus(self.raw,self.alter(131,0,128))['status'],'failed')
    def test_wrong_size(self):
        with self.assertRaises(BuildError):v.compare_corpus(b'',self.raw)
    def test_decoder_returning_zeros_refused(self):
        with patch.object(v,'_astc_decode',return_value=[bytes(64)]*v.COUNT):
            r=v.compare_corpus(self.raw,self.raw,'fake',None)
        self.assertEqual(r['status'],'failed')
    def test_independent_decoded_regression(self):
        raw=bytearray(self.raw);red=bytes((255,0,0,255))*16
        for pf in (130,131):
            off=(v.FORMATS.index(pf)*v.COUNT+3)*v.RECORD;raw[off:off+64]=red
        def decode(blocks,decoder,root,name):
            out=[bytes(64)]*v.COUNT
            if name.startswith('130-'):out[3]=red
            if name=='132-new':out[5]=bytes([2])*64
            return out
        with patch.object(v,'_astc_decode',side_effect=decode):
            r=v.compare_corpus(bytes(raw),bytes(raw),'fixture',None)
        self.assertEqual(r['status'],'failed')
        self.assertEqual(r['independent_results'][1]['regressed'],1)
    def test_install_requires_decoder(self):
        with self.assertRaisesRegex(BuildError,'independent'):v.validate_and_install('x','y')
    def test_failed_validation_never_installs(self):
        with patch.object(v,'validate',return_value=(Path('x'),{'status':'failed'})),patch('fusioncore.runtime_patch.install') as install:
            with self.assertRaisesRegex(BuildError,'refused'):v.validate_and_install('x','y',decoder='fake')
            install.assert_not_called()
    def test_validated_install(self):
        with tempfile.TemporaryDirectory() as d,patch.object(v,'validate',return_value=(Path(d),{'status':'independent_cpu_corpus_passed','candidate_blob':'example'})),patch('fusioncore.runtime_patch.install',return_value={'blob':'example'}):
            job,r=v.validate_and_install('x',d,decoder='fake')
            self.assertEqual(r['status'],'cpu_corpus_validated_patch_installed');self.assertTrue((job/'installation.json').exists());self.assertFalse(r['gpu_verified'])
