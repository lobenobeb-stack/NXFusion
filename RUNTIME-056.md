# NXFusion v0.56 — GPU Verification & Memory Optimization

## What changed

- The C++ renderer-facing ASTC path reads validated padded BC mip rows directly. It no longer allocates a second tightly packed copy of the entire compressed texture. The ABI's staging-budget field is retained for compatibility; fixed per-block scratch is used instead. Whole-chain RGBA fallback still occurs when the quality bound fails, and the rejected ASTC allocation is freed before allocating RGBA. Output budgets remain enforced.
- Uniform-color ASTC blocks skip the pairwise endpoint search and palette search in both C++ and the experimental Metal compute source. Native tests verify byte equality against the former encoder for 256 uniform fixtures. This is an algorithmic improvement, not a measured GPU FPS gain.
- A new original Objective-C iPhone diagnostic app compiles the bundled Metal shader on the device, dispatches fused BC1/BC2/BC3 conversion, uploads the resulting ASTC blocks and samples the actual texture through Metal. It checks against exact expected RGBA endpoints on 5x7 edge-cropped fixtures, records the maximum error and native BC capability, and exports `gpu-report.json` to its Documents folder. It does not use commercial game assets, Nintendo services or any personal information beyond the GPU name and OS version. The app is not part of the game runtime.

## Windows / iPhone verification

Open the updated `Start-NXFusion.cmd` and choose Build → GPU test IPA. Select trusted Clang, ld64.lld, and an authorized iPhoneOS SDK with Metal, Foundation and UIKit. The local build produces an unsigned original diagnostic app, if the toolchain succeeds. The equivalent command is:

```powershell
py -3.12 -m fusioncore gpu-probe-ipa --clang 'C:\path\clang.exe' --linker 'C:\path\ld64.lld.exe' --sdk 'C:\path\iPhoneOS.sdk' --out "$HOME\Downloads\NXFusion-Jobs"
```

Sign and install the resulting `FusionGPUProbe.ipa` using your normal authorized iOS development/install process. Open it and check the report. A pass means the three synthetic texture fixtures sampled within one channel unit of their expected output; it is not a game compatibility result. An error or crash is a failed or incomplete hardware test, not a reason to bypass GPU checks. The original C++ native tests can run on Windows or Linux:

```powershell
cmake -S native -B native-build -DCMAKE_BUILD_TYPE=Release
cmake --build native-build --config Release
ctest --test-dir native-build -C Release --output-on-failure
```

## Boundaries

The 138 passing Python tests and seven C/C++ test targets ran on Linux; three independent Arm ASTC decoder checks were skipped because astcenc was unavailable. The new diagnostic IPA packaging tests simulate compiler output. The actual Objective-C device app and Metal kernel have not been built or run on Apple hardware here. No production NVN2 call site was replaced. The existing pinned Windows source fork has a documented CPU texture fallback; local game compilation integration remains available but hardware-unverified. LAN configuration remains limited to a runtime that documents the setting; internet matchmaking, Nintendo online services, universal game compatibility and comparative gameplay performance are not established. No third-party game files, keys, SDKs or runtime binaries are bundled.
