#include "core.hpp"
#include "texture.hpp"
#include <cassert>
#include <iostream>
#include <limits>
using namespace fusion;
int main() {
    RegionPlanner p(16384);
    assert(p.reserve(1024,4096).value()==0);
    assert(p.reserve(1024,4096).value()==4096);
    assert(!p.reserve(16384,4096));
    assert(!p.reserve(1,3));
    assert(!p.reserve(0,4096));
    assert(p.release(0));
    assert(!p.release(0));
    assert(p.reserve(4096,4096).value()==0);
    assert(p.reserve(8192,4096).value()==8192);
    assert(!p.reserve(4096,4096));
    RegionPlanner huge(std::numeric_limits<uint64_t>::max());
    assert(huge.reserve(std::numeric_limits<uint64_t>::max()-1,1).value()==0);
    assert(!huge.reserve(2,8));
    assert(texture_path(true,true,true,true,true)==TexturePath::native_bc);
    assert(texture_path(false,true,true,false,false)==TexturePath::astc_transcode);
    assert(texture_path(false,true,false,true,true)==TexturePath::decoded_pixels);
    assert(texture_path(false,true,false,false,true)==TexturePath::unsupported);
    assert(texture_path(false,false,true,true,false)==TexturePath::unsupported);
    assert(p.largest_free(4096)==0);
    assert(p.release(4096));assert(p.largest_free(4096)==4096);
    RegionPlanner alias(0x118000000ULL);
    assert(alias.reserve(0x1000000,4096)==0);
    assert(!alias.reserve(62ULL*1024*1024*1024,4096));
    assert(alias.largest_free(4096)==0x117000000ULL);
    assert(huge.largest_free(8)==0);
    auto red=decode(std::vector<uint8_t>{0,248,0,0,0,0,0,0},1,1,BC::bc1);
    assert((red==std::vector<uint8_t>{255,0,0,255}));
    auto transparent=decode(std::vector<uint8_t>{0,0,0,248,255,255,255,255},3,2,BC::bc1);
    assert((transparent==std::vector<uint8_t>(24,0)));
    bool rejected=false;try{decode({},4,4,BC::bc5);}catch(const std::invalid_argument&){rejected=true;}assert(rejected);
    std::cout << "Region and texture policy checks passed\n";
}
