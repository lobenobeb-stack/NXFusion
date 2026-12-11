# NXFusion 0.63 — Weekly Studio Update

## Start on Windows
Extract the complete ZIP to a new folder; run `Start-NXFusion.cmd` with Python 3.12 installed. Your existing library and theme preferences are stored separately in `%LOCALAPPDATA%\NXFusionVisualStudio`; keep that directory. No automatic source upload or account connection. Use your own authorized game inputs and installed SDK/toolchain.

1. Home → Import game (name, real title ID, version, file/folder and optional cover/icon).
2. Build → Windows engine setup, Windows tool check, Windows compiler preflight.
3. Build IPA (local). Check History for reports, including failures. An unsigned structurally valid IPA is not a gameplay result.
4. GPU test IPA / GPU report for device verification; keep the existing CPU renderer as default. The optional exact-source GPU hook remains off unless deliberately enabled for a test, and is not hardware-validated.

## Changes
- Dashboard, seven pages, scrollable grouped build tools, console collapse and library sorting. Theme changes preserve custom wallpaper. Removing a game clears its favorite reference, not the original game file.
- History reads up to 20 local Windows job reports. Malformed and oversized reports are ignored. It does not infer gameplay from an IPA structure check.
- Windows preflight separately compiles and links the shipped `native/astc_fast.metal` shader. Its failure does not block the original CPU renderer; check `fusion_astc_shader` in preflight.json. Compiled shader output does not establish execution or source-hook compilation.
- Build cache identity includes configured toolchain information, toolchain.json content hash, and selected compiler/linker executable size/mtime. This is not a full SDK content hash. Keyed inputs and dirty checkouts use an isolated work directory. Existing content checks are retained.
- C++ BC2 decode avoids unused BC3-alpha decode; behavior is preserved.
- Existing v0.62 source patch, CPU conversion, local LAN configuration, Persona 3 Reload diagnostics, 11 themes, and custom artwork retained.

## Local verification
Linux: 180 of 183 Python tests passed, three Arm decoder tests skipped. Mesa independent software ASTC tests enabled and passed. All eight C/C++ CTest targets passed. Seven UI pages and eleven themes exercised in Xvfb, console collapse and scrolling checked at 900×650. Windows preflight tests use simulated compiler outputs here; the actual Windows compiler, Apple SDK, GPU and commercial game binaries were not available. No internet multiplayer implementation, verified A13–A16 gameplay, universal compatibility, or speed superiority claim. The Windows source-fork dependency remains; this is not a fully independent game runtime.

## Reproduce
```
cmake -S native -B native-build -DCMAKE_BUILD_TYPE=Release
cmake --build native-build --config Release
ctest --test-dir native-build -C Release --output-on-failure
```
See `.github/workflows/core-tests.yml` for Python helper variables. On Linux with Mesa ASTC software support, use `FUSION_MESA_TESTS=1` with the compiled helper paths. See RUNTIME-062.md for optional renderer patch documentation.
