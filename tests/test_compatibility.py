import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from compatibility import catalog, selection, single_nup, log_status

class CompatibilityTests(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory(); self.addCleanup(t.cleanup); self.root = Path(t.name)
    def profile(self, title, version):
        p = self.root / 'dm/games' / title / 'game.tsv'; p.parent.mkdir(parents=True)
        p.write_text(f'title_id\t{title}\nname\tTest fixture\nbuild\t{version}\t1.0\tmain=abc\npackage\t{version}\n')
    def test_families(self):
        self.profile('0100000000000000', 'v0'); self.profile('0400000000000000', 'v65536')
        data = selection(catalog(self.root)); self.assertEqual(data['profile_count'], 2); self.assertEqual(data['0400_series_count'], 1)
        self.assertFalse(data['device_gameplay_verified'])
    def test_match(self):
        self.profile('0400000000000000', 'v65536'); self.assertEqual(selection(catalog(self.root), '0400000000000000', 'v65536')['status'], 'requested-version-listed-build-id-unverified')
    def test_wrong_version(self):
        self.profile('0100000000000000', 'v0'); self.assertEqual(selection(catalog(self.root), '0100000000000000', 'v1')['status'], 'requested-version-not-listed')
    def test_unknown(self):
        self.assertEqual(selection([], '0400000000000000')['status'], 'no-exact-profile-listed')
    def test_auto(self):
        self.assertEqual(selection([])['status'], 'auto-detection-pending')
    def test_bad_title(self):
        with self.assertRaises(ValueError): selection([], '../bad')
    def test_single_nup(self):
        p = self.root / 'game.NUP'; p.touch(); self.assertEqual(single_nup(self.root), p)
    def test_mixed(self):
        (self.root/'a.nup').touch(); (self.root/'b.nup').touch(); self.assertEqual(single_nup(self.root), self.root)
    def test_log(self):
        p = self.root/'log'; self.assertEqual(log_status(p), 'not-recorded'); p.write_text('Provisional game profile'); self.assertEqual(log_status(p), 'provisional-or-unmatched'); p.write_text('Build complete'); self.assertEqual(log_status(p), 'no-provisional-warning-observed')
if __name__ == '__main__': unittest.main()
