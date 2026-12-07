import sys,tempfile,unittest,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from artwork import ArtworkClient,cdn_url,image_suffix,normalize,API,MAX_ART

class ArtTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.calls=[]
        self.client=ArtworkClient('private-token',self.tmp.name,self.fetch)
    def fetch(self,url,limit,headers):
        self.calls.append((url,limit,headers))
        if url.startswith(API+'search'):
            rows=[{'id':1,'name':'Hades II'},{'id':2,'name':'Hades'}]
        elif url.startswith(API):
            rows=[{'url':'https://evil.example/test.png','score':999},{'url':'https://cdn.steamgriddb.com/art/mature.png','nsfw':True,'score':100},{'url':'https://cdn.steamgriddb.com/art/color.png','score':10}]
        else:return b'\x89PNG\r\n\x1a\nfixture'
        return json.dumps({'success':True,'data':rows}).encode()
    def test_exact(self):self.assertEqual(self.client.exact_id('Hades II'),1)
    def test_no_wrong_match(self):
        with self.assertRaises(ValueError):self.client.exact_id('Had')
    def test_encoded_query(self):
        self.client.search('Game / ?');self.assertIn('Game%20%2F%20%3F',self.calls[0][0])
    def test_assets(self):
        a=self.client.assets(1);self.assertEqual(a['sgdb_id'],1)
        for k in ('cover','icon','hero'):self.assertTrue(Path(a[k]).is_file());self.assertIn('color.png',a[k+'_source'])
    def test_token_scope(self):
        self.client.assets(1)
        for url,_,headers in self.calls:
            if url.startswith(API):self.assertEqual(headers['Authorization'],'Bearer private-token');self.assertIn('nsfw=false',url)
            else:self.assertIsNone(headers)
    def test_reject_bad_url(self):
        for url in ('http://cdn.steamgriddb.com/a','https://cdn.steamgriddb.com.evil/a','https://evil@cdn.steamgriddb.com/a','file:///a'):
            self.assertFalse(cdn_url(url))
            with self.assertRaises(ValueError):self.client.download(url)
    def test_invalid_format(self):
        with self.assertRaises(ValueError):image_suffix(b'<html>')
    def test_missing_key(self):
        with self.assertRaises(ValueError):ArtworkClient('',self.tmp.name)
    def test_no_token_in_cache(self):
        self.client.assets(1)
        for p in Path(self.tmp.name).iterdir():self.assertNotIn(b'private-token',p.read_bytes())
    def test_bad_id(self):
        with self.assertRaises(ValueError):self.client.assets(-1)
if __name__=='__main__':unittest.main()
