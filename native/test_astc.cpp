#include "astc_fast.hpp"
#include <cassert>
#include <iostream>
// Independently read the documented mode fields and weight bitstream.
static unsigned field(const fusion::AstcBlock& a,unsigned off,unsigned n){unsigned v=0;for(unsigned i=0;i<n;i++)v|=((a[(off+i)/8]>>((off+i)%8))&1u)<<i;return v;}
int main(){using namespace fusion;
    Block b{};for(unsigned i=0;i<16;i++)b[i]={uint8_t((i%4)*85),uint8_t((i%4)*85),uint8_t((i%4)*85),255};
    auto r=encode_fast(b);assert(field(r.bytes,0,11)==66);assert(field(r.bytes,11,2)==0);assert(field(r.bytes,13,4)==12);assert(field(r.bytes,81,15)==0);assert(r.max_error<=1);
    for(unsigned i=0;i<16;i++){unsigned q=field(r.bytes,127-2*i,1)|(field(r.bytes,126-2*i,1)<<1);assert(q==i%4);}
    for(unsigned c=0;c<3;c++){assert(field(r.bytes,17+16*c,8)==0);assert(field(r.bytes,25+16*c,8)==255);}
    assert(field(r.bytes,65,8)==255&&field(r.bytes,73,8)==255);
    // Opaque gradient using all 8 weight levels: compare against v0.54's mode.
    constexpr unsigned wt[]={0,9,18,27,37,46,55,64};
    Pixel low{0,0,0,255},high{255,255,255,255};
    for(unsigned i=0;i<16;i++)b[i]=interpolate_weight(low,high,wt[i%8]);
    auto old=encode_candidate(b,low,high,false),better=encode_fast(b);
    assert(field(better.bytes,0,11)==0x53&&field(better.bytes,13,4)==8);
    assert(better.max_error==0&&old.max_error>0);
    assert(field(better.bytes,65,15)==0);
    for(unsigned i=0;i<16;i++){unsigned q=0;for(unsigned j=0;j<3;j++)q|=field(better.bytes,127-3*i-j,1)<<j;assert(q==i%8);}
    for(auto& p:b){p={15,20,30,40};}assert(encode_fast(b).max_error==0);
    for(unsigned n=0;n<256;n++){Pixel flat{uint8_t(n),uint8_t(255-n),uint8_t(n^0xa5),uint8_t(n)};b.fill(flat);auto fast=encode_fast(b);auto old=encode_candidate(b,flat,flat,false);assert(fast.bytes==old.bytes&&fast.max_error==0);}
    // Independent expected endpoint fixtures match the iPhone diagnostic app.
    for(auto fmt:{BC::bc1,BC::bc2,BC::bc3}){std::vector<uint8_t> src(block_bytes(fmt)*4);for(unsigned j=0;j<4;j++){
        auto p=src.data()+j*block_bytes(fmt);auto c=p+(fmt==BC::bc1?0:8);c[0]=c[1]=255;std::fill_n(c+4,4,0x44);
        if(fmt==BC::bc2)std::fill_n(p,8,0x0f);
        if(fmt==BC::bc3){p[0]=255;uint64_t ids=0;for(unsigned i=0;i<16;i++)ids|=uint64_t(i&1)<<(3*i);for(unsigned i=0;i<6;i++)p[2+i]=uint8_t(ids>>(8*i));}
    }auto pixels=decode(src,5,7,fmt);for(unsigned y=0;y<7;y++)for(unsigned x=0;x<5;x++)for(unsigned c=0;c<4;c++)assert(pixels[(y*5+x)*4+c]==((c==3&&fmt==BC::bc1)||!(x&1)?255:0));assert(transcode_fast(src,5,7,fmt,1).max_error<=1);}
    // The v0.57 device probe also covers the full four-color BC palette.
    for(auto fmt:{BC::bc1,BC::bc2,BC::bc3}){
        std::vector<uint8_t> src(block_bytes(fmt)*4);
        for(unsigned j=0;j<4;j++){
            auto p=src.data()+j*block_bytes(fmt);auto c=p+(fmt==BC::bc1?0:8);
            c[0]=c[1]=255;std::fill_n(c+4,4,0xe4);
            if(fmt==BC::bc2)std::fill_n(p,8,0xff);
            if(fmt==BC::bc3)p[0]=255;
        }
        const unsigned ramp[4]={255,0,170,85};auto pixels=decode(src,5,7,fmt);
        for(unsigned y=0;y<7;y++)for(unsigned x=0;x<5;x++)for(unsigned c=0;c<4;c++)assert(pixels[(y*5+x)*4+c]==(c==3?255:ramp[x%4]));
        assert(transcode_fast(src,5,7,fmt,2).max_error<=2);
    }
    for(unsigned i=0;i<16;i++){b[i]=i%3==0?Pixel{255,0,0,255}:i%3==1?Pixel{0,255,0,255}:Pixel{0,0,255,255};}assert(encode_fast(b).max_error>24);
    // Deterministic opaque and alpha corpus: never worsen the old estimated peak error.
    uint32_t seed=0x243f6a88u;unsigned improved=0,improved_peak=0;
    for(unsigned trial=0;trial<1000;trial++){
        for(auto& p:b){for(auto& c:p){seed=seed*1664525u+1013904223u;c=uint8_t(seed>>24);}if(trial%2==0)p[3]=255;}
        Pixel a=b[0],z=a;unsigned far=0;
        for(unsigned i=0;i<16;i++)for(unsigned j=i+1;j<16;j++){auto dist=distance_sq(b[i],b[j]);if(dist>far){far=dist;a=b[i];z=b[j];}}
        if(rgb_sum(a)>rgb_sum(z))std::swap(a,z);
        auto baseline=encode_candidate(b,a,z,false,false),candidate=encode_fast(b);
        auto prior=baseline;
        if(trial%2==0){auto rgb=encode_candidate(b,a,z,true,false);if(rgb.max_error<prior.max_error)prior=rgb;}
        assert(candidate.max_error<=prior.max_error);
        if(candidate.max_error<prior.max_error)++improved_peak;
        assert(candidate.max_error<=baseline.max_error);
        if(candidate.max_error<baseline.max_error)++improved;

    }
    assert(improved>0 && improved_peak>0);
    std::cout<<"Peak-aware weight selection: "<<improved_peak<<"/1000 improved over v0.56; none regressed\n";
    std::cout<<"Opaque RGB selection: "<<improved<<"/1000 mixed corpus blocks improved predicted peak error; none regressed\n";
    std::vector<uint8_t> bc{0,0xf8,0,0,0,0,0,0};auto img=transcode_fast(bc,1,1,BC::bc1,0);assert(img.bytes.size()==16&&img.max_error==0);
    bool rejected=false;try{transcode_fast(bc,5,1,BC::bc1,255);}catch(const std::invalid_argument&){rejected=true;}assert(rejected);
    std::cout<<"ASTC mode 66 layout, nonconstant gradient, alpha, quality and edge fixtures passed\n";
}
