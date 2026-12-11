# Core research notes — historical v0.37

See README.md for v0.45 setup and validation scope.

# NXFusion Core 0.1 — independent development preview for v0.37

This standalone source package begins an independent compatibility research layer. It does not contain the current NXFusion builder, a working ARM64 translator, NVN/NVN2 shader translator, GPU BC-to-ASTC converter, iOS runtime, or a game IPA. Keep the existing builder separately. No upstream source or game assets are bundled.

## Windows quick start

Install Python 3.10+ and run in this folder:

```powershell
py -3 -m unittest discover -s tests -v
py -3 -m fusioncore --help
py -3 -m fusioncore diagnose "C:\path\to\gameapp.guest.log"
py -3 -m fusioncore survey "C:\path\to\exefs\main" --title-id 040091C0232EE000 --name "Persona 3 Reload" --version v262144 --out persona3-candidate.json
```

Use your own authorized, already extracted module; this tool does not extract protected packages, acquire keys or modify game code. A candidate is keyed by title/version/module build ID and file SHA-256. It does not claim compatibility. To survey a new release, use its actual title ID and update version, not a guessed ID. The survey checks only header ranges and alignment, not decompressed data integrity or instruction validity. Keep game files and raw logs private. Diagnose output is a heuristic and does not prove root cause.

## Native research core

On a machine with a C++17 compiler: `c++ -std=c++17 -Wall -Wextra -Werror native/test_core.cpp -o core-test && ./core-test`. GitHub Actions runs the same checks. The memory planner checks virtual-offset range reservations, alignment, failure and reuse. It does not map device pages, handle guest ABI, or fix Unreal's reservation instruction. The texture policy allows a fallback only if an implementation is actually validated for a format. There is no ASTC encoder here yet.

On Apple macOS with Xcode command-line tools: `clang++ -fobjc-arc -framework Foundation -framework Metal native/metal_probe.mm -o metal-probe && ./metal-probe`. This probe is untested in this package and tests allocation, not texture sampling accuracy or transcode correctness. For iOS it must be integrated in an actual signed app and tested on hardware.

## Roadmap and gate criteria

1. Discovery: survey each authorized executable version and capture real SDK/service and GPU diagnostics. Never label unknown titles playable.
2. Memory: extend the planner into a tested guest address-space runtime. For Persona 3 Reload, instrument the unmatched Unreal reservation (62 GiB documented upstream) and keep its size variable and allocation request consistent. Test compact layouts before device runs; don't ignore allocation failures. Reference: https://github.com/seedds/nxnative/blob/d70a4b723c051c527ec66aaf9e5e4cc99d28067d/dm/games/040091C0232EE000/README.md
3. Texture: implement per-format BC decoding plus ASTC encoding for suitable LDR color formats. Validate alpha, sRGB and signed/float normal/HDR formats separately. Preserve native BC where supported; use appropriately typed decoded textures otherwise. Add GPU sampling and upload tests before enabling fallback. No bypass of GPU checks until actual compatibility is verified.
4. CPU/services/GPU: implement ARM64 execution/relocation, OS service shims, NVN/NVN2 state and shader translation in stages. Existing third-party backend remains separate and credited until replacements work.
5. Test on actual devices: boot, menus, gameplay, save/reload, controls, audio, memory and thermal stability. Start with A20-class device, then newer/older devices with compatible OS and GPU. A13–A16 and Switch 2 remain research only, not enabled support. No arbitrary 60 FPS promise.

First targets: Persona 3 Reload v262144 (known startup problem); My Hero Academia: All's Justice (Switch 2, title ID/build ID to be established from the user's authorized game files). No game has been played or rebuilt by this project yet.

## GitHub

Create a separate repository or branch, upload the contents (including hidden `.github`), and run NXFusion Core checks. Source-only tests require no game data, secrets or paid Apple runner. The workflow does not produce an IPA. No existing repo files are overwritten by this archive.
