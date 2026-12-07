import sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from legacy_policy import check, check_input, prepare, validate_result, CPU

T='0100183010F12000'
D={k:'' for k in ('DM_PSO_MTL4','DM_PSO_PREBUILD','DM_OPMODE','DM_TEST_NO_BC')}
class LegacyTests(unittest.TestCase):
    def test_all_chips(self):
        for chip,cpu in CPU.items():
            check(chip,T,'auto','zip')
            p,settings=prepare('OTHER_CFLAGS: -mcpu=apple-a18',chip,'--env-file --gpu',D)
            self.assertIn('-mcpu='+cpu,p); self.assertEqual(settings['DM_OPMODE'],'0'); self.assertNotIn('DM_TEST_NO_BC',settings)
    def test_unknown_chip(self):
        with self.assertRaises(ValueError): check('auto',T,'auto','zip')
    def test_missing_title(self):
        with self.assertRaises(ValueError): check('a14','','auto','zip')
    def test_switch2(self):
        with self.assertRaises(ValueError): check('a15','0400380020056000','auto','zip')
    def test_program(self):
        with self.assertRaises(ValueError): check('a16',T,'1','zip')
    def test_nup(self):
        with self.assertRaises(ValueError): check('a16',T,'auto','nup')
    def test_nested_nup(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/'nested'; p.mkdir(); (p/'game.NUP').touch()
            with self.assertRaises(ValueError): check_input(t)
    def test_normal_input(self):
        with tempfile.TemporaryDirectory() as t:
            (Path(t)/'game.nsp').touch(); check_input(t)
    def test_flags(self):
        with self.assertRaises(ValueError): prepare('-mcpu=apple-a18','a14','--env-file --gpu-unsupported',D)
    def test_missing_docs(self):
        with self.assertRaises(ValueError): prepare('-mcpu=apple-a18','a15','--env-file --gpu',{})
    def test_cpu_anchor(self):
        with self.assertRaises(ValueError): prepare('-mcpu=apple-a19','a16','--env-file --gpu',D)
    def test_actual_profile(self): validate_result(T,T,'org.nxnative.'+T.lower())
    def test_wrong_profile(self):
        with self.assertRaises(ValueError): validate_result(T,None,'org.nxnative.'+T.lower())
    def test_wrong_bundle(self):
        with self.assertRaises(ValueError): validate_result(T,T,'org.nxnative.other')
if __name__=='__main__': unittest.main()
