#include "nvn_stream.hpp"
#include <cassert>
#include <iostream>
#include <random>
using namespace fusion;

// Independent byte-address oracle, not the row segment tables in unpack_nvn.
static size_t address(size_t x, size_t y, size_t width, unsigned bh, bool nvn2) {
    const auto tile = ((y / (8 * bh)) * width + x / 64) * bh + (y / 8) % bh;
    const auto within = nvn2 ? (y & 4)*32 + (x & 16)*4 + (y & 3)*16
                             : (y & 6)*32 + (x & 16)*2 + (y & 1)*16;
    return tile * 512 + (x & 32)*8 + within + (x & 15);
}

int main() {
    std::mt19937 rng(102);
    for (auto order : {GobOrder::nvn, GobOrder::nvn2}) {
        for (auto fmt : {FX_BC1, FX_BC2, FX_BC3, FX_BC4, FX_BC5}) {
            for (unsigned bh = 1; bh <= 32; bh *= 2) {
                std::vector<uint8_t> tiled, expected;
                TiledMip levels[6]{};
                const size_t block = fmt == FX_BC1 || fmt == FX_BC4 ? 8 : 16;
                for (unsigned i = 0; i < 6; ++i) {
                    const uint32_t w = 133 >> i, h = 1033 >> i;
                    const size_t pitch = ((w+3)/4) * block, rows = (h+3)/4;
                    const size_t columns = (pitch+63)/64 + i%3, offset = tiled.size() + 17;
                    const unsigned height = std::max(1u, bh >> i);
                    levels[i] = {w, h, offset, columns, height};
                    tiled.resize(offset + ((rows + 8*height-1)/(8*height))*columns*height*512, 0xfa);
                    for (size_t y = 0; y < rows; ++y) {
                        for (size_t x = 0; x < pitch; ++x) {
                            expected.push_back(uint8_t(rng()));
                            tiled.at(offset + address(x, y, columns, height, order == GobOrder::nvn2)) = expected.back();
                        }
                    }
                }
                const auto data = unpack_nvn(tiled.data(), tiled.size(), order, fmt, levels, 6, expected.size());
                assert(data.bytes == expected && data.levels.size() == 6);
                const auto bc = validate_nvn(tiled.size(), order, fmt, levels, 6).bc;
                const auto decoded = decode_mips(expected, 133, 1033, bc, 6, SIZE_MAX);
                for (bool compressed : {true, false}) {
                    std::vector<uint8_t> reference;
                    const size_t bpp = nvn_channels(bc);
                    if (compressed) reference = expected;
                    else for (size_t k=0; k<decoded.size(); k+=4)
                        reference.insert(reference.end(), decoded.data()+k, decoded.data()+k+bpp);
                    const size_t min_bytes = compressed ? 34*block : 133*4*bpp;
                    for (size_t budget : {min_bytes, min_bytes*3+1, min_bytes*8}) {
                        const NVNStream plan(tiled.size(),order,fmt,levels,6,compressed,reference.size(),budget);
                        assert(plan.scratch_bytes() <= budget);
                        size_t copied = 0;
                        plan.upload(tiled.data(), tiled.size(), [&](size_t mip, size_t y, size_t w, size_t h,
                                                                    const uint8_t* bytes, size_t pitch) {
                            assert(mip<6 && y%4==0 && w==levels[mip].width && h>0 && h<=32);
                            assert(y+h<=levels[mip].height);
                            const size_t n = pitch*(compressed ? (h+3)/4 : h);
                            assert(n<=plan.scratch_bytes() && n<=reference.size()-copied);
                            assert(!std::memcmp(bytes, reference.data()+copied, n));
                            copied += n;
                        });
                        assert(copied == reference.size());
                    }
                    for (unsigned bad=0; bad<3; ++bad) {
                        try {
                            NVNStream plan(tiled.size(),order,fmt,levels,6,compressed,
                                           reference.size()-(bad==0),min_bytes-(bad==1));
                            plan.upload(tiled.data(),tiled.size()-1,[](auto...){assert(false);});
                            assert(false);
                        } catch (const std::logic_error&) {}
                    }
                }
                for (unsigned fail = 0; fail < 7; ++fail) {
                    auto saved = levels[5];
                    if (fail == 0) levels[5].offset = levels[4].offset;
                    if (fail == 1) levels[5].block_height = 3;
                    if (fail == 2) levels[5].gobs_per_row = SIZE_MAX;
                    if (fail == 3) levels[5].gobs_per_row = 0;
                    if (fail == 4) ++levels[5].width;
                    try {
                        unpack_nvn(tiled.data(), tiled.size() - (fail == 5), order, fmt, levels, 6,
                                   expected.size() - (fail == 6));
                        assert(false);
                    } catch (const std::logic_error&) {}
                    levels[5] = saved;
                }
            }
        }
    }
    std::cout << "60 tiled BC mip chains (360 levels), 420 descriptor rejections passed\n";
}
