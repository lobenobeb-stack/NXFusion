"""Actual RELR rewrite regression tests, using synthetic data only."""
import struct
import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from mod_layout import relayout_relr, Error

class RelrLayout(unittest.TestCase):
    def setUp(self):
        self.old = bytearray(0x4000)
        self.boundary, self.delta = 0x2000, 0x2000
        self.table, self.size_field = 0x1000, 0x1108
    def prepare(self, words, slots, tags=None):
        for i, word in enumerate(words): struct.pack_into('<Q', self.old, self.table+8*i, word)
        for addr, value in slots.items(): struct.pack_into('<Q', self.old, addr, value)
        size = len(words)*8
        struct.pack_into('<Q', self.old, self.size_field, size)
        self.new = self.old[:self.boundary]+bytearray(self.delta)+self.old[self.boundary:]
        self.tags = {35:size,36:self.table,37:8} if tags is None else tags
    def run_layout(self):
        return relayout_relr(self.old,self.new,self.tags,self.boundary,self.delta,self.size_field)
    def decode(self):
        size,=struct.unpack_from('<Q',self.new,self.size_field)
        result=[];cursor=None
        for (word,) in struct.iter_unpack('<Q',self.new[self.table:self.table+size]):
            if not word&1: result.append(word);cursor=word+8
            else: result.extend(cursor+8*i for i in range(63) if word&(2<<i));cursor+=504
        return result
    def test_crossing_bitmap(self):
        self.prepare([0x1ff8,3],{0x1ff8:0x2100,0x2000:0x2200})
        self.assertEqual(self.run_layout(),2)
        self.assertEqual(self.decode(),[0x1ff8,0x4000])
        self.assertEqual(struct.unpack_from('<Q',self.new,0x1ff8)[0],0x4100)
        self.assertEqual(struct.unpack_from('<Q',self.new,0x4000)[0],0x4200)
        self.assertEqual(struct.unpack_from('<Q',self.new,0x2000)[0],0)
    def test_bitmap_same_side(self):
        self.prepare([0x2100,5],{0x2100:0x100,0x2110:0x2300})
        self.assertEqual(self.run_layout(),2)
        self.assertEqual(self.decode(),[0x4100,0x4110])
        self.assertEqual(struct.unpack_from('<QQ',self.new,self.table),(0x4100,5))
    def test_reencode_with_available_capacity(self):
        self.prepare([0x1ff8,7,1],{0x1ff8:1,0x2000:2,0x2008:3})
        self.assertEqual(self.run_layout(),3)
        self.assertEqual(self.decode(),[0x1ff8,0x4000,0x4008])
    def test_insufficient_capacity_no_writes(self):
        self.prepare([0x1ff8,7],{0x1ff8:1,0x2000:2,0x2008:3})
        before=bytes(self.new)
        with self.assertRaisesRegex(Error,'more space'): self.run_layout()
        self.assertEqual(bytes(self.new),before)
    def test_compacts_empty_bitmap(self):
        self.prepare([0x2100,1],{0x2100:1})
        self.assertEqual(self.run_layout(),1)
        self.assertEqual(self.decode(),[0x4100])
        self.assertEqual(struct.unpack_from('<Q',self.new,self.size_field)[0],8)
    def test_nonmonotonic_direct_entries(self):
        self.prepare([0x2100,0x1800],{0x2100:1,0x1800:2})
        self.assertEqual(self.run_layout(),2)
        self.assertEqual(self.decode(),[0x4100,0x1800])
    def test_table_moves(self):
        self.table,self.size_field=0x2400,0x2508
        self.prepare([0x2600,3],{0x2600:0x100,0x2608:0x2700})
        self.assertEqual(self.run_layout(),2)
        self.table+=self.delta;self.size_field+=self.delta
        self.assertEqual(self.decode(),[0x4600,0x4608])
    def test_invalid_entries(self):
        for words in ([3],[0x2102],[0x4000],[0x2100,0x2100],[0x1000],[0x1108]):
            with self.subTest(words=words):
                self.setUp();self.prepare(words,{})
                with self.assertRaises(Error):self.run_layout()
    def test_invalid_metadata(self):
        for tags in ({36:0x1000},{35:8},{36:0x1000,35:7},{36:0x1000,35:8,37:4},{36:0x3ff8,35:16},{36:0x1ff8,35:16}):
            with self.subTest(tags=tags):
                self.setUp();self.prepare([],{},tags)
                with self.assertRaises(Error):self.run_layout()
    def test_overflow_no_writes(self):
        self.prepare([0x2100],{0x2100:(1<<64)-1})
        before=bytes(self.new)
        with self.assertRaisesRegex(Error,'overflow'):self.run_layout()
        self.assertEqual(bytes(self.new),before)
    def test_no_relr(self):
        self.prepare([],{},{});self.assertEqual(self.run_layout(),0)
if __name__=='__main__': unittest.main()
