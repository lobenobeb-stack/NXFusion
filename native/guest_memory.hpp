#pragma once
#include <stdint.h>

// Bounded, little-endian guest offsets; never reinterpret an offset as a host pointer.
namespace fusion_guest {
inline bool offset(uint64_t base, int64_t delta, uint64_t limit, uint64_t& out) {
    if (base > limit) return false;
    if (delta < 0) {
        const uint64_t magnitude = uint64_t(-(delta + 1)) + 1;
        if (magnitude > base) return false;
        out = base - magnitude;
    } else {
        if (uint64_t(delta) > limit - base) return false;
        out = base + uint64_t(delta);
    }
    return true;
}
inline bool range(uint64_t at, uint64_t count, uint64_t limit) {
    return at <= limit && count <= limit - at;
}
inline bool width(unsigned n) { return n == 1 || n == 2 || n == 4 || n == 8; }
inline bool read(const uint8_t* mem, uint64_t limit, uint64_t at, unsigned n, uint64_t& value) {
    if (!mem || !width(n) || !range(at,n,limit)) return false;
    uint64_t result=0;
    for (unsigned i=0; i<n; ++i) result |= uint64_t(mem[at+i]) << (8*i);
    value=result;
    return true;
}
inline bool write(uint8_t* mem, uint64_t limit, uint64_t at, unsigned n, uint64_t value) {
    if (!mem || !width(n) || !range(at,n,limit)) return false;
    for (unsigned i=0; i<n; ++i) mem[at+i]=uint8_t(value >> (8*i));
    return true;
}
inline uint64_t sign_extend(uint64_t value, unsigned n) {
    if (!width(n) || n==8) return value;
    const uint64_t sign=UINT64_C(1)<<(8*n-1);
    const uint64_t mask=(sign<<1)-1;
    return ((value&mask)^sign)-sign;
}
}
