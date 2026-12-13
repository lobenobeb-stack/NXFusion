"""Original bounded Maxwell register arithmetic decoder.

Input is an explicitly extracted, 32-byte-aligned Maxwell instruction
bundle region, not an NVN container or SPH. Each bundle has one scheduling
word followed by three 64-bit instructions. Bindings are host-supplied
fragment inputs/outputs; this does not infer the guest shader interface.
No branches, memory, predication, special-register, or Ampere support.
"""
import math
import re
import struct
from .shader import emit_fragment_msl

PTRUE=7<<16
EXIT=0xe30000000007000f
NOP=0x50b0000000070f00
MOV32=0x0100000000000000
MOVR=0x5c98000000000000
FADD=0x5c58000000000000
FMUL=0x5c68000000000000
# Only the ordinary unpredicated, no-modifier encodings are admitted.
ARITH_FIELDS=0xff|(0xff<<8)|(7<<16)|(0xff<<20)
MOVR_FIELDS=0xff|(7<<16)|(0xff<<20)|(15<<39)
MOV32_FIELDS=0xff|(15<<12)|(7<<16)|(0xffffffff<<20)
CHANNELS={'red':0,'green':1,'blue':2,'alpha':3}

def decode_fragment(raw,bindings):
    if not isinstance(raw,bytes) or not raw or len(raw)%32 or len(raw)>4096:
        raise ValueError('Expected 1–128 complete Maxwell instruction bundles')
    if not isinstance(bindings,dict) or set(bindings)!={'inputs','outputs'}:
        raise ValueError('Explicit fragment register bindings are required')
    inputs,outputs=bindings['inputs'],bindings['outputs']
    if not isinstance(inputs,dict) or len(inputs)>32 or not isinstance(outputs,list) or len(outputs)!=4:
        raise ValueError('Invalid fragment register bindings')
    if any(type(r) is not int or not 0<=r<=255 for r in outputs):
        raise ValueError('Invalid fragment output register')
    ops=[]
    regs={}
    def emit(op,**fields):
        name='v'+str(len(ops))
        ops.append(dict(id=name,op=op,**fields))
        return name
    regs[255]=emit('const',value=0)
    for key,value in inputs.items():
        if not isinstance(key,str) or not re.fullmatch(r'0|[1-9][0-9]{0,2}',key) or int(key)>=255:
            raise ValueError('Invalid fragment input register')
        if not isinstance(value,str) or value not in ('u','v',*CHANNELS):
            raise ValueError('Unsupported fragment input binding')
        regs[int(key)]=value if value in ('u','v') else emit('texel',slot=0,channel=CHANNELS[value])
    def read(r):
        if r not in regs:raise ValueError(f'Uninitialized Maxwell register R{r}')
        return regs[r]
    def write(r,value):
        if r!=255:regs[r]=value
    ended=False
    for offset in range(0,len(raw),32):
        _,*instructions=struct.unpack_from('<4Q',raw,offset)
        for slot,w in enumerate(instructions,1):
            at=offset+slot*8
            if ended:
                if w!=NOP:raise ValueError(f'Unexpected instruction after EXIT at 0x{at:x}')
                continue
            if w==EXIT:ended=True;continue
            if w==NOP:continue
            if (w&0xf0000)!=PTRUE:
                raise ValueError(f'Unsupported predicate at 0x{at:x}')
            dst=w&255
            if w&~MOV32_FIELDS==MOV32 and (w>>12)&15==15:
                bits=(w>>20)&0xffffffff
                value=struct.unpack('<f',struct.pack('<I',bits))[0]
                # Refuse NaNs, infinities and subnormals instead of silently
                # changing their payload or flush-to-zero semantics.
                if not math.isfinite(value) or (bits&0x7fffffff and (bits>>23)&255==0) or abs(value)>3.402823e38:
                    raise ValueError('Unsupported Maxwell floating immediate')
                write(dst,emit('const',value=value))
            elif w&~MOVR_FIELDS==MOVR and (w>>39)&15==15:
                write(dst,read((w>>20)&255))
            elif w&~ARITH_FIELDS in (FADD,FMUL):
                lhs=read((w>>8)&255);rhs=read((w>>20)&255)
                write(dst,emit('add' if w&~ARITH_FIELDS==FADD else 'mul',a=lhs,b=rhs))
            else:
                raise ValueError(f'Unsupported Maxwell instruction or modifier 0x{w:016x} at 0x{at:x}')
    if not ended:raise ValueError('Fragment block lacks unconditional EXIT')
    return {'ops':ops,'result':[read(r) for r in outputs]}

def translate_fragment(raw,bindings):
    return emit_fragment_msl(decode_fragment(raw,bindings))

# Original synthetic encoded block, not extracted from a commercial shader.
# R4=-1, R5=red*R4, R6=1, R5=R5+R6, EXIT, NOP.
# The scheduling words are placeholders for this translation fixture.
COLOR_BLOCK=struct.pack('<8Q',
    0, 0x010bf8000007f004, 0x5c68000000470005, 0x0103f8000007f006,
    0, 0x5c58000000670505, EXIT, NOP)
COLOR_BINDINGS={'inputs':{'0':'red','1':'blue','2':'green','3':'alpha'},'outputs':[5,1,2,3]}
