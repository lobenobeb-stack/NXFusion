import contextlib,json,sqlite3,tempfile,unittest
from pathlib import Path
from . import catalog as c
from .snapshot import REVISION,ids
T='0100000000010000'; S='04007EF00011E001'
def tree(*titles):return {'truncated':False,'tree':[{'path':f'dm/games/{t}/game.tsv','mode':'100644','type':'blob'} for t in titles]}
class CatalogTests(unittest.TestCase):
    def test_snapshot(self):
        r=c.validate(c.offline());self.assertEqual((r['profile_count'],r['switch2_profiles'],r['indexed_program_profiles']),(555,41,33));self.assertIn(S,ids());self.assertEqual(r['independent_playable_verified'],0)
    def test_tree(self):self.assertEqual(c.profile_ids(tree(S,T)),[T,S])
    def test_truncated(self):
        with self.assertRaises(ValueError):c.profile_ids({'truncated':True,'tree':[]})
    def test_duplicate(self):
        with self.assertRaises(ValueError):c.profile_ids(tree(T,T))
    def test_symlink(self):
        t=tree(T);t['tree'][0]['mode']='120000'
        with self.assertRaises(ValueError):c.profile_ids(t)
    def test_table(self):self.assertEqual(c.names_from_table(f'| [Example]({T}/README.md) | `{T}` | 1.2 |'),{T:('Example','1.2')})
    def test_profile(self):
        name,b=c.parse_profile(f'title_id\t{T}\nname\tExample\nbuild\tv0\t1.0\tmain={"a"*32}\n',T);self.assertEqual(name,'Example');r=c.record(T,name,builds=b);self.assertTrue(c.check_input(r,'v0',{'main':'a'*32})['matches']);self.assertFalse(c.check_input(r,'v0',{'main':'b'*32})['matches'])
    def test_bad_identity(self):
        with self.assertRaises(ValueError):c.parse_profile('title_id\t'+S,T)
    def test_mock_sync(self):
        rev='a'*40
        def fetch(url,*_):
            if '/git/trees/' in url:return json.dumps(tree(T,S))
            if url.endswith('README.md'):return f'| [Game]({T}/README.md) | `{T}` | 1.0 |'
            if url.endswith('game.tsv'):return 'name\tExample\nbuild\tv0\t1\tmain='+'a'*32
            raise AssertionError(url)
        rows=c.sync(rev,fetch,all_builds=True);self.assertEqual(c.validate(rows)['profiles_with_main_build_ids'],2)
    def test_export(self):
        with tempfile.TemporaryDirectory() as d:
            out=Path(d)/'report';r=c.export(c.offline(),REVISION,out);self.assertEqual(r['profile_count'],555)
            with contextlib.closing(sqlite3.connect(out/'catalog.sqlite')) as db:self.assertEqual(db.execute('SELECT count(*) FROM profiles').fetchone()[0],555)
            self.assertEqual(len(json.loads((out/'catalog.json').read_text())['profiles']),555);self.assertIn('555',(out/'index.html').read_text())
            with self.assertRaises(FileExistsError):c.export(c.offline(),REVISION,out)
    def test_no_fake_verified(self):
        row=c.record(T);row['independent_status']='playable'
        with self.assertRaises(ValueError):c.validate([row])
    def test_dashboard_injection(self):
        with tempfile.TemporaryDirectory() as d:
            out=Path(d)/'report';c.export([c.record(T,'</script><script>bad</script>')],REVISION,out);self.assertNotIn('</script><script>bad',(out/'index.html').read_text())
if __name__=='__main__':unittest.main()
