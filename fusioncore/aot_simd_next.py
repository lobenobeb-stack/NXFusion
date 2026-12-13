"""Reviewed scalar FP and integer SIMD encodings for bounded A64 translation."""
from .a64 import TranslationError

_LANES = {
    0x0e209c00: 'mul', 0x0e209400: 'mla', 0x2e209400: 'mls',
    0x0e206c00: 'smin', 0x0e206400: 'smax', 0x2e206c00: 'umin', 0x2e206400: 'umax',
    0x0e203400: 'cmgt', 0x2e208c00: 'cmeq', 0x2e203400: 'cmhi',
    0x0e203c00: 'cmge', 0x2e203c00: 'cmhs', 0x0e208c00: 'cmtst',
}
_SELECT = {0x2e601c00: 'bsl', 0x2ea01c00: 'bit', 0x2ee01c00: 'bif'}
_PERMUTE = {
    0x0e003800: 'zip1', 0x0e007800: 'zip2', 0x0e001800: 'uzp1',
    0x0e005800: 'uzp2', 0x0e002800: 'trn1', 0x0e006800: 'trn2',
}
_VECTOR_FP = {0x0e20d400: 0, 0x0ea0d400: 1, 0x2e20dc00: 2, 0x2e20fc00: 3}

def emit_simd(w):
    rd=w&31;rn=(w>>5)&31;rm=(w>>16)&31
    unary=w&0xfffffc00
    if unary in (0x1e270000,0x9e670000):
        n=8 if w>>31 else 4
        return f's.vec.scalar({rd},{n},s.read({rn}));'
    if unary in (0x1e260000,0x9e660000):
        n=8 if w>>31 else 4
        return f's.write({rd},s.vec.get({rn},{n}),{n*8});'
    for op,base in enumerate((0x1e204000,0x1e20c000,0x1e214000)):
        if unary in (base,base|0x00400000):
            n=8 if w&(1<<22) else 4
            return f's.vec.sign({rd},{rn},{n},{op});'
    # Scalar S/D only. Keep the zero form distinct from comparing with V0.
    types = 'double,uint64_t' if w & (1 << 22) else 'float,uint32_t'
    if unary in (0x1e21c000, 0x1e61c000):
        return f'if(!fusion_simd::square_root<{types}>(s.vec,{rd},{rn}))return 6;'
    if w & 0xffa0fc1f == 0x1e202000 or w & 0xffbffc1f == 0x1e202008:
        zero = 'true' if w & 8 else 'false'
        return f'if(!fusion_simd::compare<{types}>(s.vec,{rn},{rm},{zero},s.n,s.z,s.c,s.v))return 6;'
    if w & 0xffa00c00 == 0x1e200c00:  # FCSEL copies bits without FP arithmetic.
        n = 8 if w & (1 << 22) else 4
        return f's.vec.scalar({rd},{n},s.vec.get(s.cond({(w >> 12) & 15})?{rn}:{rm},{n}));'
    binary=w&0xffe0fc00
    for op,base in enumerate((0x1e202800,0x1e203800,0x1e200800,0x1e201800)):
        if binary in (base,base|0x00400000):
            n=8 if w&(1<<22) else 4
            return f'if(!fusion_simd::floating(s.vec,{rd},{rn},{rm},{n},{op}))return 6;'
    logic=w&0xbfe0fc00
    width = 16 if w & (1 << 30) else 8
    permutation = _PERMUTE.get(w & 0xbf20fc00)
    if permutation is not None:
        lane = 1 << ((w >> 22) & 3)
        if width == lane:
            raise TranslationError('Reserved single-lane permutation')
        return f'fusion_simd::permute<fusion_simd::Order::{permutation},{width},{lane}>(s.vec,{rd},{rn},{rm});'
    if w & 0xbfe08400 == 0x2e000000:
        offset = (w >> 11) & 15
        if offset >= width:
            raise TranslationError('Reserved vector extract index')
        return f'fusion_simd::extract<{width},{offset}>(s.vec,{rd},{rn},{rm});'
    if logic in _SELECT:
        # Bit selection operates on whole 64-bit words, independent of lane type.
        return f'fusion_simd::neon<fusion_simd::Neon::{_SELECT[logic]},{width},8>(s.vec,{rd},{rn},{rm});'
    fp = _VECTOR_FP.get(w & 0xbfa0fc00)
    if fp is not None:
        if width == 8 and w & (1 << 22):
            raise TranslationError('Reserved single-lane double vector operation')
        return f'if(!fusion_simd::vector_fp<{types},{width}>(s.vec,{rd},{rn},{rm},{fp}))return 6;'
    if logic in (0x0e201c00,0x0ea01c00,0x2e201c00):
        op=(0x0e201c00,0x0ea01c00,0x2e201c00).index(logic);n=16 if w&(1<<30) else 8
        return f's.vec.integer({rd},{rn},{rm},{n},1,{op});'
    arith=w&0xbf20fc00
    if arith in _LANES:
        lane = 1 << ((w >> 22) & 3)
        name = _LANES[arith]
        if lane == 8 and (width == 8 or not name.startswith('cm')):
            raise TranslationError('Reserved integer vector lane size')
        return f'fusion_simd::neon<fusion_simd::Neon::{name},{width},{lane}>(s.vec,{rd},{rn},{rm});'
    if arith in (0x0e208400,0x2e208400):
        n=16 if w&(1<<30) else 8;lane=1<<((w>>22)&3)
        if lane==8 and n==8:raise TranslationError('Reserved 64-bit single-lane vector arithmetic')
        op=3 if arith==0x0e208400 else 4
        return f's.vec.integer({rd},{rn},{rm},{n},{lane},{op});'
    mem=w&0xffc00000
    for n,store,load in ((4,0xbd000000,0xbd400000),(8,0xfd000000,0xfd400000),(16,0x3d800000,0x3dc00000)):
        if mem in (store,load):
            off=((w>>10)&4095)*n;reading=mem==load;access='read_access' if reading else 'write_access'
            action=f's.vec.load({rd},s.mem+at,{n});' if reading else f's.vec.store({rd},s.mem+at,{n});'
            return (f'uint64_t at=0;if(!s.address({rn},{off},{n},at)||!s.vm.allowed(at,{n},fusion_guest::{access}))return 2;'+action)
    return None
