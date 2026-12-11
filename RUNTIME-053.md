# NXFusion 0.53 — Native renderer interface

The C++17 static library `fusion_runtime_texture` provides a C ABI in `native/runtime_texture.h`. It is suitable for a C or Objective-C consumer of already-deswizzled 2D BC1–BC3 color texture data. The new `runtime_metal.mm` is an Objective-C++ consumer of that ABI. It reads the actual Metal device's BC capability, retains native BC on capable devices, otherwise prepares RGBA8 by default. Experimental ASTC remains opt-in for linear UNORM only; sRGB fallback preserves the sRGB pixel format. The current ASTC path in this interface is CPU encoding, not the existing experimental fused Metal kernel.

The input contains one descriptor per mip with width, height, source offset and pitch in bytes. The API verifies dimensions, ordered nonoverlapping occupied byte ranges, pitch and bounds before allocation. It strips padding without touching the caller's input. CPU staging and output budgets are separate; neither includes input, GPU allocations, driver memory or caller-retained textures. Handle lifetime is explicit. No C++ exception crosses the C ABI. Unsupported source formats and invalid or oversized input fail with an error rather than producing a fake texture.

## Windows / Linux: build and verify

```powershell
cmake -S native -B native-build -DCMAKE_BUILD_TYPE=Release
cmake --build native-build --config Release
ctest --test-dir native-build -C Release --output-on-failure
```

The new C test links the C++ static library and checks padded odd-size mips, native BC preservation, RGBA fallback, sRGB format metadata, experimental ASTC selection, truncation, overlap, overflowing pitch, budget rejection and unsupported format handling.

## Apple hardware: compile and run the new bridge

On an Apple Silicon Mac with Xcode and Metal available:

```sh
cmake -S native -B native-metal -DCMAKE_BUILD_TYPE=Release -DFUSION_APPLE_METAL_TESTS=ON
cmake --build native-metal --config Release
ctest --test-dir native-metal -C Release --output-on-failure
```

The optional targets compile the new Objective-C++ adapter, exercise the texture upload and sampling harness, and run the previous fused compute-kernel comparison. These targets have not been compiled or run in the Linux development environment. They are synthetic tests, not iPhone gameplay. For independent ASTC decoder checks, use the commands in ASTC-052.md; Arm astcenc was unavailable locally.

## Production runtime integration boundary

The reviewed Windows fork at https://github.com/TIGamingTV/NXNativeWindows/tree/e327bb3384121a619985fae5c620bebf0f4a98eb/dm/gfx/tex documents deswizzling at the `nvn_mtl.m` texture replay boundary. Before calling this library, the runtime must derive each mip's correct dimensions and linear byte ranges using its existing layout and deswizzle implementation. Do not pass guest-tiled data directly. Only use the adapter for immutable sampled 2D BC1–BC3 color textures. The runtime must preserve descriptor identity, swizzles, sRGB semantics, synchronization and lifetime, and retain its existing paths for other formats and operations. No call site is patched automatically, no device startup guard is removed, and no changes are made to the pinned external engine. Arrays, cubemaps, compressed texture copies or views, writable textures, dynamic updates and full NVN2 integration remain unfinished. This means A13–A16 gameplay remains unverified.

Apple reference: https://developer.apple.com/documentation/metal/mtltexture/replace%28region%3Amipmaplevel%3Awithbytes%3Abytesperrow%3A%29
