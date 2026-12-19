import importlib.util, json, plistlib, tempfile, unittest
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import prepare, audit_engine

class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
    def write(self,name,s):
        p=self.root/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(s if isinstance(s,bytes) else s.encode());return p
    def fixture(self):
        self.write('scripts/rust-shader-chain.txt','802d58183c87\n')
        self.write('sidestore/engine-inputs.env','ENGINE_INPUTS_SHA256='+prepare.PINS['engine_archive_sha256']+'\n')
        self.write('ios-app/project.yml','PRODUCT_BUNDLE_IDENTIFIER: dev.ibuilder.app\nMARKETING_VERSION: "0.2.6"\n')
        self.write('ios-app/HyperCore/Support/Info.plist',plistlib.dumps({'CFBundleDisplayName':'iBuilderNX','IBNXReportEmail':'example@example.invalid','BGTaskSchedulerPermittedIdentifiers':['dev.ibuilder.app.build.*']}))
        self.write('scripts/verify-ipa.sh','EXPECT_ID="dev.ibuilder.app"\nEXPECT_NAME="iBuilderNX"\n')
        self.write('ios-app/HyperCore/Settings/SettingsHome.swift','            SectionLabel(title: "Diagnostics")\n')
        self.write('ios-app/HyperCore/Engine/BackgroundTaskIDs.swift','let prefix = "dev.ibuilder.app"\n')
        return [p.relative_to(self.root).as_posix() for p in self.root.rglob('*') if p.is_file()]
    def test_branding_and_ids(self):
        changes=prepare.modifications(self.root,self.fixture(),verify=False)
        d=plistlib.loads(changes['ios-app/HyperCore/Support/Info.plist']);self.assertEqual(d['CFBundleDisplayName'],'NXFusion');self.assertEqual(d['IBNXReportEmail'],'');self.assertEqual(d['BGTaskSchedulerPermittedIdentifiers'],['org.nxfusion.mobile.build.*'])
        self.assertIn(b'org.nxfusion.mobile',changes['ios-app/HyperCore/Engine/BackgroundTaskIDs.swift'])
        self.assertIn(b'NXFusionCompatibilityCard()',changes['ios-app/HyperCore/Settings/SettingsHome.swift'])
        self.assertIn(prepare.PINS['mobile_version'].encode(),changes['ios-app/project.yml'])
        self.assertEqual(d['NXFusionEngineInfo']['mobile_chain'],prepare.PINS['mobile_chain'])
        self.assertEqual(d['NXFusionEngineInfo']['reviewed_latest_chain'],prepare.PINS['reviewed_latest_chain'])
        self.assertIn(b'UpstreamProfilesCard()',changes['ios-app/HyperCore/Settings/SettingsHome.swift'])
    def test_old_display_names(self):
        files=self.fixture()
        labels='ios-app/HyperCore/Localization/en.lproj/Localizable.strings'
        self.write(labels,'"Open NXBuilder" = "Open iBuilderNX";')
        changes=prepare.modifications(self.root,files+[labels],verify=False)
        self.assertEqual(changes[labels],b'"Open NXFusion" = "Open NXFusion";')

    def test_controller_presets_are_integrated(self):
        f=self.fixture()
        editor='ios-app/HyperCore/Library/TouchLayoutEditor.swift'
        self.write(editor,'    @State private var padOpacity = 1.0\n            sliderRow("Taille", value: Binding(')
        changes=prepare.modifications(self.root,f+[editor],verify=False)
        self.assertIn(b'T.fusionPreset',changes[editor])
        self.assertIn(b'fusionPresetHistory.apply(moves, to: &layout, set: set)',changes[editor])
        self.assertIn(b'fusionPresetHistory.undo(&layout, set: set)',changes[editor])
        self.assertIn(b'nxfusion-touch-presets',changes[editor])
        self.assertIn(b'case standard, compact, fighting, racing',changes['ios-app/HyperCore/Library/NXFusionTouchPresets.swift'])
        self.write(editor,'unexpected upstream code')
        with self.assertRaises(ValueError):prepare.modifications(self.root,f+[editor],verify=False)
    def test_original_mobile_core_is_staged(self):
        tracked = self.fixture()
        bridge = 'ios-app/HyperCore/Support/Bridging-Header.h'
        self.write(bridge, '// Existing bridge\n')
        changes = prepare.modifications(self.root, tracked + [bridge], verify=False)
        prefix = 'ios-app/HyperCore/NXFusionCore/'
        for name in ('FusionMobileCore.cpp', 'FusionMobileCore.h', 'guest_kernel.hpp', 'runtime_texture.cpp', 'runtime_texture.h', 'texture_upload.hpp'):
            self.assertIn(prefix + name, changes)
        self.assertIn(b'FusionMobileCore.h', changes[bridge])
        self.assertIn(b'NXFusionCore.h', changes[bridge])
        self.assertIn(b'nxfusion_arcade_move', changes[prefix + 'NXFusionArcade.cpp'])
        self.assertEqual(changes['ios-app/project.yml'].count(b'CLANG_CXX_LANGUAGE_STANDARD:'), 1)
        for scene in ['Aurora', 'Ocean', 'Graphite', 'Ember']:
            asset = prepare.APP + 'Assets.xcassets/Fusion' + scene + '.dataset/'
            self.assertEqual(len(changes[asset + 'scene.bin']), 320 * 128 // 2)
            self.assertIn(b'scene.bin', changes[asset + 'Contents.json'])
        self.assertIn(b'CLANG_CXX_LANGUAGE_STANDARD: "c++17"', changes['ios-app/project.yml'])
        self.assertIn(b'NXFusionMobileLab()', changes['ios-app/HyperCore/Settings/SettingsHome.swift'])
        d = plistlib.loads(changes['ios-app/HyperCore/Support/Info.plist'])
        self.assertIn('bloxicon', [row['id'] for row in d['NXFusionHomebrewCatalog']])
        self.assertGreaterEqual(len(d['NXFusionHomebrewCatalog']), 10)
        self.assertEqual(len(d['NXFusionChallenges']), 3)
    def test_refuse_changed_chain(self):
        f=self.fixture();self.write('scripts/rust-shader-chain.txt','297be8ad2fb8\n')
        with self.assertRaises(ValueError):prepare.modifications(self.root,f,verify=False)
    def test_refuse_changed_archive(self):
        f=self.fixture();self.write('sidestore/engine-inputs.env','ENGINE_INPUTS_SHA256=bad\n')
        with self.assertRaises(ValueError):prepare.modifications(self.root,f,verify=False)
    def test_exact_source_guard(self):
        f=self.fixture()
        with self.assertRaises(ValueError):prepare.modifications(self.root,f)
    def test_refuse_duplicate_anchor(self):
        f=self.fixture();self.write('ios-app/HyperCore/Settings/SettingsHome.swift','            SectionLabel(title: "Diagnostics")\n'*2)
        with self.assertRaises(ValueError):prepare.modifications(self.root,f,verify=False)
    def test_refuse_existing_workspace(self):
        with self.assertRaises(ValueError):prepare.prepare(self.root)
    def test_no_profile_not_verified(self):
        r=audit_engine.audit(self.root,'802d58183c87');self.assertFalse(r['persona3_reload']['profile_present']);self.assertFalse(r['gameplay_verified'])
    def test_registered_profile_not_playability(self):
        self.write('dm/games/040091C0232EE000/game.tsv','build\tv262144\tv262144\tmain=d6c415c3d1ff71490b10784f46ec5c2a\n')
        self.write('dm/gfx/nvn/nvn_mtl.m','supportsBCTextureCompression DM_NO_BC_ASTC')
        r=audit_engine.audit(self.root,'802d58183c87');self.assertTrue(r['persona3_reload']['registered_v262144_main']);self.assertFalse(r['persona3_reload']['iphone_boot_verified']);self.assertTrue(r['texture_source']['astc_marker']);self.assertFalse(r['texture_source']['hardware_verified'])
    def test_audit_wrong_chain(self):
        with self.assertRaises(ValueError):audit_engine.audit(self.root,'297be8ad2fb8')

if __name__=='__main__':unittest.main()
