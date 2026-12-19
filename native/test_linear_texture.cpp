#include "linear_texture.hpp"
#include <cassert>
using namespace fusion;
using F = LinearFormat;
static bool rejects(LinearImage image, size_t n, size_t budget = 8192) {
    try { linear_plan(image, n, budget); }
    catch (const std::exception&) { return true; }
    return false;
}
int main() {
    for (auto format : {F::astc4,F::bc6Unsigned,F::bc6Signed,F::bc7}) {
        const LinearImage image{format,7,5,3,2,false,false};
        const auto levels = linear_plan(image,192,192);
        assert(levels.size()==6 && levels[0].bytes==64 && levels[1].row==16);
        assert(levels[3].offset==96 && levels[5].width==1 && levels[5].offset==176);
        assert(rejects(image,191) && rejects(image,193) && rejects(image,192,191));
    }
    auto cube = linear_plan({F::rgba8,4,4,3,6,true,true},504,504);
    assert(cube.size()==18 && cube[17].slice==5 && cube[17].mip==2 && cube[17].offset==500);
    assert(linear_plan({F::depth32,2,1,1,1,false,false},8,8)[0].row==8);
    assert(rejects({F::bc6Signed,1,1,1,1,false,true},16));
    assert(rejects({F::depth32,1,1,1,1,false,true},4));
    assert(rejects({F::rgba8,1,1,2,1,false,false},8));
    assert(rejects({F::astc4,1,2,1,6,true,false},96));
    assert(rejects({F::astc4,2,2,1,5,true,false},80));
}
