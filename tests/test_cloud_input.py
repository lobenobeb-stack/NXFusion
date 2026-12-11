import hashlib, io, tempfile, unittest
from pathlib import Path
from fusioncore.cloud_input import copy_verified, check_url, InputError, digest_file

class CloudInput(unittest.TestCase):
    def test_verified(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'game.nup';raw=b'original synthetic fixture';h=hashlib.sha256(raw).hexdigest()
            self.assertEqual(copy_verified(io.BytesIO(raw),p,h,100),len(raw))
            self.assertEqual(digest_file(p),h)
    def test_wrong_hash_cleanup(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'game.nup'
            with self.assertRaises(InputError):copy_verified(io.BytesIO(b'fixture'),p,'0'*64,100)
            self.assertEqual(list(Path(d).iterdir()),[])
    def test_limit_cleanup(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'game.nup'
            with self.assertRaises(InputError):copy_verified(io.BytesIO(b'fixture'),p,'0'*64,3)
            self.assertEqual(list(Path(d).iterdir()),[])
    def test_preserve_existing(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'game.nup';p.write_bytes(b'keep')
            with self.assertRaises(InputError):copy_verified(io.BytesIO(b'new'),p,'0'*64,100)
            self.assertEqual(p.read_bytes(),b'keep')
    def test_bad_urls(self):
        for url in ('http://example.com/file','file:///tmp/file','https://u:p@example.com/file','https://example.com/file#frag',''):
            with self.subTest(url=url),self.assertRaises(InputError):check_url(url)
        self.assertEqual(check_url('https://example.com/file?token=x'),'https://example.com/file?token=x')
