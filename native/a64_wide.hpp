#pragma once
#include <stdint.h>
namespace fusion_a64 {
// 64x64 high half, portable even without a native 128-bit integer type.
inline uint64_t mul_high(uint64_t a,uint64_t b,bool signed_mul) noexcept {
    const uint64_t a0=uint32_t(a),a1=a>>32,b0=uint32_t(b),b1=b>>32;
    const uint64_t lo=a0*b0,mid=a1*b0+(lo>>32),cross=a0*b1+uint32_t(mid);
    uint64_t high=a1*b1+(mid>>32)+(cross>>32);
    if(signed_mul){if(a>>63)high-=b;if(b>>63)high-=a;}
    return high;
}
inline uint64_t mul_long(uint64_t a,uint64_t b,bool signed_mul) noexcept {
    a=uint32_t(a);b=uint32_t(b);
    if(signed_mul){if(a>>31)a|=UINT64_C(0xffffffff00000000);if(b>>31)b|=UINT64_C(0xffffffff00000000);}
    return a*b;
}
}
