#pragma once
#include "texture.hpp"
#include <limits>
#include <optional>
namespace fusion {
struct Mip {uint32_t width,height;size_t source_offset,source_size,decoded_offset,decoded_size;};
struct MipChain {std::vector<Mip> levels;size_t source_bytes=0,decoded_bytes=0;};
// Tight linear BC data, largest mip first; no tiled, array or 3D layout claims.
inline MipChain plan_mips(uint32_t w,uint32_t h,BC format,uint32_t count,size_t budget){
    if(!count||count>14)throw std::invalid_argument("invalid mip count");
    MipChain chain;
    for(uint32_t i=0;i<count;i++){
        const auto l=layout(w,h,format);
        if(l.rgba>budget-chain.decoded_bytes)throw std::length_error("decoded mip chain exceeds memory budget");
        if(l.compressed>std::numeric_limits<size_t>::max()-chain.source_bytes)throw std::length_error("source size overflow");
        chain.levels.push_back({w,h,chain.source_bytes,l.compressed,chain.decoded_bytes,l.rgba});
        chain.source_bytes+=l.compressed;chain.decoded_bytes+=l.rgba;
        if(i+1<count&&w==1&&h==1)throw std::invalid_argument("mip count exceeds complete chain");
        w=std::max(1u,w/2);h=std::max(1u,h/2);
    }
    return chain;
}
inline std::vector<uint8_t> decode_mips(const std::vector<uint8_t>& data,uint32_t w,uint32_t h,BC format,uint32_t count,size_t budget){
    const auto p=plan_mips(w,h,format,count,budget);
    if(data.size()!=p.source_bytes)throw std::invalid_argument("mip chain byte count mismatch");
    std::vector<uint8_t> out(p.decoded_bytes);
    // Decode directly into the final allocation: no per-level pixel allocation.
    for(const auto& m:p.levels){const auto l=layout(m.width,m.height,format);
        for(size_t y=0;y<l.bh;y++)for(size_t x=0;x<l.bw;x++){
            const auto block=decode_block(data.data()+m.source_offset+(y*l.bw+x)*block_bytes(format),format);
            for(size_t j=0;j<std::min<size_t>(4,m.height-y*4);j++)for(size_t i=0;i<std::min<size_t>(4,m.width-x*4);i++){
                const auto pos=m.decoded_offset+((y*4+j)*m.width+x*4+i)*4;
                std::copy(block[j*4+i].begin(),block[j*4+i].end(),out.begin()+pos);
            }
        }
    }
    return out;
}
// Raw ASTC LDR 4x4 blocks, only when every visible texel is identical.
// No average-color approximation; return no data for mixed-color inputs.
inline std::optional<std::vector<uint8_t>> solid_astc(const std::vector<uint8_t>& rgba,uint32_t w,uint32_t h){
    const auto l=layout(w,h,BC::bc3);
    if(rgba.size()!=l.rgba)throw std::invalid_argument("RGBA byte count mismatch");
    std::vector<uint8_t> out(l.bw*l.bh*16);
    for(size_t y=0;y<l.bh;y++)for(size_t x=0;x<l.bw;x++){
        const auto p=rgba.data()+((y*4)*w+x*4)*4;
        for(size_t j=0;j<std::min<size_t>(4,h-y*4);j++)for(size_t i=0;i<std::min<size_t>(4,w-x*4);i++){
            const auto q=rgba.data()+((y*4+j)*w+x*4+i)*4;
            if(!std::equal(p,p+4,q))return std::nullopt;
        }
        auto q=out.data()+(y*l.bw+x)*16;q[0]=0xfc;q[1]=0xfd;std::fill(q+2,q+8,0xff);
        for(size_t k=0;k<4;k++)q[8+2*k]=q[9+2*k]=p[k];
    }
    return out;
}
}
