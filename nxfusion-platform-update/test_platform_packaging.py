import unittest
import platform_packaging as p
import platform_update as u
from unittest.mock import patch
from pathlib import Path
import tempfile

class PlatformTests(unittest.TestCase):
    def test_windows_payload(self):
        s="FILES = ('install_nxfusion.py', 'orion_layout.py', 'nxfusion.ico')\ndest = 'Orion-0.37.3'\ncheck = 'assert sys.version_info[:2] == (3,12)'\n"
        result=p.windows(s)
        self.assertIn("'fusion_room.py'",result)
        self.assertIn('Orion-0.37.8',result)
        self.assertIn('releaselevel',result)
    def test_mac_payload(self):
        s="FILES = ('install_nxfusion.py', 'orion_layout.py', 'nxfusion.ico')\ninfo={'CFBundleShortVersionString': '0.37.3', 'CFBundleVersion': '0.37.3'}\nname='NXFusion-Orion-0.37.3-macOS-arm64.dmg'\n"
        result=p.mac(s)
        self.assertIn("'fusion_room.py'",result)
        self.assertNotIn('0.37.3',result)
    def test_mac_launcher(self):
        s="dest='Orion-0.37.3'\nfor name in 'install_nxfusion.py' 'orion_layout.py'; do echo \"$name\"; done\n"
        result=p.mac_launcher(s)
        self.assertIn('Orion-0.37.8',result)
        self.assertIn("'fusion_room.py'",result)
    def test_ui_version(self):
        s="version = QLabel('NXFusion 0.37.3 Beta')\nold='NXFusion v0.37.3 Beta · Nebula'\nnew='NXFusion v0.37.3 Beta · Orion'\n"
        result=p.update_ui_version(s)
        self.assertIn('NXFusion 0.37.8 Beta',result)
        self.assertIn('NXFusion v0.37.8 Beta · Orion',result)
        self.assertIn('NXFusion v0.37.3 Beta · Nebula',result)
    def test_refuses_unknown_anchors(self):
        with self.assertRaises(ValueError):p.windows('pass')
    def test_existing_checkout_not_overwritten(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(RuntimeError):u.checkout(Path(d))
    def test_prepare_order(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); (root/'orion').mkdir()
            (root/'orion'/'orion_layout.py').write_text("version = QLabel('NXFusion 0.37.3 Beta')\nnew='NXFusion v0.37.3 Beta · Orion'\n",encoding='utf-8')
            with patch.object(u,'run') as r:u.prepare(root)
            self.assertEqual([Path(c.args[1]).name for c in r.call_args_list[:4]], ['apply_network.py','apply_network.py','apply_room.py','apply_room.py'])
            self.assertEqual(r.call_args_list[0].args[-1],'--check')
            self.assertEqual(r.call_args_list[2].args[-1],'--check')
