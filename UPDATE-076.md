# NXFusion v0.76 — Registered-profile engine integration (validation build)

This is the cumulative v0.75.1 Studio with the profile/loading fixes, library, twelve themes, backgrounds, and independent C/C++ and Metal development tools retained. It is not an independently implemented commercial game runtime. It is not yet a public stable release.

## Why this update exists

The supplied Windows log establishes that the original toolchain is installed, that the 21.64 GiB game input hash completes, and that the older backend reaches a provisional Persona 3 Reload survey. It does not establish a crash, a successful commercial IPA, or playable iOS output. The old adapter's upstream pin predated the registered Persona 3 Reload profile and its companion NVN2 changes.

## New registered-profile build route

- The new isolated engine slot is `fusion076-8194fbd4cb09`. It fetches the exact NX2Apple pull request 1901 head `8194fbd4cb09433612ca48b576b3407fcaf6502e`, whose upstream pin is `deeec402621afe71da9770e8b51f3efbd8186f18`. The PR was open, not merged, when inspected. Its patch-queue and CI checks succeeded; this does not demonstrate Windows gameplay. If Git cannot retrieve the exact revision, setup stops. It never follows a moving branch or silently reverts to the previous profile catalog.
- Uses the upstream adapter's own engine synchronization and patch queue, rather than a three-way merge of incompatible engine files. Checks the upstream ancestry, clean tracked source and the registered Persona 3 main build ID.
- Normal Build IPA accepts registered games/updates only. No provisional profile generation or bypassed heap, shader or compiler checks. The earlier experimental checkbox and legacy source-sync buttons are removed from the normal Build page. Historical CLI/diagnostic code stays separate.
- For a supported NUP, verify the selected executable module hashes and registered build IDs before expensive rewriting. Retain the post-build extracted-module identity check. For NSP/XCI packages, including a flat package folder with updates, require actual base title ID, exact registered update, and user-supplied authorized local key file. The backend performs extraction. NUP/dump input parser limitations remain, including multi-program variants.
- Serialize rewriting and keep J=1 for low-memory PCs; retain the real backend's decoder and compiler pipeline. Do not bypass decompression failures or permit incomplete shader sets. Old build caches remain untouched; the newer shader chain needs separate caches. Work-cache reuse within the same new engine remains content keyed. Keep generated profiles in this job's own cache to avoid accidental use of earlier provisional surveys.
- Preserve previously configured local Apple SDK/Metal paths when valid, and use existing automatic dependency detection. No Apple binaries, game files or keys are included. A new application directory preserves prior installations and the shared Studio library/settings directory.
- Build to `game.pending.ipa`; publish `game.ipa` only after exit success, input-integrity recheck, registered extracted-module match, ARM64 iOS Mach-O/ZIP validation and title-ID bundle check. A successful structural check is not signing, installation or gameplay verification. Use the report and logs beside the output.

## Windows installation

Finish or stop any previous NXFusion build before opening the new Studio; do not run two large builds on the same machine. Extract the installer ZIP and run `NXFusion-v076-Setup.exe`. It installs per user into a new folder and updates the desktop shortcut. This is an unsigned cross-compiled installer. Or extract the source ZIP and start `Start-NXFusion.cmd`. Preserve `%LOCALAPPDATA%\NXFusionVisualStudio`.

Open Build > Setup all tools. The new adapter and engine are downloaded on first use. Existing detected SDK/Metal/compiler installations are reused. Setup must pass compile, link and Metal probes. Select a game that has a registered exact update; use Game profiles for the actual installed profile catalog. Click Build IPA. With an NSP/XCI input, enter the actual title ID/update in Advanced options and select your own local key file. No old experimental profile option is needed or available in the normal build action.

## Release gate — important

Do not call this a stable public release yet. The new pin is an unmerged PR with successful source/CI checks, not a verified Windows game release. Confirm the actual fresh Windows setup, a registered Switch 1 build to `game.ipa`, signing and gameplay on a supported device, then a registered Switch 2 build, signing and gameplay. Record exact engine, input version, target chip, build report and device result. Test another registered game before making broad claims. Do not distribute personal game dumps, IPAs containing game data, keys, firmware or Apple SDK/compiler files. A14–A16 remain unverified compatibility routes for registered Switch 1 games; A13 is not enabled. No claim of 100% compatibility, improved FPS, or an independent replacement for nxnative.

Persona 3 Reload's newly registered profile is for Switch 2 v262144. The upstream game note reports Mac opening gameplay, not a full iOS IPA build, and explicitly identifies an unresolved 62 GiB Unreal reservation exceeding the iPhone alias region. The new route removes the unnecessary missing-profile survey but does not claim to solve that device-runtime blocker. A previous local matcher patch and a failed Oodle shader extraction are not proof of an iOS fix and have not been silently transplanted into this engine.

## Attribution and references

- NX2Apple (MIT), https://github.com/LNPANDY/NX2Apple/pull/1901 — exact patch-queue candidate. Its checkout retains its license and notices.
- nxnative (MIT), https://github.com/seedds/nxnative/commit/f8a045a7fd8b44a8a252869b19ef37a879891a3f — Persona 3 Reload registered profile and related renderer/parser changes.
- Game-specific limits: https://github.com/seedds/nxnative/blob/deeec402621afe71da9770e8b51f3efbd8186f18/dm/games/040091C0232EE000/README.md
- Prior upstream Windows Oodle worker issue: https://github.com/LNPANDY/NX2Apple/pull/1839 — this release uses conservative serial settings instead of adding an unreviewed decoder patch.
- Third-party source is fetched from pinned repositories at installation, not represented as original NXFusion code. See earlier notices and the upstream license files.
