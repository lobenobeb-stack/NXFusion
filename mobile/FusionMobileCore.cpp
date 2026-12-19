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
