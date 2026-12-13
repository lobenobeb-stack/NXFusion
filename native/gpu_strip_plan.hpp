#pragma once
#include "bc_strip.h"
#include "gpu_texture_plan.hpp"
#include "metal_scratch093.hpp"

namespace fusion {
struct GpuStripPlan {
    GpuPlan chain;
    std::vector<FusionBCPlan> strips;
    MetalScratch093 scratch;
};

// Validate every source span and the entire final texture before allocating.
// One scratch set serves all mips, including odd-sized tails and padded rows.
inline GpuStripPlan gpu_strip_plan(size_t size, fx_format format, const fx_input_level* levels,
                                   size_t count, size_t output_budget, size_t scratch_budget,
                                   size_t max_buffer) {
    GpuStripPlan result;
    result.chain = gpu_plan(size, format, levels, count, output_budget, SIZE_MAX);
    for (const auto& m : result.chain.levels) {
        FusionBCPlan strip{};
        if (!fusion_bc_plan(&strip, m.w, m.h, format == FX_BC1 ? 8 : 16,
                            m.source_pitch, size - m.source_offset, m.astc_bytes / m.rows, m.astc_bytes,
                            scratch_budget, max_buffer))
            throw std::length_error("BC strip exceeds device or staging budget");
        const auto rows = strip.rows_per_strip;
        result.scratch.include(rows * strip.input_row, rows * strip.output_row,
                               rows * strip.columns * sizeof(uint32_t));
        result.strips.push_back(strip);
    }
    result.scratch.checked_total(scratch_budget, max_buffer);
    return result;
}
}
