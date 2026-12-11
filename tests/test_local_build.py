import sys, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import local_build as lb

class LocalTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name).resolve();self.source=self.root/'My game.nsp';self.source.write_bytes(b'fixture');self.output=self.root/'out'/'nxfusion.ipa'
    def test_windows_args(self):
        a=lb.build_args(self.root,self.source,self.output,'ios',system='windows');self.assertEqual(a[1:3],['-m','nspb_qt.win.driver']);self.assertEqual(a[3],str(self.source));self.assertEqual(a[-2:],['-o',str(self.output)])
    def test_mac_args(self):
        a=lb.build_args(self.root,self.source,self.root/'Game.app','mac-app',system='mac');self.assertTrue(a[1].endswith('build_ipa_from_nsp.py'));self.assertIn('mac-app',a)
    def test_win_mac_rejected(self):
        with self.assertRaises(ValueError):lb.build_args(self.root,self.source,self.root/'Game.app','mac-app',system='windows')
    def test_invalid_title(self):
        with self.assertRaises(ValueError):lb.build_args(self.root,self.source,self.output,'ios',title='--bad',system='windows')
    def test_wrong_output(self):
        with self.assertRaises(ValueError):lb.build_args(self.root,self.source,self.root/'foo.zip','ios',system='windows')
    def test_version_key(self):
        k=self.root/'own.keys';k.touch();a=lb.build_args(self.root,self.source,self.output,'ios',k,'0100183010F12000','v0','windows');self.assertEqual(a[a.index('-k')+1],str(k));self.assertEqual(a[a.index('--package')+1],'v0')
    @patch('local_build.host',return_value='windows')
    def test_setup_required(self,_):
        with self.assertRaisesRegex(ValueError,'Set up'):lb.build(self.root,self.source,self.output,'ios')
    @patch('local_build.fusion_engine.write_receipt')
    @patch('local_build.check_ipa')
    @patch('local_build.windows_preflight')
    @patch('local_build.run_logged')
    @patch('local_build.git_head',return_value=lb.WINDOWS_PIN)
    @patch('local_build.host',return_value='windows')
    def test_windows_build_dispatch(self,host,head,run,preflight,check,receipt):
        checkout,engine,python=lb.paths(self.root,'windows');(engine/'scripts').mkdir(parents=True);(engine/'scripts/build_ipa_from_nsp.py').touch();python.parent.mkdir(parents=True);python.touch();self.assertEqual(lb.build(self.root,self.source,self.output,'ios'),self.output);self.assertEqual(run.call_count,1);preflight.assert_called_once();self.assertIn('nspb_qt.win.driver',run.call_args_list[0].args[0]);check.assert_called_once_with(self.output);receipt.assert_called_once_with(self.output,'windows','ios',lb.WINDOWS_PIN,0)
    @patch('local_build.host',return_value='mac')
    @patch('local_build.git_head',return_value='wrong')
    def test_pin(self,*_):
        checkout,engine,python=lb.paths(self.root,'mac');(engine/'scripts').mkdir(parents=True);(engine/'scripts/build_ipa_from_nsp.py').touch();python.parent.mkdir(parents=True);python.touch()
        with self.assertRaisesRegex(ValueError,'revision mismatch'):lb.build(self.root,self.source,self.output,'ios')
    def test_local_default(self):
        s=(Path(__file__).resolve().parents[1]/'studio.py').read_text();self.assertIn('def page_build(',s);self.assertIn('self.start_mac077',s);self.assertIn('Setup Mac tools',s);self.assertIn('from fusioncore.mac077 import build,require_mac',s)
    def report(self):
        return [{'id': name, 'name':name, 'state':'ok', 'required':True} for name in lb.REQUIRED_PROBES]
    def test_valid_probe_report(self):
        self.assertEqual(lb.validate_windows_report(self.report()),self.report())
    def test_missing_shader_probe(self):
        with self.assertRaisesRegex(ValueError,'probe_metal'):lb.validate_windows_report(self.report()[:-1])
    def test_failed_shader_probe(self):
        rows=self.report();rows[-1]['state']='wrong';rows[-1]['detail']='metallib failed'
        with self.assertRaisesRegex(ValueError,'metallib failed'):lb.validate_windows_report(rows)
    def test_optional_tool_missing(self):
        rows=self.report()+[{'id':'metal_tt','required':False,'state':'missing'}]
        self.assertEqual(lb.validate_windows_report(rows),rows)
    def test_required_tool_missing(self):
        rows=self.report()+[{'id':'dotnet','required':True,'state':'missing'}]
        with self.assertRaisesRegex(ValueError,'dotnet'):lb.validate_windows_report(rows)
    def test_bad_probe_report(self):
        for rows in ({},[{}],self.report()*2):
            with self.assertRaises(ValueError):lb.validate_windows_report(rows)
    def test_save_tool_config(self):
        import json
        sdk=self.root/'iPhoneOS26.0.sdk';sdk.mkdir();(sdk/'SDKSettings.json').touch()
        metal=self.root/'Metal';(metal/'bin').mkdir(parents=True);(metal/'bin/metal.exe').touch();(metal/'bin/metallib.exe').touch()
        lb.configure_windows_tool(self.root,'ios_sdk',sdk);lb.configure_windows_tool(self.root,'metal_dir',metal)
        self.assertEqual(json.loads((self.root/'windows-toolchain.json').read_text()),{'ios_sdk':str(sdk),'metal_dir':str(metal)})
        _,engine,python=lb.paths(self.root,'windows');self.assertEqual(lb.env_for(engine,python,'windows')['NSPB_TOOLCHAIN_JSON'],str(self.root/'windows-toolchain.json'))
    def test_bad_tool_selection(self):
        for key in ('metal_dir','ios_sdk','other'):
            with self.assertRaises(ValueError):lb.configure_windows_tool(self.root,key,self.root)
    @patch('local_build.subprocess.run')
    def test_preflight_real_command(self,run):
        import json, subprocess
        run.return_value=subprocess.CompletedProcess([],0,json.dumps(self.report()),'')
        checkout,engine,python=lb.paths(self.root,'windows');log=self.root/'log.txt'
        self.assertEqual(lb.windows_preflight(checkout,python,{},log),self.report())
        self.assertIn('--json',run.call_args.args[0]);self.assertIn('preflight passed',log.read_text(encoding='utf-8'))
    @patch('local_build.subprocess.run')
    def test_preflight_bad_json(self,run):
        import subprocess
        run.return_value=subprocess.CompletedProcess([],1,'bad output','compiler failed')
        checkout,engine,python=lb.paths(self.root,'windows');log=self.root/'log.txt'
        with self.assertRaisesRegex(ValueError,'valid report'):lb.windows_preflight(checkout,python,{},log)
        self.assertIn('compiler failed',log.read_text(encoding='utf-8'))
    @patch('local_build.run_logged')
    @patch('local_build.windows_preflight',side_effect=ValueError('Metal failed'))
    @patch('local_build.git_head',return_value=lb.WINDOWS_PIN)
    @patch('local_build.host',return_value='windows')
    def test_no_build_on_failed_shader(self,host,head,preflight,run):
        checkout,engine,python=lb.paths(self.root,'windows');(engine/'scripts').mkdir(parents=True);(engine/'scripts/build_ipa_from_nsp.py').touch();python.parent.mkdir(parents=True);python.touch()
        with self.assertRaisesRegex(ValueError,'Metal failed'):lb.build(self.root,self.source,self.output,'ios')
        run.assert_not_called()
if __name__=='__main__':unittest.main()
