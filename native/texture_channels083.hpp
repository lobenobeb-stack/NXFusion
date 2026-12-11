#pragma once
#include "texture.hpp"
#include <cstring>
namespace fusion {
// Direct UNORM R8/RG8 fallback for already validated linear BC4/BC5 blocks.
// Caller guarantees 1..4 visible pixels per axis and disjoint destination rows.
inline void decode_channels083(const uint8_t* src, BC format, uint8_t* dst,
                               size_t pitch, size_t width, size_t height) noexcept {
    const auto r=alpha(src);
    if(format==BC::bc4){
        if(width==4 && height==4){
            for(size_t y=0;y<4;++y)std::memcpy(dst+y*pitch,r.data()+y*4,4);
            return;
        }
        for(size_t y=0;y<height;++y)std::memcpy(dst+y*pitch,r.data()+y*4,width);
        return;
    }
    const auto g=alpha(src+8);
    if(width==4 && height==4){
        for(size_t y=0;y<4;++y)for(size_t x=0;x<4;++x){dst[y*pitch+2*x]=r[y*4+x];dst[y*pitch+2*x+1]=g[y*4+x];}
        return;
    }
    for(size_t y=0;y<height;++y){
        auto* row=dst+y*pitch;
        for(size_t x=0;x<width;++x){row[2*x]=r[y*4+x];row[2*x+1]=g[y*4+x];}
    }
}
}
