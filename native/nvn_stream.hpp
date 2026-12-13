#pragma once
#include "nvn_texture.hpp"
#include "texture_channels084.hpp"

#if defined(__x86_64__) || defined(_M_X64)
#include <tmmintrin.h>
#if defined(_MSC_VER)
#include <intrin.h>
#endif
#endif

namespace fusion {
#if defined(__x86_64__) || defined(_M_X64)
// Color selectors pack one row into each byte. Turn it into RGB shuffles,
// clearing the alpha bytes for the independently interpolated BC3 channel.
struct BC3Shuffle { uint8_t row[256][16]; };
inline constexpr auto bc3_shuffle = [] {
    BC3Shuffle table{};
    for (unsigned code=0; code<256; ++code)
        for (unsigned c=0; c<16; ++c)
            table.row[code][c] = (c%4 == 3) ? 0x80 : uint8_t(((code >> (2*(c/4))) & 3)*4 + c%4);
    return table;
}();

inline bool bc3_has_ssse3() noexcept {
#if defined(_MSC_VER)
    static const bool supported = [] {
        int regs[4]{};
        __cpuid(regs, 1);
        return (regs[2] & (1 << 9)) != 0;
    }();
    return supported;
#else
    return __builtin_cpu_supports("ssse3");
#endif
}

#if defined(__clang__) || defined(__GNUC__)
__attribute__((target("ssse3")))
#endif
inline void bc3_rows_ssse3(const uint8_t* src, uint8_t* dst, size_t pitch) noexcept {
    static_assert(sizeof(Pixel)==4);
    const auto block = _mm_loadu_si128(reinterpret_cast<const __m128i*>(src));
    // The weighted sums fit in 11 bits. For n <= 1785 and d in {3,5,7},
    // high16(n * ceil(65536/d)) is exactly floor(n/d).
    const auto endpoints = _mm_shuffle_epi8(block, _mm_set1_epi16(0x0100));
    const bool seven = src[0] > src[1];
    const auto weights = seven ? _mm_setr_epi8(7,0,0,7,6,1,5,2,4,3,3,4,2,5,1,6)
                               : _mm_setr_epi8(5,0,0,5,4,1,3,2,2,3,1,4,0,0,0,0);
    auto values = _mm_mulhi_epu16(_mm_maddubs_epi16(endpoints, weights),
                                   _mm_set1_epi16(seven ? 9363 : 13108));
    if (!seven) values = _mm_insert_epi16(values, 255, 7);
    const auto alpha_table = _mm_packus_epi16(values, values);

    const Pixel colors[2] = {rgb565(uint16_t(le(src+8,2))), rgb565(uint16_t(le(src+10,2)))};
    const auto pair = _mm_loadl_epi64(reinterpret_cast<const __m128i*>(colors));
    const auto channels = _mm_shuffle_epi8(pair, _mm_setr_epi8(0,4,1,5,2,6,3,7,0,4,1,5,2,6,3,7));
    // Interpolate the two RGB565 endpoints with weights 2:1 and 1:2.
    const auto blend = _mm_maddubs_epi16(channels, _mm_setr_epi8(2,1,2,1,2,1,2,1,1,2,1,2,1,2,1,2));
    const auto middle = _mm_mulhi_epu16(blend, _mm_set1_epi16(21846));
    const auto rgb = _mm_unpacklo_epi64(pair, _mm_packus_epi16(middle,middle));

    // Each 24-bit group has eight 3-bit selectors. Gather adjacent byte
    // pairs, shift each selector to bits 13..15, then narrow to byte indices.
    const auto lo = _mm_setr_epi8(2,3,2,3,2,3,3,4,3,4,3,4,4,5,4,5);
    const auto hi = _mm_add_epi8(lo,_mm_set1_epi8(3));
    const auto scale = _mm_setr_epi16(8192,1024,128,4096,512,64,2048,256);
    const auto first = _mm_srli_epi16(_mm_mullo_epi16(_mm_shuffle_epi8(block,lo),scale),13);
    const auto last = _mm_srli_epi16(_mm_mullo_epi16(_mm_shuffle_epi8(block,hi),scale),13);
    const auto alpha = _mm_shuffle_epi8(alpha_table, _mm_packus_epi16(first,last));
    auto scatter = _mm_setr_epi8(-1,-1,-1,0,-1,-1,-1,1,-1,-1,-1,2,-1,-1,-1,3);
    for (size_t row=0; row<4; ++row) {
        const auto mask = _mm_loadu_si128(reinterpret_cast<const __m128i*>(bc3_shuffle.row[src[12+row]]));
        const auto pixels = _mm_or_si128(_mm_shuffle_epi8(rgb,mask),_mm_shuffle_epi8(alpha,scatter));
        _mm_storeu_si128(reinterpret_cast<__m128i*>(dst+pitch*row),pixels);
        scatter = _mm_add_epi8(scatter,_mm_setr_epi8(0,0,0,4,0,0,0,4,0,0,0,4,0,0,0,4));
    }
}
#endif

// Decoded RGB and alpha selectors are independent. Assemble complete BC3
// blocks straight into the destination rows without two 16-pixel temporaries.
inline void bc3_rows_scalar(const uint8_t* src, uint8_t* dst, size_t pitch) noexcept {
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

inline void bc3_rows(const uint8_t* src, uint8_t* dst, size_t pitch) noexcept {
#if defined(__x86_64__) || defined(_M_X64)
    if (bc3_has_ssse3()) {
        bc3_rows_ssse3(src, dst, pitch);
        return;
    }
#endif
    bc3_rows_scalar(src, dst, pitch);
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
