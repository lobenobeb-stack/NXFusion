import datetime
import hashlib
from pathlib import Path
import plistlib
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import device


class DeviceTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.app = self.root / "Player.app"
        self.framework = self.app / "Frameworks/DmGameProbe.framework"
        self.framework.mkdir(parents=True)
        self.binary = self.framework / "DmGameProbe"
        self.binary.touch()
        self.engine = "1234567890abcdef"
        (self.app / "Info.plist").write_bytes(plistlib.dumps(dict(CFBundleIdentifier="player")))
        (self.framework / "Info.plist").write_bytes(plistlib.dumps(dict(
            CFBundleIdentifier="player.DmGameProbe", CFBundleExecutable="DmGameProbe",
            CFBundlePackageType="FMWK")))
        (self.app / "HyperBuild.plist").write_bytes(plistlib.dumps(dict(
            framework_id=self.engine, shader_chain=device.PINS["mobile_chain"])))
        self.stamp = self.app / "ExportedGame/documents/gameapp.framework"
        self.stamp.parent.mkdir(parents=True)
        self.stamp.write_text("framework_id=" + self.engine)
        (self.app / "ExportedGame/manifest.tsv").write_text(
            f"framework_id\t{self.engine}\nbundle_id\tplayer\ntitle_id\tgame\nshaders\tpresent\n")

    def test_engine_upgrade(self):
        self.assertEqual(device.inspect(self.app, True), "player")
        for stale in ("", "app_build=old", "framework_id=old", self.stamp.read_text() * 2):
            self.stamp.write_text(stale)
            with self.assertRaises(ValueError):
                device.inspect(self.app, True)

    def test_documents_framework_rejected(self):
        self.framework.rename(self.app / self.framework.name)
        with self.assertRaises(ValueError):
            device.inspect(self.app, True)

    def test_missing_executable(self):
        self.binary.unlink()
        with self.assertRaises(ValueError):
            device.inspect(self.app, True)

    def test_profile(self):
        profile = dict(TeamIdentifier=["TEAM"], ExpirationDate=datetime.datetime(2099, 1, 1),
                       ProvisionedDevices=["phone"], DeveloperCertificates=[b"certificate"],
                       Entitlements={"application-identifier": "TEAM.player",
                                     "com.apple.developer.team-identifier": "TEAM",
                                     "get-task-allow": True,
                                     "com.apple.developer.kernel.increased-memory-limit": True})
        identity = hashlib.sha1(b"certificate").hexdigest()
        device.entitlements(profile, "player", "phone", identity)
        for args in [("other", "phone", identity), ("player", "other", identity), ("player", "phone", "-")]:
            with self.assertRaises(ValueError):
                device.entitlements(profile, *args)

    @patch("device.time.sleep")
    @patch("device.run")
    def test_receipt_required(self, run, sleep):
        def copy(*args):
            if "copy" in args:
                args[-1].write_text("old")
        run.side_effect = copy
        with self.assertRaises(ValueError):
            device.launch(self.app, "phone", "player", self.root)
        run.side_effect = subprocess.CalledProcessError(1, "launch")
        with self.assertRaises(subprocess.CalledProcessError):
            device.launch(self.app, "phone", "player", self.root)

    @patch("device.time.sleep")
    @patch("device.run")
    @patch("device.uuid.uuid4", return_value="fresh")
    def test_launch(self, token, run, sleep):
        def copy(*args):
            if "copy" in args:
                args[-1].write_text("fresh")
        run.side_effect = copy
        device.launch(self.app, "phone", "player", self.root)
        self.assertEqual(run.call_count, 3)

    @patch("device.subprocess.check_output")
    def test_failed_signature_stops_before_install(self, command):
        profile = self.root / "profile"
        profile.touch()
        command.return_value = plistlib.dumps({})
        commands = []

        def fake(*args):
            commands.append(args)
            if "--verify" in args:
                raise subprocess.CalledProcessError(1, args)
            return b""

        with patch("device.entitlements", return_value={}), patch("device.run", fake):
            with self.assertRaises(subprocess.CalledProcessError):
                device.sign(self.app, profile, "identity", "phone", True, self.root)
        self.assertEqual(commands[-1][-1], self.framework)
        self.assertFalse(any("install" in c for c in commands))


@unittest.skipUnless(sys.platform == "darwin", "Apple codesign required")
class AppleSignatureTests(unittest.TestCase):
    def test_modified_framework_is_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            fw = Path(folder) / "DmGameProbe.framework"
            fw.mkdir()
            binary = fw / "DmGameProbe"
            (fw / "Info.plist").write_bytes(plistlib.dumps(dict(
                CFBundleIdentifier="org.nxfusion.test.DmGameProbe", CFBundleVersion="1",
                CFBundleExecutable=binary.name, CFBundlePackageType="FMWK")))
            subprocess.run(["xcrun", "clang", "-dynamiclib", "-x", "c", "-", "-o", binary],
                           input=b'const char mark[] = "NXFusionProbe";', check=True)
            device.run("codesign", "--force", "--sign", "-", fw)
            device.run("codesign", "--verify", "--strict", fw)
            with binary.open("r+b") as f:
                data = f.read()
                offset = data.index(b"NXFusionProbe")
                f.seek(offset)
                f.write(b"X")
            with self.assertRaises(subprocess.CalledProcessError):
                device.run("codesign", "--verify", "--strict", fw)
