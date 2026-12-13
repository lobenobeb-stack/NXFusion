import struct, unittest
from fusioncore.maxwell_fragment import (decode_fragment,translate_fragment,
    COLOR_BLOCK,COLOR_BINDINGS,EXIT,NOP)

def bundle(*words):
    return struct.pack('<4Q',0,*words)

class MaxwellFragment(unittest.TestCase):
    def test_encoded_color_block(self):
        ir=decode_fragment(COLOR_BLOCK,COLOR_BINDINGS)
        self.assertEqual([op['op'] for op in ir['ops']],['const','texel','texel','texel','texel','const','mul','const','add'])
        self.assertEqual(ir['ops'][5]['value'],-1.0)
        self.assertEqual(ir['ops'][7]['value'],1.0)
        self.assertEqual(ir['result'],['v8','v2','v3','v4'])
        msl=translate_fragment(COLOR_BLOCK,COLOR_BINDINGS)
        self.assertIn('fragment float4 fusion_nvn_program_fragment',msl)
        self.assertEqual(msl.count('source.sample('),1)
        self.assertIn('float v6 = v1 * v5;',msl)
        self.assertIn('float v8 = v6 + v7;',msl)
    def test_register_move_and_zero(self):
        # MOV R2,R0, full quad mask. MOV R3,RZ.
        raw=bundle(0x5c98078000070002,0x5c9807800ff70003,EXIT)
        ir=decode_fragment(raw,{'inputs':{'0':'u'},'outputs':[2,3,255,2]})
        self.assertEqual(ir['result'],['u','v0','v0','u'])
    def test_bad_encodings(self):
        for w in (0x5c68000000400005, # conditional
                  0x5c680000004f0005, # inverted predicate
                  0x5c68100000470005, # flush mode
                  0x5c58000000470005, # undefined register
                  0x0107f8000007f006, # infinity
                  0x010000000017f006, # subnormal
                  0x0103f80000070006, # partial quad mask
                  0xdeadbeef00070000):
            with self.subTest(word=hex(w)),self.assertRaises(ValueError):
                decode_fragment(bundle(w,EXIT,NOP),COLOR_BINDINGS)
    def test_bounds_and_exit(self):
        for raw in (b'',b'\x00'*8,b'\x00'*4128,bundle(NOP,NOP,NOP),bundle(EXIT,0, NOP)):
            with self.subTest(length=len(raw)),self.assertRaises(ValueError):
                decode_fragment(raw,COLOR_BINDINGS)
        for bindings in ({'inputs':{'255':'u'},'outputs':[0]*4},
                         {'inputs':{'0':'v'},'outputs':[0,0,0,1]},
                         {'inputs':{'0':'unknown'},'outputs':[0]*4},
                         {'inputs':{'0':'u'},'outputs':[True]*4}):
            with self.assertRaises(ValueError):decode_fragment(bundle(EXIT,NOP,NOP),bindings)
