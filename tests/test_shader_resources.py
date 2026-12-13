import unittest
from fusioncore.shader import emit_msl


class ShaderResources(unittest.TestCase):
    def test_texture_liveness_and_channels(self):
        code = emit_msl({'ops': [
            {'id':'v0', 'op':'texel', 'slot':15, 'channel':3},
            {'id':'v1', 'op':'texel', 'slot':0, 'channel':1},
            {'id':'v2', 'op':'texel', 'slot':0, 'channel':3},
            {'id':'v3', 'op':'sub', 'a':'v2', 'b':'v1'}], 'result':'v3'})
        self.assertNotIn('texture(15)', code)
        self.assertEqual(code.count('texture(0)'), 1)
        self.assertEqual(code.count('tex0.read('), 1)
        self.assertIn('pixel0[3]', code)
        self.assertIn('pixel0[1]', code)
        self.assertLess(code.index('tid >= count'), code.index('tex0.read('))
        self.assertIn('xy0.y < tex0.get_height()', code)
        for slot, channel in [(16,0),(-1,2),(0,True),(1,4),(False,0),(3,'g')]:
            with self.assertRaises(ValueError):
                emit_msl({'ops':[{'id':'v0','op':'texel','slot':slot,'channel':channel}], 'result':'input'})

    def test_emit_live_bindings_in_order(self):
        code = emit_msl({'ops': [
            {'id': 'v0', 'op': 'load', 'slot': 4}, {'id': 'v1', 'op': 'load', 'slot': 30},
            {'id': 'v2', 'op': 'load', 'slot': 3}, {'id': 'v3', 'op': 'load', 'slot': 30},
            {'id': 'v4', 'op': 'fma', 'a': 'v1', 'b': 'v2', 'c': 'v3'},
            {'id': 'v5', 'op': 'div', 'a': 'input', 'b': 'v4'},
            {'id': 'v6', 'op': 'saturate', 'a': 'v5'}], 'result': 'v6'})
        self.assertNotIn('src4', code)
        self.assertLess(code.index('buffer(3)'), code.index('buffer(30)'))
        self.assertEqual(code.count('buffer(30)'), 1)
        self.assertLess(code.index('tid >= count'), code.index('src30[tid]'))
        self.assertIn('fma(v1, v2, v3)', code)
        self.assertIn('input / v4', code)
        self.assertIn('saturate(v5)', code)

    def test_refuse_invalid_loads_even_if_dead(self):
        for slot in (-1, 0, 1, 2, True, 3.0, 31, '3', [], {}):
            with self.subTest(slot=slot), self.assertRaises(ValueError):
                emit_msl({'ops': [{'id': 'v0', 'op': 'load', 'slot': slot}], 'result': 'input'})

    def test_arity_and_references(self):
        for op in ({'op': 'sqrt', 'a': 'v1'}, {'op': 'rsqrt', 'a': 'input', 'b': 'input'},
                   {'op': 'fma', 'a': 'input', 'b': 'input'}, {'op': 'abs', 'a': []},
                   {'op': 'load', 'slot': 3, 'offset': 9}, {'op': []}):
            with self.subTest(op=op), self.assertRaises(ValueError):
                emit_msl({'ops': [dict(op, id='v1')], 'result': 'input'})
