#pragma once
#include <stdint.h>
#ifdef __FAST_MATH__
#error "NXFusion bounded floating-point translation requires strict floating-point compilation"
#endif
namespace fusion_simd {
// Guest vector bits, little-endian lanes. No host SIMD ISA dependency.
struct Reg {
    uint8_t b[16]{};
    uint64_t get(unsigned at,unsigned n) const {uint64_t x=0;for(unsigned i=0;i<n;++i)x|=uint64_t(b[at+i])<<(8*i);return x;}
    void put(unsigned at,unsigned n,uint64_t x){for(unsigned i=0;i<n;++i)b[at+i]=uint8_t(x>>(8*i));}
};
struct File {
    Reg v[32]{};
    void scalar(unsigned rd,unsigned n,uint64_t x){Reg t{};t.put(0,n,x);v[rd]=t;}
    uint64_t get(unsigned rn,unsigned n) const {return v[rn].get(0,n);}
    void sign(unsigned rd,unsigned rn,unsigned n,unsigned op){
        uint64_t x=get(rn,n),mask=UINT64_C(1)<<(n*8-1);
        scalar(rd,n,op==1?x&~mask:op==2?x^mask:x);
    }
    void integer(unsigned rd,unsigned rn,unsigned rm,unsigned bytes,unsigned lane,unsigned op){
        Reg t{};
        for(unsigned i=0;i<bytes;i+=lane){auto a=v[rn].get(i,lane),b=v[rm].get(i,lane);uint64_t x=0;
            switch(op){case 0:x=a&b;break;case 1:x=a|b;break;case 2:x=a^b;break;case 3:x=a+b;break;default:x=a-b;break;}
            t.put(i,lane,x);
        }v[rd]=t;
    }
    void load(unsigned rd,const uint8_t* p,unsigned n){Reg t{};for(unsigned i=0;i<n;++i)t.b[i]=p[i];v[rd]=t;}
    void store(unsigned rn,uint8_t* p,unsigned n) const {for(unsigned i=0;i<n;++i)p[i]=v[rn].b[i];}
};
// Finite normal/zero subset, default IEEE rounding, no FPCR/FPSR model.
// Reject subnormal/special inputs, division by zero, overflow and underflow.
inline bool normal_zero(uint64_t x,unsigned n){
    const uint64_t sign=UINT64_C(1)<<(n*8-1),exp=n==4?UINT64_C(0x7f800000):UINT64_C(0x7ff0000000000000);
    uint64_t a=x&~sign;return a==0||((a&exp)!=0&&(a&exp)!=exp);
}
template<class F,class U> inline bool binary(U a,U b,unsigned op,U& out){
    static_assert(sizeof(F)==sizeof(U),"float width");
    if(!normal_zero(a,sizeof(U))||!normal_zero(b,sizeof(U)))return false;
    F x{},y{},z{}; // copy the object representation without type punning
    for(unsigned i=0;i<sizeof(U);++i){reinterpret_cast<unsigned char*>(&x)[i]=reinterpret_cast<const unsigned char*>(&a)[i];reinterpret_cast<unsigned char*>(&y)[i]=reinterpret_cast<const unsigned char*>(&b)[i];}
    if(op==3&&y==F(0))return false;
    switch(op){case 0:z=x+y;break;case 1:z=x-y;break;case 2:z=x*y;break;default:z=x/y;break;}
    U bits{};for(unsigned i=0;i<sizeof(U);++i)reinterpret_cast<unsigned char*>(&bits)[i]=reinterpret_cast<const unsigned char*>(&z)[i];
    if(!normal_zero(bits,sizeof(U)))return false;
    if(op>=2&&x!=F(0)&&y!=F(0)&&z==F(0))return false;
    out=bits;return true;
}
inline bool floating(File& v,unsigned rd,unsigned rn,unsigned rm,unsigned n,unsigned op){
    if(n==4){uint32_t r=0;if(!binary<float,uint32_t>(uint32_t(v.get(rn,n)),uint32_t(v.get(rm,n)),op,r))return false;v.scalar(rd,n,r);}
    else{uint64_t r=0;if(!binary<double,uint64_t>(v.get(rn,n),v.get(rm,n),op,r))return false;v.scalar(rd,n,r);}return true;
}
}
