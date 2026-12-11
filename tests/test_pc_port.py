import plistlib
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pc_port as pc


class PortTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()

    def touch(self, path):
        p = self.root / path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.touch()
        return p

    def test_cmake(self):
        self.touch('CMakeLists.txt')
        self.assertEqual(pc.inspect_source(self.root), 'cmake-source')

    def test_xcode(self):
        self.touch('Game.xcodeproj/project.pbxproj')
        self.assertEqual(pc.inspect_source(self.root/'Game.xcodeproj'), 'xcode-project')

    def test_workspace(self):
        self.touch('Game.xcworkspace/contents.xcworkspacedata')
        self.assertEqual(pc.inspect_source(self.root/'Game.xcworkspace'), 'xcode-workspace')

    def test_windows_binary(self):
        with self.assertRaisesRegex(ValueError, 'Windows binaries'):
            pc.inspect_source(self.touch('game.exe'))
        with self.assertRaisesRegex(ValueError, 'Windows binary folder'):
            pc.inspect_source(self.root)

    def test_unity(self):
        self.touch('ProjectSettings/ProjectVersion.txt')
        (self.root/'Assets').mkdir()
        self.assertEqual(pc.inspect_source(self.root), 'unity-source-needs-ios-export')

    def test_unreal(self):
        self.touch('Game.uproject')
        self.assertEqual(pc.inspect_source(self.root), 'unreal-source-needs-ios-export')

    def test_godot(self):
        self.touch('project.godot')
        self.assertEqual(pc.inspect_source(self.root), 'godot-source-needs-ios-export')

    def test_path_escape(self):
        with self.assertRaises(ValueError): pc.inside(self.root, '../outside')
        with self.assertRaises(ValueError): pc.inside(self.root, '/tmp')
        (self.root/'link').symlink_to(self.root.parent, target_is_directory=True)
        with self.assertRaises(ValueError): pc.inside(self.root, 'link')

    def test_app_selection(self):
        app = self.root/'Release-iphoneos'/'Game.app'
        app.mkdir(parents=True)
        self.assertEqual(pc.select_app(self.root, 'Game.app'), app)
        (self.root/'other'/'Game.app').mkdir(parents=True)
        with self.assertRaisesRegex(ValueError, 'found 2'): pc.select_app(self.root, 'Game.app')
        with self.assertRaises(ValueError): pc.select_app(self.root, '../Game.app')

    def test_plist_device(self):
        exe = self.touch('Game.app/Game')
        info = {'CFBundleExecutable':'Game','CFBundleIdentifier':'org.example.game','CFBundlePackageType':'APPL','CFBundleSupportedPlatforms':['iPhoneOS']}
        plist = exe.parent/'Info.plist'
        plist.write_bytes(plistlib.dumps(info))
        self.assertEqual(pc.app_info(exe.parent)[1], exe)
        info['CFBundleSupportedPlatforms'] = ['iPhoneSimulator']
        plist.write_bytes(plistlib.dumps(info))
        with self.assertRaisesRegex(ValueError, 'Not a device'): pc.app_info(exe.parent)
        info['CFBundleSupportedPlatforms'] = ['iPhoneOS']
        info['CFBundleExecutable'] = '../Game'
        plist.write_bytes(plistlib.dumps(info))
        with self.assertRaisesRegex(ValueError, 'Invalid app executable'): pc.app_info(exe.parent)

    def test_macho_validation(self):
        with patch.object(pc, 'capture', side_effect=['arm64\n','  platform IOS\n']): pc.validate_binary('Game')
        with patch.object(pc, 'capture', side_effect=['arm64\n','  platform IOSSIMULATOR\n']):
            with self.assertRaises(ValueError): pc.validate_binary('Game')
        with patch.object(pc, 'capture', return_value='x86_64\n'):
            with self.assertRaises(ValueError): pc.validate_binary('Game')

    def test_build_command_cmake(self):
        with patch.object(pc, 'run') as run:
            pc.build_source('cmake-source', self.root, 'Game', self.root/'work')
            self.assertIn('-DCMAKE_SYSTEM_NAME=iOS', run.call_args_list[0].args[0])
            self.assertIn('Game', run.call_args_list[1].args[0])

    def test_build_command_xcode(self):
        with patch.object(pc, 'run') as run:
            pc.build_source('xcode-project', self.root, 'Game', self.root/'work')
            self.assertIn('generic/platform=iOS', run.call_args.args[0])
            self.assertIn('CODE_SIGNING_ALLOWED=NO', run.call_args.args[0])

    def test_no_build_for_unity_export(self):
        with self.assertRaisesRegex(ValueError,'export an iOS Xcode project'):
            pc.build_source('unity-source-needs-ios-export', self.root, 'Game', self.root/'work')

if __name__ == '__main__': unittest.main()
