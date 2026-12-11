"""Small typed scalar SSA-to-MSL compute shader backend. Not an NVN2 decoder.
Only trusted, explicit IR with add/mul/sub/min/max and constant/input values.
"""
import math,re

def emit_msl(ir):
    if not isinstance(ir,dict) or set(ir)!={'ops','result'} or not isinstance(ir['ops'],list) or len(ir['ops'])>512:raise ValueError('Expected bounded shader IR')
    seen={'input'};lines=['#include <metal_stdlib>','using namespace metal;', 'kernel void fusion_compute(device const float* src [[buffer(0)]], device float* dst [[buffer(1)]], constant uint& count [[buffer(2)]], uint tid [[thread_position_in_grid]]) {','    if (tid >= count) return;','    float input = src[tid];']
    def ident(x):return isinstance(x,str) and re.fullmatch(r'v[0-9]{1,4}',x)
    def ref(x):
        if not isinstance(x,str) or x not in seen:raise ValueError('Undefined shader operand')
        return x
    for op in ir['ops']:
        if not isinstance(op,dict) or not ident(op.get('id')) or op['id'] in seen:raise ValueError('Invalid/duplicate SSA identifier')
        k=op.get('op');dst=op['id']
        if k=='const' and set(op)=={'id','op','value'}:
            x=op['value']
            if type(x) not in (int,float) or abs(x)>3.402823e38 or not math.isfinite(x):raise ValueError('Invalid float32 constant')
            expr=f'{float(x):.9e}f'
        elif k in ('add','sub','mul','min','max') and set(op)=={'id','op','a','b'}:
            a,b=ref(op['a']),ref(op['b']);expr=f'{a} { {"add":"+","sub":"-","mul":"*"}[k]} {b}' if k in ('add','sub','mul') else f'{k}({a}, {b})'
        else:raise ValueError('Unsupported shader operation')
        lines.append(f'    float {dst} = {expr};');seen.add(dst)
    lines.append(f'    dst[tid] = {ref(ir["result"])};');return '\n'.join(lines+['}',''])
