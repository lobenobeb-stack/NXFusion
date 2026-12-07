import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from playtest import record, merge, summarize

C = 'a'*40
V = '0.21'

def make(title='0100000000000000', device='iPhone test', outcome='playable', minutes=30, checks=True, **kw):
    report = dict(overlay_applied=True, ipa_structure_and_crc_verified=True, game_version='1.0', builder_version=V, engine_commit=C, ipa_sha256='b'*64, profile_selection={'requested_title_id': title})
    report.update(kw)
    return record(report,title,device,'test OS',outcome,minutes,checks,checks,checks,checks)

class Tests(unittest.TestCase):
    def test_empty(self): self.assertEqual(summarize([],C,V)['remaining'],1000)
    def test_1000_synthetic(self):
        rows=[make(f'{0x0100000000000000+i:016X}') for i in range(1000)]
        s=summarize(rows,C,V); self.assertEqual(s['remaining'],0); self.assertFalse(s['independently_verified'])
    def test_dedup(self): self.assertEqual(summarize([make(),make(device='other')],C,V)['playable_reported_unique_titles'],1)
    def test_switch2(self): self.assertEqual(summarize([make('0400000000000000')],C,V)['playable_reported_unique_titles'],1)
    def test_conflict(self): self.assertEqual(summarize([make(),make(device='other',outcome='crash')],C,V)['playable_reported_unique_titles'],0)
    def test_replace(self): self.assertEqual(merge([make()],make(outcome='crash'))[0]['outcome'],'crash')
    def test_device(self): self.assertEqual(summarize([make()],C,V,'other')['tested_unique_titles'],0)
    def test_old_release(self): self.assertEqual(summarize([make()],C,'0.19')['tested_unique_titles'],0)
    def test_other_commit(self): self.assertEqual(summarize([make()],'c'*40,V)['tested_unique_titles'],0)
    def test_short(self):
        with self.assertRaises(ValueError): make(minutes=29)
    def test_checks(self):
        with self.assertRaises(ValueError): make(checks=False)
    def test_unsigned_report_only(self):
        with self.assertRaises(ValueError): make(ipa_structure_and_crc_verified=False)
    def test_title_mismatch(self):
        with self.assertRaises(ValueError): make(profile_selection={'requested_title_id':'0400000000000000'})
    def test_boot_not_playable(self): self.assertEqual(summarize([make(outcome='boots',minutes=2,checks=False)],C,V)['playable_reported_unique_titles'],0)
    def test_nx18_report(self):
        from nx18_policy import NX18_PIN
        self.assertEqual(make(overlay_applied=False,engine='nx18-x2-release',runtime_family='nx18',engine_commit=NX18_PIN)['engine_commit'],NX18_PIN)
    def test_legacy_report(self):
        from legacy_policy import LEGACY_PIN, LEGACY_ENGINE
        self.assertEqual(make(overlay_applied=False,engine=LEGACY_ENGINE,runtime_family='nxnative',target_chip_requested='a14',engine_commit=LEGACY_PIN)['engine_commit'],LEGACY_PIN)
    def test_wrong_pin(self):
        with self.assertRaises(ValueError): make(overlay_applied=False,engine='nx18-x2-release',runtime_family='nx18')
    def test_observed_mismatch(self):
        with self.assertRaises(ValueError): make(profile_evidence={'profile_id':'0400000000000000'})
if __name__=='__main__': unittest.main()
