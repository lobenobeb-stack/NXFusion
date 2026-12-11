import os, tempfile, unittest, struct
from pathlib import Path
from fusioncore.astc_fast import transcode
from fusioncore.texture import validate_astc
EXE=os.environ.get('FUSION_ASTC_EXE')

@unittest.skipUnless(EXE,'compiled ASTC helper not supplied')
class FastAstcTests(unittest.TestCase):
    def test_nonconstant_bc1(self):
        # Black/white endpoints and four palette indices, repeated.
        data=struct.pack('<HHI',65535,0,0xe4e4e4e4)
        with tempfile.TemporaryDirectory() as d:
            out=Path(d)/'result.astc'
            transcode(data,4,4,'bc1',EXE,out,2)
            raw=out.read_bytes();validate_astc(raw,4,4)
            bits=int.from_bytes(raw[16:],'little');self.assertEqual(bits&2047,66)
            self.assertGreater(len({((bits>>(127-2*i))&1)|(((bits>>(126-2*i))&1)<<1) for i in range(16)}),1)
            with self.assertRaises(ValueError):transcode(data,4,4,'bc1',EXE,out)
    def test_quality_failure_leaves_no_file(self):
        # red/green BC2 with independent alternating alpha
        data=struct.pack('<QHHI',0x0f0ff0f00f0ff0f0,0xf800,0x07e0,0xe4e4e4e4)
        with tempfile.TemporaryDirectory() as d:
            out=Path(d)/'result.astc'
            with self.assertRaises(ValueError):transcode(data,4,4,'bc2',EXE,out,0)
            self.assertFalse(out.exists())
    def test_bad_length(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError):transcode(b'',4,4,'bc1',EXE,Path(d)/'x.astc')
