# NXFusion 0.54 — Renderer compatibility

## What is actually integrated

The existing Windows source-fork build uses TIGamingTV/NXNativeWindows revision `e327bb3384121a619985fae5c620bebf0f4a98eb`. Inspection of its actual C and Objective-C renderer source (not the stale texture README) shows:

- `dm/gfx/nvn/nvn_mtl.m` selects software BC decoding from the Metal device capability and uses CPU conversion at packaged texture uploads and buffer-to-texture copies.
- `dm/gfx/tex/bc_soft.c` and `bc_soft.h` implement BC1–BC7 decoding, CPU ASTC for BC1/2/3/7, compact channel formats for BC4/5, HDR fallback for BC6H, and sRGB mapping.
- `dm/gfx/tex/nvn_fmt_mtl.c` maps the fallback pixel format. The iOS entry point no longer refuses a device solely for lacking native BC support in this fork.
- This is existing upstream-fork code, not newly implemented GPU ASTC or proof that games work on older iPhones. NXFusion does not override the renderer, force a device capability, or remove more startup checks.

Source: https://github.com/TIGamingTV/NXNativeWindows/tree/e327bb3384121a619985fae5c620bebf0f4a98eb/dm/gfx/tex
Renderer: https://github.com/TIGamingTV/NXNativeWindows/blob/e327bb3384121a619985fae5c620bebf0f4a98eb/dm/gfx/nvn/nvn_mtl.m
Apple capability API: https://developer.apple.com/documentation/metal/mtldevice/supportsbctexturecompression

## Verify the actual local renderer on Windows

Open Studio, select Build → Renderer audit, and select the Windows runtime source installed by Windows engine setup. It compares the bytes of seven critical files to the reviewed Git blob identifiers and writes `renderer.json`. Modified or missing files are marked unverified, not silently treated as compatible. Every Windows build report also contains the source audit. No files in the source checkout are changed. The audit is not an authentication of the entire runtime tree and does not execute the code.

CLI alternative in PowerShell, from the extracted Studio directory:

```powershell
$engine = "$HOME\Downloads\NXFusion-Windows-047"
py -3.12 -m fusioncore renderer-audit "$engine"
```

Change the engine path if you installed it elsewhere. If the selected path has the old Mac engine or a changed Windows fork, the audit will say unverified. Do not discard a customized checkout just to make the check pass.

## Native C++ improvements

The additive C ABI now accepts BC4 and BC5 UNORM and returns compact R8 or RG8 fallback instead of expanding all channels to RGBA. The native BC path retains the original compressed data. The exact RGBA/R8/RG8 path decodes directly from pitched source rows into the final output allocation, eliminating a full compressed staging copy; only the experimental adaptive ASTC path still uses that staging budget. BC4/5 sRGB requests are rejected. Signed BC4/5 and BC6/7 are supported by the upstream C renderer, not by this standalone C++ bridge. The new Objective-C++ cases map the channel formats to Metal, but have not been compiled on Apple hardware.

```powershell
cmake -S native -B native-build -DCMAKE_BUILD_TYPE=Release
cmake --build native-build --config Release
ctest --test-dir native-build -C Release --output-on-failure
```

Optional test of the installed fork's *actual* C software decoder (requires the source checkout and a compatible C compiler, preferably Clang; not run in the development environment):

```powershell
cmake -S native -B native-upstream -DFUSION_WINDOWS_SOURCE="$engine" -DCMAKE_BUILD_TYPE=Release
cmake --build native-upstream --config Release
ctest --test-dir native-upstream -C Release --output-on-failure
```

This tests the source decoder's format choices, BC1 pixel output, padded edge blocks and canaries. It does not validate the decoded ASTC pixels independently or establish GPU compatibility. Apple GPU comparison commands remain in RUNTIME-053.md and ASTC-052.md. Do not force the experimental GPU encoder into the production pipeline.

## Verification limitations

The development environment was Linux, with no Apple GPU/iOS SDK, no independent astcenc decoder, and no locally cloned Windows runtime source. The external source was inspected through GitHub. Native tests and Python tests were run locally; optional external decoder and Metal tests were not run. No game IPA, device installation, online play, full GPU ASTC conversion, or A13–A16 gameplay verified.
