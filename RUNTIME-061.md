# NXFusion 0.61 — GPU dispatch and fallback bridge

## Implemented

`native/gpu_texture_plan.hpp` validates the complete BC1–BC3 linear 2D mip chain (including padded rows, gaps, non-overlap, terminal level, dimensions, source bounds and output/scratch payload budgets) before any allocation. The peak scratch is the largest level's compressed input + ASTC blocks + 32-bit error flags. Driver allocations, residency, caller-owned source data and application-wide memory are not included.

`native/runtime_metal.mm` now exposes `fx_metal_texture_gpu` through a C ABI. Given a trusted, already-compiled `fusion_bc_astc_fast` Metal compute pipeline and matching queue/device, it keeps native BC on devices supporting it; on other supported Apple GPUs, with explicit opt-in, it uploads one level's tightly repacked BC blocks, dispatches the fused shader, waits for completion, checks every error flag, and uploads the ASTC block rows. It does not return a partial texture. Any rejected level, invalid plan, missing pipeline, or unsuccessful command returns to the existing CPU/native route, with experimental CPU ASTC disabled for that fallback. sRGB and BC4/5 use the existing non-GPU path. A failed fallback returns an error. The function is synchronous and must be called outside active renderer command encoding and off the UI thread. It is not an installed production NVN2 hook. `route` distinguishes GPU (2), existing native/CPU (1), or failure (0).

`native/metal_upload_test.mm` now compiles the trusted fused shader and tests a three-level padded BC chain, samples every mip, and tests scratch-budget fallback. On a native-BC device the public bridge deliberately chooses BC, not fused ASTC; the separate compute tests cover the kernel on such devices. On a GPU without BC the new bridge test expects the fused route. Apple hardware tests have not been executed here.

## Local tests

- 12,675 padded layout fixtures plus malformed source, overlap, budget and overflow rejection cases; all eight native C/C++ CTest targets passed.
- 169 Python tests passed, three Arm-specific decoder tests skipped. Independent Mesa ASTC checks remain enabled. This is CPU/software verification, not Apple GPU testing.

## Research and constraints

- Apple Metal compressed texture uploads require block-aligned row pitches and correct edge-block handling: https://developer.apple.com/documentation/metal/mtltexture/replace(region:mipmaplevel:withbytes:bytesperrow:)
- The Windows fork documents CPU BC fallback for A16 and older: https://github.com/TIGamingTV/NXNativeWindows . The existing reviewed source has broader BC1–BC7 support than the custom GPU adapter; do not replace that renderer or remove its guards. It is still the default Windows build route.
- Newer upstream LAN documentation: https://github.com/seedds/nxnative/blob/main/docs/settings.md . This is not proof that the pinned Windows fork implements LAN. The existing LAN config gate is retained; internet matchmaking and official service integration are not implemented.

## Hardware test

On an Apple-silicon Mac with a compatible SDK:

```sh
cmake -S native -B native-build -DCMAKE_BUILD_TYPE=Release -DFUSION_APPLE_METAL_TESTS=ON
cmake --build native-build --config Release
ctest --test-dir native-build -C Release --output-on-failure
```

On Windows, the existing Build → GPU test IPA creates the separate original Objective-C kernel diagnostic (not the new Objective-C++ bridge). Run on an iPhone and import its report. The standalone GPU test cannot validate the NVN2 integration or a commercial game.

Still outstanding: Apple SDK compile and actual GPU execution of the bridge, production NVN2 texture lifecycle and call-site integration, A13–A16 gameplay, Windows game build verification, network services, full game compatibility and comparative performance. No claims of universal support or speed superiority; no external repository modified.
