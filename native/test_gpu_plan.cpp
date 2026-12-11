#include "gpu_texture_plan.hpp"
#include <cassert>
#include <iostream>
using namespace fusion;
int main(){
    fx_input_level m[]={{5,7,3,24},{2,3,51,8},{1,1,61,8}};
    auto p=gpu_plan(69,FX_BC1,m,3,96,112);
    assert(p.levels.size()==3&&p.texture_bytes==96&&p.peak_scratch==112);
    assert(p.levels[0].source_row==16&&p.levels[0].input_bytes==32&&p.levels[0].astc_bytes==64&&p.levels[0].error_bytes==16);
    auto reject=[&](size_t n,fx_format f,size_t o,size_t s){try{gpu_plan(n,f,m,3,o,s);return false;}catch(const std::exception&){return true;}};
    assert(reject(68,FX_BC1,96,112));assert(reject(69,FX_BC1,95,112));assert(reject(69,FX_BC1,96,111));assert(reject(69,FX_BC4,96,112));
    m[1].offset=42;assert(reject(69,FX_BC1,96,112));m[1].offset=51;
    m[0].row_pitch=SIZE_MAX;assert(reject(69,FX_BC1,96,112));m[0].row_pitch=24;
    m[1].width=3;assert(reject(69,FX_BC1,96,112));m[1].width=2;
    for(uint32_t w=1;w<=65;w++)for(uint32_t h=1;h<=65;h++)for(auto f:{FX_BC1,FX_BC2,FX_BC3}){
        auto b=f==FX_BC1?BC::bc1:f==FX_BC2?BC::bc2:BC::bc3;auto l=layout(w,h,b);size_t row=l.bw*block_bytes(b),pitch=row+7;
        fx_input_level one={w,h,5,pitch};size_t bytes=5+pitch*(l.bh-1)+row,n=l.bw*l.bh;
        auto plan=gpu_plan(bytes,f,&one,1,n*16,l.compressed+n*20);
        assert(plan.levels[0].input_bytes==l.compressed&&plan.peak_scratch==l.compressed+n*20);
    }
    std::cout<<"12675 padded-layout cases plus boundary tests passed\n";
}
