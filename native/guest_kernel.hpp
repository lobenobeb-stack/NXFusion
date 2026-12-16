// Original single-threaded Horizon-style event subset. No host handles or OS calls.
// ABI reference: https://switchbrew.org/wiki/SVC ; result.h / Error_codes.
#pragma once
#include <stdint.h>
struct FusionKernel {
    static constexpr uint32_t invalid_handle=0xe401, out_of_handles=0xd201,
        timed_out=0xea01, invalid_pointer=0xe601, invalid_size=0xca01;
    struct Event { unsigned refs=0; bool signaled=false; } events[32]{};
    struct Handle { uint32_t id=0; unsigned event=0; bool writable=false; } handles[64]{};
    uint32_t next=1;
    Handle* lookup(uint32_t id) {
        if(!id)return nullptr;
        for(auto &h:handles)if(h.id==id)return &h;
        return nullptr;
    }
    uint32_t create(uint64_t &w,uint64_t &r) {
        unsigned a=64,b=64,e=32;
        for(unsigned i=0;i<64;++i)if(!handles[i].id){if(a==64)a=i;else{b=i;break;}}
        for(unsigned i=0;i<32;++i)if(!events[i].refs){e=i;break;}
        if(b==64||e==32||next>UINT32_MAX-2)return out_of_handles;
        events[e]={2,false};handles[a]={next++,e,true};handles[b]={next++,e,false};
        w=handles[a].id;r=handles[b].id;return 0;
    }
    uint32_t close(uint32_t id){auto *h=lookup(id);if(!h)return invalid_handle;
        if(!--events[h->event].refs)events[h->event].signaled=false;
        *h={};return 0;}
    uint32_t signal(uint32_t id){auto*h=lookup(id);if(!h||!h->writable)return invalid_handle;events[h->event].signaled=true;return 0;}
    uint32_t clear(uint32_t id){auto*h=lookup(id);if(!h)return invalid_handle;events[h->event].signaled=false;return 0;}
    static constexpr uint32_t invalid_state=0xfa01;
    uint32_t reset_signal(uint32_t id) {
        auto* h=lookup(id);
        if(!h || h->writable)return invalid_handle;
        auto& event=events[h->event];
        if(!event.signaled)return invalid_state;
        event.signaled=false;
        return 0;
    }
    // Zero-time polling only. Validate every handle before returning a match.
    uint32_t poll(const uint8_t*mem,uint64_t size,uint64_t at,uint32_t count,uint64_t &index){
        if(count>64)return invalid_size;
        if(count && (!mem||at>size||uint64_t(count)*4>size-at))return invalid_pointer;
        uint32_t first=64;
        for(uint32_t i=0;i<count;++i){uint32_t id=0;for(unsigned j=0;j<4;++j)id|=uint32_t(mem[at+4*i+j])<<(8*j);
            auto*h=lookup(id);if(!h||h->writable)return invalid_handle;
            if(events[h->event].signaled&&first==64)first=i;}
        if(first==64)return timed_out;
        index=first;return 0;
    }
    // false = unsupported operation, not a fabricated guest success.
    bool dispatch(unsigned call,uint64_t *r,const uint8_t*mem,uint64_t size){
        switch(call){
        case 0x17:r[0]=reset_signal(uint32_t(r[0]));return true;
        case 0x45:r[0]=create(r[1],r[2]);return true;
        case 0x11:r[0]=signal(uint32_t(r[0]));return true;
        case 0x12:r[0]=clear(uint32_t(r[0]));return true;
        case 0x16:r[0]=close(uint32_t(r[0]));return true;
        case 0x18:if(r[3])return false;r[0]=poll(mem,size,r[1],uint32_t(r[2]),r[1]);return true;
        default:return false;
        }
    }
};
