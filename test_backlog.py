import json,sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from backlog import match
class Tests(unittest.TestCase):
    def test_leads(self):
        e=json.loads((ROOT/'game-test-backlog.json').read_text())['entries'];self.assertEqual(len(e),98);self.assertEqual(len({(r['platform'],r['title']) for r in e}),98);self.assertTrue(all(r['status']=='untested' and r['title_id'] is None for r in e))
    def test_exact(self):
        e=[dict(title='Game',platform='switch2')];p=[dict(name='GAME',profile_id='0400000000000000',id_family_hint='0400-series')];self.assertEqual(match(e,p)[0]['status'],'candidate-profile');self.assertFalse(match(e,p)[0]['gameplay_verified'])
    def test_no_cross_generation(self):
        self.assertEqual(match([dict(title='Game',platform='switch2')],[dict(name='Game',profile_id='0100000000000000',id_family_hint='0100-series')])[0]['status'],'unmatched')
    def test_ambiguous(self):
        p=[dict(name='Game',profile_id=f'010000000000000{i}',id_family_hint='0100-series') for i in range(2)];self.assertEqual(match([dict(title='Game',platform='switch')],p)[0]['status'],'ambiguous')
if __name__=='__main__':unittest.main()
