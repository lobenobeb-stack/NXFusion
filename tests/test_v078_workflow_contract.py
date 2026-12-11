import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

class CurrentMacWorkflow(unittest.TestCase):
    def test_private_workflow_uses_registered_mac_builder(self):
        workflow = (ROOT / '.github/workflows/private-ipa.yml').read_text(encoding='utf-8')
        source = (ROOT / 'ci/private_build.py').read_text(encoding='utf-8')
        mac = (ROOT / 'fusioncore/mac077.py').read_text(encoding='utf-8')
        self.assertIn('github.event.repository.private == true', workflow)
        self.assertIn('github.repository.default_branch' if 'github.repository.default_branch' in workflow else 'github.event.repository.default_branch', workflow)
        self.assertLess(workflow.index('ci.private_build stage'), workflow.index('ci.private_build build'))
        self.assertIn('GAME_NUP_SHA256', workflow)
        self.assertIn('mac077.build(', source)
        self.assertIn('verify_bundle(result,title)', mac)
        self.assertIn('validate_app(pending,title)', mac)
        self.assertLess(mac.index('verify_built_modules(root,cache'), mac.index('os.replace(pending,final)'))
        self.assertIn("report.update(status='failed'", mac)
        self.assertIn('if: success()', workflow)
