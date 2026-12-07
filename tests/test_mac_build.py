import os, plistlib, sys, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from mac_build import build_command, build_mac, app_executable, launch_mac, PIN

class MacTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name).resolve();self.engine=self.root/'engine';(self.engine/'scripts').mkdir(parents=True)
        (self.engine/'scripts/build_ipa_from_nsp.py').touch();self.python=Path(sys.executable);self.source=self.root/'owned game.nsp';self.source.write_bytes(b'fixture');self.output=self.root/'out'/'Game.app'
    def make_app(self):
        exe=self.output/'Contents/MacOS/game';exe.parent.mkdir(parents=True);exe.write_bytes(b'fixture');exe.chmod(0o755)
        (self.output/'Contents/Info.plist').write_bytes(plistlib.dumps({'CFBundleExecutable':'game'}));return exe
    def test_command(self):
        a=build_command(self.engine,self.python,self.source,self.output,title='0100183010F12000',version='v0')
        self.assertEqual(a[2],str(self.source));self.assertEqual(a[a.index('--platform')+1],'mac-app');self.assertEqual(a[a.index('-o')+1],str(self.output));self.assertIn('v0',a)
    def test_bad_version(self):
        with self.assertRaises(ValueError):build_command(self.engine,self.python,self.source,self.output,version='--bad')
    def test_valid_app(self):self.assertEqual(app_executable(self.output) if self.output.exists() else app_executable(self.make_app().parents[2]),self.output/'Contents/MacOS/game')
    def test_existing_output(self):
        self.make_app()
        with self.assertRaises(ValueError):build_command(self.engine,self.python,self.source,self.output)
    @patch('mac_build.platform.system',return_value='Windows')
    def test_nonmac(self,_):
        with self.assertRaises(ValueError):launch_mac(self.output)
    @patch('mac_build.require_mac')
    @patch('mac_build.subprocess.check_output',return_value='bad')
    def test_pin(self,*_):
        with self.assertRaisesRegex(ValueError,'revision mismatch'):build_mac(self.engine,self.python,self.source,self.output)
    @patch('mac_build.require_mac')
    @patch('mac_build.subprocess.check_output',return_value=PIN+'\n')
    @patch('mac_build.subprocess.run')
    def test_build(self,run,*_):
        def fake(*args,**kwargs):
            self.make_app();return type('Result',(),{'returncode':0})()
        run.side_effect=fake;self.assertEqual(build_mac(self.engine,self.python,self.source,self.output),self.output);self.assertTrue((self.output.parent/'mac-build.log').is_file())
    @patch('mac_build.require_mac')
    @patch('mac_build.subprocess.run')
    def test_launch(self,run,_):
        self.make_app();run.return_value.returncode=0;launch_mac(self.output);self.assertEqual(run.call_args.args[0],['/usr/bin/open',str(self.output)])
if __name__=='__main__':unittest.main()
