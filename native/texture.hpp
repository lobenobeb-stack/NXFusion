#pragma once
#include <array>
#include <algorithm>
#include <cstdint>
#include <stdexcept>
#include <vector>
#include <string>
namespace fusion {
enum class BC { bc1,bc2,bc3,bc4,bc5 };
using Pixel=std::array<uint8_t,4>;
using Block=std::array<Pixel,16>;
inline BC bc_format(const std::string& s) {
    if(s=="bc1") return BC::bc1;
    if(s=="bc2") return BC::bc2;
    if(s=="bc3") return BC::bc3;
    if(s=="bc4") return BC::bc4;
    if(s=="bc5") return BC::bc5;
    throw std::invalid_argument("unsupported format (BC1-BC5 UNORM only)");
}
inline size_t block_bytes(BC f) { return f==BC::bc1||f==BC::bc4?8:16; }
inline uint64_t le(const uint8_t* p,size_t n) {uint64_t v=0; for(size_t i=0;i<n;i++) v|=uint64_t(p[i])<<(8*i);return v;}
inline Pixel rgb565(uint16_t c) {
    unsigned r=(c>>11)&31,g=(c>>5)&63,b=c&31;
    return {uint8_t((r<<3)|(r>>2)),uint8_t((g<<2)|(g>>4)),uint8_t((b<<3)|(b>>2)),255};
}
inline Block colors(const uint8_t* p,bool four) {
    uint16_t a=uint16_t(le(p,2)),b=uint16_t(le(p+2,2));
    std::array<Pixel,4> pal{rgb565(a),rgb565(b),Pixel{},Pixel{}};
    for(size_t k=0;k<4;k++) {
        if(a>b||four) {pal[2][k]=uint8_t((2*pal[0][k]+pal[1][k])/3);pal[3][k]=uint8_t((pal[0][k]+2*pal[1][k])/3);}
        else pal[2][k]=uint8_t((pal[0][k]+pal[1][k])/2);
    }
    uint64_t idx=le(p+4,4);Block out{};for(size_t i=0;i<16;i++)out[i]=pal[(idx>>(2*i))&3];return out;
}
inline std::array<uint8_t,16> alpha(const uint8_t* p) {
    std::array<uint8_t,8> pal{};pal[0]=p[0];pal[1]=p[1];
    if(p[0]>p[1]){for(unsigned i=1;i<=6;i++)pal[i+1]=uint8_t(((7-i)*p[0]+i*p[1])/7);}
    else {for(unsigned i=1;i<=4;i++)pal[i+1]=uint8_t(((5-i)*p[0]+i*p[1])/5);pal[6]=0;pal[7]=255;}
    uint64_t idx=le(p+2,6);std::array<uint8_t,16> out{};for(size_t i=0;i<16;i++)out[i]=pal[(idx>>(3*i))&7];return out;
}
inline Block decode_block(const uint8_t* p,BC f) {
    if(f==BC::bc1)return colors(p,false);
    if(f==BC::bc2||f==BC::bc3){auto out=colors(p+8,true);if(f==BC::bc2){const uint64_t bits=le(p,8);for(size_t i=0;i<16;i++)out[i][3]=uint8_t(((bits>>(4*i))&15)*17);}else{const auto a=alpha(p);for(size_t i=0;i<16;i++)out[i][3]=a[i];}return out;}
    auto r=alpha(p);std::array<uint8_t,16> g{};if(f==BC::bc5)g=alpha(p+8);Block out{};for(size_t i=0;i<16;i++)out[i]={r[i],g[i],0,255};return out;
}
struct Layout {size_t bw,bh,compressed,rgba;};
inline Layout layout(uint32_t w,uint32_t h,BC f){
    if(!w||!h||w>8192||h>8192||uint64_t(w)*h>16777216)throw std::invalid_argument("texture dimensions exceed budget");
    size_t bw=(w+3)/4,bh=(h+3)/4;return {bw,bh,bw*bh*block_bytes(f),size_t(w)*h*4};
}
// Linear, tightly packed blocks only. No game container or tiling assumptions.
inline std::vector<uint8_t> decode(const std::vector<uint8_t>& src,uint32_t w,uint32_t h,BC f){
    auto l=layout(w,h,f);if(src.size()!=l.compressed)throw std::invalid_argument("compressed byte count mismatch");
    std::vector<uint8_t> out(l.rgba);
    for(size_t y=0;y<l.bh;y++)for(size_t x=0;x<l.bw;x++){
        auto b=decode_block(src.data()+(y*l.bw+x)*block_bytes(f),f);
        for(size_t j=0;j<std::min<size_t>(4,h-y*4);j++)for(size_t i=0;i<std::min<size_t>(4,w-x*4);i++){
            auto pos=((y*4+j)*w+x*4+i)*4;std::copy(b[j*4+i].begin(),b[j*4+i].end(),out.begin()+pos);
        }
    }
    return out;
}
}
