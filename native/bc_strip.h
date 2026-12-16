#ifndef FUSION_BC_STRIP_H
#define FUSION_BC_STRIP_H
// Shared by the Objective-C++ bridge and the pinned renderer's Objective-C entry point.
#include <stdint.h>
#include <stddef.h>
#include <string.h>

typedef struct {
    size_t columns, rows, rows_per_strip;
    size_t input_row, output_row;
} FusionBCPlan;

// Accumulate a pitched 3D level, including all array slices. Leave the
// previous total untouched when any factor or the final sum overflows.
static inline int fusion_upload_size(size_t *total, size_t pitch, size_t rows,
                                     size_t depth, size_t layers) {
    if (!total || !pitch || !rows || !depth || !layers ||
        pitch > (SIZE_MAX - *total) / layers / depth / rows) return 0;
    *total += pitch * rows * depth * layers;
    return 1;
}

static inline int fusion_bc_span(size_t pitch, size_t row, size_t rows, size_t available) {
    return rows && pitch >= row && available >= row &&
           (rows == 1 || pitch <= (available - row) / (rows - 1));
}

static inline int fusion_bc_plan(FusionBCPlan *p, uint32_t w, uint32_t h, size_t block_bytes,
                                 size_t src_pitch, size_t src_size, size_t dst_pitch, size_t dst_size,
                                 size_t budget, size_t max_buffer) {
    if (!p || !w || !h || w > 8192 || h > 8192 || (block_bytes != 8 && block_bytes != 16)) return 0;
    const size_t x = (w + 3) / 4, y = (h + 3) / 4;
    const size_t in = x * block_bytes, out = x * 16;
    if (!fusion_bc_span(src_pitch, in, y, src_size) || !fusion_bc_span(dst_pitch, out, y, dst_size)) return 0;
    size_t rows = budget / (in + out + x * sizeof(uint32_t));
    // The ASTC output is always the largest of the three bindings.
    if (rows > max_buffer / out) rows = max_buffer / out;
    if (rows > y) rows = y;
    if (!rows) return 0;
    const FusionBCPlan result = {x, y, rows, in, out};
    *p = result;
    return 1;
}

static inline size_t fusion_bc_rows(FusionBCPlan p, size_t first) {
    if (first >= p.rows) return 0;
    return p.rows - first < p.rows_per_strip ? p.rows - first : p.rows_per_strip;
}

// Recheck the shape at submission. A mismatched format or wrapping pitch
// must never reach CPU pointer arithmetic or Metal buffer offset calculations.
static inline int fusion_bc_window_valid(FusionBCPlan p, uint32_t w, uint32_t h,
        uint32_t fmt, size_t pitch, size_t first, size_t start) {
    if (!w || !h || w > 8192 || h > 8192 ||
        (fmt != 1 && fmt != 2 && fmt != 3 && fmt != 7)) return 0;
    if (p.columns != (w+3)/4 || p.rows != (h+3)/4 ||
        !p.rows_per_strip || p.rows_per_strip > p.rows ||
        p.input_row != p.columns*(fmt == 1 ? 8 : 16) ||
        p.output_row != p.columns*16 || first >= p.rows) return 0;
    if (start && (start != p.rows_per_strip || (start*p.columns)%64)) return 0;
    return fusion_bc_span(pitch, p.input_row, p.rows, SIZE_MAX);
}

// Split a large transfer into disjoint windows within the original scratch
// budget. All second bindings, including the four-byte flags, start at a
// 256-byte boundary. Keep small or tightly budgeted transfers single-buffered.
static inline unsigned fusion_bc_windows(FusionBCPlan *p) {
    if (!p || !p->columns || !p->rows_per_strip || p->rows <= p->rows_per_strip) return 1;
    size_t rows = p->rows_per_strip / 2;
    while (rows && (rows * p->columns) % 64) --rows;
    if (!rows || rows < p->rows_per_strip / 3) return 1;
    p->rows_per_strip = rows;
    return 2;
}

// 256 is the BC7 kernel's explicit request for a CPU block. Unwritten flags
// (UINT32_MAX) and impossible values instead invalidate the entire submission.
typedef int (*FusionBCRepair)(uint32_t, const uint8_t *, uint8_t *, size_t);
static inline int fusion_bc_validate(const uint32_t *flags, size_t blocks, uint32_t limit,
                                     uint32_t pf, size_t block_bytes, const uint8_t *input,
                                     uint8_t *output, FusionBCRepair repair) {
    if (!flags || !blocks || limit > 255) return 0;
    if (repair && (!input || !output || (block_bytes != 8 && block_bytes != 16))) return 0;
    for (size_t i = 0; i < blocks; ++i) {
        if (flags[i] <= limit) continue;
        if (!repair || flags[i] > 256 || (flags[i] == 256 && pf != 152)) return 0;
        if (repair(pf, input + i * block_bytes, output + i * 16, 16) != 0) return 0;
    }
    return 1;
}
#endif
