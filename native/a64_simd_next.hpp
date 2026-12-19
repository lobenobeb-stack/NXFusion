#pragma once
#include <stdint.h>
#if defined(_MSC_VER) && !defined(__clang__)
#include <cmath>
#endif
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
// All source operands, including the old destination for destructive forms,
// remain unchanged until the complete vector is ready. Q=0 clears bits 64..127.
enum class Order { zip1, zip2, uzp1, uzp2, trn1, trn2 };
template<Order op, unsigned bytes, unsigned lane>
inline void permute(File& f, unsigned rd, unsigned rn, unsigned rm) {
    static_assert((bytes==8 || bytes==16) && lane<bytes && (lane==1 || lane==2 || lane==4 || lane==8));
    constexpr unsigned count = bytes/lane;
    constexpr unsigned high = op==Order::zip2 || op==Order::uzp2 || op==Order::trn2;
    Reg out{};
    for (unsigned i=0; i<count; ++i) {
        unsigned reg = (i&1) ? rm : rn;
        unsigned src;
        if constexpr (op==Order::zip1 || op==Order::zip2) {
            src = i/2 + high*(count/2);
        } else if constexpr (op==Order::uzp1 || op==Order::uzp2) {
            reg = i<count/2 ? rn : rm;
            src = (i*2)%count + high;
        } else {
            src = (i & ~1u) + high;
        }
        for (unsigned byte=0; byte<lane; ++byte)
            out.b[i*lane+byte] = f.v[reg].b[src*lane+byte];
    }
    f.v[rd] = out;
}

template<unsigned bytes, unsigned offset>
inline void extract(File& f, unsigned rd, unsigned rn, unsigned rm) {
    static_assert((bytes==8 || bytes==16) && offset<bytes);
    Reg out{};
    for (unsigned i=0; i<bytes; ++i) {
        const unsigned at = i+offset;
        out.b[i] = at<bytes ? f.v[rn].b[at] : f.v[rm].b[at-bytes];
    }
    f.v[rd] = out;
}

enum class Neon { mul, mla, mls, smin, smax, umin, umax, cmgt, cmeq, cmhi,
                  cmge, cmhs, cmtst, bsl, bit, bif };
template<Neon op, unsigned bytes, unsigned lane>
inline void neon(File& file, unsigned rd, unsigned rn, unsigned rm) {
    static_assert((bytes == 8 || bytes == 16) && (lane == 1 || lane == 2 || lane == 4 || lane == 8));
    constexpr uint64_t sign = UINT64_C(1) << (8 * lane - 1);
    Reg result{};
    for (unsigned i = 0; i < bytes; i += lane) {
        const uint64_t a = file.v[rn].get(i, lane), b = file.v[rm].get(i, lane);
        const uint64_t d = file.v[rd].get(i, lane);
        // Flip the sign bit to compare signed lanes without host signed overflow.
        const bool less = (a ^ sign) < (b ^ sign);
        uint64_t value = 0;
        switch (op) {
            case Neon::mul: value = a * b; break;
            case Neon::mla: value = d + a * b; break;
            case Neon::mls: value = d - a * b; break;
            case Neon::smin: value = less ? a : b; break;
            case Neon::smax: value = less ? b : a; break;
            case Neon::umin: value = a < b ? a : b; break;
            case Neon::umax: value = a > b ? a : b; break;
            case Neon::cmgt: value = !less && a != b ? UINT64_MAX : 0; break;
            case Neon::cmge: value = !less ? UINT64_MAX : 0; break;
            case Neon::cmeq: value = a == b ? UINT64_MAX : 0; break;
            case Neon::cmhi: value = a > b ? UINT64_MAX : 0; break;
            case Neon::cmhs: value = a >= b ? UINT64_MAX : 0; break;
            case Neon::cmtst: value = (a & b) ? UINT64_MAX : 0; break;
            case Neon::bsl: value = (a & d) | (b & ~d); break;
            case Neon::bit: value = (a & b) | (d & ~b); break;
            case Neon::bif: value = (d & b) | (a & ~b); break;
        }
        result.put(i, lane, value);
    }
    file.v[rd] = result;
}

// Finite normal/zero subset, default IEEE rounding, no FPCR/FPSR model.
// Reject subnormal/special inputs, division by zero, overflow and underflow.
inline bool normal_zero(uint64_t x,unsigned n){
    const uint64_t sign=UINT64_C(1)<<(n*8-1),exp=n==4?UINT64_C(0x7f800000):UINT64_C(0x7ff0000000000000);
    uint64_t a=x&~sign;return a==0||((a&exp)!=0&&(a&exp)!=exp);
}
// Also used in freestanding iOS object builds, where the C++ library headers
// need not be available. Copying the representation avoids aliasing UB.
template<class To, class From> inline To copy_bits(From value) {
    static_assert(sizeof(To) == sizeof(From), "float width");
    To result{};
    for (unsigned i = 0; i < sizeof(To); ++i)
        reinterpret_cast<unsigned char*>(&result)[i] = reinterpret_cast<const unsigned char*>(&value)[i];
    return result;
}

