"""Translate bounded scalar SSA to Metal compute source. No guest binary decoding."""
import math
import re


def emit_msl(ir):
    """Emit one float per thread. Slots 0/1/2 hold input, output and element count.

    Extra read-only float arrays use explicit Metal buffer indices 3 through 30.
    The caller must bind at least count elements at every live array binding.
    A texel reads one channel from a 2D float-compatible texture at mip 0.
    Thread IDs address texels in row-major order. Out-of-range reads return zero.
    Comparisons produce float 0 or 1; select chooses a for nonzero condition,
    b otherwise. Arithmetic follows Metal float semantics, not guest FP flags.
    """
    return _emit(ir,fragment=False)


def emit_fragment_msl(ir):
    """Bounded scalar fragment SSA; four output channels, UV, one sampled texture."""
    return _emit(ir,fragment=True)


def _emit(ir, *, fragment):
    if (not isinstance(ir, dict) or set(ir) != {'ops', 'result'} or
            not isinstance(ir['ops'], list) or len(ir['ops']) > 512):
        raise ValueError('Expected bounded shader IR')
    seen = {'u','v'} if fragment else {'input'}
    definitions = []
    infix = {'add': '+', 'sub': '-', 'mul': '*', 'div': '/'}
    unary = {'abs': 'fabs', 'sqrt': 'sqrt', 'rsqrt': 'rsqrt', 'saturate': 'saturate',
             'floor': 'floor', 'ceil': 'ceil', 'trunc': 'trunc'}
    comparisons = {'lt': '<', 'le': '<=', 'eq': '==', 'ne': '!=', 'ge': '>=', 'gt': '>'}

    for op in ir['ops']:
        if not isinstance(op, dict) or not isinstance(op.get('id'), str):
            raise ValueError('Invalid SSA identifier')
        dst, kind = op['id'], op.get('op')
        if not re.fullmatch(r'v[0-9]{1,4}', dst) or dst in seen:
            raise ValueError('Invalid/duplicate SSA identifier')
        if not isinstance(kind, str):
            raise ValueError('Invalid shader operation')
        fields = set(op) - {'id', 'op'}
        refs = ()
        slot = None
        texture = None
        if kind == 'const' and fields == {'value'}:
            x = op['value']
            if type(x) not in (int, float) or abs(x) > 3.402823e38 or not math.isfinite(x):
                raise ValueError('Invalid float32 constant')
            expr = f'{float(x):.9e}f'
        elif kind == 'load' and fields == {'slot'}:
            slot = op['slot']
            if fragment or type(slot) is not int or not 3 <= slot <= 30:
                raise ValueError('Invalid read-only buffer binding')
            expr = f'src{slot}[tid]'
        elif kind == 'texel' and fields == {'slot', 'channel'}:
            texture, channel = op['slot'], op['channel']
            if (type(texture) is not int or not 0 <= texture <= (0 if fragment else 15) or
                    type(channel) is not int or not 0 <= channel <= 3):
                raise ValueError('Invalid texture binding or channel')
            expr = f'pixel{texture}[{channel}]'
        else:
            if kind in unary:
                keys = ('a',)
            elif kind in infix or kind in comparisons or kind in ('min', 'max'):
                keys = ('a', 'b')
            elif kind in ('fma', 'mix'):
                keys = ('a', 'b', 'c')
            elif kind == 'select':
                keys = ('condition', 'a', 'b')
            else:
                raise ValueError('Unsupported shader operation')
            if fields != set(keys):
                raise ValueError('Invalid shader operands')
            refs = tuple(op[key] for key in keys)
            if any(not isinstance(ref, str) or ref not in seen for ref in refs):
                raise ValueError('Undefined shader operand')
            if kind in infix:
                expr = f'{refs[0]} {infix[kind]} {refs[1]}'
            elif kind in comparisons:
                expr = f'({refs[0]} {comparisons[kind]} {refs[1]}) ? 1.0f : 0.0f'
            elif kind == 'select':
                expr = f'({refs[0]} != 0.0f) ? {refs[1]} : {refs[2]}'
            else:
                expr = f'{unary.get(kind, kind)}({", ".join(refs)})'
        seen.add(dst)
        definitions.append((dst, expr, refs, slot, texture))

    result = ir['result']
    if fragment:
        if not isinstance(result,list) or len(result)!=4 or any(not isinstance(x,str) or x not in seen for x in result):
            raise ValueError('Expected four defined fragment output channels')
    elif not isinstance(result, str) or result not in seen:
        raise ValueError('Undefined shader result')
    # Validate even unused instructions above. Emit only the reachable graph,
    # so an unused load never adds a resource requirement to the pipeline.
    live = set(result) if fragment else {result}
    slots = set()
    textures = set()
    body = []
    for dst, expr, refs, slot, texture in reversed(definitions):
        if dst in live:
            live.update(refs)
            if slot is not None:
                slots.add(slot)
            if texture is not None:
                textures.add(texture)
            body.append(f'    float {dst} = {expr};')
    if fragment:
        lines=['#include <metal_stdlib>', 'using namespace metal;',
               'struct FusionNvnVertexOut { float4 position [[position]]; float2 uv; };',
               'fragment float4 fusion_nvn_program_fragment(FusionNvnVertexOut in [[stage_in]],',
               '    texture2d<float> source [[texture(0)]], sampler nearestSampler [[sampler(0)]],',
               '    constant uint2& params [[buffer(0)]]) {']
        if 'u' in live:lines.append('    float u = in.uv.x;')
        if 'v' in live:lines.append('    float v = in.uv.y;')
        if textures:lines.append('    float4 pixel0 = source.sample(nearestSampler, in.uv, level(float(params.x)));')
        lines.extend(reversed(body))
        lines.extend(['    float4 value = float4('+', '.join(result)+');',
                      '    const float channels[] = {value.r,value.g,value.b,value.a,0.0f,1.0f};',
                      '    float4 output;',
                      '    for (uint i=0;i<4;++i) output[i]=channels[min((params.y>>(i*3))&7u,5u)];',
                      '    return output;', '}', ''])
        return '\n'.join(lines)
    args = ['device const float* src [[buffer(0)]]', 'device float* dst [[buffer(1)]]',
            'constant uint& count [[buffer(2)]]']
    args.extend(f'device const float* src{i} [[buffer({i})]]' for i in sorted(slots))
    args.extend(f'texture2d<float, access::read> tex{i} [[texture({i})]]' for i in sorted(textures))
    args.append('uint tid [[thread_position_in_grid]]')
    lines = ['#include <metal_stdlib>', 'using namespace metal;',
             'kernel void fusion_compute(' + ', '.join(args) + ') {', '    if (tid >= count) return;']
    if 'input' in live:
        lines.append('    float input = src[tid];')
    for i in sorted(textures):
        lines.extend([f'    uint w{i} = tex{i}.get_width();',
                      f'    uint2 xy{i} = uint2(tid % w{i}, tid / w{i});',
                      f'    float4 pixel{i} = xy{i}.y < tex{i}.get_height() ? tex{i}.read(xy{i}) : float4(0.0f);'])
    return '\n'.join([*lines, *reversed(body), f'    dst[tid] = {result};', '}', ''])
