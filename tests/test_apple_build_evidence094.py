import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from ci.apple_build_evidence094 import failure_evidence, package_evidence, job_root, write_report

class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name);self.env={'GAME_TARGET':'ios','OUTCOME_BUILD':'failure'}
    def report(self,data):
        p=self.root/'out/fusion077-mac-example/build-report.json';p.parent.mkdir(parents=True,exist_ok=True)
        p.write_text(json.dumps(data));return p
    def test_no_report(self):
        r=failure_evidence(self.root,self.env);self.assertEqual(r['steps']['build'],'failure');self.assertEqual(r['failure_stage'],'unknown')
    def test_valid_report(self):
        self.report({'failure_stage':'compile','failure_kind':'memory','p3r_compatibility':{'rewrite_verified':True},'toolchain':{'compile_link_metal_passed':True}})
        r=failure_evidence(self.root,self.env);self.assertEqual(r['failure_kind'],'memory');self.assertTrue(r['persona_region_rewrite_verified']);self.assertTrue(r['apple_toolchain_passed']);self.assertFalse(r['gameplay_verified'])
    def test_secret_exclusion(self):
        secret='https://secret.example/token'
        self.report({'error':secret,'title_id':secret,'failure_kind':secret,'failure_stage':[secret],'toolchain':{'sdk':secret},'p3r_compatibility':{'rewrite_verified':secret}})
        r=failure_evidence(self.root,{**self.env,'GAME_TARGET':secret,'OUTCOME_BUILD':secret});self.assertNotIn(secret,json.dumps(r));self.assertFalse(r['persona_region_rewrite_verified'])
    def test_bad_report(self):
        p=self.report({});p.write_text('broken');self.assertEqual(failure_evidence(self.root,self.env)['failure_kind'],'unknown')
        p.write_bytes(b'x'*(1024*1024+1));self.assertEqual(failure_evidence(self.root,self.env)['failure_kind'],'unknown')
    def test_ambiguous_report(self):
        self.report({'failure_kind':'memory'});p=self.root/'out/fusion077-mac-other/build-report.json';p.parent.mkdir();p.write_text('{}');self.assertEqual(failure_evidence(self.root,self.env)['failure_kind'],'unknown')
    def test_integrity(self):
        p=self.root/'game.ipa';p.write_bytes(b'fixture');r=package_evidence(self.root);self.assertEqual(r['sha256'],hashlib.sha256(b'fixture').hexdigest());self.assertEqual(r['bytes'],7)
    def test_missing_and_empty(self):
        with self.assertRaises(RuntimeError):package_evidence(self.root)
        (self.root/'game.ipa').touch()
        with self.assertRaises(RuntimeError):package_evidence(self.root)
    def test_two_packages(self):
        for n in ('game.ipa','game.app.zip'):(self.root/n).write_bytes(b'x')
        with self.assertRaises(RuntimeError):package_evidence(self.root)
    def test_job_root(self):
        e={'RUNNER_TEMP':str(self.root),'GITHUB_RUN_ID':'12','GITHUB_RUN_ATTEMPT':'2'};self.assertEqual(job_root(e),self.root.resolve()/'nxfusion-12-2')
        with self.assertRaises(ValueError):job_root({**e,'GITHUB_RUN_ID':'../x'})
    def test_symlinked_runner_base(self):
        actual=self.root/'actual';actual.mkdir()
        alias=self.root/'alias'
        try:alias.symlink_to(actual,target_is_directory=True)
        except (OSError,NotImplementedError):self.skipTest('Directory symlinks unavailable')
        e={'RUNNER_TEMP':str(alias),'GITHUB_RUN_ID':'12','GITHUB_RUN_ATTEMPT':'2'}
        self.assertEqual(job_root(e),actual.resolve()/'nxfusion-12-2')
        (actual/'nxfusion-12-2').symlink_to(actual,target_is_directory=True)
        with self.assertRaises(ValueError):job_root(e)
    def test_exclusive_write(self):
        p=self.root/'report.json';write_report(p,{'ok':True})
        with self.assertRaises(FileExistsError):write_report(p,{'ok':False})
        self.assertEqual(json.loads(p.read_text()),{'ok':True})
if __name__=='__main__':unittest.main()
