import json, unittest, sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import upstream_review as u

class ReviewTests(unittest.TestCase):
    def test_mismatched_chain(self):
        refs={'seedds/nxnative':'a'*40,'LNPANDY/NX2Apple':'b'*40,'Absenti/iBuilder':'c'*40}
        def fetch(url):
            for repo,ref in refs.items():
                if url.endswith(f'{repo}/commits/main'):return json.dumps({'sha':ref}).encode()
            if url.endswith('/.upstream-ref'):return b'd'*40+b'\n'
            if url.endswith('/dmsh_chain.h'):return b'#define DMSH_CHAIN "123456789abc"\n'
            raise AssertionError(url)
        r=u.review(fetch)
        self.assertFalse(r['native_chain_matches'])
        self.assertFalse(r['automatic_engine_install'])
        self.assertFalse(r['gameplay_verified'])
        self.assertEqual(r['adapter_native_pin'],'d'*40)
    def test_invalid_metadata(self):
        for x in (b'bad',b'#define DMSH_CHAIN "abc"\n'):
            with self.assertRaises(ValueError):u.chain(x)
        with self.assertRaises(ValueError):u.sha('../main')
