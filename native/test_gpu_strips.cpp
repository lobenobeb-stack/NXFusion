#include "gpu_strip_plan.hpp"
#include "nvn_bc7.hpp"
#include <cassert>
#include <cstring>
#include <iostream>
#include <random>
#ifdef FUSION_COMPARE_BC7
extern "C" {
#include "bc_soft.h"
}
#endif

static int repair(uint32_t pf, const uint8_t* input, uint8_t* output, size_t pitch) {
    assert(pf == 152 && pitch == 16);
    std::memcpy(output, input, 16);
    return 0;
}

static void validate_blocks() {
    uint8_t input[64]{}, output[64]{};
    for (size_t i = 0; i < 64; ++i) input[i] = uint8_t(i + 1);
    uint32_t flags[] = {0, 9, 256, 8};
    assert(fusion_bc_validate(flags, 4, 8, 152, 16, input, output, repair));
    for (size_t i = 0; i < 64; ++i) assert(output[i] == (i >= 16 && i < 48 ? input[i] : 0));
    assert(!fusion_bc_validate(flags, 4, 8, 152, 16, input, output, nullptr));
    assert(!fusion_bc_validate(flags + 2, 1, 8, 130, 8, input, output, repair));
    flags[2] = UINT32_MAX;
    assert(!fusion_bc_validate(flags, 4, 8, 152, 16, input, output, repair));
    assert(!fusion_bc_validate(flags, 4, 8, 152, 16, input, output,
                               [](uint32_t, const uint8_t*, uint8_t*, size_t) { return -1; }));
}

static void strips() {
    size_t bytes = 7;
    assert(fusion_upload_size(&bytes, 64, 17, 4, 6));
    assert(bytes == 7 + 64 * 17 * 4 * 6);
    const size_t before = bytes;
    assert(!fusion_upload_size(&bytes, 16, 0, 1, 1));
    assert(!fusion_upload_size(&bytes, 64, 8, SIZE_MAX / 512, 2));
    assert(!fusion_upload_size(&bytes, SIZE_MAX - before + 1, 1, 1, 1));
    assert(bytes == before);
    assert(fusion_upload_size(&bytes, SIZE_MAX - before, 1, 1, 1) && bytes == SIZE_MAX);

    constexpr size_t mib = 1024 * 1024;
    const fx_input_level big{4096, 4096, 0, 16384};
    auto plan = fusion::gpu_strip_plan(16*mib, FX_BC3, &big, 1, 16*mib, 4*mib, 2*mib);
    assert(plan.chain.texture_bytes == 16*mib && plan.chain.peak_scratch == 36*mib);
    assert(plan.scratch.checked_total(4*mib, 2*mib) == 113 * 1024 * 36);
    assert(plan.strips[0].rows_per_strip == 113);
    auto split = plan.strips[0];
    assert(fusion_bc_windows(&split) == 2 && split.rows_per_strip == 56);
    fx_input_level chain[] = {{5, 7, 3, 24}, {2, 3, 51, 8}, {1, 1, 61, 8}};
    auto odd = fusion::gpu_strip_plan(69, FX_BC1, chain, 3, 96, 56, 32);
    assert(odd.strips[0].rows_per_strip == 1 && odd.scratch.checked_total(56, 32) == 56);
    for (int i = 0; i < 4; ++i) {
        try {
            fusion::gpu_strip_plan(i == 0 ? 68 : 69, FX_BC1, chain, 3, i == 1 ? 95 : 96,
                                   i == 2 ? 55 : 56, i == 3 ? 31 : 32);
            assert(false);
        } catch (const std::exception&) {}
    }
    FusionBCPlan p{};
    assert(fusion_bc_plan(&p, 256, 12, 8, 512, 1536, 1024, 3072, 1792, 1024));
    assert(fusion_bc_window_valid(p,256,12,1,512,1,1));
    assert(!fusion_bc_window_valid(p,256,12,3,512,1,1));
    assert(!fusion_bc_window_valid(p,256,12,1,SIZE_MAX,1,1));
    assert(!fusion_bc_window_valid(p,256,12,1,512,1,SIZE_MAX));
    assert(!fusion_bc_window_valid(p,256,12,1,512,3,0));
    assert(!fusion_bc_plan(&p, 0, 1, 8, 8, 8, 16, 16, 32, 32));
    assert(!fusion_bc_plan(&p, 4, 8, 8, SIZE_MAX, SIZE_MAX, 16, 32, 64, 32));
    assert(!fusion_bc_plan(&p, 4, 8, 8, 8, 16, SIZE_MAX, SIZE_MAX, 64, 32));
    assert(!fusion_bc_plan(&p, 8193, 1, 8, 8, 8, 16, 16, 32, 32));
    std::mt19937 rng(4242);
    for (size_t k = 0; k < 100000; ++k) {
        const uint32_t w = 1 + (rng() % 8192), h = 1 + (rng() % 8192);
        const size_t x = (w + 3) / 4, y = (h + 3) / 4, b = k % 2 ? 8 : 16;
        const size_t sp = x * b + rng() % 33, dp = x * 16 + rng() % 33;
        const size_t src = (y - 1) * sp + x * b, dst = (y - 1) * dp + x * 16;
        const size_t limit = rng() % (4 * mib), buffer = rng() % (2 * mib);
        const size_t expected = std::min({y, limit / (x * (b + 20)), buffer / (16 * x)});
        assert(bool(fusion_bc_plan(&p, w, h, b, sp, src, dp, dst, limit, buffer)) == bool(expected));
        if (!expected) continue;
        assert(p.rows_per_strip == expected && p.input_row == x*b && p.output_row == x*16);
        const auto slots = fusion_bc_windows(&p);
        assert(p.rows_per_strip && p.rows_per_strip * slots <= expected);
        if (slots == 2) {
            assert((p.rows_per_strip * x * sizeof(uint32_t)) % 256 == 0);
            assert((p.rows_per_strip * p.input_row) % 256 == 0);
            assert((p.rows_per_strip * p.output_row) % 256 == 0);
        }
        size_t first = 0;
        while (first < y) {
            const size_t rows = fusion_bc_rows(p, first);
            assert(rows && rows <= expected && (first + rows - 1)*dp + p.output_row <= dst);
            first += rows;
        }
        assert(first == y && !fusion_bc_rows(p, y));
        assert(!fusion_bc_plan(&p, w, h, b, sp, src - 1, dp, dst, limit, buffer));
        assert(!fusion_bc_plan(&p, w, h, b, sp, src, dp, dst - 1, limit, buffer));
    }
}

