#include "texture_chain.hpp"
#include "core.hpp"
#include <cassert>
#include <iostream>
using namespace fusion;
int main(){
    const auto p=plan_mips(5,7,BC::bc1,3,168);
    assert(p.source_bytes==48&&p.decoded_bytes==168);
    assert(p.levels[1].width==2&&p.levels[1].height==3&&p.levels[1].decoded_offset==140);
    std::vector<uint8_t> src(p.source_bytes);for(size_t i=0;i<src.size();i+=8){src[i]=0;src[i+1]=248;}
    auto all=decode_mips(src,5,7,BC::bc1,3,168);assert(all.size()==168);
    for(size_t i=0;i<all.size();i+=4)assert(all[i]==255&&all[i+1]==0&&all[i+2]==0&&all[i+3]==255);
    bool rejected=false;try{plan_mips(5,7,BC::bc1,3,167);}catch(const std::length_error&){rejected=true;}assert(rejected);
    rejected=false;try{plan_mips(5,7,BC::bc1,4,1024);}catch(const std::invalid_argument&){rejected=true;}assert(rejected);
    rejected=false;try{decode_mips({},5,7,BC::bc1,3,168);}catch(const std::invalid_argument&){rejected=true;}assert(rejected);
    std::vector<uint8_t> rgba(all.begin(),all.begin()+140);auto astc=solid_astc(rgba,5,7);assert(astc&&astc->size()==64);
    for(size_t i=0;i<astc->size();i+=16){assert((*astc)[i]==0xfc&&(*astc)[i+1]==0xfd&&(*astc)[i+8]==255&&(*astc)[i+15]==255);}
    rgba[4]=0;assert(!solid_astc(rgba,5,7));
    std::cout<<"Mip budget, direct decode and exact solid ASTC tests passed\n";
}
