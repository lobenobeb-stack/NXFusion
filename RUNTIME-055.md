# NXFusion 0.55 — Texture quality and build integrity

## Improvements in this release

- C++17 experimental ASTC encoder evaluates the previous 4-weight RGBA direct mode and, for opaque blocks only, an 8-weight RGB direct mode. It keeps the old encoding on ties or worse predicted peak error. Both are 16-byte blocks. The Metal compute kernel mirrors the selection logic but has not been compiled or dispatched on Apple hardware.
- On a deterministic synthetic corpus (500 opaque and 500 arbitrary-alpha blocks), 321 of 1,000 blocks improved predicted peak channel error, zero worsened; all alpha-block bytes were identical to the previous candidate. This uses the encoder's own interpolation model, not an independent decoder or rendered-game benchmark.
- Windows work cache now incorporates the input tree's SHA-256 content manifest and relative file names in addition to source path, title/version, and runtime revision. A dirty runtime gets isolated job storage. The input is hashed before and after compilation; changed input fails the build report. This costs additional disk reads for large games. Use a separate output folder, not a directory inside the game input. Linked input directories and nonregular files are refused. Toolchain and runtime-internal cache behavior still depends on the external fork.
- `verify-build` compares the IPA hash and length with its successful build report, then streams all ZIP members to check sizes and CRCs. It never signs or executes an IPA and does not establish a valid device signature or gameplay.

## Windows usage

Extract this release and open `Start-NXFusion.cmd`. Continue using the existing Windows engine setup and local IPA build. The source-fork engine and all themes are retained. To verify a completed unsigned game artifact after a build (change path to actual job directory):

```powershell
$job = 'C:\path\to\actual-build-job'
py -3.12 -m fusioncore verify-build "$job\game.ipa" --report "$job\build-report.json"
```

No full-build success is implied by this command's success. It establishes archive and report integrity only.

## Native tests

```powershell
cmake -S native -B native-build -DCMAKE_BUILD_TYPE=Release
cmake --build native-build --config Release
ctest --test-dir native-build -C Release --output-on-failure
```

The independent ASTC decoder tests require an installed trusted Arm astcenc binary and the native encoder helper (`FUSION_ASTCENC` and `FUSION_ASTC_EXE`). The optional Metal targets need the Apple SDK and hardware; see ASTC-052.md and RUNTIME-053.md. Neither the Arm decoder nor a working Apple GPU or Windows environment was available here. Installing an external decoder and fetching its source were attempted but network/dependency access failed. No changes to the production NVN2 call sites are made in this release. Existing fork CPU BC1–BC7 support is retained.

## Evidence and limits

135 Python tests passed, three independent decoder tests skipped; seven native CTest targets passed on Linux. Tests of the Windows orchestration use synthetic ZIPs and simulated driver outputs. Device support, production GPU ASTC, Persona 3 Reload gameplay, commercial-game IPA execution, and superiority to NXNative/NX2Apple remain unverified. A 100% local test pass rate is not a 100% compatibility claim. No game files, keys, SDKs or third-party runtime binaries are bundled.
