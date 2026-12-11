"""Fail-closed AArch64 leaf-function AOT subset. No game binaries are executed.
Supports MOVZ/MOVN/MOVK, ADD/SUB immediate or shifted register, logical shifted register, MADD/MSUB, UDIV, NOP, RET X30.
No stack pointer, branches, memory, external calls, flags, or ABI translation.
"""
import struct

class TranslationError(ValueError): pass


def translate_leaf(code: bytes, name='fusion_leaf') -> str:
    if name != 'fusion_leaf': raise TranslationError('Fixed symbol name required')
    if not code or len(code)%4 or len(code)>4096: raise TranslationError('Expected 1–1024 aligned ARM64 instructions')
    lines=['#include <stdint.h>', 'uint64_t fusion_leaf(uint64_t arg) {', '    uint64_t r[31] = {0};', '    r[0] = arg;']
    initialized={0}; returned=False
    def val(r):
        if r==31: return 'UINT64_C(0)'
        if r not in initialized: raise TranslationError(f'read of uninitialized x{r}')
        return f'r[{r}]'
    def assign(r,expr,bits):
        if 18 <= r <= 30: raise TranslationError('Reserved or callee-preserved register write not supported')
        if r!=31:
            lines.append(f'    r[{r}] = (uint{bits}_t)({expr});');initialized.add(r)
    for offset,(w,) in enumerate(struct.iter_unpack('<I',code)):
        if returned: raise TranslationError('Instructions after RET are not supported')
        sf=w>>31;bits=64 if sf else 32;rd=w&31
        if w==0xd503201f: continue
        if w==0xd65f03c0:
            lines.append(f'    return {val(0)};');returned=True;continue
        if (w&0x1f800000)==0x12800000: # move-wide immediate
            opc=(w>>29)&3;shift=((w>>21)&3)*16;imm=(w>>5)&0xffff
            if opc==1 or shift>=bits: raise TranslationError('Invalid move-wide encoding')
            n=imm<<shift;literal=f'UINT64_C({n})'
            if opc==0:expr=f'~{literal}'
            elif opc==2:expr=literal
            else:expr=f'({val(rd)} & ~UINT64_C({0xffff<<shift})) | {literal}'
            assign(rd,expr,bits);continue
        if (w&0x1f800000)==0x11000000 and not (w&(1<<29)):
            rn=(w>>5)&31
            if rn==31 or rd==31: raise TranslationError('SP arithmetic not supported')
            imm=((w>>10)&0xfff)<<(12 if w&(1<<22) else 0);op='-' if w&(1<<30) else '+'
            assign(rd,f'{val(rn)} {op} UINT64_C({imm})',bits);continue
        # Three-source multiply/add/subtract, including MUL and MNEG aliases.
        # Operands are width-cast before multiplication; unsigned arithmetic wraps.
        if (w&0x7fe00000)==0x1b000000:
            rn=(w>>5)&31;rm=(w>>16)&31;ra=(w>>10)&31
            op='-' if w&(1<<15) else '+'
            assign(rd,f'((uint{bits}_t){val(ra)}) {op} ((uint{bits}_t){val(rn)} * (uint{bits}_t){val(rm)})',bits);continue
        # AArch64 unsigned divide returns zero for a zero divisor, unlike C.
        if (w&0x7fe0fc00)==0x1ac00800:
            rn=(w>>5)&31;rm=(w>>16)&31
            numerator=f'((uint{bits}_t){val(rn)})';denominator=f'((uint{bits}_t){val(rm)})'
            assign(rd,f'{denominator} ? {numerator} / {denominator} : 0',bits);continue
        # Shifted-register integer operations, with explicit unsigned-width arithmetic.
        group=w&0x1f200000
        if (group==0x0b000000 and not (w&(1<<29))) or (w&0x1f000000)==0x0a000000:
            logical=(w&0x1f000000)==0x0a000000
            shift=(w>>22)&3;amount=(w>>10)&63;rn=(w>>5)&31;rm=(w>>16)&31
            if amount>=bits or (not logical and shift==3):raise TranslationError('Invalid register shift')
            # Do not rely on implementation-defined signed right shifts.
            x=f'((uint{bits}_t){val(rm)})'
            if shift==0:y=f'({x} << {amount})'
            elif shift==1:y=f'({x} >> {amount})'
            elif shift==2:
                y=x if not amount else f'(({x} >> {amount}) | ((UINT{bits}_MAX * ({x} >> {bits-1})) << {bits-amount}))'
            else:y=x if not amount else f'(({x} >> {amount}) | ({x} << {bits-amount}))'
            if logical:
                opc=(w>>29)&3
                if opc==3:raise TranslationError('Flag-setting logical instruction not supported')
                if w&(1<<21):y=f'(~{y})'
                op=['&','|','^'][opc]
            else:op='-' if w&(1<<30) else '+'
            assign(rd,f'((uint{bits}_t){val(rn)}) {op} {y}',bits);continue
        raise TranslationError(f'Unsupported instruction 0x{w:08x} at byte 0x{offset*4:x}')
    if not returned: raise TranslationError('Function must end with RET X30')
    return '\n'.join(lines+['}',''])

# Original test program: movz x1,#7; add x0,x0,#5; sub x0,x0,#2; ret.
SMOKE_CODE=struct.pack('<4I',0xd28000e1,0x91001400,0xd1000800,0xd65f03c0)
