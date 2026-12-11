#include "runtime_texture.h"
#include <cassert>
#include <chrono>
#include <cstring>
#include <iostream>
#include <vector>
#include <random>
int main(){
    std::mt19937 gen(65);
    for(auto f:{FX_BC1,FX_BC2,FX_BC3,FX_BC4,FX_BC5}){
        uint32_t w=1023,h=517;size_t b=(f==FX_BC1||f==FX_BC4)?8:16;
        std::vector<fx_input_level> levels;size_t n=7;
        for(int i=0;i<4;i++){
            size_t row=((w+3)/4)*b+13,rows=(h+3)/4;
            levels.push_back({w,h,n,row});n+=row*rows+5;w/=2;h/=2;
        }
        std::vector<uint8_t> bytes(n);for(auto& v:bytes)v=static_cast<uint8_t>(gen());
        fx_policy p{16*1024*1024,0,0,0,0,0};fx_texture* ref=nullptr;
        assert(fx_texture_prepare_workers(bytes.data(),bytes.size(),f,levels.data(),levels.size(),&p,1,&ref,nullptr,0)==FX_OK);
        size_t ref_n;auto ref_data=fx_texture_bytes(ref,&ref_n);
        for(unsigned workers:{0u,2u,4u,8u}){
            fx_texture* t=nullptr;assert(fx_texture_prepare_workers(bytes.data(),bytes.size(),f,levels.data(),levels.size(),&p,workers,&t,nullptr,0)==FX_OK);
            size_t len;auto data=fx_texture_bytes(t,&len);assert(len==ref_n&&std::memcmp(data,ref_data,len)==0);assert(fx_texture_format(t)==fx_texture_format(ref));fx_texture_free(t);
        }
        fx_texture* bad=nullptr;assert(fx_texture_prepare_workers(bytes.data(),bytes.size(),f,levels.data(),levels.size(),&p,9,&bad,nullptr,0)==FX_INVALID&&!bad);fx_texture_free(ref);
    }
    std::cout<<"20 parallel/serial comparisons across BC1-BC5 padded odd-sized mip chains passed\n";
}
