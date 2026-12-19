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
    # Scalar FMADD/FMSUB/FNMADD/FNMSUB. Bit 21 negates the
    # accumulator and flips the product sign relative to bit 15.
    if w & 0xff800000 == 0x1f000000:
        size = 8 if w & (1 << 22) else 4
        neg = (w >> 21) & 1
        subtract = ((w >> 15) & 1) ^ neg
        ra = (w >> 10) & 31
        return f'if(!fusion_simd::fused<{types},{size}>(s.vec,{rd},{rn},{rm},{ra},{subtract},{neg}))return 6;'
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
    # FMLA/FMLS, vector by vector. Scalar-by-element forms are distinct.
    if w & 0xbf20fc00 == 0x0e20cc00:
        if width == 8 and w & (1 << 22):
            raise TranslationError('Reserved FMLA/FMLS lane arrangement')
        subtract = (w >> 23) & 1
        return f'if(!fusion_simd::fused<{types},{width}>(s.vec,{rd},{rn},{rm},{rd},{subtract},0))return 6;'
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
    # SIMD/FP STP and LDP: S, D and Q. Non-temporal pairs remain
    # unsupported; duplicate destinations on loads are unpredictable.
    if w&0x3e000000==0x2c000000:
        opc=w>>30;mode=w>>23&3;reading=bool(w&(1<<22));rt2=w>>10&31
        if opc==3 or mode==0 or (reading and rd==rt2):
            raise TranslationError('Unsupported SIMD pair encoding')
        n=4<<opc
        imm=w>>15&127;off=((imm^64)-64)*n
        return f'if(!s.vector_mem({rd},{rt2},{rn},{off},{n},{mode},{str(reading).lower()},true))return 2;'
    # SIMD/FP B/H/S/D/Q loads and stores. Q uses opc 2/3 and size 0.
    unsigned=w&0x3f000000==0x3d000000
    unscaled=w&0x3f200000==0x3c000000
    indexed=w&0x3f200c00==0x3c200800
    if unsigned or unscaled or indexed:
        size=w>>30;opc=w>>22&3
        if opc>=2 and size!=0:raise TranslationError('Reserved SIMD memory width')
        n=16 if opc>=2 else 1<<size
        reading=str(bool(opc&1)).lower()
        if indexed:
            option=w>>13&7
            if option not in (2,3,6,7):raise TranslationError('Reserved SIMD memory extend')
            scale=(n.bit_length()-1) if w&(1<<12) else 0
            return f'if(!s.vector_index({rd},{rn},{rm},{option},{scale},{n},{reading}))return 2;'
        if unsigned:
            mode=0;off=(w>>10&4095)*n
        else:
            mode=w>>10&3
            if mode==2:raise TranslationError('Unsupported SIMD unprivileged memory access')
            imm=w>>12&511;off=(imm^256)-256
        return f'if(!s.vector_mem({rd},0,{rn},{off},{n},{mode},{reading},false))return 2;'
    return None
