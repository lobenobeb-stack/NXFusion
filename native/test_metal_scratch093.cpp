#include "metal_scratch093.hpp"
#include <iostream>
#include <limits>
#include <stdexcept>
using fusion::MetalScratch093;
static void require(bool b){if(!b)throw std::runtime_error("scratch test failed");}
template<class F> void reject(F f){bool failed=false;try{f();}catch(const std::exception&){failed=true;}require(failed);}
int main(){
    unsigned n=0;
    for(std::size_t blocks=1;blocks<=4096;++blocks)for(std::size_t stride:{8u,16u}){
        MetalScratch093 p;
        for(auto m=blocks;;m=(m+3)/4){p.include(m*stride,m*16,m*4);if(m==1)break;}
        auto sum=blocks*(stride+20);
        require(p.checked_total(sum,blocks*16)==sum);
        reject([&]{p.checked_total(sum-1,blocks*16);});
        reject([&]{p.checked_total(sum,blocks*16-1);});++n;
    }
    MetalScratch093 p;p.include(10,20,30);p.include(40,5,6);
    require(p.checked_total(90,40)==90);reject([&]{p.checked_total(89,40);});
    MetalScratch093 empty;reject([&]{empty.checked_total(100,100);});reject([&]{empty.include(0,1,1);});
    MetalScratch093 big;auto max=std::numeric_limits<std::size_t>::max();big.include(max,1,1);reject([&]{big.checked_total(max,max);});
    std::cout<<n<<" reusable scratch plan scenarios plus boundary checks passed"<<'\n';
}
