import unittest
from fusioncore.shader import emit_fragment_msl,emit_msl

class FragmentIR(unittest.TestCase):
    def test_liveness_and_abi(self):
        src=emit_fragment_msl({'ops':[
            {'id':'v0','op':'texel','slot':0,'channel':0},
            {'id':'v1','op':'texel','slot':0,'channel':1},
            {'id':'v2','op':'const','value':1},
            {'id':'v3','op':'sub','a':'v2','b':'v0'},
            {'id':'v4','op':'mul','a':'v','b':'v1'}],
            'result':['v3','u','v1','v2']})
        self.assertIn('fragment float4 fusion_nvn_program_fragment',src)
        self.assertEqual(src.count('source.sample('),1)
        self.assertIn('float u = in.uv.x;',src)
        self.assertNotIn('float v =',src)
        self.assertNotIn('float v4 =',src)
        self.assertIn('float4(v3, u, v1, v2)',src)
        self.assertIn('params.y',src)
    def test_constant_and_uv_without_sampling(self):
        src=emit_fragment_msl({'ops':[{'id':'v0','op':'texel','slot':0,'channel':2}], 'result':['u','v','u','v']})
        self.assertNotIn('source.sample(',src)
    def test_invalid_even_if_dead(self):
        for op in [
            {'op':'texel','slot':1,'channel':0},
            {'op':'load','slot':3},
            {'op':'add','a':'input','b':'u'},
            {'op':'texel','slot':0,'channel':4},
            {'op':'const','value':float('nan')},
        ]:
            with self.subTest(op=op),self.assertRaises(ValueError):
                emit_fragment_msl({'ops':[dict(op,id='v0')],'result':['u']*4})
    def test_outputs_and_compute_contract(self):
        for result in ('u', ['u']*3,['u']*5,['u','v','bad','u'],['u','v',{},'u']):
            with self.subTest(result=result),self.assertRaises(ValueError):
                emit_fragment_msl({'ops':[],'result':result})
        self.assertIn('dst[tid] = input;',emit_msl({'ops':[],'result':'input'}))
        with self.assertRaises(ValueError):emit_msl({'ops':[],'result':['input']*4})
