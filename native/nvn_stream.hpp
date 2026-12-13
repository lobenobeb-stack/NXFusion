#pragma once
#include "nvn_texture.hpp"
#include "texture_channels084.hpp"

namespace fusion {
// Decoded RGB and alpha selectors are independent. Assemble complete BC3
// blocks straight into the destination rows without two 16-pixel temporaries.
inline void bc3_rows(const uint8_t* src, uint8_t* dst, size_t pitch) noexcept {
    uint8_t alpha_table[8];
    palette084(src, alpha_table);
    const auto alpha_bits = selectors084(src);
    const auto colors_bits = uint32_t(le(src + 12, 4));
    const Pixel a = rgb565(uint16_t(le(src + 8, 2)));
    const Pixel b = rgb565(uint16_t(le(src + 10, 2)));
    Pixel palette[4] = {a, b, {}, {}};
    for (size_t i=0; i<3; ++i) {
        palette[2][i] = uint8_t((2*a[i]+b[i])/3);
        palette[3][i] = uint8_t((a[i]+2*b[i])/3);
    }
    for (size_t row=0; row<4; ++row) {
        auto* line = dst + pitch*row;
        for (size_t col=0; col<4; ++col) {
            const size_t i = 4*row+col;
            auto pixel = palette[(colors_bits >> (2*i)) & 3];
            pixel[3] = alpha_table[(alpha_bits >> (3*i)) & 7];
            std::memcpy(line+4*col, pixel.data(), 4);
        }
    }
}

inline size_t nvn_channels(BC bc) {
    return bc == BC::bc4 ? 1 : bc == BC::bc5 ? 2 : 4;
}

// The plan is built once, including a copy of the validated tile descriptors.
// The consumer must finish each synchronous upload before the next strip.
class NVNStream {
    std::array<TiledMip, 14> mips{};
    size_t count, span;
    size_t bytes = 0;
    BC bc;
    bool compressed;
    bool second;
public:
    NVNStream(size_t size, GobOrder order, fx_format format, const TiledMip* levels, size_t n,
              bool native, size_t output_budget, size_t scratch_budget)
        : count(n), span(size), compressed(native), second(order == GobOrder::nvn2) {
        const auto plan = validate_nvn(size, order, format, levels, count);
        bc = plan.bc;
        size_t total = 0;
        for (size_t i=0; i<count; ++i) {
            mips[i] = levels[i];
            const auto& m = mips[i];
            const size_t pitch = compressed ? plan.levels[i].row_pitch : m.width * nvn_channels(bc);
            const size_t rows = compressed ? (m.height+3)/4 : m.height;
            const size_t quantum = compressed ? 1 : 4;
            if (pitch*rows > output_budget-total)
                throw std::length_error("NVN output exceeds budget");
            total += pitch*rows;
            const size_t cap = std::min(8*quantum, scratch_budget/pitch);
            if (cap < std::min(rows, quantum))
                throw std::length_error("NVN staging cannot hold one block row");
            bytes = std::max(bytes, std::min(rows, cap)*pitch);
        }
    }

    size_t scratch_bytes() const { return bytes; }

    template<class Sink>
    void upload(const uint8_t* data, size_t size, Sink&& sink) const {
        if (!data || size < span) throw std::invalid_argument("missing NVN source");
        std::vector<uint8_t> buffer(bytes);
        const auto& x = tile_x[second];
        const auto& y = tile_y[second];
        const auto step = block_bytes(bc);
        const auto channels = nvn_channels(bc);
        for (size_t level=0; level<count; ++level) {
            const auto& m = mips[level];
            const size_t stride = 512*m.block_height;
            const size_t blocks = (m.width+3)/4;
            const size_t pitch = compressed ? blocks*step : m.width*channels;
            const size_t capacity = std::max<size_t>(1, bytes/pitch/(compressed ? 1 : 4));
            for (size_t row=0; row*4<m.height;) {
                const size_t gob = row/8;
                const size_t start = gob/m.block_height * m.gobs_per_row * stride +
                                     gob%m.block_height * 512;
                const auto* tile = data + m.offset + start;
                const size_t rows = std::min({capacity, 8-row%8, (m.height+3)/4-row});
                const size_t height = std::min(rows*4, m.height-row*4);
                if (compressed) {
                    fusion_gob_unpack(tile, buffer.data(), uint32_t(pitch), pitch, stride,
                                      uint32_t(rows), x, y+row%8);
                } else {
                    for (size_t j=0; j<rows; ++j) {
                        const auto* line = tile+y[row%8+j];
                        for (size_t col=0; col<blocks; ++col) {
                            const size_t byte = col*step;
                            const auto* src = line + (byte/64)*stride + x[(byte/16)%4] + byte%16;
                            auto* dst = buffer.data() + 4*(j*pitch+col*channels);
                            const size_t w = std::min<size_t>(4, m.width-col*4);
                            const size_t h = std::min<size_t>(4, height-j*4);
                            if (channels != 4) {
                                decode_channels084(src, bc, dst, pitch, w, h);
                            } else if (bc == BC::bc3 && w == 4 && h == 4) {
                                bc3_rows(src, dst, pitch);
                            } else {
                                const auto block = decode_block(src, bc);
                                for (size_t k=0; k<h; ++k)
                                    std::memcpy(dst+k*pitch, block.data()+4*k, w*4);
                            }
                        }
                    }
                }
                sink(level, row*4, m.width, height, buffer.data(), pitch);
                row += rows;
            }
        }
    }
};
}
