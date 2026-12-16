"""Original bounded A64-to-C++ AOT compiler. No Horizon OS or external engine.
Compiles every instruction in a small, closed code region before execution.
Guest memory uses bounded little-endian offsets; optional 64 KiB guarded arena.
"""
import struct
from pathlib import Path
from .a64 import TranslationError
from .aot_wide import emit_wide
from .aot_image import image_runtime, emit_pc_relative
from .aot_simd_next import emit_simd
from .aot_code_ranges import code_offsets, local_adr_target

RUNTIME = (Path(__file__).resolve().parents[1] / "native/guest_kernel.hpp").read_text(encoding="utf-8").replace("#pragma once\n", "") + (Path(__file__).resolve().parents[1] / "native/guest_memory.hpp").read_text(encoding="utf-8").replace("#pragma once\n", "") + (Path(__file__).resolve().parents[1] / "native/guest_vm.hpp").read_text(encoding="utf-8").replace("#pragma once\n", "") + (Path(__file__).resolve().parents[1] / 'native/a64_wide.hpp').read_text(encoding='utf-8').replace('#pragma once\n', '') + (Path(__file__).resolve().parents[1] / 'native/a64_simd_next.hpp').read_text(encoding='utf-8').replace('#pragma once\n', '') + r'''
#include <stdint.h>
#ifndef FUSION_GUEST_BYTES
#define FUSION_GUEST_BYTES 4096
#endif
struct State {
    fusion_simd::File vec;
    uint64_t r[31]={}, sp=FUSION_GUEST_BYTES;
    uint8_t mem[FUSION_GUEST_BYTES]={};
    fusion_guest::GuestPages<sizeof(mem)> vm;
    State() {
        using namespace fusion_guest;
        if constexpr (sizeof(mem)==4096) {
            vm.map(mem,0,sizeof(mem),read_write);
        } else {
            // Page 0 and page 8 are guard pages; page 1 is read-only.
            vm.map(mem,4096,4096,read_access);
            vm.map(mem,8192,24576,read_write);
            vm.map(mem,36864,28672,read_write);
        }
    }
    bool n=false,z=false,c=false,v=false;
    FusionKernel kernel;
    bool kernel_call(unsigned call){
        // Validate the full handle-array span before passing it to the event model.
        if(call==0x18 && r[3]==0){
            const uint32_t count=uint32_t(r[2]);
            if(count && count<=64 && !vm.allowed(r[1],uint64_t(count)*4,fusion_guest::read_access)){
                r[0]=FusionKernel::invalid_pointer;return true;
            }
        }
        return kernel.dispatch(call,r,mem,sizeof(mem));
    }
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
    // Unsigned arithmetic avoids undefined behavior at signed minima.
    uint64_t carry_arith(uint64_t a,uint64_t b,unsigned bits,bool sub,bool flags){
        const uint64_t m=mask(bits),sign=UINT64_C(1)<<(bits-1);
        a&=m;b&=m;if(sub)b=(~b)&m;
        const uint64_t carry=c?1:0, first=(a+b)&m, result=(first+carry)&m;
        if(flags){n=(result&sign)!=0;z=result==0;c=first<a||result<first;
            v=((~(a^b)&(a^result)&sign)!=0);}
        return result;
    }
    static uint64_t signed_div(uint64_t a,uint64_t b,unsigned bits){
        const uint64_t m=mask(bits),sign=UINT64_C(1)<<(bits-1);
        a&=m;b&=m;if(!b)return 0;
        const bool an=(a&sign)!=0,bn=(b&sign)!=0;
        const uint64_t q=(an?((UINT64_C(0)-a)&m):a)/(bn?((UINT64_C(0)-b)&m):b);
        return (an!=bn?UINT64_C(0)-q:q)&m;
    }
    static uint64_t extend_reg(uint64_t x,unsigned option,unsigned amount,unsigned bits){
        const unsigned width=8u<<(option&3);
        const uint64_t m=width==64?UINT64_MAX:((UINT64_C(1)<<width)-1);
        x&=m;
        if(option>=4 && width<64 && (x&(UINT64_C(1)<<(width-1))))x|=~m;
        return (x<<amount)&mask(bits);
    }
    static uint64_t bitfield(uint64_t src,uint64_t dst,unsigned bits,unsigned opc,unsigned r,unsigned s,uint64_t wm,uint64_t tm){
        uint64_t bot=shift(src,3,r,bits)&wm,top=0;
        if(opc==1){bot=(dst&~wm)|bot;top=dst;}
        if(opc==0 && ((src>>s)&1))top=mask(bits);
        return ((top&~tm)|(bot&tm))&mask(bits);
    }
    static uint64_t extract(uint64_t hi,uint64_t lo,unsigned shift_n,unsigned bits){
        const uint64_t m=mask(bits);hi&=m;lo&=m;
        if(!shift_n)return lo;
        return ((hi<<(bits-shift_n))|(lo>>shift_n))&m;
    }
    static uint64_t bit_unary(uint64_t x,unsigned bits,unsigned op){
        x&=mask(bits);
        if(op>=4){
            if(op==5 && (x>>(bits-1)))x=(~x)&mask(bits);
            unsigned n=0;for(unsigned i=bits;i>0;--i){if((x>>(i-1))&1)break;++n;}
            return op==5?n-1:n;
        }
        if(op==0){
            x=((x>>1)&UINT64_C(0x5555555555555555))|((x&UINT64_C(0x5555555555555555))<<1);
            x=((x>>2)&UINT64_C(0x3333333333333333))|((x&UINT64_C(0x3333333333333333))<<2);
            x=((x>>4)&UINT64_C(0x0f0f0f0f0f0f0f0f))|((x&UINT64_C(0x0f0f0f0f0f0f0f0f))<<4);
        }
        const unsigned group=op==0?bits/8:1u<<op;
        uint64_t y=0;
        for(unsigned b=0;b<bits/8;b++){
            const unsigned to=(b/group)*group+group-1-b%group;
            y|=((x>>(8*b))&255)<<(8*to);
        }
        return y;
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
        uint64_t a,x=0;if(!address(rn,off,size,a)||!vm.allowed(a,size,fusion_guest::read_access))return false;
        for(unsigned i=0;i<size;++i)x|=uint64_t(mem[a+i])<<(i*8);
        write(rt,x,size==8?64:32);return true;
    }
    bool store(unsigned rt,unsigned rn,uint64_t off,unsigned size){
        uint64_t a;if(!address(rn,off,size,a)||!vm.allowed(a,size,fusion_guest::write_access))return false;
        uint64_t x=read(rt);for(unsigned i=0;i<size;++i)mem[a+i]=uint8_t(x>>(i*8));return true;
    }
    // Integer immediate access. Writeback only after successful bounded access.
    bool single(unsigned rt,unsigned rn,int64_t delta,unsigned size,unsigned mode,unsigned opc){
        const uint64_t base=read(rn,true);
        if(rn==31 && (base&15))return false;
        uint64_t updated=0;
        if(!fusion_guest::offset(base,delta,sizeof(mem),updated))return false;
        const uint64_t at=mode==1?base:updated;
        if(!vm.allowed(at,size,opc==0?fusion_guest::write_access:fusion_guest::read_access))return false;
        if(opc==0){
            if(!fusion_guest::write(mem,sizeof(mem),at,size,read(rt)))return false;
        }else{
            uint64_t x=0;
            if(!fusion_guest::read(mem,sizeof(mem),at,size,x))return false;
            if(opc>=2)x=fusion_guest::sign_extend(x,size);
            write(rt,x,(opc==2||(opc==1&&size==8))?64:32);
        }
        if(mode==1||mode==3)write(rn,updated,64,true);
        return true;
    }
    // Register-offset integer access, checked before signed conversion or scaling.
    bool indexed(unsigned rt,unsigned rn,unsigned rm,unsigned option,unsigned scale,unsigned size,unsigned opc){
        uint64_t raw=read(rm);
        if(option==2||option==6)raw=uint32_t(raw);
        const unsigned bits=option==6?32:64;
        const bool neg=(option==6||option==7)&&((raw>>(bits-1))&1);
        uint64_t mag=raw;
        if(neg)mag=bits==32?uint64_t(uint32_t(0)-uint32_t(raw)):uint64_t(0)-raw;
        if(scale>3||mag>(sizeof(mem)>>scale))return false;
        const int64_t delta=int64_t(mag<<scale);
        return single(rt,rn,neg?-delta:delta,size,0,opc);
    }
    // SIMD memory transfers share the guest page checks. Validate the whole
    // span before touching either register or memory; writeback is last.
    bool vector_mem(unsigned rt,unsigned rt2,unsigned rn,int64_t delta,unsigned size,unsigned mode,bool reading,bool paired){
        const uint64_t base=read(rn,true);
        if(rn==31 && (base&15))return false;
        uint64_t updated=0;
        if(!fusion_guest::offset(base,delta,sizeof(mem),updated))return false;
        const uint64_t at=mode==1?base:updated;
        if(!vm.allowed(at,uint64_t(size)*(paired?2:1),reading?fusion_guest::read_access:fusion_guest::write_access))return false;
        if(reading){
            vec.load(rt,mem+at,size);
            if(paired)vec.load(rt2,mem+at+size,size);
        }else{
            vec.store(rt,mem+at,size);
            if(paired)vec.store(rt2,mem+at+size,size);
        }
        if(mode==1||mode==3)write(rn,updated,64,true);
        return true;
    }
    bool vector_index(unsigned rt,unsigned rn,unsigned rm,unsigned option,unsigned scale,unsigned size,bool reading){
        uint64_t raw=read(rm);
        if(option==2||option==6)raw=uint32_t(raw);
        const unsigned bits=option==6?32:64;
        const bool neg=(option==6||option==7)&&((raw>>(bits-1))&1);
        uint64_t mag=raw;
        if(neg)mag=bits==32?uint64_t(uint32_t(0)-uint32_t(raw)):uint64_t(0)-raw;
        if(scale>4||mag>(sizeof(mem)>>scale))return false;
        const int64_t delta=int64_t(mag<<scale);
        return vector_mem(rt,0,rn,neg?-delta:delta,size,0,reading,false);
    }
    bool pair(unsigned rt,unsigned rt2,unsigned rn,int64_t off,unsigned size,unsigned mode,
              bool reading,bool signed_words){
        // Only commit register changes after validating both addresses and permissions.
        const uint64_t base=read(rn,true);
        uint64_t updated=0;
        if((rn==31 && (base&15)) || (size!=4 && size!=8) ||
           !fusion_guest::offset(base,off,sizeof(mem),updated))return false;
        const uint64_t a=mode==1?base:updated;
        if(!vm.allowed(a,uint64_t(size)*2,reading?fusion_guest::read_access:fusion_guest::write_access))return false;
        if(reading){
            uint64_t x=0,y=0;
            if(!fusion_guest::read(mem,sizeof(mem),a,size,x) ||
               !fusion_guest::read(mem,sizeof(mem),a+size,size,y))return false;
            if(signed_words){
                x=fusion_guest::sign_extend(x,4);
                y=fusion_guest::sign_extend(y,4);
            }
            write(rt,x,signed_words?64:size*8);
            write(rt2,y,signed_words?64:size*8);
        }else{
            fusion_guest::write(mem,sizeof(mem),a,size,read(rt));
            fusion_guest::write(mem,sizeof(mem),a+size,size,read(rt2));
        }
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

def decode_masks(n, imms, immr, bits, *, logical):
    # ARM DecodeBitMasks: determine the power-of-two element and replicate it.
    length=((n<<6)|((~imms)&63)).bit_length()-1
    if length<1 or (1<<length)>bits:raise TranslationError('Invalid bitmask element')
    levels=(1<<length)-1;size=1<<length
    s=imms&levels;r=immr&levels
    if logical and s==levels:raise TranslationError('Reserved logical immediate')
    d=(s-r)&levels
    element=(1<<(s+1))-1
    element=((element>>r)|(element<<(size-r)))&((1<<size)-1)
    top=(1<<(d+1))-1
    return (sum(element<<i for i in range(0,bits,size)),sum(top<<i for i in range(0,bits,size)))

def fast_dispatch_runtime(runtime):
    anchor='for(;;){if(!budget--)return 1;switch(pc){'
    if runtime.count(anchor)!=1:raise TranslationError('Unexpected dispatch runtime layout')
    return runtime.replace(anchor,'for(;;){switch(pc){',1)


def translate_region(code, *, kernel=False, paged_memory=False, _image=None, code_ranges=None, fast_dispatch=False, local_indirect=False, _import_targets=None):
    if not code or len(code)%4 or len(code)>16384:
        raise TranslationError('Expected 1–4096 aligned A64 instructions')
    base=0 if _image is None else _image.base
    if _image is not None and (not paged_memory or code!=_image.text):raise TranslationError("Invalid image translation context")
    selected=set(code_offsets(len(code),code_ranges))
    rows=[]
    def branch(pc,delta):
        t=pc+delta*4
        if t-base not in selected:raise TranslationError(f'Branch at 0x{pc:x} leaves closed code region')
        return t
    for i,(w,) in enumerate(struct.iter_unpack('<I',code)):
        if i*4 not in selected:continue
        pc=base+i*4;nxt=pc+4;bits=64 if w>>31 else 32;rd=w&31;rn=w>>5&31;rm=w>>16&31
        go=f'pc={nxt};break;';s=None
        write=lambda e,stack=False:f's.write({rd},{e},{bits},{str(stack).lower()});'
        if w==0xd503201f:s=''
        elif (simd := emit_simd(w)) is not None:s=simd
        elif w&0xfffffc1f in (0xd65f0000,0xd61f0000,0xd63f0000):
            # RET/BR/BLR register; all destinations go through checked dispatch.
            op=w&0xfffffc1f;reg=w>>5&31
            if reg==31:raise TranslationError('Invalid indirect branch register')
            s=f'pc=s.read({reg});'
            if op==0xd65f0000:s+='if(pc==UINT64_MAX){*out=s.r[0];return 0;}'
            else:
                if _import_targets is not None and i*4 in _import_targets:
                    target=_import_targets[i*4]
                    if i*4-4 not in selected or i*4-8 not in selected:
                        raise TranslationError('Imported call predecessor is not selected code')
                    s+=f'if(pc!={target})return 3;'
                elif local_indirect:
                    target=local_adr_target(code,i*4,w)
                    if i*4-4 not in selected or target not in selected:
                        raise TranslationError('Local indirect branch target/predecessor is not selected code')
                    # A different incoming edge or modified register must
                    # never silently become the inferred constant branch.
                    s+=f'if(pc!={base+target})return 3;'
                if op==0xd63f0000:s+=f's.r[30]={nxt};'
            s+='break;';go=''
        elif w&0xffe0001f==0xd4000001 and kernel:
            call=w>>5&0xffff
            if call==7:s='*out=0;return 0;';go='' # ExitProcess in the bounded fixture
            elif call in (0x11,0x12,0x16,0x17,0x18,0x45):s=f'if(!s.kernel_call({call}))return 5;'
            else:raise TranslationError(f'Unsupported SVC 0x{call:x} at 0x{pc:x}')
        elif _image is not None and (relative := emit_pc_relative(w,pc,_image)) is not None:s=relative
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
        elif w&0x1f800000==0x12000000:
            # AND/ORR/EOR/ANDS immediate: replicate the decoded logical mask.
            n=w>>22&1;opc=w>>29&3
            if bits==32 and n:raise TranslationError('Invalid 32-bit logical immediate')
            wm,_=decode_masks(n,w>>10&63,w>>16&63,bits,logical=True)
            if opc==3:
                s=f'uint64_t result=s.read({rn})&{lit(wm)};s.n=(result>>({bits}-1))!=0;s.z=result==0;s.c=s.v=false;'+write('result')
            else:s=write(f's.read({rn}){["&","|","^"][opc]}{lit(wm)}',True)
        elif w&0x1f800000==0x13000000:
            # SBFM/BFM/UBFM (including common bitfield and shift aliases).
            n=w>>22&1;opc=w>>29&3;r=w>>16&63;t=w>>10&63
            if n!=int(bits==64) or opc==3 or r>=bits or t>=bits:raise TranslationError('Invalid bitfield encoding')
            wm,tm=decode_masks(n,t,r,bits,logical=False)
            s=write(f'State::bitfield(s.read({rn}),s.read({rd}),{bits},{opc},{r},{t},{lit(wm)},{lit(tm)})')
        elif w&0x7fa00000==0x13800000:
            n=w>>22&1;amount=w>>10&63
            if n!=int(bits==64) or amount>=bits:raise TranslationError('Invalid EXTR encoding')
            s=write(f'State::extract(s.read({rn}),s.read({rm}),{amount},{bits})')
        elif w&0x1fe0fc00==0x1a000000:
            sub=str(bool(w&(1<<30))).lower();flags=str(bool(w&(1<<29))).lower()
            s=write(f's.carry_arith(s.read({rn}),s.read({rm}),{bits},{sub},{flags})')
        elif w&0x1fe00000==0x0b200000:
            option=w>>13&7;amount=w>>10&7;flags=bool(w&(1<<29))
            if amount>4 or (bits==32 and option in (3,7)):raise TranslationError('Unsupported extended register encoding')
            s=write(f's.arith(s.read({rn},true),State::extend_reg(s.read({rm}),{option},{amount},{bits}),{bits},{str(bool(w&(1<<30))).lower()},{str(flags).lower()})',not flags)
        elif w&0x7fe0fc00==0x1ac00c00:
            s=write(f'State::signed_div(s.read({rn}),s.read({rm}),{bits})')
        elif w&0x7fe0fc00 in (0x1ac02000,0x1ac02400,0x1ac02800,0x1ac02c00):
            kind=(w>>10)&3
            s=write(f'State::shift(s.read({rn}),{kind},unsigned(s.read({rm})&{bits-1}),{bits})')
        elif w&0x7ffffc00 in (0x5ac00000,0x5ac00400,0x5ac00800,0x5ac00c00,0x5ac01000,0x5ac01400):
            op=(w>>10)&7
            if bits==32 and op==3:raise TranslationError('Reserved 32-bit REV64')
            s=write(f'State::bit_unary(s.read({rn}),{bits},{op})')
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
        elif (wide := emit_wide(w)) is not None:s=wide
        elif w&0x7fe00000==0x1b000000:
            ra=w>>10&31;op='-' if w&(1<<15) else '+';s=write(f's.read({ra}){op}(s.read({rn})*s.read({rm}))')
        elif w&0x7fe0fc00==0x1ac00800:
            den=f'(s.read({rm})&State::mask({bits}))';num=f'(s.read({rn})&State::mask({bits}))';s=write(f'{den}?{num}/{den}:0')
        elif w&0x3e000000==0x28000000:
            # Integer STP/LDP and LDPSW. Reject non-temporal forms and STGP.
            opc=w>>30;mode=w>>23&3;reading=bool(w&(1<<22));rt2=w>>10&31
            if opc==3 or (opc==1 and not reading) or mode==0 or (reading and rd==rt2) or (mode!=2 and rn!=31 and rn in (rd,rt2)):
                raise TranslationError('Unsupported or overlapping pair access')
            size=8 if opc==2 else 4;off=sext(w>>15&127,7)*size
            s=f'if(!s.pair({rd},{rt2},{rn},{off},{size},{mode},{str(reading).lower()},{str(opc==1).lower()}))return 2;'
        elif w&0x3fe00800==0x1a800000:
            # CSEL, CSINC, CSINV, CSNEG.
            alt=f's.read({rm})';op=((w>>30&1)<<1)|(w>>10&1)
            alt=[alt,f'({alt}+1)',f'~{alt}',f'(UINT64_C(0)-{alt})'][op]
            s=write(f's.cond({w>>12&15})?s.read({rn}):{alt}')
        elif w&0x3f200c00==0x38200800:
            # Register-offset integer LD/ST, no SIMD, prefetch, or reserved extends.
            size=1<<(w>>30);opc=w>>22&3;option=w>>13&7
            if option not in (2,3,6,7) or (opc==2 and size==8) or (opc==3 and size>=4):
                raise TranslationError('Unsupported register-offset access')
            scale=(w>>30) if w&(1<<12) else 0
            s=f'if(!s.indexed({rd},{rn},{rm},{option},{scale},{size},{opc}))return 2;'
        elif w&0x3f000000==0x39000000 or w&0x3f200000==0x38000000:
            # Integer immediate: scaled unsigned or signed unscaled/pre/post index.
            # Opc 2 is sign extension to X; opc 3 to W. No PRFM or unprivileged forms.
            size=1<<(w>>30);opc=w>>22&3
            if (opc==2 and size==8) or (opc==3 and size>=4):
                raise TranslationError('Unsupported signed/extended load')
            if w&0x3f000000==0x39000000:
                mode=0;off=(w>>10&0xfff)*size
            else:
                mode=w>>10&3;off=sext(w>>12&0x1ff,9)
                if mode==2:raise TranslationError('Unsupported unprivileged access')
                if mode in (1,3) and rn!=31 and rn==rd:
                    raise TranslationError('Unsupported overlapping writeback register')
            s=f'if(!s.single({rd},{rn},{off},{size},{mode},{opc}))return 2;'
        if s is None:raise TranslationError(f'Unsupported instruction 0x{w:08x} at byte 0x{pc:x}')
        if fast_dispatch:
            # Keep every legal entry address and charge every instruction.
            # Consecutive ordinary instructions can execute without redispatch.
            if go==f'pc={nxt};break;' and nxt-base in selected:
                go=f'pc={nxt};[[fallthrough]];'
            rows.append(f'case {pc}:{{if(!budget--)return 1;{s}{go}}}')
        else:
            rows.append(f'case {pc}:{{{s}{go}}}')
    runtime=RUNTIME if _image is None else image_runtime(RUNTIME,_image)
    footer='\ndefault:return 3;}}}\n'
    if fast_dispatch:
        runtime=fast_dispatch_runtime(runtime)
        # The old loop checks the budget before rejecting an invalid PC.
        footer='\ndefault:return budget?3:1;}}}\n'
    return ('#define FUSION_GUEST_BYTES 65536\n' if paged_memory else '')+runtime+'\n'.join(rows)+footer

# Original fixture: stack frame, loop, memory round-trip, return (arg+3).
# sub sp,sp,#16; movz x1,#3; add x0,x0,#1; subs x1,x1,#1;
# b.ne loop; str x0,[sp]; ldr x0,[sp]; add sp,sp,#16; ret
REGION_SMOKE=struct.pack('<9I',0xd10043ff,0xd2800061,0x91000400,0xf1000421,0x54ffffc1,0xf90003e0,0xf94003e0,0x910043ff,0xd65f03c0)

# Original event create/poll/signal/clear/close fixture, returns arg+3.
KERNEL_SMOKE=struct.pack("<37I",0xaa0003e9,0xd40008a1,0x35000420,0xaa0103ea,0xaa0203eb,0xd10043ff,0xb90003eb,0x910003e1,0x52800022,0xd2800003,0xd4000301,0x529d4024,0x6b04001f,0x540002c1,0xaa0a03e0,0xd4000221,0x35000260,0x910003e1,0x52800022,0xd2800003,0xd4000301,0x350001c0,0x350001a1,0xaa0b03e0,0xd4000241,0x35000140,0xaa0a03e0,0xd40002c1,0x350000e0,0xaa0b03e0,0xd40002c1,0x35000080,0x910043ff,0x91000d20,0xd65f03c0,0xd2807ce0,0xd65f03c0)
