import hashlib,json,sys,tempfile,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from desktop_core import dispatch_args, validate_download, repo_name
from benchmark import compare
class DesktopTests(unittest.TestCase):
    def args(self,chip='a20',title='0400380020056000',fmt='nup'):
        return dispatch_args('owner/private',title,chip,fmt,'auto','xcode-27',True)
    def test_nx18(self):self.assertIn('engine=nx18-x2-release',self.args())
    def test_legacy(self):self.assertIn('engine=nxnative-legacy-a15-a16',self.args('a14','0100183010F12000','zip'))
    def test_old_switch2_block(self):
        with self.assertRaises(ValueError):self.args('a16')
    def test_private_name(self):
        with self.assertRaises(ValueError):repo_name('--repo bad')
    def test_preflight(self):self.assertIn('preflight_only=true',self.args())
    def test_integrity(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);data=b'fixture';h=hashlib.sha256(data).hexdigest();(p/'nxfusion.ipa').write_bytes(data);(p/'SHA256.txt').write_text(h+'  nxfusion.ipa\n');(p/'build-report.json').write_text(json.dumps(dict(ipa_sha256=h,ipa_structure_and_crc_verified=True,ipa_bytes=len(data))))
            self.assertEqual(validate_download(p),p/'nxfusion.ipa');(p/'nxfusion.ipa').write_bytes(b'corrupt')
            with self.assertRaises(ValueError):validate_download(p)
    def test_benchmark(self):
        a=dict(profile_id='0100183010F12000',gpu='Apple A20 Pro GPU',last_frame=600,frame_time_p95_ms=20);b=dict(a,frame_time_p95_ms=16)
        self.assertEqual(compare(a,b)['metrics']['frame_time_p95_ms']['reduction_percent'],20)
        self.assertFalse(compare(a,b)['controlled_benchmark_verified'])
    def test_benchmark_mismatch(self):
        a=dict(profile_id='x',gpu='y',last_frame=600,frame_time_p95_ms=20)
        with self.assertRaises(ValueError):compare(a,dict(a,gpu='z'))
    def test_workflow_output(self):
        w=(Path(__file__).resolve().parents[1]/'tests/fixtures/legacy-v036-build.yml').read_text();self.assertNotIn('NXNative.ipa',w);self.assertIn('shasum -a 256 nxfusion.ipa',w);self.assertIn('NXFusion-v034-beta-',w)
if __name__=='__main__':unittest.main()
