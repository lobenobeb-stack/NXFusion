#include "guest_vm.hpp"
#include <cassert>
using namespace fusion_guest;
int main(){
    constexpr uint64_t p=4096;
    uint8_t arena[4*p]{};
    GuestPages<sizeof(arena)> vm;
    assert(!vm.allowed(0,1,read_access));
    assert(!vm.map(arena,1,p,read_write));
    assert(!vm.map(arena,0,0,read_write));
    assert(!vm.map(arena,0,p,0));
    assert(!vm.map(arena,0,p,4));
    assert(!vm.map(arena,UINT64_MAX,p,read_write));
    assert(!vm.map(arena,p,UINT64_MAX,read_write));
    arena[p]=42;
    assert(vm.map(arena,p,p,read_write));
    assert(arena[p]==0&&vm.mapped_bytes()==p);
    arena[p]=123;
    assert(!vm.map(arena,0,2*p,read_write));
    assert(arena[p]==123&&!vm.allowed(0,1,read_access));
    assert(vm.map(arena,2*p,p,read_access));
    assert(vm.allowed(2*p-4,8,read_access));
    assert(!vm.allowed(2*p-4,8,write_access));
    assert(!vm.allowed(3*p-4,8,read_access));
    assert(!vm.allowed(UINT64_MAX,1,read_access));
    assert(!vm.allowed(0,UINT64_MAX,read_access));
    assert(!vm.protect(p,3*p,read_access));
    assert(vm.allowed(p,1,write_access));
    assert(vm.protect(p,2*p,read_write));
    assert(vm.allowed(2*p-4,8,write_access));
    assert(!vm.unmap(arena,p,3*p));
    assert(vm.mapped_bytes()==2*p&&arena[p]==123);
    assert(vm.unmap(arena,p,p));
    assert(arena[p]==0&&!vm.allowed(p,1,read_access));
    assert(vm.map(arena,p,p,read_access));
    assert(arena[p]==0&&!vm.allowed(p,1,write_access));
    assert(vm.allowed(4*p,0,read_access));
    assert(!vm.allowed(4*p,1,read_access));
    assert(!vm.allowed(4*p+1,0,read_access));
}
