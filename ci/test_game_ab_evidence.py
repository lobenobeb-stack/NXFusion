import copy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from ci import game_ab_evidence as g

COMMIT='a'*40

def report(mode='baseline',target='ios'):
    return {'target':target,'status':g.FILES[target][1],'engine_pin':g.PIN,'title_id':'040091C0232EE000','version':'v262144',
            'input_manifest':{'sha256':'b'*64,'bytes':123},'toolchain':{'compile_link_metal_passed':True,'metal_lock_matched':True,'xcode':'Xcode 27.2\nBuild version fixture','metal':'Metal fixture','sdk_version':'27.2','sdk':'SECRET_PATH'},
            'production_graphics':{'mode':mode,'pin':g.PIN,'source_blob':g.BLOB,'header_sha256':None if mode=='baseline' else 'c'*64,'overlay_sha256':None if mode=='baseline' else 'd'*64,
                                   **({'original_blob':g.BLOB,'patched_blob':'e'*40,'source_overlay_applied':True} if mode=='fusion' else {})},'error':'SECRET_URL'}

def pkg(mode='baseline',target='ios'):
    return {'filename':g.FILES[target][0], 'bytes':len(mode),'sha256':hashlib.sha256(mode.encode()).hexdigest()}

def make(mode='baseline',target='ios'):
    return g.build_manifest(report(mode,target),pkg(mode,target),COMMIT,mode)

class TestAB(unittest.TestCase):
    def test_pair(self):
        self.assertTrue(g.compare(make(),make('fusion'))['paired_builds'])
        self.assertFalse(g.compare(make(),make('fusion'))['gameplay_verified'])
    def test_mac_pair(self):self.assertEqual(g.compare(make(target='mac-app'),make('fusion','mac-app'))['target'],'mac-app')
    def test_mismatch(self):
        for key in ('commit','title_id','version','target','input_sha256','input_bytes','toolchain_identity','persona_overlay','source_blob','engine_pin'):
            with self.subTest(key=key):
                f=make('fusion');f[key]='mismatch'
                with self.assertRaises(ValueError):g.compare(make(),f)
    def test_same_package(self):
        f=make('fusion');f['package']=make()['package']
        with self.assertRaises(ValueError):g.compare(make(),f)
    def test_mode(self):
        with self.assertRaises(ValueError):g.compare(make('fusion'),make())
        with self.assertRaises(ValueError):g.build_manifest(report(),pkg(),COMMIT,'fusion')
    def test_missing_overlay(self):
        r=report('fusion');r['production_graphics'].pop('source_overlay_applied')
        with self.assertRaises(ValueError):g.build_manifest(r,pkg('fusion'),COMMIT,'fusion')
    def test_wrong_blob(self):
        r=report('fusion');r['production_graphics']['original_blob']='f'*40
        with self.assertRaises(ValueError):g.build_manifest(r,pkg('fusion'),COMMIT,'fusion')
    def test_failed_build(self):
        r=report();r['status']='failed'
        with self.assertRaises(ValueError):g.build_manifest(r,pkg(),COMMIT,'baseline')
    def test_toolchain(self):
        r=report();r['toolchain']['metal_lock_matched']=False
        with self.assertRaises(ValueError):g.build_manifest(r,pkg(),COMMIT,'baseline')
    def test_persona(self):
        b=report();f=report('fusion');p={'rewrite_verified':True,'patch_sha256':'1'*64,'gate_sha256':'2'*64}
        b['p3r_compatibility']=p;f['p3r_compatibility']=p
        self.assertTrue(g.compare(g.build_manifest(b,pkg(),COMMIT,'baseline'),g.build_manifest(f,pkg('fusion'),COMMIT,'fusion'))['paired_builds'])
        f['p3r_compatibility']={**p,'rewrite_verified':False}
        with self.assertRaises(ValueError):g.build_manifest(f,pkg('fusion'),COMMIT,'fusion')
    def test_exclude_secrets(self):
        self.assertNotIn('SECRET',json.dumps(make()))
    def test_verify_package(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/'game.ipa';p.write_bytes(b'baseline');g.verify_package(make(),t)
            p.write_bytes(b'corrupt')
            with self.assertRaises(ValueError):g.verify_package(make(),t)
    def test_record(self):
        with tempfile.TemporaryDirectory() as t:
            env={'RUNNER_TEMP':t,'GITHUB_RUN_ID':'1','GITHUB_RUN_ATTEMPT':'1','GITHUB_SHA':COMMIT,'NXFUSION_TEXTURE_ENGINE':'fusion'}
            root=g.job_root(env);dest=root/'deliverable';dest.mkdir(parents=True);(dest/'game.ipa').write_bytes(b'fusion')
            p=root/'out/fusion077-mac-test/build-report.json';p.parent.mkdir(parents=True);p.write_text(json.dumps(report('fusion')))
            g.record(env);self.assertEqual(g.read_json(dest/'game-ab-manifest.json'),make('fusion'));self.assertEqual(g.read_json(dest/'package-integrity.json')['sha256'],pkg('fusion')['sha256'])
    def test_record_no_report(self):
        with tempfile.TemporaryDirectory() as t:
            env={'RUNNER_TEMP':t,'GITHUB_RUN_ID':'1','GITHUB_RUN_ATTEMPT':'1','GITHUB_SHA':COMMIT,'NXFUSION_TEXTURE_ENGINE':'baseline'}
            dest=g.job_root(env)/'deliverable';dest.mkdir(parents=True);(dest/'game.ipa').write_bytes(b'baseline')
            with self.assertRaises(ValueError):g.record(env)
            self.assertFalse((dest/'game-ab-manifest.json').exists())

if __name__=='__main__':unittest.main()
