import struct, unittest
from fusioncore.ampere_fragment import (decode_fragment,translate_fragment,COLOR_BLOCK,COLOR_BINDINGS,EXIT,EXIT_CONDITION,NOP)

def instructions(*pairs):
    return b''.join(struct.pack('<QQ',*pair) for pair in pairs)

class AmpereFragment(unittest.TestCase):
    def test_binary_to_metal(self):
        ir=decode_fragment(COLOR_BLOCK,COLOR_BINDINGS)
        self.assertEqual([op['op'] for op in ir['ops']],['const','texel','texel','texel','texel','const','const','fma'])
        self.assertEqual(ir['ops'][5]['value'],-1.0)
        self.assertEqual(ir['ops'][6]['value'],1.0)
        self.assertEqual(ir['result'],['v7','v2','v3','v4'])
        self.assertIn('float v7 = fma(v1, v5, v6);',translate_fragment(COLOR_BLOCK,COLOR_BINDINGS))
    def test_register_and_immediate(self):
        raw=instructions((0x0000000000027202,0xf00),
                         (0x0000000202037221,0), # R3=R2+R2
                         (0x4000000003047820,4<<20), # R4=R3*2
                         (0x3f80000004047821,0), # R4=R4+1
                         (EXIT,EXIT_CONDITION))
        ir=decode_fragment(raw,{'inputs':{'0':'u'},'outputs':[4,2,3,255]})
        self.assertEqual([x['op'] for x in ir['ops']],['const','add','const','mul','const','add'])
        self.assertEqual(ir['result'],['v5','u','v1','v0'])
    def test_scheduling_metadata(self):
        code=instructions((0x0000000000027202,0xf00|(0x7e0<<41)),(EXIT,EXIT_CONDITION|(0x7e0<<41)))
        self.assertEqual(decode_fragment(code,{'inputs':{'0':'u'},'outputs':[2]*4})['result'],['u']*4)
    def test_reject_unsupported(self):
        for lo,hi in [(0x0000000400057223,6), # undefined register
                      (0x0000000000027202,0), # non-full MOV mask
                      (0x0000000000020202,0xf00), # predicated
                      (0x0000000000027220,0), # invalid FMUL scale
                      (0x0000000000027221,1<<14), # rounding
                      (0x7f80000000027802,0xf00), # infinity
                      (0x0000000100027802,0xf00), # subnormal
                      (NOP,1<<62), # reserved
                      (0x7947,0), # branch
                      (EXIT,0)]: # conditional exit
            with self.subTest(lo=hex(lo),hi=hex(hi)),self.assertRaises(ValueError):
                decode_fragment(instructions((lo,hi),(EXIT,EXIT_CONDITION)),COLOR_BINDINGS)
    def test_bounds_and_bindings(self):
        for raw in (b'',b'\0'*8,b'\0'*4112,instructions((NOP,0)),
                    instructions((EXIT,EXIT_CONDITION),(0x7221,0))):
            with self.assertRaises(ValueError):decode_fragment(raw,COLOR_BINDINGS)
        with self.assertRaises(ValueError):decode_fragment(instructions((EXIT,EXIT_CONDITION)),{'inputs':{'255':'u'},'outputs':[255]*4})
