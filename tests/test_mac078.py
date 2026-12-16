import os, plistlib, tempfile, unittest, zipfile
from pathlib import Path
from unittest.mock import patch
from contextlib import nullcontext
from fusioncore import mac077 as mac
from fusioncore.build import BuildError
from ci import mac_release, private_build

class Mac078Tests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);self.root=Path(t.name)
        self.lock=self.root/'dmsh_chain.lock';self.lock.write_text('metal_macosx\tMetal mac\nmetal_iphoneos\tMetal ios\n')
    def test_exact_lock(self):
        self.assertEqual(mac.check_toolchain_versions('Xcode 27.2\nBuild version X','Metal ios\nTarget blah',self.lock,'iphoneos'),'Metal ios')
    def test_reject_wrong_xcode(self):
        with self.assertRaisesRegex(BuildError,'Xcode 27.2'):mac.check_toolchain_versions('Xcode 27.3','Metal ios',self.lock,'iphoneos')
    def test_reject_wrong_metal(self):
        with self.assertRaisesRegex(BuildError,'Metal compiler'):mac.check_toolchain_versions('Xcode 27.2','Metal mac',self.lock,'iphoneos')
    def test_mac_only_setup(self):
        with patch.object(mac,'require_mac'),patch.object(mac,'locations',return_value=(self.root,self.root/'engine',self.root/'python')),patch.object(mac,'lock',return_value=nullcontext()),patch.object(mac,'prepare',return_value=(self.root,self.root/'python',{})),patch.object(mac,'preflight') as p:
            mac.setup(self.root,target='mac-app');p.assert_called_once_with(self.root,{},print,'mac-app')
    def test_both_setup(self):
        with patch.object(mac,'require_mac'),patch.object(mac,'locations',return_value=(self.root,self.root/'engine',self.root/'python')),patch.object(mac,'lock',return_value=nullcontext()),patch.object(mac,'prepare',return_value=(self.root,self.root/'python',{})),patch.object(mac,'preflight') as p:
            mac.setup(self.root);self.assertEqual([c.args[-1] for c in p.call_args_list],['ios','mac-app'])
    def test_invalid_target(self):
        with self.assertRaises(BuildError):mac.setup(self.root,target='bad')
    def test_private_target(self):
        self.assertEqual(private_build.target_for('mac-app','darwin'),'mac-app');self.assertEqual(private_build.target_for('ios','win32'),'ios')
        with self.assertRaises(RuntimeError):private_build.target_for('mac-app','win32')
        with self.assertRaises(RuntimeError):private_build.target_for('bad','darwin')
    def test_mac_app_payload(self):
        exe=self.root/'fake-native-launcher';exe.write_bytes(b'fixture')
        app=mac_release.assemble(self.root/'NXFusion.app',exe)
        plist=plistlib.loads((app/'Contents/Info.plist').read_bytes());self.assertEqual(plist['CFBundleIdentifier'],'org.nxfusion.studio');self.assertEqual(plist['CFBundleShortVersionString'],mac_release.VERSION)
        self.assertEqual(plist['CFBundleVersion'],mac_release.BUILD)
        self.assertEqual(plist['LSMinimumSystemVersion'],'13.0')
        payload=app/'Contents/Resources/Studio';self.assertTrue((payload/'bootstrap.py').is_file());self.assertTrue((payload/'fusioncore/mac077.py').is_file());self.assertFalse((payload/'NXFusion.exe').exists());self.assertFalse((payload/'.github').exists())
        self.assertEqual((app/'Contents/MacOS/NXFusion').read_bytes(),b'fixture')
    def test_mac_dmg_not_faked_on_linux(self):
        with patch.object(mac_release.sys,'platform','linux'):
            with self.assertRaises(RuntimeError):mac_release.build(self.root)
    def test_workflows_private_and_native(self):
        root=mac_release.ROOT
        p=(root/'.github/workflows/private-ipa.yml').read_text();self.assertIn('github.event.repository.private == true',p);self.assertIn('GAME_TARGET: ${{ inputs.target }}',p)
        w=(root/'.github/workflows/mac-validation.yml').read_text();self.assertIn('runs-on: xcode-27',w);self.assertIn('ci.mac_native_check',w);self.assertIn('ci.mac_release',w)

class MacExecutableTests(unittest.TestCase):
    def test_platform_and_file_kind(self):
        import struct
        with tempfile.TemporaryDirectory() as t:
            path=Path(t)/'test'
            for platform in (1,2):
                cmd=struct.pack('<6I',0x32,24,platform,0,0,0)+struct.pack('<IIQQ',0x80000028,24,0,0)
                path.write_bytes(struct.pack('<8I',0xfeedfacf,0x100000c,0,2,2,len(cmd),0,0)+cmd)
                self.assertTrue(mac.inspect_macho(path,platform))
                with self.assertRaises(BuildError):mac.inspect_macho(path,3-platform)
            path.write_bytes(b'not a binary')
            with self.assertRaises(BuildError):mac.inspect_macho(path,1)

if __name__=='__main__':unittest.main()
