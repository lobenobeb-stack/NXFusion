#pragma once
#include <algorithm>
#include <cstdint>
#include <stdexcept>
#include <vector>

namespace fusion {
// Contiguous, linear, slice-major input only. Do not infer guest tiling or row padding.
enum class LinearFormat { rgba8, astc4, bc6Unsigned, bc6Signed, bc7, depth32 };
struct LinearImage {
    LinearFormat format;
    uint32_t width, height, levels, slices;
    bool cube, srgb;
};
struct LinearLevel {
    uint32_t width, height, slice, mip;
    size_t offset, row, bytes;
};
inline std::vector<LinearLevel> linear_plan(LinearImage image, size_t length, size_t budget) {
    using F = LinearFormat;
    if (!image.width || !image.height || image.width > 8192 || image.height > 8192 ||
        !image.levels || image.levels > 14 || !image.slices || image.slices > 256 ||
        (image.cube && (image.slices != 6 || image.width != image.height)))
        throw std::invalid_argument("invalid image shape");
    bool compressed = false;
    switch (image.format) {
        case F::bc6Signed: case F::bc6Unsigned: case F::depth32:
            if (image.srgb) throw std::invalid_argument("no sRGB representation");
            compressed = image.format != F::depth32;
            break;
        case F::astc4: case F::bc7: compressed = true; break;
        case F::rgba8: break;
        default: throw std::invalid_argument("unrecognized pixel format");
    }
    size_t used = 0;
    std::vector<LinearLevel> plan;
    for (uint32_t slice = 0; slice < image.slices; ++slice) {
        uint32_t w = image.width, h = image.height;
        for (uint32_t mip = 0; mip < image.levels; ++mip) {
            const size_t row = compressed ? ((w + 3) / 4) * 16 : w * 4;
            const size_t bytes = row * (compressed ? (h + 3) / 4 : h);
            if (bytes > length - used) throw std::invalid_argument("truncated texture");
            if (bytes > budget - used) throw std::length_error("texture budget exceeded");
            plan.push_back({w,h,slice,mip,used,row,bytes});
            used += bytes;
            if (w == 1 && h == 1 && mip + 1 < image.levels)
                throw std::invalid_argument("too many mip levels");
            w = std::max(1u, w/2); h = std::max(1u, h/2);
        }
    }
    if (used != length) throw std::invalid_argument("unexpected trailing bytes");
    return plan;
}
}
