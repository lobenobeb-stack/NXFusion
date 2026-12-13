import json, os, subprocess, tempfile, unittest, zipfile
from pathlib import Path
from unittest.mock import patch
from fusioncore import windows_build as w
from fusioncore.build import BuildError
from tests import test_ipa_guard

class WindowsBuildTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.home=Path(self.temp.name);self.root=self.home/'source';self.root.mkdir()
        self.game=self.home/'game';self.game.mkdir();self.out=self.home/'out'
        for f in w.REQUIRED:
            p=self.root/f;p.parent.mkdir(parents=True,exist_ok=True);p.write_text('# fixture\n')
        (self.root/'dm/host').mkdir(parents=True)
        p=self.root/'dm/games/040091C0232EE000/game.tsv';p.parent.mkdir(parents=True);p.write_text('name\tFixture\nbuild\tv262144\tv262144\tmain=fixture\n')
        self.info={'head':'1'*40,'dirty':False,'path':str(self.root)}
        self.mock=patch.object(w,'status',return_value=self.info);self.mock.start();self.addCleanup(self.mock.stop)
        self.pf=patch('fusioncore.windows_preflight.preflight',return_value=(self.home/'preflight',{'status':'toolchain_preflight_passed'}));self.pfmock=self.pf.start();self.addCleanup(self.pf.stop)
    def test_profiles(self):
        p=w.profiles(self.root);self.assertEqual(p['profile_count'],1);self.assertFalse(p['profiles'][0]['device_verified']);self.assertEqual(w.profile_state(self.root,'040091C0232EE000','v262144'),'exact_version_listed');self.assertEqual(w.profile_state(self.root,'040091C0232EE000','v0'),'other_version_listed');self.assertEqual(w.profile_state(self.root,'0000000000000000','v0'),'no_profile')
    def test_environment(self):
        with patch.dict(os.environ,{'DM_SKIP':'1','ALLOW_DAMAGED':'1','PYTHONPATH':'untrusted','J':'99','NXW_SPLIT_DATA':'1'}):
            e=w.env_for(1);self.assertNotIn('DM_SKIP',e);self.assertNotIn('ALLOW_DAMAGED',e);self.assertNotIn('PYTHONPATH',e);self.assertEqual(e['J'],'1');self.assertEqual(e['NXW_SPLIT_DATA'],'0')
        with self.assertRaises(BuildError):w.env_for(0)
    def run_build(self,title='040091C0232EE000',version='v262144',experimental=False,doctor=0,exitcode=0,valid=True,gpu_astc=None,copy_setting=True,linked_hook=True):
        self.cmd=None
        def runner(cmd,root,env,emit):
            self.cmd=list(map(str,cmd));p=Path(self.cmd[self.cmd.index('-o')+1]);
            if valid:
                marker=b'DM_FUSION_GPU_ASTC\0NXFusion ASTC pipeline unavailable: %s\0'
                test_ipa_guard.IPA().fixture(p,extra_executable=marker if linked_hook and '--env-file' in self.cmd else b'')
                if copy_setting and '--env-file' in self.cmd:
                    setting=Path(self.cmd[self.cmd.index('--env-file')+1])
                    with zipfile.ZipFile(p,'a') as z:
                        z.write(setting,'Payload/A.app/dm/env.txt')
            else:p.write_bytes(b'not ipa')
            return exitcode
        with patch.object(w.sys,'platform','win32'),patch.object(w,'doctor',return_value=doctor),patch.object(w,'run_stream',side_effect=runner):
            return w.build(self.root,self.game,title,version,self.out,experimental=experimental,log=lambda _:None,gpu_astc=gpu_astc)
    def test_success_structure_only(self):
        job=self.run_build();r=json.loads((job/'build-report.json').read_text());self.assertEqual(r['status'],'ipa_structurally_valid');self.assertFalse(r['playable_verified']);self.assertIn('--no-split-data',self.cmd);self.assertNotIn('--provisional',self.cmd);self.assertIn('--work-dir',self.cmd);self.assertFalse(list(self.out.rglob('.nxfusion-build-lock')))
    def test_unknown_refused(self):
        with self.assertRaisesRegex(BuildError,'Version not explicitly listed'):self.run_build(title='0000000000000000')
        self.assertIsNone(self.cmd)
    def test_unknown_opt_in(self):
        self.run_build(title='0000000000000000',experimental=True);self.assertIn('--provisional',self.cmd)
    def test_other_version_not_force_provisional(self):
        self.run_build(version='v0',experimental=True);self.assertNotIn('--provisional',self.cmd)
    def test_doctor_failure(self):
        with self.assertRaisesRegex(BuildError,'dependency check failed'):self.run_build(doctor=1)
        self.assertIsNone(self.cmd)
    def test_preflight_failure_stops_driver(self):
        self.pfmock.return_value=(self.home/'preflight',{'status':'failed'})
        with self.assertRaisesRegex(BuildError,'preflight failed'):self.run_build()
        self.assertIsNone(self.cmd)
    def test_driver_failure(self):
        with self.assertRaisesRegex(BuildError,'returned 9'):self.run_build(exitcode=9)
        self.assertFalse(list(self.out.rglob('.nxfusion-build-lock')))
    def test_invalid_ipa(self):
        with self.assertRaises(BuildError):self.run_build(valid=False)
        self.assertFalse(list(self.out.rglob('.nxfusion-build-lock')))
    def test_existing_work_folder(self):
        (self.game/'extract').mkdir()
        with self.assertRaisesRegex(BuildError,'bare extraction'):self.run_build()
    def test_lock(self):
        cache=w.cache_path(self.out,self.game.resolve(),'040091C0232EE000','v262144',self.info,w.input_fingerprint(self.game),self.out/'unused')
        lock=cache/'.nxfusion-build-lock';lock.mkdir(parents=True)
        with self.assertRaisesRegex(BuildError,'locked'):self.run_build()
        self.assertTrue(lock.is_dir())

    def test_cache_content_change_same_size_and_timestamp(self):
        f=self.game/'fixture.nsp';f.write_bytes(b'AAAA');before=f.stat()
        self.run_build();first=self.cmd[self.cmd.index('--work-dir')+1]
        f.write_bytes(b'BBBB');os.utime(f,ns=(before.st_atime_ns,before.st_mtime_ns))
        self.run_build();second=self.cmd[self.cmd.index('--work-dir')+1]
        self.assertNotEqual(first,second)
        self.run_build();self.assertEqual(second,self.cmd[self.cmd.index('--work-dir')+1])
    def test_dirty_checkout_never_reuses_cache(self):
        self.info['dirty']=True
        self.run_build();first=self.cmd[self.cmd.index('--work-dir')+1]
        self.run_build();self.assertNotEqual(first,self.cmd[self.cmd.index('--work-dir')+1])
    def test_mutated_input_not_accepted(self):
        manifest=w.input_fingerprint(self.game)
        with patch.object(w,'input_fingerprint',side_effect=[manifest,dict(manifest,sha256='changed')]):
            with self.assertRaisesRegex(BuildError,'changed during compilation'):self.run_build()
        report=json.loads(next(self.out.rglob('build-report.json')).read_text())
        self.assertEqual(report['status'],'failed')
    def test_fingerprint_paths_matter(self):
        f=self.game/'a.nsp';f.write_bytes(b'fixture');first=w.input_fingerprint(self.game);f.rename(self.game/'b.nsp')
        self.assertNotEqual(first,w.input_fingerprint(self.game))
    def test_refuse_nested_output(self):
        self.out=self.game/'out'
        with self.assertRaisesRegex(BuildError,'outside'):self.run_build()

    def test_gpu_hook_auto_bundles_setting(self):
        with patch('fusioncore.renderer_audit.audit',return_value={'status':'reviewed_gpu_hook_present','opt_in_gpu_hook_source_present':True}):
            job=self.run_build()
            self.assertIn('--env-file',self.cmd)
            report=json.loads((job/'build-report.json').read_text())
            self.assertTrue(report['gpu_texture']['bundled_setting_verified'])
            self.assertTrue(report['gpu_texture']['linked_marker_verified'])
            self.assertFalse(report['gpu_texture']['device_execution_verified'])
            self.assertEqual(report['cache_policy'],'isolated_gpu_build')
            self.run_build(gpu_astc=False)
            self.assertNotIn('--env-file',self.cmd)
            with self.assertRaisesRegex(BuildError,'GPU texture setting missing'):
                self.run_build(copy_setting=False)
            with self.assertRaisesRegex(BuildError,'GPU renderer markers missing'):
                self.run_build(linked_hook=False)

    def test_unverified_gpu_request_refused(self):
        with self.assertRaisesRegex(BuildError,'reviewed source hook'):
            self.run_build(gpu_astc=True)
        self.assertIsNone(self.cmd)

    def test_gpu_source_change_during_build_rejected(self):
        before={'status':'reviewed_gpu_hook_present','opt_in_gpu_hook_source_present':True,
                'files':[{'path':'renderer','actual_git_blob':'old'}]}
        after=dict(before,files=[{'path':'renderer','actual_git_blob':'new'}])
        with patch('fusioncore.renderer_audit.audit',side_effect=[before,after]):
            with self.assertRaisesRegex(BuildError,'Reviewed renderer changed'):
                self.run_build()
