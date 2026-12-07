import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import fusion_engine as fe


class EngineTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()

    def test_manifest_payload(self):
        self.assertEqual(len(fe.overlay_manifest()['files']), 13)

    def test_verify_applied_overlay(self):
        m = fe.overlay_manifest()
        for name in m['files']:
            p = self.root / name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes((fe.RESOURCE_ROOT / 'overlay' / name).read_bytes())
        self.assertEqual(fe.verify_mac_overlay(self.root), 13)
        p.write_bytes(b'corrupted')
        with self.assertRaisesRegex(ValueError, 'overlay mismatch'):
            fe.verify_mac_overlay(self.root)

    def test_missing_overlay(self):
        with self.assertRaisesRegex(ValueError, 'overlay mismatch'):
            fe.verify_mac_overlay(self.root)

    @patch('fusion_engine.verify_mac_overlay', return_value=13)
    @patch('fusion_engine.overlay_apply.apply', return_value=4)
    def test_prepare(self, apply, verify):
        self.assertEqual(fe.prepare_mac_overlay(self.root), 4)
        apply.assert_called_once_with(self.root)
        verify.assert_called_once_with(self.root)

    def test_receipt(self):
        p = self.root / 'nxfusion.ipa'
        p.write_bytes(b'fixture')
        r = json.loads(fe.write_receipt(p, 'windows', 'ios', 'pin', 0).read_text())
        self.assertEqual(r['sha256'], fe.digest(p))
        self.assertEqual(r['nxfusion_overlay_files_verified'], 0)
        self.assertFalse(r['gameplay_verified'])
        self.assertNotIn(str(self.root), json.dumps(r))

    def test_bundled_payload(self):
        workflow = (fe.RESOURCE_ROOT / '.github/workflows/desktop-release.yml').read_text()
        for name in ('manifest.json:.','overlay:overlay','UPSTREAM-LICENSE.txt:.','THIRD-PARTY-NOTICES.md:.'):
            self.assertEqual(workflow.count(name), 2)


if __name__ == '__main__':
    unittest.main()
