import json, plistlib, struct, tempfile, unittest, zipfile
from pathlib import Path
from unittest.mock import patch
from fusioncore import gpu_probe as gp
from fusioncore.build import BuildError

class GPUProbeTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name);self.clang=self.root/'clang';self.link=self.root/'ld64.lld';self.clang.touch();self.link.touch();self.sdk=self.root/'SDK';self.out=self.root/'out'
        for f in ('UIKit','Foundation','Metal'):(self.sdk/'System/Library/Frameworks'/f'{f}.framework').mkdir(parents=True)
        (self.sdk/'usr/lib').mkdir(parents=True)
    def fake_run(self,cmd,log):
        cmd=list(map(str,cmd));target=Path(cmd[cmd.index('-o')+1]);log('simulated compiler output')
        if '-c' in cmd:target.write_bytes(struct.pack('<8I',0xfeedfacf,0x100000c,0,1,0,0,0,0))
        else:
            raw=struct.pack('<6I',0x32,24,2,0,0,0)+struct.pack('<IIQQ',0x80000028,24,0,0)
            target.write_bytes(struct.pack('<8I',0xfeedfacf,0x100000c,0,2,2,len(raw),0,0)+raw)
    def test_packaging_only(self):
        with patch.object(gp,'run_cmd',side_effect=self.fake_run) as call:
            job=gp.build_gpu_probe(self.clang,self.link,self.sdk,self.out,lambda _:None)
        self.assertEqual(call.call_count,2)
        r=json.loads((job/'build-report.json').read_text());self.assertEqual(r['status'],'probe_ipa_structurally_valid');self.assertFalse(r['gpu_verified']);self.assertFalse(r['gameplay_verified'])
        with zipfile.ZipFile(job/'FusionGPUProbe.ipa') as z:
            base='Payload/FusionGPUProbe.app/'
            self.assertIn(base+'probe-manifest.plist',z.namelist());self.assertIn(base+'astc_fast.metal',z.namelist());self.assertIn(b'fusion_bc_astc_fast',z.read(base+'astc_fast.metal'))
            self.assertTrue(plistlib.loads(z.read(base+'Info.plist'))['UIFileSharingEnabled'])
    def test_missing_metal(self):
        (self.sdk/'System/Library/Frameworks/Metal.framework').rmdir()
        with self.assertRaisesRegex(BuildError,'Metal'):gp.build_gpu_probe(self.clang,self.link,self.sdk,self.out,lambda _:None)
    def test_failure_report(self):
        with patch.object(gp,'run_cmd',side_effect=BuildError('test failure')):
            with self.assertRaisesRegex(BuildError,'test failure'):gp.build_gpu_probe(self.clang,self.link,self.sdk,self.out,lambda _:None)
        r=json.loads(next(self.out.rglob('build-report.json')).read_text());self.assertEqual(r['status'],'failed');self.assertFalse(r['gpu_verified'])

    def reports(self):
        with patch.object(gp,'run_cmd',side_effect=self.fake_run):
            job=gp.build_gpu_probe(self.clang,self.link,self.sdk,self.out,lambda _:None)
        build=job/'build-report.json';b=json.loads(build.read_text());device=job/'gpu-report.json';ipa=job/'FusionGPUProbe.ipa'
        d={'schema':2,'probe_id':b['probe_id'],'shader_sha256':b['shader_sha256'],'passed':True,'gameplay_verified':False,'gpu':'Synthetic fixture','os':'Fixture OS','native_bc':False,'tests':[{'format':f,'fixture':g,'passed':True,'estimated_error':1,'sample_max_error':2} for f in (1,2,3) for g in ('endpoints','gradient')]}
        return build,device,ipa,d
    def check_report(self,change=None):
        b,p,i,d=self.reports()
        if change:change(d)
        p.write_text(json.dumps(d))
        return gp.import_device_report(b,p,i)
    def test_import_matches(self):
        r=self.check_report();self.assertEqual(r['status'],'reported_synthetic_pass');self.assertFalse(r['hardware_attestation_verified']);self.assertFalse(r['gameplay_verified'])
    def test_import_wrong_identity(self):
        with self.assertRaisesRegex(BuildError,'identity mismatch'):self.check_report(lambda d:d.update(probe_id='0'*32))
    def test_import_duplicate_fixture(self):
        with self.assertRaisesRegex(BuildError,'duplicate'):self.check_report(lambda d:d['tests'].__setitem__(1,d['tests'][0]))
    def test_import_rejects_fake_pass(self):
        with self.assertRaisesRegex(BuildError,'channel errors'):self.check_report(lambda d:d['tests'][0].update(sample_max_error=3))
    def test_import_incomplete(self):
        def fail(d):d['tests'].pop();d['passed']=False
        self.assertEqual(self.check_report(fail)['status'],'reported_failed_or_incomplete')
    def test_import_rejects_missing_test(self):
        with self.assertRaisesRegex(BuildError,'conflicts'):self.check_report(lambda d:d['tests'].pop())
    def test_import_rejects_mismatched_ipa(self):
        b,p,i,d=self.reports();p.write_text(json.dumps(d))
        with zipfile.ZipFile(i,'a') as z:z.writestr('different.txt','changed')
        with self.assertRaises(BuildError):gp.import_device_report(b,p,i)
