#ifndef FUSION_GOB_ROW_H
#define FUSION_GOB_ROW_H
#include <stdint.h>
#include <string.h>
/* Four 16-byte segments per GOB. Unaligned loads/stores via memcpy.
 * No change to layout or clipped edges. Source and destination disjoint. */
static inline void fusion_gob_row(uint8_t *bl, uint8_t *lin, uint32_t bytes,
                                  uint64_t block, const uint16_t x[4], int to_linear) {
    uint32_t groups = bytes / 64, remain = bytes % 64;
    uint8_t *b, *l;
    if (to_linear) {
        for (uint32_t i = 0; i < groups; ++i) {
            b=bl+(uint64_t)i*block; l=lin+(size_t)i*64;
            memcpy(l, b+x[0],16); memcpy(l+16,b+x[1],16);
            memcpy(l+32,b+x[2],16); memcpy(l+48,b+x[3],16);
        }
        if (!remain) return;
        b=bl+(uint64_t)groups*block; l=lin+(size_t)groups*64;
        for (uint32_t j = 0; j < remain/16; ++j) memcpy(l+j*16,b+x[j],16);
        if (remain%16) memcpy(l+(remain/16)*16,b+x[remain/16],remain%16);
    } else {
        for (uint32_t i = 0; i < groups; ++i) {
            b=bl+(uint64_t)i*block; l=lin+(size_t)i*64;
            memcpy(b+x[0],l,16); memcpy(b+x[1],l+16,16);
            memcpy(b+x[2],l+32,16); memcpy(b+x[3],l+48,16);
        }
        if (!remain) return;
        b=bl+(uint64_t)groups*block; l=lin+(size_t)groups*64;
        for (uint32_t j = 0; j < remain/16; ++j) memcpy(b+x[j],l+j*16,16);
        if (remain%16) memcpy(b+x[remain/16],l+(remain/16)*16,remain%16);
    }
}
/* A validated GOB contains up to eight output rows. Visit each tile once,
 * including all visible rows, before stepping to the next (often distant)
 * column. No scratch and no speculative reads of clipped columns. */
static inline void fusion_gob_unpack(const uint8_t *src, uint8_t *dst, uint32_t bytes,
                                     size_t pitch, uint64_t stride, uint32_t rows,
                                     const uint16_t x[4], const uint16_t y[8]) {
    const uint32_t full = bytes / 64;
    for (uint32_t col = 0; col < full; ++col) {
        const uint8_t *tile = src + (uint64_t)col * stride;
        for (uint32_t r = 0; r < rows; ++r) {
            const uint8_t *s = tile + y[r];
            uint8_t *d = dst + r * pitch + col * 64;
            memcpy(d, s + x[0], 16);
            memcpy(d + 16, s + x[1], 16);
            memcpy(d + 32, s + x[2], 16);
            memcpy(d + 48, s + x[3], 16);
        }
    }
    const uint32_t tail = bytes % 64;
    if (!tail) return;
    for (uint32_t r = 0; r < rows; ++r) {
        const uint8_t *s = src + (uint64_t)full * stride + y[r];
        uint8_t *d = dst + r * pitch + full * 64;
        for (uint32_t i = 0; i < tail / 16; ++i) memcpy(d + i*16, s + x[i], 16);
        if (tail % 16) memcpy(d + (tail/16)*16, s + x[tail/16], tail % 16);
    }
}
#endif
