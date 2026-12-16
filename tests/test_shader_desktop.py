import unittest
from fusioncore.shader import emit_compute, emit_msl

PROGRAM = {'ops': [
    {'op':'load','slot':30,'id':'v0'},
    {'op':'texel','slot':15,'channel':2,'id':'v1'},
    {'op':'texel','slot':3,'channel':1,'id':'v2'},
    {'op':'abs','a':'input','id':'v3'},
    {'op':'rsqrt','a':'v3','id':'v4'},
    {'op':'saturate','a':'v1','id':'v5'},
    {'op':'fma','a':'v4','b':'v0','c':'v5','id':'v6'},
    {'op':'mix','a':'v6','b':'v3','c':'v5','id':'v7'},
], 'result':'v7'}


class DesktopShaders(unittest.TestCase):
    def test_resources(self):
        self.assertEqual(emit_compute(PROGRAM), emit_msl(PROGRAM))
        for backend, tokens in [('vulkan', ['binding=47', 'binding=30', 'inversesqrt', 'texelFetch']),
                                ('d3d12', ['register(t47)', 'register(t30)', 'lerp', 'mad('])]:
            text = emit_compute(PROGRAM, backend)
            for token in tokens:
                self.assertIn(token, text)
            self.assertNotIn('tex3', text)
            self.assertLess(text.index('tid >= count'), text.index('src[tid]'))

    def test_missing_input_and_invalid_ir(self):
        for backend in ('vulkan','d3d12'):
            text = emit_compute({'ops':[], 'result':'input'},backend)
            self.assertIn('dst[tid] = sourceValue;', text)
            with self.assertRaises(ValueError):
                emit_compute({'ops':[{'id':'v0','op':'load','slot':31}], 'result':'input'},backend)
        with self.assertRaises(ValueError):
            emit_compute(PROGRAM,'unknown')
