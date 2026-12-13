import json, sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from nx18_policy import auto_engine, nx18_input, check_target, identification_report

class NX18Tests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory(); self.addCleanup(t.cleanup); self.root=Path(t.name)
    def test_a20_switch2(self): self.assertEqual(auto_engine('a20','0400380020056000','auto','auto'),'nx18-x2-release')
    def test_switch1(self): self.assertEqual(auto_engine('a20','0100183010F12000','auto','auto'),'nxfusion')
    def test_unknown(self): self.assertEqual(auto_engine('a20','','auto','auto'),'nxfusion')
    def test_sibling(self): self.assertEqual(auto_engine('a20','0400F2C0115B6001','auto','auto'),'nxfusion')
    def test_program(self): self.assertEqual(auto_engine('a20','0400380020056000','auto','1'),'nxfusion')
    def test_a19(self): self.assertEqual(auto_engine('a19','0400380020056000','auto','auto'),'nxfusion')
    def test_legacy(self): self.assertEqual(auto_engine('a15','0100183010F12000','auto','auto'),'nxnative-legacy-a15-a16')
    def test_legacy_switch2(self):
        with self.assertRaises(ValueError): auto_engine('a15','0400380020056000','auto','auto')
    def test_sonic(self): self.assertEqual(auto_engine('a20','01006E001823C000','v720896','auto'),'nxnative-sonic-v720896')
    def test_nup(self):
        p=self.root/'game.NUP'; p.touch(); (self.root/'readme.md').touch(); (self.root/'__MACOSX').mkdir(); self.assertEqual(nx18_input(self.root),p)
    def test_nx(self):
        p=self.root/'game.nx'; p.touch(); self.assertEqual(nx18_input(self.root),p)
    def test_two_packs(self):
        (self.root/'game.nx').touch(); (self.root/'game.nup').touch()
        with self.assertRaises(ValueError): nx18_input(self.root)
    def test_mixed(self):
        (self.root/'game.nup').touch(); (self.root/'game.nsp').touch()
        with self.assertRaises(ValueError): nx18_input(self.root)
    def test_dump(self):
        (self.root/'base').mkdir(); self.assertEqual(nx18_input(self.root),self.root)
    def test_unlocked_metal(self):
        with self.assertRaises(ValueError): check_target('nx18-x2-release','','auto','true')
    def test_edition_guard(self):
        with self.assertRaises(ValueError): check_target('nx18-x2-release','0400F2C0115B6001','auto','false')
        with self.assertRaises(ValueError): check_target('nx18-x2-release','0400380020056000','1','false')
        check_target('nxfusion','0400F2C0115B6001','1','false')

    def test_sonic_does_not_route_unrelated_title(self):
        for title in ('', '0100183010F12000', '0400380020056000'):
            with self.subTest(title=title), self.assertRaises(ValueError):
                auto_engine('a20', title, 'v720896', 'auto')
        with self.assertRaises(ValueError):
            auto_engine('a15','01006E001823C000','v720896','auto')

    def test_identify_metadata(self):
        log = self.root/'identify.log'
        row = {'ev':'identify','title_id':'0400380020056000','platform':'switch2',
               'versions':[{'version':'v0','build':'0123456789ABCDEF','registered':True},
                           {'version':'v65536','build':None,'registered':None}],
               'packs':'v65536','profile':'0400380020056000',
               'name':'private game name','future_field':'/private/path'}
        def write(events):
            log.write_text('non-json startup line\n' + '\n'.join(json.dumps(e) for e in events), encoding='utf-8')
        write([{'ev':'progress'},row])
        report = identification_report(log, '', 'auto')
        self.assertEqual(report['selected']['version'],'v65536')
        self.assertIsNone(report['selected']['registered'])
        self.assertNotIn('private', json.dumps(report))
        self.assertFalse(report['gameplay_verified'])
        self.assertTrue(identification_report(log,row['title_id'].lower(),'v0')['selected']['registered'])
        for title, version in [('0100183010F12000','auto'),('', 'v42')]:
            with self.assertRaises(ValueError): identification_report(log,title,version)
        for invalid in [dict(row, title_id='0400380020056001'),
                        dict(row, versions=[row['versions'][0]]*2),
                        dict(row, versions=[{'version':'v0','build':'bad','registered':True}]),
                        dict(row, profile='/private/path'),dict(row, platform='unknown')]:
            write([invalid])
            with self.assertRaises(ValueError): identification_report(log)
        write([row,row])
        with self.assertRaises(ValueError): identification_report(log)
        write([{'ev':'stage_end'}])
        with self.assertRaises(ValueError): identification_report(log)

if __name__=='__main__': unittest.main()
