import hashlib,json,plistlib,tempfile,unittest,zipfile
from pathlib import Path
from ci.verify_ios_gpu_report import check
class Tests(unittest.TestCase):
    def setUp(self):
        self.t=tempfile.TemporaryDirectory();self.addCleanup(self.t.cleanup);self.root=Path(self.t.name);self.ipa=self.root/'FusionGPU.ipa';self.b=self.root/'build.json';self.d=self.root/'device.json';self.commit='a'*40
        with zipfile.ZipFile(self.ipa,'w') as z:z.writestr('Payload/FusionGPU.app/Info.plist',plistlib.dumps({'FusionSourceCommit':self.commit,'CFBundleIdentifier':'org.nxfusion.gputest'}))
        self.build={'schema':1,'commit':self.commit,'sdk_link_passed':True,'ipa':{'sha256':hashlib.sha256(self.ipa.read_bytes()).hexdigest(),'bytes':self.ipa.stat().st_size}}
        self.device={'schema':1,'commit':self.commit,'native_bc_supported':False,'gpu':'fixture GPU','os':'26.0','commercial_gameplay_verified':False,'status':'passed','gpu_fixture_passed':True,'fixture_exit_code':0,'fixture_output':'Metal upload and mip sampling passed (synthetic textures only)'}
    def run_check(self):
        self.b.write_text(json.dumps(self.build));self.d.write_text(json.dumps(self.device));return check(self.ipa,self.b,self.d)
    def test_pass(self):self.assertEqual(self.run_check()['reported_fixture_status'],'passed')
    def test_stream_samples(self):
        with zipfile.ZipFile(self.ipa, 'w') as z:
            z.writestr('Payload/FusionGPU.app/Info.plist', plistlib.dumps({'FusionSourceCommit':self.commit,
                       'CFBundleIdentifier':'org.nxfusion.gputest','FusionStreamSamples':120}))
        self.build['ipa']={'sha256':hashlib.sha256(self.ipa.read_bytes()).hexdigest(),'bytes':self.ipa.stat().st_size}
        marker=self.device['fixture_output']
        sample='NVN stream samples=120 p50_ns=1000 p95_ns=2100 max_ns=2700 metal_before=99 metal_sample_peak=200 metal_after=130'
        self.device['fixture_output']=sample+'\n'+marker
        self.assertEqual(self.run_check()['synthetic_upload_and_readback']['p95_ns'],2100)
        for bad in ('',sample+'\n'+sample,sample.replace('120','119'),sample.replace('2700','400'),sample.replace('200','9')):
            self.device['fixture_output']=bad+'\n'+marker
            with self.assertRaises(ValueError):self.run_check()
    def test_wrong_commit(self):
        self.device['commit']='b'*40
        with self.assertRaises(ValueError):self.run_check()
    def test_wrong_package(self):
        self.ipa.write_bytes(b'wrong')
        with self.assertRaises(ValueError):self.run_check()
    def test_missing_marker(self):
        self.device['fixture_output']=''
        with self.assertRaises(ValueError):self.run_check()
    def test_started(self):
        self.device.update(status='started',gpu_fixture_passed=False);self.assertEqual(self.run_check()['reported_fixture_status'],'started')
    def test_failed(self):
        self.device.update(status='failed',gpu_fixture_passed=False,fixture_exit_code=2);self.assertEqual(self.run_check()['reported_fixture_status'],'failed')
    def test_false_claim(self):
        self.device['commercial_gameplay_verified']=True
        with self.assertRaises(ValueError):self.run_check()
    def test_inconsistent_status(self):
        self.device['fixture_exit_code']=2
        with self.assertRaises(ValueError):self.run_check()
if __name__=='__main__':unittest.main()
