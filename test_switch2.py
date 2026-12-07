import sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from compatibility import single_nup, unwrap_directory, profile_policy, selection

class Switch2Tests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory(); self.addCleanup(t.cleanup); self.root=Path(t.name)
    def test_metadata(self):
        game=self.root/'game.nup'; game.touch(); (self.root/'__MACOSX').mkdir(); (self.root/'.DS_Store').touch(); (self.root/'readme.md').touch()
        self.assertEqual(single_nup(self.root),game)
    def test_mixed(self):
        (self.root/'game.nup').touch(); (self.root/'game.nsp').touch(); self.assertEqual(single_nup(self.root),self.root)
    def test_dlc_directory(self):
        (self.root/'game.nup').touch(); (self.root/'dlc').mkdir(); self.assertEqual(single_nup(self.root),self.root)
    def test_wrapped(self):
        folder=self.root/'folder'/'nested'; folder.mkdir(parents=True); (folder/'game.nup').touch(); (self.root/'__MACOSX').mkdir(); (self.root/'readme.txt').touch()
        self.assertEqual(unwrap_directory(self.root),folder)
    def test_dump(self):
        (self.root/'base').mkdir(); self.assertEqual(unwrap_directory(self.root),self.root)
    def test_warn(self):
        self.assertIn('not listed',profile_policy(selection([],'0400000000000000'),'warn'))
    def test_strict(self):
        with self.assertRaises(ValueError): profile_policy(selection([],'0400000000000000'),'require-profile')
    def test_switch1_unaffected(self):
        self.assertIsNone(profile_policy(selection([],'0100000000000000'),'require-profile'))
    def test_auto_unaffected(self):
        self.assertIsNone(profile_policy(selection([]),'require-profile'))
    def test_registered(self):
        p={'profile_id':'0400000000000000','title_id':'0400000000000000','registered_versions':['v0'],'id_family_hint':'0400-series'}
        self.assertIsNone(profile_policy(selection([p],p['title_id'],'v0'),'require-profile'))
        with self.assertRaises(ValueError): profile_policy(selection([p],p['title_id'],'v1'),'require-profile')
if __name__=='__main__': unittest.main()
