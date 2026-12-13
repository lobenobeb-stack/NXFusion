"""Reviewed scalar FP and integer SIMD encodings for bounded A64 translation."""
from .a64 import TranslationError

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
    if logic in (0x0e201c00,0x0ea01c00,0x2e201c00):
        op=(0x0e201c00,0x0ea01c00,0x2e201c00).index(logic);n=16 if w&(1<<30) else 8
        return f's.vec.integer({rd},{rn},{rm},{n},1,{op});'
    arith=w&0xbf20fc00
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
