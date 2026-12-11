import tempfile,unittest
from pathlib import Path
from fusioncore.network import local_peers,export_lan,peers_documented
class LANPeers(unittest.TestCase):
    def test_parse(self):
        self.assertEqual(local_peers('192.168.1.2, 10.0.0.4,192.168.1.2'),['192.168.1.2','10.0.0.4'])
    def test_reject(self):
        for v in ['8.8.8.8','127.0.0.1','::1','host.local','http://192.168.1.1','192.168.1.2,','192.168.1.2\nDM_NETWORK=off']:
            with self.subTest(v=v),self.assertRaises(ValueError):local_peers(v)
    def test_gate(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);(p/'docs').mkdir();doc=p/'docs/settings.md';doc.write_text('| LAN play | `DM_NETWORK` | `lan`, `off` |')
            with self.assertRaises(ValueError):export_lan(p,p/'env.txt',True,'192.168.1.2')
            self.assertFalse((p/'env.txt').exists())
            doc.write_text(doc.read_text()+'\n| Players on this network | `DM_LAN_PEERS` | comma-separated IPv4 addresses on this LAN (`lan` only) |')
            self.assertTrue(peers_documented(p))
            with self.assertRaises(ValueError):export_lan(p,p/'env.txt',False,'192.168.1.2')
            self.assertEqual(export_lan(p,p/'env.txt',True,'192.168.1.2').read_text(),'DM_NETWORK=lan\nDM_LAN_PEERS=192.168.1.2\n')
