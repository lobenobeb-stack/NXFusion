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

    def test_comparison_select_liveness_and_validation(self):
        for op, symbol in [('lt','<'),('le','<='),('eq','=='),('ne','!='),('ge','>='),('gt','>')]:
            with self.subTest(op=op):
                code = emit_msl({'ops': [
                    {'id':'v0','op':'load','slot':3},
                    {'id':'v1','op':op,'a':'input','b':'v0'},
                    {'id':'v2','op':'select','condition':'v1','a':'v0','b':'input'},
                    {'id':'v3','op':'texel','slot':2,'channel':0}], 'result':'v2'})
                self.assertIn(f'(input {symbol} v0) ? 1.0f : 0.0f', code)
                self.assertIn('(v1 != 0.0f) ? v0 : input', code)
                self.assertNotIn('texture(2)', code)
        for bad in [
            {'op':'select','condition':'v9','a':'input','b':'input'},
            {'op':'select','condition':'input','a':'input'},
            {'op':'gt','a':'input','b':False},
            {'op':'mix','a':'input','b':'input'},
        ]:
            with self.subTest(op=bad), self.assertRaises(ValueError):
                emit_msl({'ops':[dict(bad,id='v0')], 'result':'input'})

    def test_rounding_and_mix(self):
        code = emit_msl({'ops':[
            {'id':'v0','op':'floor','a':'input'},
            {'id':'v1','op':'ceil','a':'input'},
            {'id':'v2','op':'trunc','a':'input'},
            {'id':'v3','op':'mix','a':'v0','b':'v1','c':'v2'}], 'result':'v3'})
        for expected in ['floor(input)','ceil(input)','trunc(input)','mix(v0, v1, v2)']:
            self.assertIn(expected, code)
