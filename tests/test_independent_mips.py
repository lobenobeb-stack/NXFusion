import os, struct, tempfile, unittest
from pathlib import Path
from fusioncore.astc_fast import transcode
from fusioncore.astc_verify import verify

@unittest.skipUnless(os.environ.get('FUSION_ASTCENC') and os.environ.get('FUSION_ASTC_EXE'), 'independent Arm decoder or compiled encoder not installed')
class IndependentMips(unittest.TestCase):
    def test_three_formats_odd_dimensions_and_mips(self):
        color=struct.pack('<HHI',65535,0,0xe4e4e4e4)
        for fmt, block in [('bc1',color),('bc2',b'\xff'*8+color),('bc3',b'\xff\xff'+b'\0'*6+color)]:
            for w,h in [(5,7),(2,3),(1,1)]:
                with self.subTest(fmt=fmt,width=w,height=h), tempfile.TemporaryDirectory() as d:
                    data=block*(((w+3)//4)*((h+3)//4));out=Path(d)/'test.astc'
                    transcode(data,w,h,fmt,os.environ['FUSION_ASTC_EXE'],out,2)
                    self.assertTrue(verify(data,out.read_bytes(),w,h,fmt,os.environ['FUSION_ASTCENC'],2)['passed'])
