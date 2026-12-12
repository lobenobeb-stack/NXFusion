#include "legacy_strip_plan.hpp"
#include <iostream>
#include <vector>
#include <limits>
using namespace fusion;
struct Level {uint32_t width,height;size_t offset,row_pitch;};
static void check(bool b){if(!b)throw std::runtime_error("strip plan regression");}
template<class F>void reject(F f){bool bad=false;try{f();}catch(const std::exception&){bad=true;}check(bad);}
int main(){
    size_t cases=0;
    for(unsigned width=1;width<=129;width++)for(unsigned height=1;height<=129;height++)for(unsigned format=0;format<5;format++){
        size_t bb=format==0||format==3?8:16,bpp=format==3?1:format==4?2:4;
        std::vector<Level> lv;size_t end=0,total=0;unsigned w=width,h=height;
        for(unsigned i=0;i<4;i++){
            size_t row=((w+3)/4)*bb,rows=(h+3)/4,pitch=row+7,off=end+5;
            lv.push_back({w,h,off,pitch});end=off+(rows-1)*pitch+row;total+=size_t(w)*h*bpp;
            if(w==1&&h==1)break;
            w=std::max(1u,w/2);h=std::max(1u,h/2);
        }
        auto p=legacy_strip_plan(lv.data(),lv.size(),end,total,bb,bpp);
        check(p.total==total&&p.count==lv.size()&&p.peak<=size_t(width)*std::min(height,32u)*bpp);
        size_t done=0;
        for(size_t i=0;i<lv.size();i++){
            const auto& in=lv[i];unsigned next=0;
            for(unsigned y=0;y<in.height;y+=strip_rows){auto s=legacy_strip_at(p,i,y);check(s.y==next&&s.offset==in.offset+size_t(y/4)*in.row_pitch&&s.pitch==in.row_pitch&&s.bytes==size_t(in.width)*s.height*bpp&&s.bytes<=p.peak);next+=s.height;done+=s.bytes;}
            check(next==in.height);
        }
        check(done==total);reject([&]{legacy_strip_plan(lv.data(),lv.size(),end-1,total,bb,bpp);});reject([&]{legacy_strip_plan(lv.data(),lv.size(),end,total-1,bb,bpp);});++cases;
    }
    Level full{4096,4096,0,16384};auto big=legacy_strip_plan(&full,1,16777216,67108864,16,4);check(big.total==67108864&&big.peak==524288);
    Level bad{1,9,0,std::numeric_limits<size_t>::max()};reject([&]{legacy_strip_plan(&bad,1,100,100,16,4);});
    Level extra[2]={{1,1,0,8},{1,1,8,8}};reject([&]{legacy_strip_plan(extra,2,16,8,8,4);});
    Level overlap[2]={{8,8,0,16},{4,4,20,8}};reject([&]{legacy_strip_plan(overlap,2,64,1000,8,4);});
    reject([&]{legacy_strip_at(big,0,1);});reject([&]{legacy_strip_at(big,1,0);});
    std::cout<<cases<<" mip/strip cases plus invalid span, budget, overlap, alignment and overflow checks passed\n";
}
