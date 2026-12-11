import json, tempfile, unittest
from pathlib import Path
from fusioncore.history import recent_jobs
from fusioncore.windows_build import cache_path
from studio import load_state,save_state,DEFAULT

class ReleaseTests(unittest.TestCase):
    def test_history(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);a=p/'windows-a';a.mkdir();b=p/'windows-b';b.mkdir();c=p/'windows-c';c.mkdir()
            (a/'build-report.json').write_text(json.dumps(dict(schema=1,status='ipa_structurally_valid',title_id='123',version='v0',playable_verified=True)))
            (b/'build-report.json').write_text('not-json');(c/'build-report.json').write_text(json.dumps(dict(schema=1,status='failed',error='example')))
            rows=recent_jobs(p);self.assertEqual(len(rows),2);self.assertEqual({r['status'] for r in rows},{'failed','ipa_structurally_valid'});self.assertTrue(all('playable_verified' not in r for r in rows));self.assertEqual(len(recent_jobs(p,1)),1)
    def test_cache_toolchain(self):
        p=Path('/example');args=(p,p/'game','A'*16,'v0',dict(dirty=False,head='1'*40),dict(sha256='2'*64),p/'job')
        self.assertNotEqual(cache_path(*args,toolchain={'sdk_version':'26.0'}),cache_path(*args,toolchain={'sdk_version':'27.0'}))
        self.assertEqual(cache_path(*args,keys=True),p/'job'/'work')
    def test_preferences(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'library.json';save_state(p,{**DEFAULT,'console_expanded':False,'library_sort':'Name Z–A'});self.assertFalse(load_state(p)['console_expanded']);self.assertEqual(load_state(p)['library_sort'],'Name Z–A')
            save_state(p,{**DEFAULT,'console_expanded':'bad','library_sort':[]});self.assertTrue(load_state(p)['console_expanded']);self.assertEqual(load_state(p)['library_sort'],'Favorites first')
