# NXFusion 0.48: C++ compatibility toolkit

The new portable C++17 helper decodes linear BC1–BC5 UNORM compressed texture data into RGBA8, including transparency, interpolated alpha, two-channel BC5, and partial edge blocks. It refuses unsupported formats, incorrect byte counts and oversized images. `native/texture.hpp` is usable as a library; `native/texture_cli.cpp` provides a binary stdin/stdout interface. This is an offline decoder, **not** connected to NVN2 texture uploads or the Windows IPA builder. It does not implement Switch tiled layouts, mip-chain discovery, BC6H, BC7, SNORM, GPU ASTC encoding or texture residency.

Build using CMake and a trusted local C++ compiler (Visual Studio Build Tools with C++ on Windows, or a compatible C++17 compiler):

```powershell
cmake -S native -B native-build -DCMAKE_BUILD_TYPE=Release
cmake --build native-build --config Release
ctest --test-dir native-build -C Release --output-on-failure
$decoder = (Resolve-Path .\native-build\Release\fusion_texture.exe).Path
py -3.12 -m fusioncore texture examples\red.bc1 --format bc1 --width 4 --height 4 --native-decoder $decoder --out red.png
$env:FUSION_TEXTURE_EXE = $decoder
py -3.12 -m unittest discover -s tests -v
```

With a single-configuration generator the executable may instead be in `native-build\fusion_texture.exe`. Specify the real path. Optional: pass both `--native-decoder` and `--astcenc` with a trusted Arm astcenc binary for offline CPU ASTC encoding of BC1–BC3. This combination was not tested with a real astcenc installation here. Neither compiler nor encoder is bundled.

Apple's Metal API exposes `supportsBCTextureCompression`; use actual device capability and supported texture formats rather than assuming compatibility based on chip labels. The separate Metal probe in `native/metal_probe.mm` has not been run on Apple devices. Decoded RGBA8 uses more memory than BC, so automatic game-wide replacement is not appropriate without layout, texture lifecycle and memory-budget integration. A13–A16 device gameplay remains unverified.

`RegionPlanner::largest_free` now reports the largest aligned contiguous virtual range without allocating or changing game memory. The C++ test verifies that a 62 GiB reservation cannot fit into the documented 4.375 GiB example alias range. This is an arithmetic test, not an actual game fix. The existing exact-build P3R experimental matcher is unchanged.

References: https://developer.apple.com/documentation/metal/mtldevice/supportsbctexturecompression ; https://learn.microsoft.com/en-us/windows/win32/direct3d10/d3d10-graphics-programming-guide-resources-block-compression ; https://github.com/seedds/nxnative/blob/d70a4b723c051c527ec66aaf9e5e4cc99d28067d/dm/games/040091C0232EE000/README.md

107 Python tests passed locally, including eight new native-helper regression tests (150 deterministic differential texture fixtures). CMake C++ build and CTest passed on Linux. The CLI generated an original red PNG using the C++ helper. A synthetic CPU-only speed comparison is recorded in TEST-RESULTS.txt. Windows/macOS CI configuration is provided but has not been run. No actual game IPA, GPU kernel dispatch, or device gameplay has been verified.
