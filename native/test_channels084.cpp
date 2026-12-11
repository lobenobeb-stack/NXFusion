#include "texture_channels083.hpp"
#include "texture_channels084.hpp"
#include <array>
#include <iostream>
#include <random>
#include <chrono>
#include <vector>
#include <algorithm>
#include <stdexcept>
using namespace fusion;
static void old_block(const uint8_t* s,BC f,uint8_t* d,size_t pitch,size_t w,size_t h){
    auto b=decode_block(s,f);size_t n=f==BC::bc4?1:2;
    for(size_t y=0;y<h;y++)for(size_t x=0;x<w;x++)std::copy_n(b[y*4+x].begin(),n,d+y*pitch+x*n);
}
int main(int argc,char**){
    std::mt19937 gen(4183);std::array<uint8_t,16> s{};size_t cases=0;
    for(auto f:{BC::bc4,BC::bc5})for(size_t k=0;k<512;k++){
        for(auto& v:s)v=uint8_t(gen());
        if(k%4==0)s[0]=s[1];
        if(k%4==1)s[8]=s[9];
        for(size_t h=1;h<=4;h++)for(size_t w=1;w<=4;w++){
            std::array<uint8_t,80> a,b;a.fill(0xa5);b=a;
            old_block(s.data(),f,a.data()+3,17,w,h);decode_channels084(s.data(),f,b.data()+3,17,w,h);
            if(a!=b)throw std::runtime_error("channel or padding mismatch");
            ++cases;
        }
    }
    std::cout<<cases<<" exact channel/crop/padding comparisons passed\n";
    if(argc<2)return 0;
    constexpr size_t w=2048,h=2048,bw=w/4,bh=h/4;
    for(auto f:{BC::bc4,BC::bc5}){
        size_t bytes=block_bytes(f),n=f==BC::bc4?1:2,pitch=w*n;
        std::vector<uint8_t> src(bw*bh*bytes),dst(w*h*n),ref(dst.size());for(auto& v:src)v=uint8_t(gen());
        std::vector<double> t[2];uint64_t sum=0;
        for(unsigned i=0;i<12;i++)for(unsigned j=0;j<2;j++){
            unsigned mode=(i+j)%2;auto& out=mode?dst:ref;
            auto start=std::chrono::steady_clock::now();
            for(size_t y=0;y<bh;y++)for(size_t x=0;x<bw;x++){
                auto* p=src.data()+(y*bw+x)*bytes;auto* d=out.data()+y*4*pitch+x*4*n;
                if(mode)decode_channels084(p,f,d,pitch,4,4);else decode_channels083(p,f,d,pitch,4,4);
            }
            auto stop=std::chrono::steady_clock::now();sum+=out[i];
            if(i>=2)t[mode].push_back(std::chrono::duration<double,std::milli>(stop-start).count());
        }
        if(dst!=ref)throw std::runtime_error("benchmark output differs");
        for(auto& v:t)std::sort(v.begin(),v.end());
        std::cout<<(f==BC::bc4?"BC4":"BC5")<<" v083_ms="<<(t[0][4]+t[0][5])/2<<" v084_ms="<<(t[1][4]+t[1][5])/2<<" checksum="<<sum<<'\n';
    }
}
