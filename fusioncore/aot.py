"""Original bounded A64-to-C++ AOT compiler. No Horizon OS or external engine.
Compiles every instruction in a small, closed code region before execution.
Guest memory is a private little-endian 4 KiB arena, never a host pointer.
"""
import struct
from pathlib import Path
from .a64 import TranslationError

RUNTIME = (Path(__file__).resolve().parents[1] / "native/guest_kernel.hpp").read_text(encoding="utf-8").replace("#pragma once\n", "") + r'''
#include <stdint.h>
struct State {
    uint64_t r[31]={}, sp=4096;
    uint8_t mem[4096]={};
    bool n=false,z=false,c=false,v=false;
    FusionKernel kernel;
    uint64_t read(unsigned i, bool stack=false) const {return i==31 ? (stack?sp:0) : r[i];}
    void write(unsigned i,uint64_t x,unsigned bits,bool stack=false) {
        if(bits==32) x=(uint32_t)x;
        if(i<31) r[i]=x; else if(stack) sp=x;
    }
    static uint64_t mask(unsigned bits){return bits==32?UINT32_MAX:UINT64_MAX;}
    uint64_t arith(uint64_t a,uint64_t b,unsigned bits,bool sub,bool flags){
        const uint64_t m=mask(bits),sign=UINT64_C(1)<<(bits-1);
        a&=m;b&=m;uint64_t x=(sub?a-b:a+b)&m;
        if(flags){n=(x&sign)!=0;z=x==0;c=sub?a>=b:x<a;
            v=((sub?(a^b):~(a^b))&(a^x)&sign)!=0;}
        return x;
    }
    static uint64_t shift(uint64_t x,unsigned kind,unsigned amount,unsigned bits){
        const auto m=mask(bits);x&=m;if(!amount)return x;
        switch(kind){case 0:return (x<<amount)&m;case 1:return x>>amount;
        case 2:return (x>>amount)|(((x>>(bits-1)?m:0)<<(bits-amount))&m);
        default:return ((x>>amount)|(x<<(bits-amount)))&m;}
    }
    bool cond(unsigned k) const {switch(k){case 0:return z;case 1:return !z;
        case 2:return c;case 3:return !c;case 4:return n;case 5:return !n;
        case 6:return v;case 7:return !v;case 8:return c&&!z;case 9:return !c||z;
        case 10:return n==v;case 11:return n!=v;case 12:return !z&&n==v;
        case 13:return z||n!=v;default:return true;}}
    bool address(unsigned rn,uint64_t off,unsigned size,uint64_t &a) const {
        uint64_t base=read(rn,true);
        if(rn==31 && (base&15))return false;
        if(base>sizeof(mem)||off>sizeof(mem)-base)return false;
        a=base+off;return size<=sizeof(mem)-a;
    }
    bool load(unsigned rt,unsigned rn,uint64_t off,unsigned size){
        uint64_t a,x=0;if(!address(rn,off,size,a))return false;
        for(unsigned i=0;i<size;++i)x|=uint64_t(mem[a+i])<<(i*8);
        write(rt,x,size==8?64:32);return true;
    }
    bool store(unsigned rt,unsigned rn,uint64_t off,unsigned size){
        uint64_t a;if(!address(rn,off,size,a))return false;
        uint64_t x=read(rt);for(unsigned i=0;i<size;++i)mem[a+i]=uint8_t(x>>(i*8));return true;
    }
    bool pair(unsigned rt,unsigned rt2,unsigned rn,int64_t off,unsigned size,unsigned mode,bool reading){
        // mode 1 post-index, 2 signed offset, 3 pre-index. No host pointers.
        uint64_t base=read(rn,true),updated=base;
        if(rn==31 && (base&15))return false;
        if(base>sizeof(mem))return false;
        if(off<0){auto n=uint64_t(-off);if(n>base)return false;updated=base-n;}
        else{if(uint64_t(off)>sizeof(mem)-base)return false;updated=base+uint64_t(off);}
        uint64_t a=mode==1?base:updated;
        if(size*2>sizeof(mem)-a)return false;
        if(reading){uint64_t x=0,y=0;for(unsigned i=0;i<size;++i){x|=uint64_t(mem[a+i])<<(i*8);y|=uint64_t(mem[a+size+i])<<(i*8);}write(rt,x,size*8);write(rt2,y,size*8);}
        else{uint64_t x=read(rt),y=read(rt2);for(unsigned i=0;i<size;++i){mem[a+i]=uint8_t(x>>(i*8));mem[a+size+i]=uint8_t(y>>(i*8));}}
        if(mode!=2)write(rn,updated,64,true);
        return true;
    }

};
// 0 success, 1 instruction budget, 2 invalid guest memory, 3 invalid PC, 4 invalid ABI, 5 unsupported kernel operation.
extern "C" int fusion_run(uint64_t arg,uint64_t budget,uint64_t *out){
    if(!out)return 4;
    State s;s.r[0]=arg;s.r[30]=UINT64_MAX;
    uint64_t pc=0;
    for(;;){if(!budget--)return 1;switch(pc){
'''

