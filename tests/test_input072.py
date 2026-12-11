import tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from fusioncore.nup_input import Nup
from fusioncore.independent import prepare_input
from fusioncore import managed_upstream as m
from fusioncore.build import BuildError
from tests.test_nup069 import fixture,TID

class InputHotfix(unittest.TestCase):
    def test_no_romfs_blocks_before_download(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);p=fixture(root/'game.nup',rom=False)
            with patch.object(m,'managed_runtime') as rt:
                with self.assertRaisesRegex(BuildError,'no declared RomFS.*Available'):m.build(root,p,TID,'v262144',root/'out')
                rt.assert_not_called()
    def test_code_only_prepare_is_explicit(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);p=fixture(root/'game.nup',rom=False)
            import json
            job=prepare_input(p,TID,'v262144',root/'out',lambda _:None)
            r=json.loads((job/'input-audit.json').read_text());self.assertFalse(r['romfs_declared']);self.assertFalse(r['game_ipa_supported']);self.assertTrue(r['exefs_hashes_verified'])
    def test_placeholder_base_does_not_build(self):
        with tempfile.TemporaryDirectory() as d:
            p=fixture(Path(d)/'game.nup')
            with Nup(p) as n:
                with self.assertRaisesRegex(BuildError,'RomFS'):n.require_game_data('v0')
                self.assertTrue(n.require_game_data('v262144')['v262144']['exefs_declared'])
    def test_missing_update_explains_versions(self):
        with tempfile.TemporaryDirectory() as d:
            p=fixture(Path(d)/'game.nup')
            with Nup(p) as n:
                with self.assertRaisesRegex(BuildError,'Available:.*v262144'):n.require_game_data('v65536')
