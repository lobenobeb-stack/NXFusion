#pragma once
#include "texture.hpp"
#include <limits>
#include <cstdlib>
#include <optional>
namespace fusion {
// LDR linear, single partition, 4x4 weights, direct RGBA (CEM 12) or opaque RGB (CEM 8).
// Format mapping: Khronos Data Format ASTC and UASTC mode 14 (ASTC mode 66).
// This is a deliberately limited, lossy encoder, not a general ASTC optimizer.
using AstcBlock=std::array<uint8_t,16>;
struct FastBlock {AstcBlock bytes{};unsigned max_error=0;};
inline unsigned distance_sq(const Pixel& a,const Pixel& b){unsigned d=0;for(size_t k=0;k<4;k++){int v=int(a[k])-int(b[k]);d+=unsigned(v*v);}return d;}
inline unsigned rgb_sum(const Pixel& p){return unsigned(p[0])+p[1]+p[2];}
inline void put_bits(AstcBlock& out,unsigned offset,unsigned n,unsigned v){for(unsigned j=0;j<n;j++)if((v>>j)&1u)out[(offset+j)/8]|=uint8_t(1u<<((offset+j)%8));}
// 4-level and 8-level ASTC LDR weight tables. Preserve old block on ties.
inline Pixel interpolate_weight(const Pixel& a,const Pixel& b,unsigned w){Pixel p{};for(size_t c=0;c<4;c++)p[c]=uint8_t(((unsigned(a[c])*257u*(64-w)+unsigned(b[c])*257u*w+32u)>>6)>>8);return p;}
inline Pixel interpolate(const Pixel& a,const Pixel& b,unsigned index){constexpr unsigned weights[]={0,21,43,64};return interpolate_weight(a,b,weights[index]);}
inline FastBlock encode_candidate(const Block& pixels,const Pixel& a,const Pixel& b,bool rgb,bool minimize_peak=true){
    constexpr unsigned w2[]={0,21,43,64},w3[]={0,9,18,27,37,46,55,64};
    const unsigned bits=rgb?3:2, count=1u<<bits, channels=rgb?3:4;
    FastBlock out;put_bits(out.bytes,0,11,rgb?0x53:0x42);put_bits(out.bytes,13,4,rgb?8:12);
    for(unsigned c=0;c<channels;c++){put_bits(out.bytes,17+16*c,8,a[c]);put_bits(out.bytes,25+16*c,8,b[c]);}
    std::array<Pixel,8> palette{};for(unsigned i=0;i<count;i++)palette[i]=interpolate_weight(a,b,rgb?w3[i]:w2[i]);
    for(unsigned i=0;i<16;i++){
        unsigned best=0,err=std::numeric_limits<unsigned>::max(),peak=256;
        for(unsigned j=0;j<count;j++){
            unsigned d=distance_sq(pixels[i],palette[j]),m=0;
            for(unsigned c=0;c<4;c++)m=std::max(m,unsigned(std::abs(int(pixels[i][c])-int(palette[j][c]))));
            if((minimize_peak && (m<peak || (m==peak && d<err))) || (!minimize_peak && d<err)){err=d;peak=m;best=j;}
        }
        for(unsigned c=0;c<4;c++)out.max_error=std::max(out.max_error,unsigned(std::abs(int(pixels[i][c])-int(palette[best][c]))));
        for(unsigned j=0;j<bits;j++)if((best>>j)&1u){unsigned pos=127-bits*i-j;out.bytes[pos/8]|=uint8_t(1u<<(pos%8));}
    }
    return out;
}
inline FastBlock encode_fast(const Block& pixels){
    Pixel a=pixels[0],b=a;unsigned far=0;bool opaque=true;
    bool uniform=true;
    for(const auto& p:pixels){opaque=opaque&&p[3]==255;uniform=uniform&&p==a;}
    if(uniform){FastBlock out;put_bits(out.bytes,0,11,0x42);put_bits(out.bytes,13,4,12);for(unsigned c=0;c<4;c++){put_bits(out.bytes,17+16*c,8,a[c]);put_bits(out.bytes,25+16*c,8,a[c]);}return out;}
    for(size_t i=0;i<16;i++)for(size_t j=i+1;j<16;j++){auto d=distance_sq(pixels[i],pixels[j]);if(d>far){far=d;a=pixels[i];b=pixels[j];}}
    if(rgb_sum(a)>rgb_sum(b))std::swap(a,b);
    auto old=encode_candidate(pixels,a,b,false);
    if(opaque){auto rgb=encode_candidate(pixels,a,b,true);if(rgb.max_error<old.max_error)return rgb;}
    return old;
}
struct FastImage {std::vector<uint8_t> bytes;unsigned max_error=0;};
inline FastImage transcode_fast(const std::vector<uint8_t>& src,uint32_t w,uint32_t h,BC fmt,unsigned limit){
    if(fmt!=BC::bc1&&fmt!=BC::bc2&&fmt!=BC::bc3)throw std::invalid_argument("color formats BC1-BC3 only");
    if(limit>255)throw std::invalid_argument("error limit must be 0-255");
    const auto l=layout(w,h,fmt);if(src.size()!=l.compressed)throw std::invalid_argument("compressed byte count mismatch");
    FastImage result;result.bytes.resize(l.bw*l.bh*16);
    for(size_t y=0;y<l.bh;y++)for(size_t x=0;x<l.bw;x++){
        const size_t i=y*l.bw+x;auto block=decode_block(src.data()+i*block_bytes(fmt),fmt);
        // Replicate visible edge texels: ignore padding in partial blocks.
        unsigned vw=std::min<size_t>(4,w-4*x),vh=std::min<size_t>(4,h-4*y);
        for(unsigned j=0;j<4;j++)for(unsigned k=0;k<4;k++)block[j*4+k]=block[std::min(j,vh-1)*4+std::min(k,vw-1)];
        const auto r=encode_fast(block);result.max_error=std::max(result.max_error,r.max_error);
        if(r.max_error>limit)throw std::runtime_error("ASTC approximation exceeds error limit; use full astcenc or RGBA fallback");
        std::copy(r.bytes.begin(),r.bytes.end(),result.bytes.begin()+i*16);
    }
    return result;
}
}
