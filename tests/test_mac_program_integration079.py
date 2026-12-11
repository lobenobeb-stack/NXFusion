"""Regression against the repository's synthetic NUP fixture and real Mac selector."""
import tempfile
import unittest
from pathlib import Path
from fusioncore.auto_input import detect
from fusioncore.build import BuildError
from fusioncore import mac077 as mac
from fusioncore.nup_input import Nup
from tests.test_nup069 import fixture

ID='0400000000001001'
V='v262144'

class IndexedNupIntegration(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.root=Path(t.name).resolve();self.source=fixture(self.root/'own.nup',title=ID)
        self.engine=self.root/'engine';self.profile=self.engine/'dm/games'/ID/'game.tsv'
        self.profile.parent.mkdir(parents=True)
        with Nup(self.source) as n:self.mods=n.inspect(ID,V)['modules']
        self.profile.write_text('name\tSynthetic\npackage\t'+V+'\nbuild\t'+V+'\t1.0\t'+'\t'.join(k+'='+v for k,v in self.mods.items())+'\n',encoding='utf-8')
    def test_mac_accepts_indexed_single_program(self):
        p,title,version,_=mac.select_input(self.engine,self.source,'','auto')
        self.assertEqual((p,title,version),(self.source,ID,V))
    def test_other_callers_keep_original_guard(self):
        with self.assertRaisesRegex(BuildError,'base game title ID'):detect(self.source)
    def test_exact_profile_required(self):
        self.profile.unlink()
        with self.assertRaises(BuildError):mac.select_input(self.engine,self.source,'','auto')
    def test_explicit_wrong_identity_refused(self):
        with self.assertRaises(BuildError):mac.select_input(self.engine,self.source,'0400000000001000','auto')
    def test_module_mismatch_refused(self):
        self.profile.write_text(self.profile.read_text().replace(self.mods['main'],'f'*32))
        with self.assertRaisesRegex(BuildError,'differ'):mac.select_input(self.engine,self.source,'','auto')

if __name__=='__main__':unittest.main()
