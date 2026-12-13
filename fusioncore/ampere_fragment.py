"""Original bounded Ampere (Switch 2 NVN2) straight-line fragment decoder.

Takes extracted 16-byte instructions, not a complete NVN2 program container.
The caller supplies fragment register bindings, just as for Maxwell.
Only ordinary FP32 instructions with no modifiers are admitted. Scheduling
metadata in bits 105..125 is ignored; reserved bits 126..127 must be zero.
Metal float semantics apply; this is not bit-exact NVIDIA floating point.
"""
import struct
from .fragment_registers import registers, float_immediate
from .shader import emit_fragment_msl

# Low word: 12-bit opcode/form, 4-bit predicate, Rd, Ra, Rb or imm32.
# High word: Rc and operation-specific modifiers, then scheduling fields.
PTRUE=0x7000
MOV_REG=0x202
MOV_IMM=0x802
FADD_REG=0x221
FADD_IMM=0x821
FMUL_REG=0x220
FMUL_IMM=0x820
FFMA_REG=0x223
EXIT=0x94d|PTRUE
NOP=0x918|PTRUE
MOV_MASK=0xf00
MUL_SCALE=4<<20
EXIT_CONDITION=7<<23
RD=255<<16
RA=255<<24
RB=255<<32
IMM=0xffffffff<<32
SEMANTIC_HI=(1<<41)-1

def decode_fragment(raw,bindings):
    if not isinstance(raw,bytes) or not raw or len(raw)%16 or len(raw)>4096:
        raise ValueError('Expected 1–256 complete Ampere instructions')
    ops,outputs,emit,read,write=registers(bindings)
    ended=False
    for at,(lo,hi) in enumerate(struct.iter_unpack('<QQ',raw)):
        at*=16
        if hi>>62:raise ValueError(f'Reserved Ampere instruction bits at 0x{at:x}')
        hi &= SEMANTIC_HI
        if (lo,hi)==(NOP,0):continue
        if ended:raise ValueError(f'Unexpected Ampere instruction after EXIT at 0x{at:x}')
        if (lo,hi)==(EXIT,EXIT_CONDITION):ended=True;continue
        if lo&0xf000!=PTRUE:raise ValueError(f'Unsupported Ampere predicate at 0x{at:x}')
        opcode=lo&0xfff;dst=(lo>>16)&255
        a=(lo>>24)&255;b=(lo>>32)&255
        if opcode in (MOV_REG,MOV_IMM):
            mask=RD|(RB if opcode==MOV_REG else IMM)
            if lo&~mask!=opcode|PTRUE or hi!=MOV_MASK:
                raise ValueError('Unsupported Ampere MOV fields')
            value=read(b) if opcode==MOV_REG else emit('const',value=float_immediate(lo>>32))
            write(dst,value)
        elif opcode in (FADD_REG,FADD_IMM,FMUL_REG,FMUL_IMM):
            immediate=opcode in (FADD_IMM,FMUL_IMM)
            multiply=opcode in (FMUL_REG,FMUL_IMM)
            mask=RD|RA|(IMM if immediate else RB)
            if lo&~mask!=opcode|PTRUE or hi!=(MUL_SCALE if multiply else 0):
                raise ValueError('Unsupported Ampere floating-point modifiers')
            lhs=read(a)
            rhs=emit('const',value=float_immediate(lo>>32)) if immediate else read(b)
            write(dst,emit('mul' if multiply else 'add',a=lhs,b=rhs))
        elif opcode==FFMA_REG:
            if lo&~(RD|RA|RB)!=opcode|PTRUE or hi>255:
                raise ValueError('Unsupported Ampere FFMA modifiers')
            write(dst,emit('fma',a=read(a),b=read(b),c=read(hi)))
        else:
            raise ValueError(f'Unsupported Ampere opcode 0x{opcode:03x} at 0x{at:x}')
    if not ended:raise ValueError('Ampere fragment block lacks unconditional EXIT')
    return {'ops':ops,'result':[read(r) for r in outputs]}

def translate_fragment(raw,bindings):
    return emit_fragment_msl(decode_fragment(raw,bindings))

# Original synthetic translation fixture, never executed as NVIDIA code.
# R4=-1.0; R6=1.0; R5=fma(red,R4,R6); EXIT; NOP.
COLOR_BLOCK=struct.pack('<10Q',
    0xbf80000000047802,0xf00,
    0x3f80000000067802,0xf00,
    0x0000000400057223,6,
    EXIT,EXIT_CONDITION,
    NOP,0)
COLOR_BINDINGS={'inputs':{'0':'red','1':'blue','2':'green','3':'alpha'},'outputs':[5,1,2,3]}
