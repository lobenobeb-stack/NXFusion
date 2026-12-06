import tempfile
import unittest
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from compatibility import build_evidence, enforce_log, program_index, profile_policy, selection

class FamilyTests(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory(); self.addCleanup(t.cleanup); self.log = Path(t.name) / 'build.log'
    def test_switch1_warn(self):
        self.assertIn('not listed', profile_policy(selection([], '0100000000000000'), 'warn', all_titles=True))
    def test_switch1_strict(self):
        with self.assertRaises(ValueError): profile_policy(selection([], '0100000000000000'), 'require-profile', all_titles=True)
    def test_switch2_strict(self):
        with self.assertRaises(ValueError): profile_policy(selection([], '0400000000000000'), 'require-profile', all_titles=True)
    def test_auto_precheck(self):
        self.assertIsNone(profile_policy(selection([]), 'require-profile', all_titles=True))
    def test_program_indexes(self):
        for x in ('auto','0','1','2','3','4095'): self.assertEqual(program_index(x),x)
        self.assertEqual(program_index('003'),'3')
    def test_bad_program(self):
        for x in ('-1','4096','1;echo','1.5','', '00000'):
            with self.assertRaises(ValueError): program_index(x)
    def test_missing_log(self):
        self.assertEqual(build_evidence(self.log)['profile_status'],'not-recorded')
        with self.assertRaises(ValueError): enforce_log(self.log,'require-profile')
    def test_no_positive_evidence(self):
        self.log.write_text('build complete')
        self.assertEqual(build_evidence(self.log)['profile_status'],'profile-not-confirmed')
        with self.assertRaises(ValueError): enforce_log(self.log,'require-profile')
    def test_provisional(self):
        self.log.write_text('[17:06:57] game profile: 0100183010F12000 (provisional: /private/path)')
        self.assertEqual(build_evidence(self.log)['profile_status'],'provisional-or-unmatched')
        with self.assertRaises(ValueError): enforce_log(self.log,'require-profile')
    def test_both_families(self):
        for title in ('0100183010F12000','0400000000000000'):
            self.log.write_text(f'[17:06:57] game profile: {title}\n[1/8] rewrite · main\n')
            data = enforce_log(self.log,'require-profile'); self.assertEqual(data['profile_id'],title); self.assertEqual(data['last_stage'],'rewrite'); self.assertFalse(data['gameplay_verified'])
    def test_no_secret_copied(self):
        self.log.write_text('[1/8] extract privateTokenABC\nhttps://example.test/secret\n')
        self.assertNotIn('privateTokenABC',str(build_evidence(self.log))); self.assertNotIn('https',str(build_evidence(self.log)))
    def test_warning_overrides_match(self):
        self.log.write_text('no profile registers its main build\ngame profile: 0100183010F12000\n')
        with self.assertRaises(ValueError): enforce_log(self.log,'require-profile')
if __name__ == '__main__': unittest.main()
