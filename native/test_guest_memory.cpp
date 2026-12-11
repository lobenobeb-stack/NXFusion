#include "guest_memory.hpp"
#include <cassert>
int main() {
    using namespace fusion_guest;
    uint8_t mem[16]={}; uint64_t a=99, v=99;
    assert(offset(8,-8,16,a) && a==0);
    assert(offset(8,8,16,a) && a==16);
    assert(!offset(0,-1,16,a));
    assert(!offset(8,INT64_MIN,16,a));
    assert(!offset(UINT64_MAX,0,16,a));
    assert(!offset(8,INT64_MAX,16,a));
    assert(range(16,0,16) && !range(16,1,16));
    assert(!range(UINT64_MAX,8,16));
    assert(write(mem,16,8,8,UINT64_C(0x0123456789abcdef)));
    assert(mem[8]==0xef && mem[15]==1);
    assert(read(mem,16,8,8,v) && v==UINT64_C(0x0123456789abcdef));
    assert(!write(mem,16,15,2,0) && mem[15]==1);
    assert(!read(mem,16,15,2,v) && v==UINT64_C(0x0123456789abcdef));
    assert(!write(mem,16,0,3,0));
    assert(sign_extend(0x80,1)==UINT64_C(0xffffffffffffff80));
    assert(sign_extend(0x8000,2)==UINT64_C(0xffffffffffff8000));
    assert(sign_extend(0x80000000,4)==UINT64_C(0xffffffff80000000));
    assert(sign_extend(0xff,1)==UINT64_MAX);
    assert(sign_extend(0x7f,1)==0x7f);
}
