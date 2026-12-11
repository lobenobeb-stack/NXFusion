import struct,unittest
from fusioncore.reloc import inventory,RelocError

SEG=[{'virtual_offset':0,'size':4096}]
def fixture():
    b=bytearray(4096);struct.pack_into('<I',b,4,0x20);b[0x20:0x24]=b'MOD0';struct.pack_into('<i',b,0x24,0x20)
    tags=[(7,0x200),(8,48),(9,24),(5,0x300),(10,32),(6,0x380),(11,24),(35,16),(36,0x280),(37,8),(0,0)]
    for i,t in enumerate(tags):struct.pack_into('<qQ',b,0x40+16*i,*t)
    struct.pack_into('<QQq',b,0x200,0x800,1027,4);struct.pack_into('<QQq',b,0x218,0x808,(1<<32)|1026,0)
    struct.pack_into('<QQ',b,0x280,0x810,0b1011)
    b[0x300:0x30b]=b'\0test_call\0';struct.pack_into('<IBBHQQ',b,0x398,1,0x12,0,0,0,0)
    return b
class RelocTests(unittest.TestCase):
    def test_inventory(self):
        r=inventory(fixture(),SEG);self.assertEqual(r['relocations'],{'JUMP_SLOT':1,'RELATIVE':1,'RELR':3});self.assertEqual(r['imports'],{'test_call':1});self.assertEqual(r['slots'],5)
    def test_bad_relr(self):
        b=fixture();struct.pack_into('<Q',b,0x280,3)
        with self.assertRaisesRegex(RelocError,'bitmap before'):inventory(b,SEG)
    def test_duplicate(self):
        b=fixture();struct.pack_into('<Q',b,0x280,0x800)
        with self.assertRaisesRegex(RelocError,'Duplicate'):inventory(b,SEG)
    def test_bad_name(self):
        b=fixture();struct.pack_into('<I',b,0x398,32)
        with self.assertRaisesRegex(RelocError,'name out'):inventory(b,SEG)
    def test_slot_outside(self):
        b=fixture();struct.pack_into('<Q',b,0x200,0x2000)
        with self.assertRaisesRegex(RelocError,'outside'):inventory(b,SEG)
    def test_unknown(self):
        b=fixture();struct.pack_into('<Q',b,0x208,12345)
        self.assertEqual(inventory(b,SEG)['unknown_types'],{'12345':1})
    def test_no_mod0(self):self.assertEqual(inventory(bytes(32),SEG)['status'],'no_mod0')
