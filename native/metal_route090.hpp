#pragma once
namespace fusion {
// Explicit policy; never claim hardware support when it is absent.
constexpr bool metal_native_bc(bool hardware_support, bool allow_native) noexcept {
    return hardware_support && allow_native;
}
constexpr bool metal_try_astc(bool enabled, bool native_bc, bool srgb, bool eligible) noexcept {
    return enabled && !native_bc && !srgb && eligible;
}
}