def sext(x,n): return (x ^ (1<<(n-1))) - (1<<(n-1))
def lit(x): return f'UINT64_C({x})'

def translate_region(code, *, kernel=False):
    if not code or len(code)%4 or len(code)>16384:
        raise TranslationError('Expected 1–4096 aligned A64 instructions')
    rows=[]
    def branch(pc,delta):
        t=pc+delta*4
        if not 0<=t<len(code):raise TranslationError(f'Branch at 0x{pc:x} leaves closed code region')
        return t
    for i,(w,) in enumerate(struct.iter_unpack('<I',code)):
        pc=i*4;nxt=pc+4;bits=64 if w>>31 else 32;rd=w&31;rn=w>>5&31;rm=w>>16&31
        go=f'pc={nxt};break;';s=None
        write=lambda e,stack=False:f's.write({rd},{e},{bits},{str(stack).lower()});'
        if w==0xd503201f:s=''
        elif w&0xfffffc1f in (0xd65f0000,0xd61f0000,0xd63f0000):
            # RET/BR/BLR register; all destinations go through checked dispatch.
            op=w&0xfffffc1f;reg=w>>5&31
            if reg==31:raise TranslationError('Invalid indirect branch register')
            s=f'pc=s.read({reg});'
            if op==0xd65f0000:s+='if(pc==UINT64_MAX){*out=s.r[0];return 0;}'
            elif op==0xd63f0000:s+=f's.r[30]={nxt};'
            s+='break;';go=''
        elif w&0xffe0001f==0xd4000001 and kernel:
            call=w>>5&0xffff
            if call==7:s='*out=0;return 0;';go='' # ExitProcess in the bounded fixture
            elif call in (0x11,0x12,0x16,0x18,0x45):s=f'if(!s.kernel.dispatch({call},s.r,s.mem,sizeof(s.mem)))return 5;'
            else:raise TranslationError(f'Unsupported SVC 0x{call:x} at 0x{pc:x}')
        elif w&0x9f000000==0x10000000:
            # ADR, byte-relative address within the original closed region.
            target=pc+sext(((w>>5&0x7ffff)<<2)|(w>>29&3),21)
            if not 0<=target<len(code):raise TranslationError('ADR leaves closed code region')
            s=f's.write({rd},{lit(target)},64);'
        elif w&0x7c000000==0x14000000:
            t=branch(pc,sext(w&0x3ffffff,26));s=(f's.r[30]={nxt};' if w>>31 else '')+f'pc={t};break;';go=''
        elif w&0xff000010==0x54000000:
            t=branch(pc,sext(w>>5&0x7ffff,19));s=f'pc=s.cond({w&15})?{t}:{nxt};break;';go=''
        elif w&0x7e000000==0x34000000:
            t=branch(pc,sext(w>>5&0x7ffff,19));op='!=' if w&(1<<24) else '=='
            s=f'pc=((s.read({rd})&State::mask({bits})){op}0)?{t}:{nxt};break;';go=''
        elif w&0x7e000000==0x36000000:
            t=branch(pc,sext(w>>5&0x3fff,14));bit=(w>>31)*32+(w>>19&31);op='!=' if w&(1<<24) else '=='
            s=f'pc=((s.read({rd})>>{bit}&1){op}0)?{t}:{nxt};break;';go=''
        elif w&0x1f800000==0x12800000:
            opc=w>>29&3;shift=(w>>21&3)*16;imm=(w>>5&0xffff)<<shift
            if opc==1 or shift>=bits:raise TranslationError('Invalid move-wide encoding')
            e=lit(imm) if opc==2 else f'~{lit(imm)}' if opc==0 else f'(s.read({rd})&~{lit(0xffff<<shift)})|{lit(imm)}'
            s=write(e)
        elif w&0x1f800000==0x11000000:
            imm=(w>>10&0xfff)<<(12 if w&(1<<22) else 0);sub=str(bool(w&(1<<30))).lower();flags=bool(w&(1<<29))
            s=write(f's.arith(s.read({rn},true),{lit(imm)},{bits},{sub},{str(flags).lower()})',not flags)
        elif w&0x1f200000==0x0b000000:
            kind=w>>22&3;amount=w>>10&63
            if kind==3 or amount>=bits:raise TranslationError('Invalid arithmetic shift')
            s=write(f's.arith(s.read({rn}),State::shift(s.read({rm}),{kind},{amount},{bits}),{bits},{str(bool(w&(1<<30))).lower()},{str(bool(w&(1<<29))).lower()})')
        elif w&0x1f000000==0x0a000000:
            kind=w>>22&3;amount=w>>10&63;opc=w>>29&3
            if amount>=bits:raise TranslationError('Unsupported logical encoding')
            y=f'State::shift(s.read({rm}),{kind},{amount},{bits})';y='~'+y if w&(1<<21) else y
            if opc==3:
                s=f'uint64_t v=(s.read({rn})&({y}))&State::mask({bits});s.n=(v>>({bits}-1))!=0;s.z=v==0;s.c=s.v=false;'+write('v')
            else:s=write(f's.read({rn}){["&","|","^"][opc]}({y})')
        elif w&0x7fe00000==0x1b000000:
            ra=w>>10&31;op='-' if w&(1<<15) else '+';s=write(f's.read({ra}){op}(s.read({rn})*s.read({rm}))')
        elif w&0x7fe0fc00==0x1ac00800:
            den=f'(s.read({rm})&State::mask({bits}))';num=f'(s.read({rn})&State::mask({bits}))';s=write(f'{den}?{num}/{den}:0')
        elif w&0x3e000000==0x28000000:
            # Integer STP/LDP (no SIMD, LDPSW or non-temporal forms).
            opc=w>>30;mode=w>>23&3;reading=bool(w&(1<<22));rt2=w>>10&31
            if opc not in (0,2) or mode==0 or (reading and rd==rt2) or (mode!=2 and rn!=31 and rn in (rd,rt2)):
                raise TranslationError('Unsupported or overlapping pair access')
            size=8 if opc==2 else 4;off=sext(w>>15&127,7)*size
            s=f'if(!s.pair({rd},{rt2},{rn},{off},{size},{mode},{str(reading).lower()}))return 2;'
        elif w&0x3fe00800==0x1a800000:
            # CSEL, CSINC, CSINV, CSNEG.
            alt=f's.read({rm})';op=((w>>30&1)<<1)|(w>>10&1)
            alt=[alt,f'({alt}+1)',f'~{alt}',f'(UINT64_C(0)-{alt})'][op]
            s=write(f's.cond({w>>12&15})?s.read({rn}):{alt}')
        elif w&0x3f000000==0x39000000:
            size=1<<(w>>30);opc=w>>22&3
            if opc>1:raise TranslationError('Unsupported signed/extended load')
            off=(w>>10&0xfff)*size;s=f'if(!s.{"load" if opc else "store"}({rd},{rn},{off},{size}))return 2;'
        if s is None:raise TranslationError(f'Unsupported instruction 0x{w:08x} at byte 0x{pc:x}')
        rows.append(f'case {pc}:{{{s}{go}}}')
    return RUNTIME+'\n'.join(rows)+'\ndefault:return 3;}}}\n'

