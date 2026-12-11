#include "texture_upload.hpp"
#include <cassert>
#include <iostream>
using namespace fusion;
template<class F> void rejected(F f){bool fail=false;try{f();}catch(const std::exception&){fail=true;}assert(fail);}
int main(){
    for(auto fmt:{BC::bc1,BC::bc2,BC::bc3}){
        auto p=plan_mips(5,7,fmt,3,512);std::vector<uint8_t> src(p.source_bytes,0);
        auto a=adaptive_texture(src,5,7,fmt,3,512,255);auto ap=upload_plan(a,512);
        assert(a.storage==TextureStorage::astc4x4&&ap.size()==3&&ap[0].row_bytes==32&&ap[0].rows==2&&ap[1].offset==64&&ap[2].offset==80);
        auto r=exact_rgba_texture(src,5,7,fmt,3,512);auto rp=upload_plan(r,512);
        assert(rp[0].row_bytes==20&&rp[0].rows==7&&rp[1].offset==140&&rp[2].offset==164);
        assert(r.bytes==decode_mips(src,5,7,fmt,3,512));
        auto bad=a;bad.levels[1].offset--;rejected([&]{upload_plan(bad,512);});
        bad=a;bad.levels[1].width++;rejected([&]{upload_plan(bad,512);});
        bad=a;bad.levels[1].bytes++;rejected([&]{upload_plan(bad,512);});
        bad=a;bad.bytes.pop_back();rejected([&]{upload_plan(bad,512);});
        bad=a;bad.bytes.push_back(0);rejected([&]{upload_plan(bad,512);});
        bad=a;bad.levels.clear();rejected([&]{upload_plan(bad,512);});
        bad=a;bad.storage=static_cast<TextureStorage>(99);rejected([&]{upload_plan(bad,512);});
        rejected([&]{upload_plan(a,95);});
        rejected([&]{exact_rgba_texture(src,5,7,fmt,3,167);});
    }
    AdaptiveTexture extra{TextureStorage::rgba8,{{1,1,0,4},{1,1,4,4}},std::vector<uint8_t>(8),0};rejected([&]{upload_plan(extra,8);});
    auto a=exact_rgba_texture(std::vector<uint8_t>(8),1,1,BC::bc1,1,4);assert(upload_plan(a,4)[0].row_bytes==4);
    std::cout<<"Validated upload layout, edge mips, exact fallback and invalid payload checks passed\n";
}
