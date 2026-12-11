import sys, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import local_build as lb

class RecentMacTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name).resolve();self.game=self.root/'own.nup';self.game.touch();self.out=self.root/'out'/'Game.app'
    def test_separate_checkout_and_logs(self):
        a=lb.paths(self.root,'mac');b=lb.paths(self.root,'mac','recent-mac')
        self.assertTrue(all(x!=y for x,y in zip(a,b)))
        self.assertEqual(lb.engine_log(self.root,'mac','recent-mac','setup.log'),b[0].parent/'setup.log')
        self.assertEqual(lb.engine_pin('mac'),lb.PIN);self.assertNotEqual(lb.PIN,lb.RECENT_MAC_PIN)
    def test_reject_wrong_platform_target(self):
        for system,target in [('windows','ios'),('mac','ios')]:
            with self.assertRaises(ValueError):lb.build_args(self.root,self.game,self.out,target,system=system,mode='recent-mac')
        with self.assertRaises(ValueError):lb.paths(self.root,'mac','unknown')
    def test_recent_args(self):
        args=lb.build_args(self.root,self.game,self.out,'mac-app',title='040074F013262001',system='mac',mode='recent-mac')
        self.assertIn('recent-'+lb.RECENT_MAC_PIN[:12],args[1]);self.assertIn('040074F013262001',args)
        self.assertIn('mac-app',args)
    @patch('local_build.host',return_value='mac')
    @patch('local_build.git_head',return_value=lb.RECENT_MAC_PIN)
    @patch('local_build.run_logged')
    @patch('local_build.app_executable')
    @patch('local_build.fusion_engine.verify_mac_overlay')
    @patch('local_build.fusion_engine.write_receipt')
    def test_build_separate_receipt(self,receipt,overlay,app,run,head,host):
        checkout,engine,python=lb.paths(self.root,'mac','recent-mac');(engine/'scripts').mkdir(parents=True);(engine/'scripts/build_ipa_from_nsp.py').touch();python.parent.mkdir(parents=True);python.touch()
        self.assertEqual(lb.build(self.root,self.game,self.out,'mac-app',mode='recent-mac'),self.out)
        overlay.assert_not_called();receipt.assert_called_once_with(self.out,'mac','mac-app',lb.RECENT_MAC_PIN,0)
        self.assertEqual(run.call_args.args[1],engine)
    @patch('local_build.host',return_value='mac')
    @patch('local_build.git_head',return_value=lb.PIN)
    @patch('local_build.run_logged')
    def test_reject_old_pin(self,run,head,host):
        _,engine,python=lb.paths(self.root,'mac','recent-mac');(engine/'scripts').mkdir(parents=True);(engine/'scripts/build_ipa_from_nsp.py').touch();python.parent.mkdir(parents=True);python.touch()
        with self.assertRaisesRegex(ValueError,'revision mismatch'):lb.build(self.root,self.game,self.out,'mac-app',mode='recent-mac')
        run.assert_not_called()
    @patch('local_build.host',return_value='mac')
    @patch('local_build.shutil.which',return_value='/usr/bin/tool')
    @patch('local_build.find_python',return_value=['python3'])
    @patch('local_build.git_head',return_value=lb.RECENT_MAC_PIN)
    @patch('local_build.run_logged')
    @patch('local_build.fusion_engine.prepare_mac_overlay')
    def test_setup_pins_new_engine(self,overlay,run,head,py,which,host):
        log=lb.setup(self.root,'recent-mac');overlay.assert_not_called()
        self.assertTrue(any(lb.RECENT_MAC_PIN in call.args[0] for call in run.call_args_list))
        self.assertIn(lb.RECENT_MAC_PIN,Path(log).read_text())
    def test_ui_and_catalog(self):
        self.assertEqual(set(lb.RECENT_MAC_GAMES),{'0400F5802371E000','040074F013262001'})
        self.assertIn('from fusioncore.mac077 import inventory',(Path(__file__).resolve().parents[1]/'studio.py').read_text())
if __name__=='__main__':unittest.main()
