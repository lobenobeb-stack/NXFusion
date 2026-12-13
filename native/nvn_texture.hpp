#pragma once
#include "fusion_gob_row.h"
#include "runtime_texture.h"
#include "texture_chain.hpp"

namespace fusion {
// A resolved 2D slice. The caller supplies each mip's actual placement,
// padded width in 64-byte GOBs, and block height in GOBs.
enum class GobOrder { nvn, nvn2 };
struct TiledMip {
    uint32_t width, height;
    size_t offset, gobs_per_row;
    uint32_t block_height;
};
struct LinearBC {
    std::vector<uint8_t> bytes;
    std::vector<fx_input_level> levels;
};

inline constexpr uint16_t tile_x[2][4] = {{0,32,256,288}, {0,64,256,320}};
inline constexpr uint16_t tile_y[2][8] = {{0,16,64,80,128,144,192,208}, {0,16,32,48,128,144,160,176}};
struct NVNLayout {
    BC bc;
    size_t bytes;
    std::array<fx_input_level, 14> levels{};
};
inline NVNLayout validate_nvn(size_t size, GobOrder order, fx_format format,
                              const TiledMip* levels, size_t count) {
    if (!levels || !count || count > 14 ||
        (order != GobOrder::nvn && order != GobOrder::nvn2))
        throw std::invalid_argument("invalid NVN mip descriptors");
    BC bc;
    switch (format) {
        case FX_BC1: bc = BC::bc1; break;
        case FX_BC2: bc = BC::bc2; break;
        case FX_BC3: bc = BC::bc3; break;
        case FX_BC4: bc = BC::bc4; break;
        case FX_BC5: bc = BC::bc5; break;
        default: throw std::invalid_argument("unsupported tiled BC format");
    }
    const auto chain = plan_mips(levels[0].width, levels[0].height, bc, static_cast<uint32_t>(count), SIZE_MAX);
    NVNLayout result{bc, chain.source_bytes, {}};
    size_t end = 0;
    for (size_t i = 0; i < count; ++i) {
        const auto& m = chain.levels[i];
        const auto& in = levels[i];
        const auto block = in.block_height;
        const auto pitch = size_t((m.width + 3) / 4) * block_bytes(bc);
        if (in.width != m.width || in.height != m.height || !block || block > 32 ||
            (block & (block - 1)) || in.gobs_per_row < (pitch + 63) / 64 ||
            in.offset < end || in.offset > size)
            throw std::invalid_argument("invalid NVN geometry or overlapping mip");
        const size_t rows = (m.height + 3) / 4;
        const size_t group_rows = (rows + 8 * block - 1) / (8 * block);
        const size_t column_bytes = group_rows * block * 512;
        if (in.gobs_per_row > (size - in.offset) / column_bytes)
            throw std::invalid_argument("truncated NVN tile storage");
        end = in.offset + in.gobs_per_row * column_bytes;
        result.levels[i] = {m.width, m.height, m.source_offset, pitch};
    }
    return result;
}

inline LinearBC unpack_nvn(const uint8_t* source, size_t size, GobOrder order, fx_format format,
                           const TiledMip* levels, size_t count, size_t budget) {
    if (!source) throw std::invalid_argument("missing NVN source");
    const auto plan = validate_nvn(size, order, format, levels, count);
    if (plan.bytes > budget) throw std::length_error("NVN linear staging exceeds budget");
    LinearBC result;
    result.levels.assign(plan.levels.begin(), plan.levels.begin()+count);
    result.bytes.resize(plan.bytes);
    const auto layout_index = order == GobOrder::nvn2 ? 1 : 0;
    for (size_t i = 0; i < count; ++i) {
        const auto& in = levels[i];
        const auto& out = result.levels[i];
        const size_t stride = 512 * in.block_height;
        const size_t rows = (in.height + 3) / 4;
        for (size_t row = 0; row < rows; row += 8) {
            const auto gob = row / 8;
            const auto group = gob / in.block_height;
            const auto offset = in.offset + group * in.gobs_per_row * stride +
                                (gob % in.block_height) * 512;
            fusion_gob_unpack(source + offset, result.bytes.data() + out.offset + row * out.row_pitch,
                              static_cast<uint32_t>(out.row_pitch), out.row_pitch, stride,
                              static_cast<uint32_t>(std::min<size_t>(8, rows - row)),
                              tile_x[layout_index], tile_y[layout_index]);
        }
    }
    return result;
}
}
