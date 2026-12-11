#pragma once
#include "texture.hpp"
#include <cstring>
namespace fusion {
inline void palette084(const uint8_t* p, uint8_t (&pal)[8]) noexcept {
    const unsigned a=p[0],b=p[1];pal[0]=p[0];pal[1]=p[1];
    if(a>b){for(unsigned i=1;i<=6;++i)pal[i+1]=uint8_t(((7-i)*a+i*b)/7);}
    else{for(unsigned i=1;i<=4;++i)pal[i+1]=uint8_t(((5-i)*a+i*b)/5);pal[6]=0;pal[7]=255;}
}
inline uint64_t selectors084(const uint8_t* p) noexcept {
    return uint64_t(p[2]) | uint64_t(p[3])<<8 | uint64_t(p[4])<<16 | uint64_t(p[5])<<24 | uint64_t(p[6])<<32 | uint64_t(p[7])<<40;
}
// Direct extraction, no decoded 16-element channel arrays. Only called for validated BC4/5 UNORM blocks.
inline void decode_channels084(const uint8_t* src, BC format, uint8_t* dst, size_t pitch, size_t width,size_t height) noexcept {
    uint8_t r[8];palette084(src,r);uint64_t ri=selectors084(src);
    if(format==BC::bc4){
        for(size_t y=0;y<height;++y){auto* row=dst+y*pitch;uint32_t bits=uint32_t(ri>>(12*y));
            if(width==4){row[0]=r[bits&7];row[1]=r[(bits>>3)&7];row[2]=r[(bits>>6)&7];row[3]=r[(bits>>9)&7];}
            else for(size_t x=0;x<width;++x)row[x]=r[(bits>>(3*x))&7];
        }return;
    }
    uint8_t g[8];palette084(src+8,g);uint64_t gi=selectors084(src+8);
    for(size_t y=0;y<height;++y){auto* row=dst+y*pitch;uint32_t rb=uint32_t(ri>>(12*y)),gb=uint32_t(gi>>(12*y));
        if(width==4){for(unsigned x=0;x<4;++x){row[2*x]=r[(rb>>(3*x))&7];row[2*x+1]=g[(gb>>(3*x))&7];}}
        else for(size_t x=0;x<width;++x){row[2*x]=r[(rb>>(3*x))&7];row[2*x+1]=g[(gb>>(3*x))&7];}
    }
}
}
