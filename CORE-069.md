# NXFusion 0.69 — independent Switch 2 input and AOT update

## What is fixed

The independent Core can now prepare selected executable modules directly from an unencrypted NUP v1 file, rather than accepting only its metadata. Both Switch and Switch 2 program IDs are supported. No NXNativeWindows checkout, NX2Apple installation or engine download is invoked by this path.

The implementation uses the public NUP format specification (https://github.com/a55uka/nup/blob/meow/SPEC.md). It checks the header, TOC hash, record and selected file bounds, selected update, NPDM program ID, module names, file SHA-256, and NSO headers. It accepts a base placeholder when a selected update contains the executable. Raw and single-frame Zstandard-compressed module records are supported. Windows uses the zstandard Python wheel; Linux can use its system libzstd if the wheel is absent. Selected modules are extracted to a private temporary directory and passed to the existing NSO preparation routine, which checks declared segment hashes and prepares image files. Temporary extraction is removed on completion or failure. NUP limits: 128 MiB TOC and individual module payload, 512 MiB combined executable payload. No arbitrary archive paths are written. This validates the selected ExeFS, not all container records, RomFS or DLC content.

The A64-to-C++17 compiler now handles integer STP/LDP for 32-bit and 64-bit registers with signed offset, pre-index and post-index modes, and CSEL. Paired memory accesses are checked against the private 4 KiB arena before data transfer; overlapping writeback operands, SIMD pairs and unsupported variants are rejected. The AOT compiler still operates on small, closed original code regions, not arbitrary game programs.

## Windows

Extract the Windows Installer ZIP and run the included unsigned `NXFusion-v069-Setup.exe`. Python 3.12 is required. Installation creates a desktop shortcut with the original NXFusion icon. Alternatively extract the source ZIP and run `NXFusion.exe` or `Start-NXFusion.cmd`. The Windows executables were cross-compiled on Linux, not executed on Windows. The launcher installs the Python dependencies if missing; no external game engine is downloaded.

In Studio → Build, choose a local unencrypted NUP using Browse, or select a folder containing exactly one NUP. Enter the actual 16-digit title ID and numeric update (`v262144`, for example). Click Check game input or Prepare modules. The latter writes a private job with `input-audit.json`, `build-report.json`, `build.log` and verified decoded NSO module images. It does not generate a commercial game IPA.

Equivalent command:

```powershell
py -3.12 -m fusioncore prepare "C:\Games\game.nup" --title-id YOUR_ACTUAL_TITLE_ID --version v262144 --out "$HOME\Downloads\NXFusion-Jobs"
```

Use the actual game title ID and update, not these example placeholders. NSP/XCI extraction is not implemented. This release reads unencrypted NUPs or extracted files that the user is authorized to use.

## Validation

236 Python tests discovered: 233 passed, 3 optional Arm decoder tests skipped. The 15 newly added tests cover 11 NUP cases and 4 AOT cases. Actual raw and Zstandard-compressed synthetic NUP preparation and generated C++ execution passed. Nine C/C++ CTest targets passed. Independent Mesa ASTC checks passed. Seven UI pages, eleven themes, and the NUP file chooser were exercised under Xvfb. No commercial game files, Windows execution, linked game IPA, or Apple hardware execution were available. No superiority over NXNative has been established.

## Remaining work

The independent runtime still lacks a full A64 and SIMD implementation, module linking, Horizon OS services, NVN/NVN2 GPU command replay and shader translation, audio and other platform services. A NUP passing preparation is not evidence of a playable game. Historical optional external-backend CLI tools remain in the source, but are not used by the independent workflow. Existing UI, C++ texture processing and GPU diagnostic tools are retained.
