/* NXFusion: use the ELF SysV hash nchain count, not adjacent-table layout. */
#ifndef FUSION_SYMCOUNT_H
#define FUSION_SYMCOUNT_H
#include <stdint.h>
#include <stddef.h>
#include <limits.h>
static inline int fusion_range(uint64_t off, uint64_t n, uint64_t span) {
    return off <= span && n <= span-off;
}
static inline uint32_t fusion_le32(const uint8_t *p) {
    return (uint32_t)p[0] | (uint32_t)p[1]<<8 | (uint32_t)p[2]<<16 | (uint32_t)p[3]<<24;
}
/* Return 0 for malformed metadata; prefer an explicit symbol count. The
 * legacy fallback is retained for modules without a SysV hash. */
static inline int fusion_symcount(const uint8_t *image, uint64_t span,
                                 uint64_t sym, uint64_t str, int has_hash,
                                 uint64_t hash, unsigned *out) {
    uint64_t count;
    if (!image || !out || !fusion_range(sym, 24, span) || !fusion_range(str, 1, span)) return 0;
    if (has_hash) {
        if (!fusion_range(hash, 8, span)) return 0;
        uint64_t buckets = fusion_le32(image+hash);
        count = fusion_le32(image+hash+4);
        if (!buckets || !count || !fusion_range(hash, 8+4*(buckets+count), span)) return 0;
    } else {
        if (str < sym) return 0;
        count = (str-sym)/24;
    }
    /* Hash table allocation doubles the count then rounds to a power of two. */
    if (!count || count > UINT_MAX/4 || !fusion_range(sym, count*24, span)) return 0;
    *out = (unsigned)count;
    return 1;
}
#endif
