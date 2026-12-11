#pragma once
#include "astc_fast.hpp"
#include "texture_chain.hpp"
namespace fusion {
enum class TextureStorage { astc4x4, rgba8 };
struct TextureLevel {uint32_t width,height;size_t offset,bytes;};
struct AdaptiveTexture {TextureStorage storage;std::vector<TextureLevel> levels;std::vector<uint8_t> bytes;unsigned estimated_error=0;};
// An offline whole-chain selection. Budget covers output bytes, not the input
// or tiny per-block scratch. Only tightly packed linear UNORM color textures.
inline AdaptiveTexture adaptive_texture(const std::vector<uint8_t>& src,uint32_t w,uint32_t h,BC fmt,uint32_t mips,size_t budget,unsigned limit){
    if(fmt!=BC::bc1&&fmt!=BC::bc2&&fmt!=BC::bc3)throw std::invalid_argument("adaptive color route supports BC1-BC3 only");
    if(limit>255)throw std::invalid_argument("invalid error limit");
    auto chain=plan_mips(w,h,fmt,mips,std::numeric_limits<size_t>::max());
    if(src.size()!=chain.source_bytes)throw std::invalid_argument("mip chain byte count mismatch");
    unsigned worst=0;size_t total=0;std::vector<TextureLevel> levels;
    for(auto& m:chain.levels){auto l=layout(m.width,m.height,fmt);size_t n=l.bw*l.bh*16;levels.push_back({m.width,m.height,total,n});total+=n;}
    if(total<=budget){
        // Keep ASTC allocation inside a scope so it is released before fallback.
        AdaptiveTexture result{TextureStorage::astc4x4,levels,std::vector<uint8_t>(total),0};bool good=true;
        for(size_t i=0;i<chain.levels.size()&&good;i++){
            auto m=chain.levels[i];auto l=layout(m.width,m.height,fmt);
            for(size_t y=0;y<l.bh&&good;y++)for(size_t x=0;x<l.bw;x++){
                size_t idx=y*l.bw+x;auto b=decode_block(src.data()+m.source_offset+idx*block_bytes(fmt),fmt);
                unsigned vw=std::min<size_t>(4,m.width-x*4),vh=std::min<size_t>(4,m.height-y*4);
                for(unsigned j=0;j<4;j++)for(unsigned k=0;k<4;k++)b[j*4+k]=b[std::min(j,vh-1)*4+std::min(k,vw-1)];
                auto enc=encode_fast(b);worst=std::max(worst,enc.max_error);
                if(enc.max_error>limit){good=false;break;}
                std::copy(enc.bytes.begin(),enc.bytes.end(),result.bytes.begin()+levels[i].offset+idx*16);
            }
        }
        if(good){result.estimated_error=worst;return result;}
    }
    // No mixing ASTC and RGBA in one texture; fail if the whole fallback cannot fit.
    if(chain.decoded_bytes>budget)throw std::length_error("neither acceptable ASTC nor RGBA8 fallback fits output budget");
    levels.clear();for(auto& m:chain.levels)levels.push_back({m.width,m.height,m.decoded_offset,m.decoded_size});
    return {TextureStorage::rgba8,std::move(levels),decode_mips(src,w,h,fmt,mips,budget),0};
}
}
