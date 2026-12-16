#include "guest_kernel.hpp"
#include <cassert>
int main(){
    FusionKernel k;uint64_t w=0,r=0,idx=999;uint8_t mem[8]{};
    assert(k.create(w,r)==0 && w!=r);
    for(unsigned j=0;j<4;++j)mem[j]=uint8_t(r>>(j*8));
    assert(k.poll(mem,8,0,1,idx)==k.timed_out && idx==999);
    assert(k.signal(uint32_t(r))==k.invalid_handle);
    assert(k.signal(uint32_t(w))==0);
    assert(k.poll(mem,8,0,1,idx)==0 && idx==0);
    assert(k.poll(mem,8,0,2,idx)==k.invalid_handle);
    assert(k.poll(mem,8,UINT64_MAX,1,idx)==k.invalid_pointer);
    assert(k.poll(mem,8,0,65,idx)==k.invalid_size);
    assert(k.poll(nullptr,8,0,1,idx)==k.invalid_pointer);
    assert(k.reset_signal(uint32_t(w))==k.invalid_handle);
    uint64_t reset_regs[4]={r};
    assert(k.dispatch(0x17,reset_regs,mem,8) && !reset_regs[0]);
    assert(k.reset_signal(uint32_t(r))==k.invalid_state);
    assert(k.clear(uint32_t(r))==0);
    assert(k.poll(mem,8,0,1,idx)==k.timed_out);
    assert(k.close(uint32_t(w))==0 && k.close(uint32_t(w))==k.invalid_handle);
    assert(k.close(uint32_t(r))==0);
    auto old=r;assert(k.create(w,r)==0 && old!=r);
    assert(k.close(uint32_t(w))==0 && k.close(uint32_t(r))==0);
    for(unsigned i=0;i<32;++i)assert(k.create(w,r)==0);
    assert(k.create(w,r)==k.out_of_handles);
    uint64_t regs[31]{};regs[3]=1;assert(!k.dispatch(0x18,regs,mem,8));assert(!k.dispatch(0xffff,regs,mem,8));
}
