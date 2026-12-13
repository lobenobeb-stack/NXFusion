import plistlib, struct, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
from fusioncore.device_install import install,validate_app
from fusioncore.build import BuildError

DEVICE='00008110-0012345678901234'

class SignedInstall(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.app=Path(tmp.name)/'Game.app';self.app.mkdir()
        (self.app/'Info.plist').write_bytes(plistlib.dumps({'CFBundleExecutable':'Game','CFBundleIdentifier':'org.nxfusion.fixture'}))
        self.binary=self.app/'Game'
        self.write_macho(2)
    def write_macho(self,platform):
        cmds=struct.pack('<6I',0x32,24,platform,0,0,0)+struct.pack('<IIQQ',0x80000028,24,0,0)
        self.binary.write_bytes(struct.pack('<8I',0xfeedfacf,0x100000c,0,2,2,len(cmds),0,0)+cmds)
    def test_platform(self):
        self.assertEqual(validate_app(self.app)[1],'org.nxfusion.fixture')
        self.write_macho(1)
        with self.assertRaises(BuildError):validate_app(self.app)
    def test_signed_install_command(self):
        results=[SimpleNamespace(returncode=0,stderr=''),
                 SimpleNamespace(returncode=0,stderr='TeamIdentifier=ABC1234567\n'),
                 SimpleNamespace(returncode=0,stderr='')]
        with patch('fusioncore.device_install.sys.platform','darwin'),patch('fusioncore.device_install.subprocess.run',side_effect=results) as run:
            self.assertFalse(install(self.app,DEVICE,log=lambda _:None)['gameplay_verified'])
            args=run.call_args.args[0]
            self.assertEqual(args[:6],['/usr/bin/xcrun','devicectl','device','install','app','--device'])
            self.assertEqual(args[6],DEVICE)
    def test_refuse_unsigned_and_invalid_device(self):
        with patch('fusioncore.device_install.sys.platform','darwin'),patch('fusioncore.device_install.subprocess.run',return_value=SimpleNamespace(returncode=1,stderr='')) as run:
            with self.assertRaises(BuildError):install(self.app,'--help',log=lambda _:None)
            run.assert_not_called()
            with self.assertRaises(BuildError):install(self.app,DEVICE,log=lambda _:None)
            self.assertEqual(run.call_count,1)