// Keep the old register file intact when any lane is outside the supported
// default-rounding finite subset. Never round the intermediate product.
template<class F, class U, unsigned bytes>
inline bool fused(File& file, unsigned rd, unsigned rn, unsigned rm, unsigned ra,
                  bool negate_product, bool negate_addend) {
    static_assert(bytes <= 16 && bytes % sizeof(F) == 0);
    Reg value{};
    for (unsigned offset = 0; offset < bytes; offset += sizeof(U)) {
        const U x = U(file.v[rn].get(offset, sizeof(U)));
        const U y = U(file.v[rm].get(offset, sizeof(U)));
        const U z = U(file.v[ra].get(offset, sizeof(U)));
        if (!normal_zero(x, sizeof(U)) || !normal_zero(y, sizeof(U)) || !normal_zero(z, sizeof(U)))
            return false;
        const F a = negate_product ? -copy_bits<F>(x) : copy_bits<F>(x);
        const F b = copy_bits<F>(y);
        const F c = negate_addend ? -copy_bits<F>(z) : copy_bits<F>(z);
        F out;
#if defined(_MSC_VER) && !defined(__clang__)
        out = std::fma(a,b,c);
#else
        if constexpr (sizeof(F) == 4) out = __builtin_fmaf(a,b,c);
        else out = __builtin_fma(a,b,c);
#endif
        const U bits = copy_bits<U>(out);
        if (!normal_zero(bits, sizeof(U)) || (out == F(0) && a != F(0) && b != F(0) && c == F(0)))
            return false;
        value.put(offset, sizeof(U), bits);
    }
    file.v[rd] = value;
    return true;
}

template<class F, class U> inline bool square_root(File& file, unsigned rd, unsigned rn) {
    const U raw = U(file.get(rn, sizeof(U)));
    if (!normal_zero(raw, sizeof(U))) return false;
    const F x = copy_bits<F>(raw);
    if (x < F(0)) return false;
    F result;
#if defined(_MSC_VER) && !defined(__clang__)
    result = std::sqrt(x);
#else
    if constexpr (sizeof(F) == 4) result = __builtin_sqrtf(x);
    else result = __builtin_sqrt(x);
#endif
    file.scalar(rd, sizeof(U), copy_bits<U>(result));
    return true;
}

// A rejected FCMP must preserve the previous NZCV state.
template<class F, class U> inline bool compare(const File& file, unsigned rn, unsigned rm,
                                               bool zero, bool& n, bool& z, bool& c, bool& v) {
    const U a = U(file.get(rn, sizeof(U))), b = zero ? U(0) : U(file.get(rm, sizeof(U)));
    if (!normal_zero(a, sizeof(U)) || !normal_zero(b, sizeof(U))) return false;
    const F x = copy_bits<F>(a), y = copy_bits<F>(b);
    n = x < y;
    z = x == y;
    c = !n;
    v = false;
    return true;
}

template<class F,class U> inline bool binary(U a,U b,unsigned op,U& out){
    static_assert(sizeof(F)==sizeof(U),"float width");
    if(!normal_zero(a,sizeof(U))||!normal_zero(b,sizeof(U)))return false;
    const F x=copy_bits<F>(a),y=copy_bits<F>(b);
    F z{};
    if(op==3&&y==F(0))return false;
    switch(op){case 0:z=x+y;break;case 1:z=x-y;break;case 2:z=x*y;break;default:z=x/y;break;}
    const U bits=copy_bits<U>(z);
    if(!normal_zero(bits,sizeof(U)))return false;
    if(op>=2&&x!=F(0)&&y!=F(0)&&z==F(0))return false;
    out=bits;return true;
}
template<class F, class U, unsigned bytes>
inline bool vector_fp(File& file, unsigned rd, unsigned rn, unsigned rm, unsigned op) {
    Reg result{};
    for (unsigned i = 0; i < bytes; i += sizeof(U)) {
        U bits{};
        if (!binary<F,U>(U(file.v[rn].get(i, sizeof(U))), U(file.v[rm].get(i, sizeof(U))), op, bits))
            return false;
        result.put(i, sizeof(U), bits);
    }
    file.v[rd] = result;
    return true;
}
inline bool floating(File& v,unsigned rd,unsigned rn,unsigned rm,unsigned n,unsigned op){
    if(n==4){uint32_t r=0;if(!binary<float,uint32_t>(uint32_t(v.get(rn,n)),uint32_t(v.get(rm,n)),op,r))return false;v.scalar(rd,n,r);}
    else{uint64_t r=0;if(!binary<double,uint64_t>(v.get(rn,n),v.get(rm,n),op,r))return false;v.scalar(rd,n,r);}return true;
}
}
