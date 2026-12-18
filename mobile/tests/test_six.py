from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from fusioncore.mobile_core import source
from prepare import PINS
from profile_pack import PACK, checked_tables, overlay, verify_bundle
from validate_catalog import verify


class MobileSix(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_profile_snapshot(self):
        tables = checked_tables(PINS)
        self.assertEqual(sum(t.startswith('01') for t in tables), 26)
        self.assertEqual(sum(t.startswith('04') for t in tables), 13)
        self.assertNotIn('04009B802881A000', tables)  # graphics requires a newer host
        self.assertIn('Hades II', tables['0400A00019DE0000'].decode())
        self.assertIn('seedds', (PACK/'nxnative-LICENSE.txt').read_text())

    def test_modified_table_refused(self):
        pack = self.root/'profiles'
        shutil.copytree(PACK, pack)
        next(pack.glob('*.tsv')).write_bytes(b'edited')
        with self.assertRaisesRegex(ValueError, 'checksum'):
            checked_tables(PINS, pack)

    def test_no_overwrite(self):
        tid = next(iter(checked_tables(PINS)))
        (self.root/'app/game-tables'/tid).mkdir(parents=True)
        with self.assertRaisesRegex(ValueError, 'replace'):
            overlay(self.root, PINS)

    def test_final_bundle_and_rejection(self):
        tables = checked_tables(PINS)
        for tid, data in tables.items():
            folder = self.root/'dm/games'/tid
            folder.mkdir(parents=True)
            (folder/'game.tsv').write_bytes(data)
        pins = dict(PINS, base_profile_counts={})
        self.assertEqual(verify_bundle(self.root, pins), {'01':26, '04':13})
        (folder/'game.tsv').write_bytes(b'invalid')
        with self.assertRaisesRegex(ValueError, 'Bundled profile mismatch'):
            verify_bundle(self.root, pins)

    def test_wrong_version_or_chain_refused(self):
        info = dict(CFBundleShortVersionString='0.4.0', NXFusionNewProfiles=sorted(checked_tables(PINS)))
        with self.assertRaisesRegex(ValueError, 'version'):
            verify(self.root, info, {})
        info['CFBundleShortVersionString'] = PINS['mobile_version']
        with self.assertRaisesRegex(ValueError, 'shader'):
            verify(self.root, info, dict(framework_id='abc',shader_chain=PINS['mobile_chain'],rust_shader_chain='other'))

    @unittest.skipUnless(shutil.which('c++'), 'C++17 compiler required')
    def test_linked_cpu_diagnostic(self):
        program = self.root/'core.cpp'
        program.write_text(source()+"""
int main() {
    for (unsigned seed = 0; seed < 65536; ++seed)
        if (nxfusion_core_check(seed)) return 1;
    return 0;
}
""")
        subprocess.run(['c++','-std=c++17','-O2',str(program),'-o',str(self.root/'core')],check=True)
        subprocess.run([str(self.root/'core')],check=True)
