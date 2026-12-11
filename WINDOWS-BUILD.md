# NXFusion 0.47 — Local Windows build

This is an integration of the MIT-licensed **NXNativeWindows** source fork, not a new independent game runtime. Its pinned source is https://github.com/TIGamingTV/NXNativeWindows/tree/e327bb3384121a619985fae5c620bebf0f4a98eb . The source checkout retains its LICENSE. No NX2Apple application or cloud account is required. The Windows fork is a separate revision from the newer Mac source used by previous NXFusion builds; game profiles may differ. No commercial game or physical iPhone was tested here.

## Setup

1. Extract this release and open `Start-NXFusion.cmd` (Python 3.12 required). Install Git if missing.
2. In Build, select **Windows engine setup** and choose a parent folder, such as Downloads. Fetch the pinned source or reuse an existing checkout containing that exact revision. This creates `NXFusion-Windows-047` without overwriting existing directories.
3. In PowerShell, from this release directory, install the source fork's additional Python packages:

```powershell
py -3.12 -m pip install -r requirements.txt fonttools backports.zstd
```

4. Install the dependencies listed by **Windows tool check**. Refer to the pinned source's `win/README.md` and `win/toolchain.example.json`. For LLVM, .NET SDK, Metal and the authorized iPhoneOS SDK, follow the upstream dependency and licensing instructions; no SDK or Apple tool binaries are bundled. Copy the example configuration to `win/toolchain.json` in the source checkout and adjust it to your actual installations when automatic detection fails. The developer's toolchain check, not a version claim, determines readiness.
5. Use **Windows profiles** to export the actual game/version catalog. A profile is not proof that the game runs.
6. Import your own authorized game package folder or a supported NUP, enter the exact title ID and update version, then **Build IPA (local)**. The source engine runs on your PC. Unknown profiles require explicit experimental approval, and this source revision cannot generate an unknown profile directly from a NUP or extracted dump. Select a package folder instead when appropriate. Bare `extract` work directories and raw NSO executables are not supported as build inputs in this Windows revision. A local key file is requested only when needed for your authorized input; no upload occurs.
7. Inspect `build.log` and `build-report.json` in the job folder. A successful run places `game.ipa` there. The IPA is structurally checked for an arm64 iOS device executable, but signing and actual device execution are separate checks. A compile failure is not a playable game. Start with one supported game/version before testing additional profiles.

### CLI equivalent

```powershell
py -3.12 -m fusioncore windows-setup --dest "$HOME\Downloads\NXFusion-Windows-047"
py -3.12 -m fusioncore windows-doctor "$HOME\Downloads\NXFusion-Windows-047"
py -3.12 -m fusioncore windows-catalog "$HOME\Downloads\NXFusion-Windows-047" --out "$HOME\Downloads\NXFusion-Windows-Profiles.json"
```

```powershell
py -3.12 -m fusioncore windows-build "C:\Games\MyGame" --engine "$HOME\Downloads\NXFusion-Windows-047" --title-id YOUR_ACTUAL_TITLE_ID --version v0 --out "$HOME\Downloads\NXFusion-Jobs" --workers 1
```

Replace example input and title ID with real values. `--experimental` permits unlisted versions, not guaranteed compatibility. The job retains a separate work cache scoped to source path, title, version and engine commit; a lock prevents overlapping runs in that cache. One shader worker is the default for lower-memory PCs; this is not a promise that every build fits in 8 GB. Free disk space is needed for extraction and output. If a process is interrupted, confirm it has stopped before removing its cache lock. Keep the source game and SDK private and do not publish game IPAs.

## Limits

Some games need shader capture or unsupported runtime features. The Windows fork's capabilities depend on its version, installed tools, game profile and hardware. Persona 3 Reload's startup crash, full ASTC GPU transcoding, broad A13–A16 compatibility and full independent ARM64/NVN2 implementations are not established by this integration. No speed or compatibility superiority over NXNative/NX2Apple has been benchmarked. The source checkout is fetched on demand; the full upstream source and toolchain are not in this ZIP.
