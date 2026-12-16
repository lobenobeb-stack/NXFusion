import json, os, plistlib, struct, tempfile, unittest
from pathlib import Path
from unittest.mock import patch, Mock
from fusioncore import mac077 as mac
from fusioncore.build import BuildError
from tests.test_nup069 import fixture,TID
from fusioncore.nup_input import Nup
from ci import profile_catalog, private_build
from fusioncore.history import recent_jobs

class Mac077Tests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);self.root=Path(t.name).resolve();self.engine=self.root/'engine'
        self.source=fixture(self.root/'game.nup');self.ver='v262144'
        with Nup(self.source) as n:self.mods=n.inspect(TID,self.ver)['modules']
        p=self.engine/'dm/games'/TID/'game.tsv';p.parent.mkdir(parents=True)
        p.write_text('name\tSynthetic\npackage\t'+self.ver+'\nbuild\t'+self.ver+'\t1.0\t'+'\t'.join(k+'='+v for k,v in self.mods.items())+'\n')
    def test_real_nup_registered_input(self):
        source,title,version,p=mac.select_input(self.engine,self.source,'','auto')
        self.assertEqual((source,title,version),(self.source,TID,self.ver));self.assertEqual(p['name'],'Synthetic')
    def test_unregistered_refused(self):
        with self.assertRaises(BuildError):mac.select_input(self.root,self.source,'','auto')
    def test_mismatch_refused(self):
        p=self.engine/'dm/games'/TID/'game.tsv';p.write_text(p.read_text().replace(self.mods['main'],'aa'*16))
        with self.assertRaisesRegex(BuildError,'differ'):mac.select_input(self.engine,self.source,'','auto')
    def test_non_mac_refused(self):
        with patch.object(mac.sys,'platform','win32'):
            with self.assertRaises(BuildError):mac.require_mac()
    def test_package_requires_keys(self):
        p=self.root/'game.nsp';p.touch()
        with self.assertRaisesRegex(BuildError,'key file'):mac.select_input(self.engine,p,'0100000000000000','v0')
    def test_catalog_counts_eligible_not_gameplay(self):
        p=self.engine/'dm/games'/'0100000000000000'/'game.tsv';p.parent.mkdir();p.write_text('name\tIncomplete\nbuild\tv0\t1.0\n')
        r=profile_catalog.report(self.engine);self.assertEqual(r['profile_count'],2);self.assertEqual(r['registered_main_build_id_count'],1);self.assertEqual(r['gameplay_verified_count'],0)
    def make_app(self,platform=1,bundle=None):
        app=self.root/'game.app';d=app/'Contents/MacOS';d.mkdir(parents=True)
        (app/'Contents/Info.plist').write_bytes(plistlib.dumps({'CFBundleExecutable':'Game','CFBundleIdentifier':bundle or 'org.nxnative.'+TID.lower()}))
        cmds=struct.pack('<6I',0x32,24,platform,0,0,0)+struct.pack('<IIQQ',0x80000028,24,0,0)
        (d/'Game').write_bytes(struct.pack('<8I',0xfeedfacf,0x100000c,0,2,2,len(cmds),0,0)+cmds)
        return app
    def test_truncated_tool_table(self):
        app = self.make_app()
        binary = app / 'Contents/MacOS/Game'
        data = bytearray(binary.read_bytes())
        struct.pack_into('<I', data, 52, 1)
        binary.write_bytes(data)
        with self.assertRaisesRegex(BuildError, 'LC_BUILD_VERSION'):
            mac.validate_app(app, TID)

    def test_valid_app(self):self.assertIn('executable_sha256',mac.validate_app(self.make_app(),TID))
    def test_wrong_platform(self):
        with self.assertRaisesRegex(BuildError,'macOS'):mac.validate_app(self.make_app(2),TID)
    def test_wrong_bundle(self):
        with self.assertRaisesRegex(BuildError,'bundle identifier'):mac.validate_app(self.make_app(bundle='wrong'),TID)
    def test_history_mac(self):
        p=self.root/'fusion077-mac-abc';p.mkdir();(p/'build-report.json').write_text(json.dumps({'schema':1,'title_id':TID,'version':self.ver,'status':'app_structurally_valid'}));self.assertEqual(recent_jobs(self.root)[0]['status'],'app_structurally_valid')
    def test_private_root(self):
        with patch.dict(os.environ,{'RUNNER_TEMP':str(self.root),'GITHUB_RUN_ID':'123','GITHUB_RUN_ATTEMPT':'1'}):self.assertEqual(private_build.job_root(),self.root/'nxfusion-123-1')
        with patch.dict(os.environ,{'RUNNER_TEMP':str(self.root),'GITHUB_RUN_ID':'../bad','GITHUB_RUN_ATTEMPT':'1'}):
            with self.assertRaises(RuntimeError):private_build.job_root()
    def test_preflight_failure_invalidates_old_result(self):
        slot=self.root/'slot';slot.mkdir();env={'PATH':''}
        with patch.object(mac.shutil,'which',return_value=None):
            with self.assertRaises(BuildError):mac.preflight(slot,env)
        self.assertFalse(json.loads((slot/'preflight-ios.json').read_text())['compile_link_metal_passed'])
    def test_build_uses_real_target_and_never_publishes_on_failure(self):
        from contextlib import nullcontext
        from functools import partial
        import subprocess
        # Use a genuine Git checkout; the production overlay must verify HEAD.
        subprocess.run(['git','init','-q',str(self.engine)],check=True)
        mac.production.git(self.engine,'add','.')
        mac.production.git(self.engine,'-c','user.name=NXFusion Test','-c','user.email=test@example.invalid','commit','-m','synthetic engine fixture')
        fixture_pin=mac.production.git(self.engine,'rev-parse','HEAD')
        fixture_overlay=partial(mac.production.engine,pin=fixture_pin)
        slot=self.root/'slot';slot.mkdir();out=self.root/'out'
        with patch.dict(os.environ,{'NXFUSION_TEXTURE_ENGINE':'baseline'}),patch.object(mac.production,'engine',side_effect=fixture_overlay) as overlay,patch.object(mac,'require_mac'),patch.object(mac,'locations',return_value=(slot,self.engine,self.root/'python')),patch.object(mac,'lock',return_value=nullcontext()),patch.object(mac,'prepare',return_value=(self.engine,self.root/'python',{})),patch.object(mac,'preflight',return_value={'test':True}),patch.object(mac,'command',side_effect=BuildError('compiler failed')) as command:
            with self.assertRaisesRegex(BuildError,'compiler failed'):mac.build(self.root,self.source,'','auto',out,'mac-app',log=lambda _:None)
            overlay.assert_called_once()
            args=command.call_args.args[0];self.assertIn('mac-app',args);self.assertIn('--profile-out',args);self.assertNotIn('--provisional',args)
        self.assertFalse(list(out.glob('*/game.app')))
        report=json.loads(next(out.glob('*/build-report.json')).read_text())
        self.assertEqual(report['status'],'failed')
        self.assertEqual(report['failure_stage'],'compile')
        self.assertEqual(report['production_graphics']['mode'],'baseline')
    def test_legacy_windows_unchanged(self):
        self.assertEqual(mac.WINDOWS_PIN,'8194fbd4cb09433612ca48b576b3407fcaf6502e')

if __name__=='__main__':unittest.main()
