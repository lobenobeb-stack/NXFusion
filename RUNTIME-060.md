# NXFusion 0.60 — Independent ASTC verification

This release corrects the v0.58/0.59 production CPU ASTC patch's final weight selection. The error calculation previously rounded interpolation directly in 8-bit space. The corrected patch expands endpoint values by 257, interpolates in the wider domain, and truncates back to 8 bits. It preserves the original endpoint fitting and first pass. Exact pinned-source checking is retained; only the exact original or exact prior NXFusion patch can be upgraded. Other edits are refused.

## Independent results (executed locally)

Mesa 25.0.7-2, llvmpipe LLVM 19.1.7, OpenGL 4.5 software renderer:

- 1,024 synthetic ASTC mode 66/83 endpoint/weight blocks: all 65,536 RGBA channel values match the corrected calculation exactly. The old formula differs on 6,348 channel values, by at most one.
- 3,072 additional blocks produced by the compiled NXFusion C++ encoder (1,024 each of BC1, BC2, BC3). Actual maximum error from independently decoded ASTC matched the predicted maximum for each corpus: 231, 167, 166 respectively. Random blocks can be difficult to compress; these high errors demonstrate why the quality rejection is necessary, not that the approximation is suitable for every texture.
- Nine odd-sized mip fixtures (BC1/2/3, dimensions 5x7, 2x3, 1x1) passed the two-channel-value error limit. Solid red and renderer corpus extraction checks passed.
- 169 Python tests passed, 3 Arm-specific tests skipped; 7/7 C/C++ CTest targets passed. Five Studio pages smoke-tested.

This is independent CPU decoding of actual compressed bytes, not a simulated decoder. It is not Apple GPU testing, production renderer benchmarking, or a commercial game test. Khronos ASTC format documentation: https://github.com/KhronosGroup/DataFormat/blob/main/astc.txt

## Use

Windows: launch Start-NXFusion.cmd. Choose Build → Validate & install, select the reviewed Windows engine checkout and the trusted Arm astcenc executable installed on your PC. The validator recompiles both actual renderer versions and refuses installation unless its independent corpus check passes. The experimental installer remains available for developers; do not treat that installer as validation.

Linux with a trusted Mesa software driver supporting ASTC LDR, EGL surfaceless and configless contexts:

```sh
python -m fusioncore renderer-validate /path/to/NXNativeWindows --out ./reports --mesa
python -m fusioncore renderer-install-validated /path/to/NXNativeWindows --out ./reports --mesa
python -m fusioncore astc-verify input.bc output.astc --format bc1 --width 4 --height 4 --mesa --max-error 24
```

Run the independent regression suite from the project folder after compiling native tools:

```sh
cmake -S native -B native-build -DCMAKE_BUILD_TYPE=Release
cmake --build native-build --config Release
FUSION_MESA_TESTS=1 FUSION_ASTC_EXE="$PWD/native-build/fusion_astc" FUSION_TEXTURE_EXE="$PWD/native-build/fusion_texture" FUSION_ADAPTIVE_EXE="$PWD/native-build/fusion_adaptive" python -m unittest discover -s tests -v
```

Mesa is opt-in and runs in a separate process with bounded input. No driver or decoder is automatically downloaded. The Mesa path is Linux-only; Windows continues to use the explicit astcenc executable. The full upstream C source checkout and actual iPhone hardware are unavailable here. The corrected production patch is still experimental until full-source comparison and device tests pass. GPU ASTC, custom NVN2 integration, actual Windows game builds, A13–A16 gameplay, online multiplayer and universal compatibility are not established by this release. No superiority claim or GitHub push.
