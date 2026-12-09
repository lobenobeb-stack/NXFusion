import ast, unittest
import room_integration as r
import network as n

class IntegrationTests(unittest.TestCase):
    def test_gui(self):
        ns={'brand':lambda p,s:s,'ast':ast};exec(r.BRAND_ADD,ns)
        src='class UI:\n    def target(self):\n'+r.ANCHOR+'\n'
        s=ns['brand']('x/ui.py',src);ast.parse(s)
        self.assertIn('Test private room transport',s);self.assertIn('QProcess',s)
        self.assertEqual(ns['brand']('x/model.py','pass'),'pass')
        with self.assertRaises(ValueError): ns['brand']('x/ui.py','pass')
    def test_installer(self):
        src='def brand(p,s):return s\n'+n.BRAND_ANCHOR+']\ndef f():\n    if True:\n'+r.OLD_ACCEPT+'\ndef launch():\n'+r.ENV_ANCHOR+'\n'
        out=r.transform(src);self.assertEqual(out,r.transform(out));self.assertIn('brand_network_base(rel, original)',out)
        self.assertIn("env['NXFUSION_ROOM_TEST']",out)
