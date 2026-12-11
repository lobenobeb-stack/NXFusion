import json
import shutil
import tempfile
import unittest
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from verify_package import verify

class PackageTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name) / 'package'
        shutil.copytree(ROOT, self.root, ignore=shutil.ignore_patterns('__pycache__', '.git'))
    def test_valid(self):
        self.assertEqual(verify(self.root)['overlay_files_verified'], 13)
    def test_missing_manifest(self):
        (self.root / 'manifest.json').unlink()
        with self.assertRaisesRegex(ValueError, 'Missing required file'):
            verify(self.root)
    def test_corrupt_overlay(self):
        (self.root / 'overlay/dm/host/loader.c').write_text('corrupt')
        with self.assertRaisesRegex(ValueError, 'hash mismatch'):
            verify(self.root)
    def test_missing_overlay(self):
        (self.root / 'overlay/dm/host/loader.c').unlink()
        with self.assertRaisesRegex(ValueError, 'Missing or invalid overlay'):
            verify(self.root)
    def test_wrong_workflow(self):
        p = self.root / 'tests/fixtures/legacy-v036-build.yml'
        p.write_text(p.read_text().replace('v0.36 Native Source Builder (Beta)', 'v0.21 Native Source Builder'))
        with self.assertRaisesRegex(ValueError, 'revision/version mismatch'):
            verify(self.root)
    def test_unexpected_overlay(self):
        (self.root / 'overlay/extra.txt').write_text('extra')
        with self.assertRaisesRegex(ValueError, 'Unexpected files'):
            verify(self.root)
    def test_missing_test(self):
        (self.root / 'tests/test_loader.py').unlink()
        with self.assertRaisesRegex(ValueError, 'Missing regression test'):
            verify(self.root)
    def test_traversal(self):
        p = self.root / 'manifest.json'
        m = json.loads(p.read_text()); m['files']['../escape'] = {'new': '0'*64}; p.write_text(json.dumps(m))
        with self.assertRaisesRegex(ValueError, 'Invalid overlay path'):
            verify(self.root)

if __name__ == '__main__':
    unittest.main()
