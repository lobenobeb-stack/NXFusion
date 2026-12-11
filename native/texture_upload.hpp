#pragma once
#include "adaptive_texture.hpp"
namespace fusion {
struct UploadLevel { uint32_t width,height; size_t offset,row_bytes,rows,bytes; };
// Validate the complete tight payload before any Metal allocation or upload.
// This interface intentionally excludes arrays, tiled data, sRGB and HDR.
inline std::vector<UploadLevel> upload_plan(const AdaptiveTexture& image,size_t budget){
    if(image.levels.empty()||image.levels.size()>14)throw std::invalid_argument("invalid upload mip count");
    if(image.storage!=TextureStorage::astc4x4&&image.storage!=TextureStorage::rgba8)throw std::invalid_argument("invalid upload format");
    if(image.bytes.size()>budget)throw std::length_error("upload payload exceeds budget");
    uint32_t w=image.levels.front().width,h=image.levels.front().height;
    size_t offset=0;std::vector<UploadLevel> out;
    for(size_t i=0;i<image.levels.size();i++){
        const auto& m=image.levels[i];const auto l=layout(w,h,BC::bc3);
        size_t row=image.storage==TextureStorage::astc4x4?l.bw*16:size_t(w)*4;
        size_t rows=image.storage==TextureStorage::astc4x4?l.bh:h;
        size_t n=row*rows;
        if(m.width!=w||m.height!=h||m.offset!=offset||m.bytes!=n||offset>image.bytes.size()||n>image.bytes.size()-offset)
            throw std::invalid_argument("invalid upload mip layout or truncated payload");
        out.push_back({w,h,offset,row,rows,n});offset+=n;
        if(i+1<image.levels.size()&&w==1&&h==1)throw std::invalid_argument("extra mip after 1x1");
        w=std::max(1u,w/2);h=std::max(1u,h/2);
    }
    if(offset!=image.bytes.size())throw std::invalid_argument("trailing upload bytes");
    return out;
}
inline AdaptiveTexture exact_rgba_texture(const std::vector<uint8_t>& src,uint32_t w,uint32_t h,BC fmt,uint32_t mips,size_t budget){
    if(fmt!=BC::bc1&&fmt!=BC::bc2&&fmt!=BC::bc3)throw std::invalid_argument("color upload supports BC1-BC3 only");
    auto p=plan_mips(w,h,fmt,mips,budget);std::vector<TextureLevel> levels;
    for(auto& m:p.levels)levels.push_back({m.width,m.height,m.decoded_offset,m.decoded_size});
    return {TextureStorage::rgba8,std::move(levels),decode_mips(src,w,h,fmt,mips,budget),0};
}
}
