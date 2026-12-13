#ifndef FUSION_NVN_BC7_HPP
#define FUSION_NVN_BC7_HPP
// Single-subset BC7. Shared C++ and Metal source so the CPU reference tests
// exercise the same bit offsets, endpoint expansion, fixups and rotation.
#ifdef __METAL_VERSION__
#define FX_BC7_SRC device const uchar*
#define FX_BC7_DST thread uint4*
#else
#include "texture.hpp"
namespace fusion {
#define FX_BC7_SRC const uint8_t*
#define FX_BC7_DST Pixel*
#endif

// All fields here are at most eight bits and end at or before bit 128.
static inline unsigned bc7_field(FX_BC7_SRC p, unsigned bit, unsigned width) {
    unsigned value = p[bit / 8];
    if ((bit & 7) + width > 8) value |= unsigned(p[bit / 8 + 1]) << 8;
    return (value >> (bit & 7)) & ((1u << width) - 1);
}

static inline unsigned bc7_weight(unsigned index, unsigned bits) {
    const unsigned w2[] = {0, 21, 43, 64};
    const unsigned w3[] = {0, 9, 18, 27, 37, 46, 55, 64};
    const unsigned w4[] = {0, 4, 9, 13, 17, 21, 26, 30, 34, 38, 43, 47, 51, 55, 60, 64};
    return bits == 2 ? w2[index] : bits == 3 ? w3[index] : w4[index];
}

static inline unsigned bc7_selector(FX_BC7_SRC p, unsigned base, unsigned bits, unsigned pixel) {
    // The first index in each stream omits its most significant bit.
    return bc7_weight(bc7_field(p, base + pixel * bits - (pixel != 0), bits - (pixel == 0)), bits);
}

static inline bool bc7_single_subset(FX_BC7_SRC p, FX_BC7_DST pixels) {
    if ((p[0] & 15u) || !(p[0] & 112u)) return false;
    const unsigned mode = (p[0] & 16u) ? 4 : (p[0] & 32u) ? 5 : 6;
    const unsigned rotate = mode == 6 ? 0 : bc7_field(p, mode + 1, 2);
    const bool swap_indices = mode == 4 && (p[0] & 128u);
    unsigned pos = mode == 6 ? 7 : 8;
    unsigned endpoints[2][4];
    for (unsigned c = 0; c < 4; ++c) {
        unsigned bits = c == 3 ? (mode == 4 ? 6 : mode == 5 ? 8 : 7) : (mode == 4 ? 5 : 7);
        for (unsigned e = 0; e < 2; ++e) {
            const unsigned v = bc7_field(p, pos, bits);
            pos += bits;
            endpoints[e][c] = mode == 6 ? (v << 1) | bc7_field(p, 63 + e, 1)
                                        : (v << (8 - bits)) | (v >> (2 * bits - 8));
        }
    }
    if (mode == 6) pos += 2;
    for (unsigned i = 0; i < 16; ++i) {
        const unsigned first = bc7_selector(p, pos, mode == 6 ? 4 : 2, i);
        const unsigned second = mode == 6 ? first : bc7_selector(p, pos + 31, mode == 4 ? 3 : 2, i);
        for (unsigned c = 0; c < 4; ++c) {
            const unsigned w = ((c == 3) != swap_indices) ? second : first;
            const unsigned channel = !rotate ? c : c == 3 ? rotate - 1 : c == rotate - 1 ? 3 : c;
            const unsigned v = ((64 - w) * endpoints[0][c] + w * endpoints[1][c] + 32) >> 6;
            pixels[i][channel] = static_cast<unsigned char>(v);
        }
    }
    return true;
}
#ifndef __METAL_VERSION__
}
#endif
#undef FX_BC7_SRC
#undef FX_BC7_DST
#endif
