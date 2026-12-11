#pragma once
#include <stdint.h>

// Bounded guest virtual offsets with page permissions. No host virtual-memory
// calls, executable pages, scheduling, or guest-to-host pointer conversion.
namespace fusion_guest {
enum Access : uint8_t { read_access=1, write_access=2, read_write=3 };
template<uint64_t Bytes> class GuestPages {
public:
    static constexpr uint64_t page_size=4096;
    static_assert(Bytes>=page_size && Bytes%page_size==0 && Bytes<=16*1024*1024,
                  "Guest arena must contain whole pages within 16 MiB");
private:
    uint8_t rights[Bytes/page_size]{};
    static bool aligned_span(uint64_t at,uint64_t n) {
        return n!=0 && at%page_size==0 && n%page_size==0 && at<=Bytes && n<=Bytes-at;
    }
    static bool valid_access(uint8_t access) { return access!=0 && (access&~read_write)==0; }
public:
    bool allowed(uint64_t at,uint64_t n,uint8_t access) const {
        if(!valid_access(access)||at>Bytes||n>Bytes-at)return false;
        if(!n)return true;
        const uint64_t last=(at+n-1)/page_size;
        for(uint64_t p=at/page_size;p<=last;++p) {
            if((rights[p]&access)!=access)return false;
        }
        return true;
    }
    // The caller owns the backing arena for this map. Mapping and unmapping
    // scrub bytes, and a rejected operation changes neither rights nor bytes.
    bool map(uint8_t (&mem)[Bytes],uint64_t at,uint64_t n,uint8_t access) {
        if(!valid_access(access)||!aligned_span(at,n))return false;
        const uint64_t first=at/page_size,end=(at+n)/page_size;
        for(uint64_t p=first;p<end;++p)if(rights[p])return false;
        for(uint64_t i=at;i<at+n;++i)mem[i]=0;
        for(uint64_t p=first;p<end;++p)rights[p]=access;
        return true;
    }
    bool protect(uint64_t at,uint64_t n,uint8_t access) {
        if(!valid_access(access)||!aligned_span(at,n))return false;
        const uint64_t first=at/page_size,end=(at+n)/page_size;
        for(uint64_t p=first;p<end;++p)if(!rights[p])return false;
        for(uint64_t p=first;p<end;++p)rights[p]=access;
        return true;
    }
    bool unmap(uint8_t (&mem)[Bytes],uint64_t at,uint64_t n) {
        if(!aligned_span(at,n))return false;
        const uint64_t first=at/page_size,end=(at+n)/page_size;
        for(uint64_t p=first;p<end;++p)if(!rights[p])return false;
        for(uint64_t i=at;i<at+n;++i)mem[i]=0;
        for(uint64_t p=first;p<end;++p)rights[p]=0;
        return true;
    }
    uint64_t mapped_bytes() const {
        uint64_t result=0;
        for(auto r:rights)if(r)result+=page_size;
        return result;
    }
};
}
