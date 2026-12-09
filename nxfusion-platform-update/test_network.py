import ast
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import network as n

class NetworkTests(unittest.TestCase):
    def test_gui_transform(self):
        src='class UI:\n    def target(self):\n'+n.UI_ANCHOR+'\n'
        model='class Model:\n    def run(self):\n        a = ('+n.MODEL_OLD+')\n        b = ('+n.MODEL_OLD+')\n'
        ns={'brand':lambda p,s:s,'ast':ast}
        exec(n.BRAND_ADD,ns)
        gui=ns['brand']('a/ui.py',src);ast.parse(gui)
        self.assertIn("self.m.nxfusion_network_mode = 'off'",gui)
        mod=ns['brand']('a/model.py',model);ast.parse(mod)
        self.assertEqual(mod.count('DM_NETWORK='),2)
        with self.assertRaises(ValueError):ns['brand']('a/model.py','pass')
    def test_config(self):
        src='def build(root,platform,chip):\n    args=[]\n'+n.CI_OLD+'\n    return args\n'
        patched=src.replace(n.CI_OLD,n.CI_NEW)
        ns={'os':os,'LEGACY':{'a15'},'orion':SimpleNamespace(LEGACY_ENV='DM_NO_BC_ASTC=all\n')};exec(patched,ns)
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            for mode in n.MODES:
                with patch.dict(os.environ,{'NETWORK_MODE':mode}):
                    self.assertEqual(ns['build'](root,'mac-app','a15'),[])
                    args=ns['build'](root,'ios','a15');self.assertIn('--env-file',args)
                    self.assertEqual((root/'legacy.env').read_text(),f'DM_NO_BC_ASTC=all\nDM_NETWORK={mode}\n')
                    args=ns['build'](root,'ios','a20')
                    if mode=='off': self.assertEqual(args,[])
                    else:self.assertEqual((root/'network.env').read_text(),f'DM_NETWORK={mode}\n')
            with patch.dict(os.environ,{'NETWORK_MODE':'bad\nOTHER=1'}):
                with self.assertRaises(ValueError):ns['build'](root,'ios','a20')
    def test_workflow(self):
        src='      preflight_only:\n        default: true\n      GAME_FORMAT: ${{ inputs.game_format }}\n'
        out=n.workflow(src);self.assertEqual(out,n.workflow(out));self.assertIn('default: "off"',out)
    def test_installer(self):
        src='def brand(p,s):return s\n'+n.BRAND_ANCHOR+']\ndef f():\n    if True:\n'+n.ACCEPT_OLD+'\n'
        out=n.installer(src);self.assertEqual(out,n.installer(out));self.assertIn('brand_compat_base(rel, original)',out)
    def test_fixture(self):
        src='s = """    def _build_builds_page(self) -> QWidget:\n        pass\n"""\nt="        real_driver()\\n"\n'
        out=n.fixture(src);self.assertEqual(out,n.fixture(out));self.assertIn('env_a',out)
