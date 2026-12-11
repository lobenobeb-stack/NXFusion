# NXFusion 0.50 — experimental nonconstant ASTC texture encoding

The portable C++17 core now has an original single-partition 4x4 LDR linear ASTC encoder, using direct RGBA endpoints (CEM 12), block mode 66, and four weight values per texel. It selects endpoints from the farthest color pair and assigns the nearest representable color to each texel. It is lossy and deliberately limited to one mode. The CPU path accepts linear BC1–BC3 data and directly decodes each compressed block before re-encoding it; no full RGBA staging image is needed. Partial edge blocks replicate visible pixels. The maximum estimated linear RGBA channel error is checked for every block before any output is written. Rejected textures need a full encoder (e.g. the existing Arm astcenc integration) or RGBA fallback; neither is automatic in the game runtime. No sRGB, tiled texture, BC6H/BC7, array, HDR or normal-map encoding claim.

## Windows CPU test

Install CMake and a C++ compiler, then run in PowerShell from the extracted folder:

```powershell
cmake -S native -B native-build -DCMAKE_BUILD_TYPE=Release
cmake --build native-build --config Release
ctest --test-dir native-build -C Release --output-on-failure
$encoder = (Resolve-Path .\native-build\Release\fusion_astc.exe).Path
py -3.12 -m fusioncore astc-fast examples\gradient.bc1 --format bc1 --width 4 --height 4 --encoder $encoder --out gradient.astc --max-error 24
```

For a single-config CMake generator, the helper may be at `native-build\fusion_astc.exe` instead. Use a fresh output filename. The new `astc-fast` command validates input and output size and invokes only the explicitly selected encoder. The example is an original four-color grayscale BC1 block, not game content. The actual output file was generated on Linux, not Windows. The maximum error is a model-derived estimate, not a perceptual metric or an independent decoder measurement.

## Metal GPU experiment

`native/astc_fast.metal` uses the same endpoint and weight algorithm on RGBA8 buffers, one thread per block. It emits per-block maximum-error values; an integrating host must check them before upload and discard failed output. The existing BC1/BC3 GPU decode kernel can supply RGBA data, but they are not wired into the actual NVN/NVN2 runtime. The Objective-C++ comparison harness accepts a third kernel argument:

```sh
xcrun clang++ -std=c++17 -fobjc-arc -fblocks -framework Foundation -framework Metal native/metal_texture_test.mm -o metal_texture_test
./metal_texture_test native/bc_decode.metal native/bc_astc_solid.metal native/astc_fast.metal
```

No Apple GPU or Apple SDK was available in this environment; the new Metal kernel and harness were not compiled or dispatched. No independent ASTC decoder was available; the C++ fixture tests validate the intended block layout and reconstruction model, not full format conformance. The next verification step is an independent decoder and Apple GPU sampling of emitted blocks, then integration into the runtime's texture upload and layout handling. Older iPhones and game compatibility remain unverified.

References: https://github.com/KhronosGroup/DataFormat/blob/main/astc.txt ; https://github.com/KhronosGroup/DataFormat/blob/main/uastc.txt (mode 14 mapping); https://github.com/ARM-software/astc-encoder/blob/main/Docs/FormatOverview.md .
