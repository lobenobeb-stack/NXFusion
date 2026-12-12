# NXFusion production texture candidate

A real source overlay of the pinned nxnative CPU NVN/NVN2 texture deswizzle / swizzle path (`dm/gfx/tex/nvn_deswizzle.c`). The original source remains in its upstream repository under its original license. The new C header processes a whole GOB column's four 16-byte row pieces per iteration, with exact tail handling. The new code is used by the actual Apple game compiler's temporary checkout only when `NXFUSION_TEXTURE_ENGINE=fusion`; baseline remains the default. The build cache key includes the renderer variant and header/overlay hashes. The Persona 3 source overlay is preserved. No unsupported older-device BC gate is removed. No game files are included.

## Install on a checkout

Extract this ZIP outside your repository. In the NXFusion repository, run the extracted `install.py` with Python 3.12 and commit the changed files. It refuses unknown source anchors or conflicting additive files. The production overlay additionally verifies the exact Git source blob of the reviewed upstream pin. Keep the upstream license and attribution.

## Validation and comparison

Run **NXFusion production texture A-B validation** on GitHub. It runs the 32,896-case row fixture and the existing upstream CPU texture tests on both original and modified source. The local benchmark file in the ZIP uses deterministic synthetic 4096-byte rows, GCC and Clang -O2 on Linux x86-64, not Apple hardware. Each of five trials per GOB order alternates baseline/candidate execution order. The reference reproduces the pinned row-loop algorithm; not a benchmark of the full renderer. Neither the Apple workflow nor commercial games ran in the local environment. Apple runner configuration is inherited from the repository; check its availability.

For real gameplay A/B use a private repository and the existing private registered game build workflow. Build the same authorized input and target twice with `texture_engine=baseline` then `texture_engine=fusion`. Use the same iPhone or Mac, installation method, game version, scene, resolution, FPS cap, thermal state and settings. Compare loading time, frame times (median and p95), peak memory, crashes and visual correctness. Keep the baseline output separate. Local Mac builders can select the candidate with `NXFUSION_TEXTURE_ENGINE=fusion` in the launching shell. Normal game compilation still depends on the pinned nxnative runtime. The CPU change does not integrate the independent GPU ASTC encoder, replace NVN/NVN2, prove support for A13–A16, or guarantee better gameplay FPS.