# Original fixture: stack frame, loop, memory round-trip, return (arg+3).
# sub sp,sp,#16; movz x1,#3; add x0,x0,#1; subs x1,x1,#1;
# b.ne loop; str x0,[sp]; ldr x0,[sp]; add sp,sp,#16; ret
REGION_SMOKE=struct.pack('<9I',0xd10043ff,0xd2800061,0x91000400,0xf1000421,0x54ffffc1,0xf90003e0,0xf94003e0,0x910043ff,0xd65f03c0)

# Original event create/poll/signal/clear/close fixture, returns arg+3.
KERNEL_SMOKE=struct.pack("<37I",0xaa0003e9,0xd40008a1,0x35000420,0xaa0103ea,0xaa0203eb,0xd10043ff,0xb90003eb,0x910003e1,0x52800022,0xd2800003,0xd4000301,0x529d4024,0x6b04001f,0x540002c1,0xaa0a03e0,0xd4000221,0x35000260,0x910003e1,0x52800022,0xd2800003,0xd4000301,0x350001c0,0x350001a1,0xaa0b03e0,0xd4000241,0x35000140,0xaa0a03e0,0xd40002c1,0x350000e0,0xaa0b03e0,0xd40002c1,0x35000080,0x910043ff,0x91000d20,0xd65f03c0,0xd2807ce0,0xd65f03c0)
