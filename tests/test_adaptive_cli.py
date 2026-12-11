import json, os, struct, subprocess, unittest
from fusioncore.texture import decode
EXE=os.environ.get('FUSION_ADAPTIVE_EXE')

@unittest.skipUnless(EXE,'compiled adaptive helper not supplied')
class AdaptiveTests(unittest.TestCase):
    def run_helper(self, data, fmt, w,h,count,budget,limit):
        return subprocess.run([EXE,fmt,*map(str,(w,h,count,budget,limit))],input=data,capture_output=True,timeout=10)
    def test_astc_output(self):
        data=struct.pack('<HHI',65535,0,0xe4e4e4e4)
        r=self.run_helper(data,'bc1',4,4,1,16,2)
        self.assertEqual(r.returncode,0,r.stderr);report=json.loads(r.stderr)
        self.assertEqual(report['format'],'astc4x4');self.assertEqual(len(r.stdout),16)
        self.assertEqual(report['levels'],[{'width':4,'height':4,'offset':0,'bytes':16}])
    def test_rgba_output(self):
        data=struct.pack('<QHHI',0x0f0ff0f00f0ff0f0,0xf800,0x07e0,0xe4e4e4e4)
        r=self.run_helper(data,'bc2',4,4,1,64,0)
        self.assertEqual(r.returncode,0,r.stderr);self.assertEqual(json.loads(r.stderr)['format'],'rgba8');self.assertEqual(r.stdout,decode(data,4,4,'bc2'))
    def test_no_partial_on_failure(self):
        data=struct.pack('<QHHI',0x0f0ff0f00f0ff0f0,0xf800,0x07e0,0xe4e4e4e4)
        r=self.run_helper(data,'bc2',4,4,1,16,0)
        self.assertNotEqual(r.returncode,0);self.assertEqual(r.stdout,b'')
