"""Shared original scalar fragment register-to-SSA lowering."""
import re
import struct
import math

CHANNELS={'red':0,'green':1,'blue':2,'alpha':3}

def registers(bindings):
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
        if r not in regs:raise ValueError(f'Uninitialized GPU register R{r}')
        return regs[r]
    def write(r,value):
        if r!=255:regs[r]=value
    return ops,outputs,emit,read,write

def float_immediate(bits):
    value=struct.unpack('<f',struct.pack('<I',bits))[0]
    if not math.isfinite(value) or (bits&0x7fffffff and (bits>>23)&255==0) or abs(value)>3.402823e38:
        raise ValueError('Unsupported GPU floating immediate')
    return value
