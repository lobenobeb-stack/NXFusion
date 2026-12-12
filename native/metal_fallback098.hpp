#pragma once
namespace fusion {
// Native BC first, then eligible GPU ASTC, then exact CPU fallback.
// Attempts must return true only if a complete texture is ready to publish.
enum class TextureRoute098 { none, native_bc, gpu_astc, cpu };
template<class Native, class GPU, class CPU>
TextureRoute098 texture_fallback098(bool native_allowed, bool gpu_allowed,
                                   Native native, GPU gpu, CPU cpu) {
    if (native_allowed && native()) return TextureRoute098::native_bc;
    if (gpu_allowed && gpu()) return TextureRoute098::gpu_astc;
    if (cpu()) return TextureRoute098::cpu;
    return TextureRoute098::none;
}
}
