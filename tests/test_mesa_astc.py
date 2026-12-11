"""Real independent software OpenGL checks; enable explicitly on Linux."""
import os, random, struct, subprocess, unittest
from fusioncore.mesa_astc import decode
from fusioncore.astc_verify import verify_mesa
from fusioncore.astc_solid import transcode_solid


def header(w,h):
    return b'\x13\xab\xa1\x5c\x04\x04\x01'+w.to_bytes(3,'little')+h.to_bytes(3,'little')+b'\x01\0\0'


def endpoint_corpus():
    """Original mode 66/83 fixtures; test every weight with independent readback."""
    r=random.Random(60);w=h=128;data=bytearray(header(w,h));expected=bytearray(w*h*4);legacy=bytearray(w*h*4)
    for j in range(1024):
        a,b=[tuple(r.randrange(256) for _ in range(4)) for _ in range(2)];rgb=j%2==0
        if rgb:a=a[:3]+(255,);b=b[:3]+(255,)
        if sum(a[:3])>sum(b[:3]):a,b=b,a
        bits=3 if rgb else 2;weights=(0,9,18,27,37,46,55,64) if rgb else (0,21,43,64);v=(0x53 if rgb else 0x42)|((8 if rgb else 12)<<13)
        for c in range(3 if rgb else 4):v|=a[c]<<(17+c*16);v|=b[c]<<(25+c*16)
        for i in range(16):
            k=i%len(weights);q=weights[k];p=((j//32*4+i//4)*w+j%32*4+i%4)*4
            for m in range(bits):v|=((k>>m)&1)<<(127-i*bits-m)
            for c in range(4):
                expected[p+c]=((257*a[c]*(64-q)+257*b[c]*q+32)>>6)>>8
                legacy[p+c]=(a[c]*(64-q)+b[c]*q+32)>>6
        data.extend(v.to_bytes(16,'little'))
    return bytes(data),bytes(expected),bytes(legacy)


class MesaInputTests(unittest.TestCase):
    def test_reject_invalid_header(self):
        with self.assertRaises(ValueError):decode(b'bad')
        with self.assertRaises(ValueError):decode(header(4,4))
    def test_reject_large_dimensions(self):
        with self.assertRaises(ValueError):decode(header(8192,8192))


@unittest.skipUnless(os.environ.get('FUSION_MESA_TESTS')=='1','explicit Mesa software decoder tests not enabled')
class MesaIndependentTests(unittest.TestCase):
    def test_solid(self):
        bc=struct.pack('<HHI',0xf800,0,0);astc=transcode_solid(bc,4,4,'bc1')
        report=verify_mesa(bc,astc,4,4,'bc1',0);self.assertTrue(report['passed']);self.assertIn('Mesa',report['decoder'])
    def test_endpoint_interpolation(self):
        data,expected,legacy=endpoint_corpus();actual,backend=decode(data)
        self.assertEqual(actual,expected)
        self.assertEqual(sum(a!=b for a,b in zip(actual,legacy)),6348)
    def test_renderer_corpus_backend(self):
        from fusioncore.renderer_validate import _astc_decode,COUNT
        from tempfile import TemporaryDirectory
        from pathlib import Path
        data=transcode_solid(struct.pack('<HHI',0xf800,0,0),4,4,'bc1')
        with TemporaryDirectory() as d:
            blocks=_astc_decode([data[16:]]*COUNT,'mesa',Path(d),'red')
        self.assertEqual(blocks,[bytes((255,0,0,255))*16]*COUNT)
    @unittest.skipUnless(os.environ.get('FUSION_ASTC_EXE'),'compiled ASTC encoder not selected')
    def test_random_bc_formats(self):
        from fusioncore.texture import decode as bc_decode
        r=random.Random(123)
        for fmt in ('bc1','bc2','bc3'):
            w=h=128;data=r.randbytes((w//4)*(h//4)*(8 if fmt=='bc1' else 16))
            out=subprocess.run([os.environ['FUSION_ASTC_EXE'],fmt,str(w),str(h),'255'],input=data,capture_output=True,check=True)
            predicted=int(out.stderr.decode().strip().rsplit(' ',1)[1]);actual,_=decode(out.stdout);ref=bc_decode(data,w,h,fmt)
            self.assertEqual(predicted,max(abs(a-b) for a,b in zip(actual,ref)))
    @unittest.skipUnless(os.environ.get('FUSION_ASTC_EXE'),'compiled ASTC encoder not selected')
    def test_gradient_partial_mips(self):
        color=struct.pack('<HHI',65535,0,0xe4e4e4e4)
        for fmt,block in [('bc1',color),('bc2',b'\xff'*8+color),('bc3',b'\xff\xff'+b'\0'*6+color)]:
            for w,h in [(5,7),(2,3),(1,1)]:
                with self.subTest(format=fmt,width=w,height=h):
                    data=block*(((w+3)//4)*((h+3)//4))
                    out=subprocess.run([os.environ['FUSION_ASTC_EXE'],fmt,str(w),str(h),'2'],input=data,capture_output=True,check=True)
                    self.assertTrue(verify_mesa(data,out.stdout,w,h,fmt,2)['passed'])
