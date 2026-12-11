import os, struct, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from subprocess import CompletedProcess
from PIL import Image
from fusioncore.astc_verify import compare, verify
from fusioncore.astc_solid import transcode_solid

class VerifyTests(unittest.TestCase):
    def test_channel_error(self):
        self.assertEqual(compare(bytes([10,20,30,40]),bytes([10,22,28,45]),5)['max_channel_error'],[0,2,2,5])
        self.assertFalse(compare(bytes([10,20,30,40]),bytes([10,22,28,45]),4)['passed'])
    def test_bad_length(self):
        with self.assertRaises(ValueError):compare(b'1',b'2',10)
    def test_decoder_invocation(self):
        bc=struct.pack('<HHI',0xf800,0,0);astc=transcode_solid(bc,4,4,'bc1')
        with tempfile.TemporaryDirectory() as d:
            exe=Path(d)/'mock';exe.touch()
            def run(cmd,**kwargs):
                self.assertEqual(cmd[1],'-dl');self.assertEqual(Path(cmd[2]).read_bytes(),astc)
                Image.new('RGBA',(4,4),(255,0,0,255)).save(cmd[3]);return CompletedProcess(cmd,0,b'',b'')
            with patch('fusioncore.astc_verify.subprocess.run',side_effect=run):self.assertTrue(verify(bc,astc,4,4,'bc1',exe,0)['passed'])
    def test_missing_decoder(self):
        bc=struct.pack('<HHI',0xf800,0,0);astc=transcode_solid(bc,4,4,'bc1')
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError):verify(bc,astc,4,4,'bc1',Path(d)/'missing')
    @unittest.skipUnless(os.environ.get('FUSION_ASTCENC'),'independent Arm decoder not installed')
    def test_real_decoder(self):
        bc=struct.pack('<HHI',0xf800,0,0);astc=transcode_solid(bc,4,4,'bc1')
        self.assertTrue(verify(bc,astc,4,4,'bc1',os.environ['FUSION_ASTCENC'],1)['passed'])

    @unittest.skipUnless(os.environ.get('FUSION_ASTCENC') and os.environ.get('FUSION_ASTC_EXE'),'independent Arm decoder or compiled encoder not installed')
    def test_real_nonconstant(self):
        from fusioncore.astc_fast import transcode
        bc=struct.pack('<HHI',65535,0,0xe4e4e4e4)
        with tempfile.TemporaryDirectory() as d:
            out=Path(d)/'gradient.astc'
            transcode(bc,4,4,'bc1',os.environ['FUSION_ASTC_EXE'],out,2)
            self.assertTrue(verify(bc,out.read_bytes(),4,4,'bc1',os.environ['FUSION_ASTCENC'],2)['passed'])
