import struct
import tempfile
import unittest
from pathlib import Path
from fusioncore.__main__ import survey, diagnose

class SurveyTests(unittest.TestCase):
    def sample(self):
        h = bytearray(256)
        h[:4] = b'NSO0'
        h[64:96] = bytes(range(32))
        for i in range(3):
            struct.pack_into('<III',h,16+i*16,256+i*4,i*4096,4)
        return h + b'abcdefghijkl'
    def read(self, b):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)/'main'; p.write_bytes(b)
            return survey(p)
    def test_valid(self):
        self.assertEqual(self.read(self.sample())['status'],'surveyed_only')
    def test_short(self):
        with self.assertRaises(ValueError): self.read(b'NSO0')
    def test_range(self):
        with self.assertRaises(ValueError): self.read(self.sample()[:-1])
    def test_overlap(self):
        b=self.sample(); struct.pack_into('<I',b,32,256)
        with self.assertRaises(ValueError): self.read(b)
    def test_alignment(self):
        b=self.sample(); struct.pack_into('<I',b,36,1)
        with self.assertRaises(ValueError): self.read(b)
    def test_guest_exit(self):
        r=diagnose('alias 0x70 (16.00 GB)\n>>> nninitStartup\nreceived svcExitProcess: graceful exit')
        self.assertEqual(r['status'],'startup_guest_exit'); self.assertEqual(r['alias_gib'],16.0)
        self.assertFalse(r['playable_verified'])
    def test_main(self):
        self.assertEqual(diagnose('>>> nnMain')['status'],'guest_main_observed')
    def test_unknown(self):
        self.assertEqual(diagnose('boot')['status'],'inconclusive')
    def test_no_leak(self):
        self.assertNotIn('private/path',str(diagnose('private/path\n[RED]')))

if __name__=='__main__': unittest.main()
