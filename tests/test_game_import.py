import sys, unittest, tempfile, zipfile, plistlib, hashlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from game_import import inspect_source, file_sha256, check_expected_input, embedded_icon
from desktop_core import dispatch_args
from library_store import Library


class ImportTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()
        self.source = self.root / 'Example [0100183010F12000][v0].nsp'
        self.source.write_bytes(b'local fixture')

    def test_source(self):
        i = inspect_source(self.source)
        self.assertEqual(i['title_id'], '0100183010F12000')
        self.assertEqual(i['name'], 'Example')
        self.assertFalse(i['verified'])

    def test_sidecar(self):
        p = self.source.with_suffix('.png')
        p.write_bytes(b'art')
        self.assertEqual(
            Path(inspect_source(self.source)['cover']).resolve(),
            p.resolve()
        )

    def test_hash(self):
        h = file_sha256(self.source)
        self.assertEqual(h, hashlib.sha256(b'local fixture').hexdigest())
        check_expected_input(self.source, h)
        self.source.write_bytes(b'different')
        with self.assertRaisesRegex(ValueError, 'does not match'):
            check_expected_input(self.source, h)

    def test_bad_hash(self):
        with self.assertRaises(ValueError):
            check_expected_input(self.source, 'bad')

    def test_import_library(self):
        l = Library(self.root / 'lib')
        i = l.add(self.source)
        self.assertTrue(i['source'])
        self.assertEqual(Library(l.root).items, [i])

    def test_bad_zip(self):
        p = self.root / 'invalid.zip'
        p.write_bytes(b'not zip')
        with self.assertRaises(ValueError):
            inspect_source(p)

    def test_icon(self):
        p = self.root / 'test.ipa'
        with zipfile.ZipFile(p, 'w') as z:
            z.writestr(
                'Payload/Test.app/Info.plist',
                plistlib.dumps({'CFBundleDisplayName': 'Test'})
            )
            z.writestr(
                'Payload/Test.app/AppIcon60x60.png',
                b'fixture icon'
            )
        self.assertEqual(embedded_icon(p), b'fixture icon')
        self.assertTrue(
            Path(Library(self.root / 'lib').add(p)['cover']).is_file()
        )

    def test_dispatch_binding(self):
        h = file_sha256(self.source)
        a = dispatch_args(
            'owner/private', '0100183010F12000',
            'a20', 'nsp', 'auto', 'xcode-27', False, h
        )
        self.assertIn('game_sha256=' + h, a)
        self.assertIn('preflight_only=false', a)

    def test_unsupported_legacy_switch2(self):
        with self.assertRaises(ValueError):
            dispatch_args(
                'owner/private', '0400380020056000',
                'a14', 'nup', 'auto', 'xcode-27', False
            )

    def test_workflow_guards(self):
        s = (
            Path(__file__).resolve().parents[1]
            / '.github/workflows/build.yml'
        ).read_text()
        self.assertIn('check_expected_input', s)
        self.assertIn(
            'IPA bundle does not match requested title ID', s
        )
        self.assertLess(
            s.index('check_expected_input'),
            s.index('Build unsigned iOS IPA')
        )


if __name__ == '__main__':
    unittest.main()
