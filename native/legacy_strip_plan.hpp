#pragma once
#include <algorithm>
#include <array>
#include <cstddef>
#include <cstdint>
#include <stdexcept>

namespace fusion {
// A 32-row tile keeps decoded scratch below 1 MiB for an 8192-pixel RGBA image.
// All mip dimensions, source spans, overlap and destination payload are checked
// before the caller allocates the Metal texture or uploads a single byte.
struct StripMip {
    uint32_t width=0,height=0;
    size_t offset=0,pitch=0,block_row=0;
};
struct StripPlan {
    std::array<StripMip,14> mip{};
    size_t count=0,total=0,peak=0,bpp=0;
};
struct Strip {uint32_t y,height;size_t offset,pitch,bytes;};
constexpr uint32_t strip_rows=32;
template<class Level>
StripPlan legacy_strip_plan(const Level* levels,size_t count,size_t source_size,
                             size_t output_budget,size_t block_bytes,size_t bpp) {
    if(!levels||!count||count>14||
       (block_bytes!=8&&block_bytes!=16)||(bpp!=1&&bpp!=2&&bpp!=4))
        throw std::invalid_argument("invalid strip format or mip list");
    StripPlan p; p.count=count;p.bpp=bpp;
    uint32_t w=levels[0].width,h=levels[0].height;
    size_t end=0;
    for(size_t i=0;i<count;i++) {
        const auto& in=levels[i];
        if(!w||!h||w>8192||h>8192||uint64_t(w)*h>16777216||in.width!=w||in.height!=h)
            throw std::invalid_argument("invalid mip dimensions");
        const size_t row=size_t((w+3)/4)*block_bytes, rows=(h+3)/4;
        if(in.offset<end||in.offset>source_size||in.row_pitch<row||row>source_size-in.offset||
           (rows>1&&in.row_pitch>(source_size-in.offset-row)/(rows-1)))
            throw std::invalid_argument("invalid compressed source span");
        end=in.offset+(rows-1)*in.row_pitch+row;
        const size_t bytes=size_t(w)*h*bpp;
        if(bytes>output_budget-p.total)throw std::length_error("decoded texture exceeds output budget");
        p.total+=bytes;
        p.peak=std::max(p.peak,size_t(w)*std::min(h,strip_rows)*bpp);
        p.mip[i]={w,h,in.offset,in.row_pitch,row};
        if(i+1<count&&w==1&&h==1)throw std::invalid_argument("extra mip after 1x1");
        w=std::max(1u,w/2);h=std::max(1u,h/2);
    }
    return p;
}
inline Strip legacy_strip_at(const StripPlan& p,size_t level,uint32_t y) {
    if(level>=p.count)throw std::invalid_argument("strip level out of range");
    const auto& m=p.mip[level];
    if(y>=m.height||y%strip_rows)throw std::invalid_argument("unaligned strip");
    const uint32_t h=std::min(strip_rows,m.height-y);
    return {y,h,m.offset+size_t(y/4)*m.pitch,m.pitch,size_t(m.width)*h*p.bpp};
}
}
