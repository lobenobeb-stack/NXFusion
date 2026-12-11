# NXFusion v0.57 — Texture Quality & Device Validation

## Native encoder
The C++17 reference and experimental Metal kernel now select interpolation weights by minimum maximum channel error, using squared error as a tie-breaker. This aligns the selection criterion with the existing whole-chain quality threshold. The previous squared-error-only selection is retained as a C++ test reference, not a default. A deterministic 1,000-block synthetic comparison against the v0.56 selection logic produced 785 strictly lower predicted peak errors, 215 equal peak errors, and zero higher peak errors. The 16-byte block size is unchanged. Lower peak error may trade off against mean/squared error; this is not an FPS benchmark or independent ASTC decode result.

## Device test
Build → GPU test IPA creates an original unsigned diagnostic app. The test now covers both endpoint and four-color gradient textures for BC1, BC2, and BC3 with a two-channel-unit maximum absolute error threshold per channel, including cropped 5x7 edges. The corresponding CPU reference fixtures pass. Actual Metal compilation and texture sampling still require Apple hardware. The original package contains a randomly generated probe ID and SHA-256 of the bundled shader, recorded in its local build report and copied to the device report.

1. Build the diagnostic app on Windows using your trusted Clang, Mach-O linker, and authorized iPhoneOS SDK. Keep the original `FusionGPUProbe.ipa` and its `build-report.json` together.
2. Sign/install the diagnostic app through your authorized iOS installation process and run it. Copy `gpu-report.json` from its Documents folder to the PC.
3. In the Build page select GPU report, then the device report, original build report, and original **unsigned** IPA (not the re-signed copy). Or run:

```powershell
py -3.12 -m fusioncore import-gpu-report 'C:\path\gpu-report.json' --build-report 'C:\path\build-report.json' --ipa 'C:\path\FusionGPUProbe.ipa'
```

The importer rejects mismatched artifact fingerprints, shader identity, duplicated or missing passing fixtures, invalid pass flags, and contradictory error values. A failed/incomplete report exits nonzero. This matches a user-supplied report to an original diagnostic artifact; it does not authenticate the phone, guarantee the reported data are genuine, verify a signature, or establish game compatibility. No report is uploaded.

## Validation
Linux: 145 Python tests passed, 3 skipped (independent Arm decoder unavailable); 7/7 native CTest targets passed; gradient and endpoint reference fixtures tested. Original IPA packaging and device-report import tests use synthetic compiler/device results, not an iPhone. The Windows source-fork compiler, library, all eleven themes, artwork, and LAN settings are retained. No production NVN2 changes, online service implementation, iOS device run, or full game IPA verification in this release. No claim of universal compatibility or performance superiority over another engine.
