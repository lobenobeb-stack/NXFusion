"""Additional reviewed A64 encodings for the bounded original compiler."""
def emit_wide(w):
    rd=w&31;rn=(w>>5)&31;rm=(w>>16)&31;ra=(w>>10)&31
    high=w&0xffe0fc00
    if high in (0x9bc07c00,0x9b407c00):
        signed='true' if high==0x9b407c00 else 'false'
        return f's.write({rd},fusion_a64::mul_high(s.read({rn}),s.read({rm}),{signed}),64);'
    long=w&0xffe00000
    if long in (0x9ba00000,0x9b200000):
        signed='true' if long==0x9b200000 else 'false'
        op='-' if w&(1<<15) else '+'
        return f's.write({rd},s.read({ra}){op}fusion_a64::mul_long(s.read({rn}),s.read({rm}),{signed}),64);'
    if w&0x3fe00410==0x3a400000:
        bits=64 if w>>31 else 32;sub='true' if w&(1<<30) else 'false';cond=(w>>12)&15
        rhs=f'UINT64_C({rm})' if w&(1<<11) else f's.read({rm})'
        nzcv=w&15
        flags=''.join(f's.{name}={str(bool(nzcv&bit)).lower()};' for name,bit in zip('nzcv',(8,4,2,1)))
        return f'if(s.cond({cond})){{(void)s.arith(s.read({rn}),{rhs},{bits},{sub},true);}}else{{{flags}}}'
    return None
