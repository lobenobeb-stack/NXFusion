#include <cstring>
#include "FusionMobileCore.h"
#include "guest_kernel.hpp"
#include "runtime_texture.h"

extern "C" uint32_t nxfusion_mobile_core_test(void) {
    uint32_t passed = 0;
    FusionKernel kernel;
    uint64_t write = 0, read = 0, index = 999;
    if (kernel.create(write, read) == 0) {
        uint8_t memory[4]{};
        for (unsigned i = 0; i < 4; ++i) memory[i] = uint8_t(read >> (8 * i));
        if (kernel.poll(memory, 4, 0, 1, index) == kernel.timed_out &&
            kernel.signal(uint32_t(write)) == 0 &&
            kernel.poll(memory, 4, 0, 1, index) == 0 && index == 0 &&
            kernel.clear(uint32_t(read)) == 0 &&
            kernel.poll(memory, 4, 0, 1, index) == kernel.timed_out &&
            kernel.close(uint32_t(write)) == 0 && kernel.close(uint32_t(read)) == 0)
            passed |= 1;
    }
    const uint8_t red[8] = {0, 248, 0, 0, 0, 0, 0, 0};
    fx_input_level level{4, 4, 0, 8};
    fx_policy policy{1024, 1024, 0, 0, 0, 0};
    fx_texture* texture = nullptr;
    if (fx_texture_prepare(red, sizeof red, FX_BC1, &level, 1, &policy, &texture, nullptr, 0) == FX_OK) {
        size_t size = 0;
        const uint8_t* pixels = fx_texture_bytes(texture, &size);
        bool correct = pixels && size == 64 && fx_texture_format(texture) == FX_RGBA8;
        for (size_t i = 0; correct && i < size; i += 4)
            correct = pixels[i] == 255 && pixels[i+1] == 0 && pixels[i+2] == 0 && pixels[i+3] == 255;
        if (correct) passed |= 2;
    }
    fx_texture_free(texture);
    return passed;
}

// Decode only the fixed-size, tightly packed backgrounds shipped in Assets.car.
// The caller owns the RGBA buffer. No borrowed texture storage crosses the ABI.
extern "C" int nxfusion_background(const uint8_t* source, size_t size, uint8_t* rgba, size_t capacity) {
    constexpr uint32_t width = 320, height = 128;
    constexpr size_t bytes = width * height * 4;
    if (!source || !rgba || size != width * height / 2 || capacity < bytes) return FX_INVALID;
    const fx_input_level level{width, height, 0, width * 2};
    const fx_policy policy{bytes, 0, 0, 0, 1, 0};
    fx_texture* texture = nullptr;
    const int status = fx_texture_prepare_workers(source, size, FX_BC1, &level, 1, &policy, 1,
                                                  &texture, nullptr, 0);
    if (status != FX_OK) return status;
    size_t count = 0;
    const auto* pixels = fx_texture_bytes(texture, &count);
    const bool valid = pixels && count == bytes && fx_texture_format(texture) == FX_RGBA8;
    if (valid) std::memcpy(rgba, pixels, count);
    fx_texture_free(texture);
    return valid ? FX_OK : FX_INTERNAL;
}