static void bc7() {
    uint8_t block[16]{};
    fusion::Block pixels{};
    assert(!fusion::bc7_single_subset(block, pixels.data()));
    for (unsigned mode = 4; mode <= 6; ++mode) {
        block[0] = uint8_t(1u << mode);
        assert(fusion::bc7_single_subset(block, pixels.data()));
        for (auto px : pixels) assert(px == fusion::Pixel{});
    }
    std::mt19937 rng(77);
    for (unsigned mode = 0; mode < 8; ++mode) {
        for (int i = 0; i < 4096; ++i) {
            for (auto& byte : block) byte = uint8_t(rng());
            block[0] = uint8_t((block[0] & (0xffu << (mode + 1))) | (1u << mode));
            bool decoded = fusion::bc7_single_subset(block, pixels.data());
            assert(decoded == (mode >= 4 && mode <= 6));
#ifdef FUSION_COMPARE_BC7
            if (decoded) {
                uint8_t ref[64];
                assert(bc_soft_block(152, block, ref, 16) == 0);
                assert(std::memcmp(ref, pixels.data(), sizeof(ref)) == 0);
            } else {
                uint8_t ref[16], out[16];
                uint32_t flag = 256;
                assert(bc_soft_decode(152, block, 16, 4, 4, ref, 16) == 0);
                assert(fusion_bc_validate(&flag, 1, 8, 152, 16, block, out, bc_soft_out_block));
                assert(std::memcmp(ref, out, sizeof(ref)) == 0);
            }
#endif
        }
    }
}
int main() {
    strips();
    validate_blocks();
    bc7();
    std::cout << "100000 strip layouts and 32768 BC7 routing cases passed\n";
#ifdef FUSION_COMPARE_BC7
    std::cout << "Compared 12288 BC7 decodes and 20480 CPU repairs with the pinned renderer\n";
#endif
}
