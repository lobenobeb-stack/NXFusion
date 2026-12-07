"""Regression tests for the actual relocation-table rewrite called by patch_nso.
Synthetic module images; no proprietary game data or Capstone needed for table tests.
"""
import struct
import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import mod_layout

class Relayout(unittest.TestCase):
    def setUp(self):
        self.old = bytearray(0x3000)
        self.data = 0x2000
        self.delta = 0x2000
        self.rela = 0x1100
        self.jmp = 0x2200

    def run_rows(self, rows, jmp=False, bss=0, tags=None):
        pos = self.jmp if jmp else self.rela
        for i, row in enumerate(rows):
            struct.pack_into('<QQq', self.old, pos+24*i, *row)
        new = self.old[:self.data]+bytearray(self.delta)+self.old[self.data:]
        if tags is None:
            tags = {23: pos, 2: 24*len(rows), 20: 7} if jmp else {7: pos, 8: 24*len(rows), 9: 24}
        n = mod_layout.relayout_rela(self.old, new, tags, self.data, self.delta, bss)
        dst = pos + (self.delta if jmp else 0)
        return n, [struct.unpack_from('<QQq', new, dst+24*i) for i in range(len(rows))]

    def test_relative_targets_and_addends(self):
        n, rows = self.run_rows([(0x2400,1027,0x2600),(0x1800,1027,0x100),(0x2408,1027,-8)])
        self.assertEqual((n,rows),(3,[(0x4400,1027,0x4600),(0x1800,1027,0x100),(0x4408,1027,-8)]))

    def test_symbol_less_abs64(self):
        self.assertEqual(self.run_rows([(0x2400,257,0x2600)])[1],[(0x4400,257,0x4600)])

    def test_named_symbol_addend_unchanged(self):
        for typ in (257,1025,1026):
            with self.subTest(typ=typ):
                info=(3<<32)|typ
                self.assertEqual(self.run_rows([(0x2400,info,0x2600)])[1],[(0x4400,info,0x2600)])

    def test_none_ignored_even_with_unused_large_offset(self):
        row=(2**64-1,0xFFFF<<32,-1)
        self.assertEqual(self.run_rows([row]),(0,[row]))

    def test_all_guest_tls_types(self):
        for typ in sorted(mod_layout.R_TLS):
            for add in (0x2600,-8,0):
                with self.subTest(typ=typ,add=add):
                    info=(3<<32)|typ
                    self.assertEqual(self.run_rows([(0x2400,info,add)])[1],[(0x4400,info,add)])

    def test_jmprel_table_itself_moves(self):
        self.assertEqual(self.run_rows([(0x2600,1026,0)],jmp=True)[1],[(0x4600,1026,0)])

    def test_bss_destination(self):
        self.assertEqual(self.run_rows([(0x3100,1031,16)],bss=0x1000)[1],[(0x5100,1031,16)])

    def test_descriptor_full_width_checked(self):
        with self.assertRaisesRegex(mod_layout.Error,'invalid relocation destination'):
            self.run_rows([(0x2ff8,1031,0)])

    def test_descriptor_crossing_page_move(self):
        with self.assertRaisesRegex(mod_layout.Error,'invalid relocation destination'):
            self.run_rows([(0x1ff8,1031,0)])

    def test_unknown_relocation_rejected(self):
        with self.assertRaisesRegex(mod_layout.Error,'relocation type 65535'):
            self.run_rows([(0x2400,65535,0)])

    def test_bad_table_metadata(self):
        for tags in ({7:0x1100},{8:24},{7:0x1100,8:23},{7:0x2ff8,8:24},
                     {7:0x1101,8:24},{7:0x1100,8:24,9:16},{23:0x1100,2:24,20:17},
                     {7:0x1ff8,8:24}):
            with self.subTest(tags=tags), self.assertRaises(mod_layout.Error):
                self.run_rows([],tags=tags)

    def test_out_of_range_destination(self):
        with self.assertRaises(mod_layout.Error):
            self.run_rows([(0x3000,1027,0)])

    def test_no_tables(self):
        self.assertEqual(self.run_rows([],tags={}), (0,[]))

    def test_source_unchanged(self):
        self.run_rows([(0x2400,1031,0x2600)])
        self.assertEqual(struct.unpack_from('<QQq',self.old,self.rela),(0x2400,1031,0x2600))

if __name__ == '__main__': unittest.main()
