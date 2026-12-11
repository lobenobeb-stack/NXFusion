import json, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from fusioncore import next_windows as n
from fusioncore.build import BuildError
from fusioncore.nup_input import Nup
from tests.test_nup069 import fixture, TID

class RegisteredTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);self.root=Path(t.name).resolve()
        self.source=fixture(self.root/'game.nup');self.version='v262144'
        with Nup(self.source) as f: self.mods=f.inspect(TID,self.version)['modules']
        self.profile={'builds':{self.version:{'modules':self.mods}},'recommended':self.version}
    def test_pin_isolated(self):
        slot,adapter,py=n.locations(self.root)
        self.assertEqual(n.PIN,'8194fbd4cb09433612ca48b576b3407fcaf6502e')
        self.assertIn('fusion076-',str(slot));self.assertNotIn(n.PREVIOUS_PIN[:12],str(slot))
    def test_exact_ids(self):
        self.assertEqual(len(n.check_nup_modules(self.source,TID,self.version,self.profile)),2)
    def test_mismatched_module(self):
        self.profile['builds'][self.version]['modules']['main']='ab'*16
        with self.assertRaisesRegex(BuildError,'differ'):n.check_nup_modules(self.source,TID,self.version,self.profile)
    def test_bad_payload(self):
        fixture(self.source,bad=True)
        with self.assertRaisesRegex(BuildError,'SHA-256'):n.check_nup_modules(self.source,TID,self.version,self.profile)
    def test_package_folder(self):
        source=self.root/'packages';source.mkdir();(source/'base.nsp').touch();(source/'update.nsp').touch()
        self.assertTrue(n.package_input(source));self.assertTrue(n.package_input(source/'base.nsp'))
        (source/'game.nup').touch()
        with self.assertRaises(BuildError):n.package_input(source)
    def test_unknown_never_default(self):
        d=dict(title=TID,versions=[self.version],version=self.version)
        with self.assertRaisesRegex(BuildError,'registered profile'):n.select_profile(d,None)
    def test_provisional_not_allowed_in_main_builder(self):
        with patch.object(n.sys,'platform','win32'):
            with self.assertRaisesRegex(BuildError,'does not generate'):n.build(self.root,self.source,'','auto',self.root/'out',allow_experimental=True)
    def test_bundle(self):
        n.verify_bundle({'bundle_id':'org.nxnative.'+TID.lower()},TID)
        for v in (None,'org.nxnative.wrong','org.nxnative.'+TID.lower()+'.bad'):
            with self.assertRaises(BuildError):n.verify_bundle({'bundle_id':v},TID)
    def test_reuse_tool_paths(self):
        sdk=self.root/'iPhoneOS27.2.sdk';sdk.mkdir();(sdk/'SDKSettings.json').touch()
        metal=self.root/'metal';metal.mkdir();(metal/'metal.exe').touch();(metal/'metallib.exe').touch()
        old=self.root/'upstream-runtimes'/('fusion075-'+n.PREVIOUS_PIN[:12])/'toolchain.json';old.parent.mkdir(parents=True);old.write_text(json.dumps(dict(ios_sdk=str(sdk),metal_dir=str(metal),untrusted='ignored')))
        slot,_,_=n.locations(self.root);slot.mkdir(parents=True)
        n.inherit_tool_config(self.root,slot,lambda _:None)
        self.assertEqual(json.loads((slot/'toolchain.json').read_text()),dict(ios_sdk=str(sdk),metal_dir=str(metal)))
        self.assertIn('untrusted',json.loads(old.read_text()))
    def test_unsupported_legacy_still_blocked(self):
        with self.assertRaises(BuildError):n.device_policy(self.root,TID,'a16')
    def test_new_ui_and_pending_output(self):
        studio=(Path(n.__file__).parents[1]/'studio.py').read_text()
        self.assertNotIn('self.experimental_profiles',studio)
        self.assertIn('Registered games and updates',studio)
        code=Path(n.__file__).read_text()
        self.assertIn("ipa=job/'game.pending.ipa'",code)
        self.assertIn('os.replace(ipa,final_ipa)',code)
        self.assertNotIn("cmd+=['--profile-out'",code)

if __name__=='__main__':unittest.main()
