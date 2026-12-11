# NXFusion 0.52 — Metal texture upload bridge

This release adds a C++17 preflight for linear, tightly packed 2D mip chains and an Objective-C++ Metal upload bridge. It validates the entire source payload before allocation, computes ASTC block-row and RGBA pixel-row strides, rejects overlapping/truncated/trailing data and impossible mip chains, and enforces a payload budget. The exact RGBA8 fallback uses the existing BC1–BC3 UNORM decoder. The budget does not include source data, Metal allocations, driver overhead, or temporary GPU readback buffers.

The shared-storage bridge requires an Apple GPU and defaults to disallowing experimental ASTC. ASTC must be explicitly enabled by the caller. No production NVN2 hook is installed: guest tiling, descriptors, sampling state, dynamic texture updates, copy synchronization, private texture residency, sRGB, arrays, cubemaps, signed and HDR formats remain out of scope. The bridge is an experimental standalone component. It is not proof that an older iPhone can run a game.

## Windows CPU validation

```powershell
cmake -S native -B native-build -DCMAKE_BUILD_TYPE=Release
cmake --build native-build --config Release
ctest --test-dir native-build -C Release --output-on-failure
```

## Independent ASTC verification

Use an official trusted Arm decoder from https://github.com/ARM-software/astc-encoder/releases. See ASTC-051.md for the individual verifier. After building native tools, run these on Windows (adjust paths to actual installed binaries):

```powershell
$env:FUSION_ASTCENC = 'C:\Tools\astcenc.exe'
$env:FUSION_ASTC_EXE = (Resolve-Path .\native-build\Release\fusion_astc.exe).Path
py -3.12 -m unittest discover -s tests -p 'test_*astc*.py' -v
py -3.12 -m unittest discover -s tests -p test_independent_mips.py -v
```

The additional test covers nine combinations of BC1–BC3 and odd-size/small mips. The Arm binary was unavailable in this environment (network access to GitHub failed); real independent decoding tests are skipped, not counted as passed.

## Apple hardware verification

On an Apple Silicon Mac with Xcode installed:

```sh
xcrun clang++ -std=c++17 -fobjc-arc -framework Foundation -framework Metal native/metal_upload_test.mm native/runtime_metal.mm native/runtime_texture.cpp -o metal_upload_test
./metal_upload_test
xcrun clang++ -std=c++17 -fobjc-arc -fblocks -framework Foundation -framework Metal native/metal_texture_test.mm -o metal_texture_test
./metal_texture_test native/bc_decode.metal native/bc_astc_solid.metal native/astc_fast.metal
```

The first harness uploads RGBA8 and ASTC mip chains, samples them with explicit mip levels in Metal and compares every visible channel to the CPU reference. The second harness compares the fused compute kernel with the native encoder. These harnesses have not been compiled or run here. They use synthetic textures only, not game data. An iOS test target and representative device runs are still necessary before enabling game integration.

Reference: Apple's Metal texture upload documentation https://developer.apple.com/documentation/metal/mtltexture/replace%28region%3Amipmaplevel%3Awithbytes%3Abytesperrow%3A%29 and Arm ASTC Encoder https://github.com/ARM-software/astc-encoder.
