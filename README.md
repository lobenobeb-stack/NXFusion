# NXFusion 0.36 Beta — Native Engine & UI Update

**Appearance:** Settings → Appearance provides six color themes (Black & White, Pure White, Ocean Blue, Dark Ocean, Midnight, Gray Glass), a local PNG/JPEG/WebP wallpaper picker, adjustable background softening, brightness and panel transparency, and reset controls. Changes preview immediately and persist in the local library settings. Wallpaper images are copied into the local application data folder, resized as needed, and never uploaded. Theme changes do not alter game art, engine versions or build inputs. The layout uses a rounded toolbar, larger game cards and grouped build controls. No resolution or FPS controls added.

Adds an optional **Newer Mac game profiles** engine in Local Build, pinned to nxnative `ba97cd07c1fa52eec29a8476a1e49ef9a268e562` (19 commits newer than the managed engine). Select it, run Set up local engine, choose This Mac (.app), and build your owned game. The separate checkout leaves the managed NXFusion engine and its 13 verified overlay files intact. No GitHub account is needed for local builds. The Windows backend, iOS route and optional cloud builder are unchanged.

| Profile | Version | Evidence |
| --- | --- | --- |
| Elden Ring Tarnished Edition (`0400F5802371E000`) | 1.0.1 / v0 | Upstream Mac development-host boot, character creation and opening gameplay; iOS untested. |
| Xenoblade Chronicles 3 Switch 2 Edition (`040074F013262001`) | 3.0.0 | Upstream M6 development-host opening gameplay; final Mac app and IPA not tested. |

The newer engine includes upstream shader translation, memory/storage-class, NUP extraction, compressed module and controller changes. Four overlay paths changed upstream; the older patches are deliberately not applied to the new engine. No claim that these games work on M3, iPhone or Windows. This update integrates a pinned build route; it does not certify finished game packages or gameplay. See [LOCAL-SETUP.md](LOCAL-SETUP.md), [component notices](THIRD-PARTY-NOTICES.md) and [upstream changes](https://github.com/seedds/nxnative/compare/efdac60a0a3c5d03c83af4bf2bbbf4cfc6629cac...ba97cd07c1fa52eec29a8476a1e49ef9a268e562).

# NXFusion 0.35 Beta — Managed Native Builder

NXFusion provides its own desktop library, artwork integration, local build management, runtime overlay and diagnostics. Import an owned game, configure tools once and build locally without a cloud account. On Apple Silicon, the managed engine now applies and verifies the NXFusion runtime overlay before building. The Windows compiler adapter remains independently pinned. Each successful local build records backend and output provenance. No graphics/FPS settings are added.

See [Local setup](LOCAL-SETUP.md) and [component notices](THIRD-PARTY-NOTICES.md). Physical Windows/Mac game builds and gameplay still require validation. Compiler and SDK tools are installed separately. This release does not claim an independently written translation or shader compiler.

# NXFusion 0.34 Beta — Local Builder / Windows shader preflight

Adds Windows compiler path selection and automatic missing LLVM/.NET/zstd setup using the pinned NX2Apple fetchers. Requires actual ARM64 compile/link and Metal AIR/metallib probe success before local game compilation. No FPS/resolution controls; no GitHub account required for local builds. The Apple tools/SDK and per-game runtime shader capture are not bundled or certified.

Local Build is the default route; no repository or GitHub account required. It uses pinned upstream nxnative on Mac and the credited NX2Apple Windows adapter on Windows. Setup downloads source and Python dependencies; Git, Python and platform SDK/compiler tools still need installation. The local backend does not apply NXFusion overlays or guarantee older-chip compatibility. Cloud builds remain optional in Settings. See LOCAL-SETUP.md.

# NXFusion v0.32 Beta — Native Mac game route

Adds a local Mac Games build tab and a Play on Mac action for `.app` bundles. See [MAC-SETUP.md](MAC-SETUP.md) for the external pinned engine and prerequisites. Existing iPhone workflows remain available. No physical game or desktop binary validation is claimed for this version.

# NXFusion v0.31 Beta — Full-color library

The Qt desktop interface uses black, charcoal and white controls with unchanged full-color SteamGridDB images. Import a local package, enter your own SteamGridDB API key in Settings (https://www.steamgriddb.com/profile/preferences), and use Find artwork to select an exact game edition. The key is session-only, or supplied through STEAMGRIDDB_API_KEY; no key is packaged or written to the library. Imports and selected builds try an exact name match when configured. Only game names and IDs are sent to SteamGridDB; no game files or keys are uploaded. Cached heroes, landscape covers and icons remain available offline. Unavailable art falls back to local art or initials. SteamGridDB is community artwork, not necessarily publisher-official. No downloaded artwork is bundled in the source release.

Run Actions > NXFusion Desktop 0.31 Beta for NXFusion.exe and NXFusion.dmg; the game workflow still produces nxfusion.ipa. No new runtime, GPU or older-device compatibility changes. Live SteamGridDB requests require a valid user key. Native desktop packaging and device gameplay require separate testing.

# NXFusion v0.29 Beta — Fusion Studio

This is a source overlay for the supplied nxnative archive at commit
`efdac60a0a3c5d03c83af4bf2bbbf4cfc6629cac`, not a second launcher or a new independent runtime.
The upstream MIT license is included. The pinned source inherits upstream profiles;
new titles follow the original survey/provisional-profile pipeline. Profiles and successful
packaging do not prove gameplay. No copyrighted game data, game keys, or signed IPA is included.

## v0.30 Beta — Studio and source-bound builds

- Original Qt/PySide6 library and build studio with drag-and-drop game-file import, title-ID hints from filenames, local sidecar artwork, embedded IPA icon import and a generated placeholder when artwork is absent. Encrypted NSP/XCI artwork is not extracted; choose a local cover manually. Metadata hints are not proof of title identity.
- Choose an original NSP/XCI/NUP/NX/NSZ/XCZ/ZIP package and the base title ID. The desktop build command hashes the local file and passes the expected SHA-256 to the existing private builder. The runner checks the actual downloaded file before unpacking. No automatic cloud upload: configure `GAME_ARCHIVE_URL` to that exact privately hosted file, and any required keys as private repository secrets. For multiple games or updates, use the correct ZIP. This does not change the engine or bypass platform signing.
- Real GitHub run listing and selected-run job stages, validated download to a separate run folder as `nxfusion.ipa`. A successful build or download does not mean a game boots. Preflight-only builds produce no IPA.
- **Desktop binaries:** in Actions, run **NXFusion Desktop 0.30 Beta** (`desktop-release.yml`). Windows runner packages `NXFusion.exe`, Apple silicon macOS runner packages `NXFusion.dmg` with the app. Download the respective Actions artifacts. Neither is included in this source ZIP. Release signing/notarization is not configured. GitHub CLI must be installed and authenticated separately for private builds.
- Run from source with Python 3.12 and `python -m pip install -r requirements-desktop.txt`, then `python studio.py`. Older `desktop.py` is retained as a fallback. No new graphics engine patches; A14–A16 Switch 1 beta and all other existing chip routing remain unchanged. Native Qt GUI checks and macOS game compilation run in CI; physical device testing remains necessary.

## v0.29 Beta — Fusion Studio

- Redesigned local-first Library with a featured game banner, horizontal cover shelf, search, editable local cover art and persistent package metadata. Import your own IPA or macOS .app; a verified private download is automatically registered. Removing a library entry never deletes the original package. An IPA is located in Explorer/Finder, not played on Windows. macOS can open a locally installed compatible .app.
- Four working views: Library, Builds, Performance and Settings. Build dispatch, run refresh, and checksum verification remain private GitHub CLI operations. Performance compares local guest logs and does not upload them. Settings store preferences, never keys or login tokens.
- Python 3.10+ with Tk; Pillow is optional for covers and geometric artwork (`python -m pip install Pillow`). The fallback UI remains usable without it. GitHub CLI is required for remote builds, not local browsing. On macOS install a Python distribution with Tk support.
- Desktop UI only: no new shader changes, gameplay optimizations or old-chip Switch 2 support. Local imports are unverified; downloaded package integrity is not a gameplay test.

## v0.28 Beta — Desktop and private IPA downloads

- Windows and macOS: launch `desktop.py` with Python 3.10+ (Tk) and authenticated GitHub CLI. Use `Start-NXFusion.cmd` on Windows or `Start-NXFusion.command` on macOS. Builds run on the configured Mac runner, not on Windows.
- Enter your private builder repository (not the public source repo), title ID, game format and chip. The app dispatches the existing workflow using its configured private secrets, lists recent runs, and downloads the validated `nxfusion.ipa` with matching SHA-256 into a run-specific folder. Never publish game IPAs or keys.
- Compare two guest logs with `python benchmark.py baseline.log candidate.log`. Matching game profile/GPU and comparable frame counts are required; manually match game version, scene, settings, device and OS. No speed or graphics superiority is established by these summaries alone.
- A14–A16 Switch 1 remains beta, not device verified; Switch 2 is not enabled on these chips. Do not force the A20-only NX18 runtime onto unsupported devices.
- No new renderer, shader fix or on-device benchmark is claimed. Existing source overlays and engine pins are unchanged.

## v0.27 — Build validation and test backlog

- New `ipa_guard.py` checks the main executable for a thin ARM64 iOS device Mach-O and valid load-command bounds. It rejects simulator/macOS binaries, unsafe ZIP member paths and duplicate members. The build report includes binary metadata. This does not prove signing, valid instructions for each chip, or gameplay.
- `game-test-backlog.json` contains 98 title/platform leads from the supplied lists (50 Switch, 48 Switch 2, including editions and DLC). They start untested. `backlog.py` matches normalized names against the selected engine's actual profile inventory without inventing IDs. Ambiguous names remain ambiguous; no match is not proof of incompatibility. The workflow includes `backlog-matches.json`.
- The selected engines and all 13 NXFusion overlay files are unchanged. Legacy A14–A16 remains a Switch 1 experiment. NX18 X2.0.2 stays isolated on A20; PC source workflow remains available. No new graphics fix or universal game support is claimed.
- Switch 2 games have a larger memory budget than Switch 1. A CPU-compatible device still needs correct graphics translation, system service behavior, and enough memory. Do not force extra memory, ignore shader mismatches or disable thermal protections.
- For private testing run source checks, preflight, build, then test boot, graphics, audio, controls and save/reload. Record actual results in the local ledger. The 1,000-game goal is not a verified count.

## v0.26 — A14/A15/A16 beta build route

- Older chips use the isolated, pinned [NXNative PR #488](https://github.com/seedds/nxnative/pull/488) CPU BC texture decoder (`9f2a895c56bd62422e901d70e0a982036c876749`). The PR was closed without merging and the authors did not test it on A14/A15/A16 hardware. Decoded textures use substantially more memory. This is not a guarantee that a game boots or renders correctly.
- Select `engine: auto` (or `nxnative-legacy-a15-a16`), explicit `target_chip: a14`, `a15` or `a16`, your Switch 1 `game_title_id`, `program: auto`, `fps_mode: engine-default`, `memory_mode: engine-default`, `game_format: zip/nsp/xci/nsz/xcz`. Run `preflight_only: true` first. This runs a target-CPU compiler probe and the branch's BC decoder CPU tests on the Mac runner, not on an iPhone. Handheld mode, no Metal 4 pipeline archive, and capability-based BC fallback are retained. The older builder lacks the new `--title-id`/`--program` flags; the output profile and bundle identity are checked instead. NX/NUP, Switch 2 and nonzero programs are excluded from this route.
- A14 (iPhone 12 family), A15 (iPhone 13 family and iPhone 14/14 Plus), A16 (iPhone 14 Pro and 15/15 Plus) are beta only. The legacy project requires iOS 26 or later. NX18 X2.0.2 remains A20-only for the iPhone workflow. No new GPU decoder, shader fix or hardware validation is claimed.
- `python3 runtime_log.py gameapp.guest.log --expected-commit <full engine SHA>` produces a redacted numeric report of the latest boot, frame timings, GPU memory, thermal and fault indicators. It cannot prove correct graphics or gameplay. Keep raw logs private.
- `playtest.py` now accepts validated pinned NX18 and legacy build reports as well as overlay reports. Counts remain per engine revision, and tester-reported evidence is not independent verification.
- Public source checks need no games. Build commercial game IPAs only in a private builder repository. Keep game files, keys and logs out of public releases.

## v0.25 — Isolated NX18 X2.0.2 route

- `auto` selects the exact NX18 X2.0.2 release (`672d855e36cf182402a01ad20d00730eec1712a0`) for an explicitly supplied 0400-series base title ID on A20, with auto/program 0. This is an ID hint, not proof of platform or compatibility. For unknown IDs, select `nx18-x2-release` explicitly; automatic routing retains NXFusion otherwise. Switch 2 Edition sibling programs are not supported by this NX18 release; use NXFusion betaly instead. No fallback after a failed build is automatic.
- NX18 gets a standalone NUP or NX directly. Mixed containers are rejected rather than silently choosing one. Dump folders remain supported. The original release wrapper, shader chain, compiler lock, Dynamic Fit, handheld defaults and memory management stay intact. No NXFusion overlays are applied to NX18. The pinned release refuses the untested-compiler override.
- The release incorporates NX18 X2.0.1's fix for premature render-target release under ample memory, and X2.0.2's iPad CPU-check fix. This builder currently targets iPhones, not iPad. These fixes are inherited, not authored here or verified on our devices.
- Keep FPS, memory and display settings at engine-default initially; use Balanced/Handheld in NX18 and leave frame generation off while investigating graphics. Do not force an older engine's Metal switches into NX18. If graphics are wrong, share the new run's log and screenshots; do not reuse shader libraries from a different engine.
- Build reports record runtime family and explicitly leave graphics accuracy and device gameplay unverified. No new runtime or shader fixes are claimed by NXFusion v0.25. Requires GitHub macOS compilation and device testing.
- Credits: [NX18](https://github.com/kencalx/NX18), [X2.0.2 release](https://github.com/kencalx/NX18/releases/tag/X2.0.2) (MIT), and [NXNative](https://github.com/seedds/nxnative) (MIT). Retain their license notices and dependency licenses; the NX18 source is fetched separately at build time.

## v0.12 changes

* Validate the MOD0 header and signed dynamic offset before pointer arithmetic; bound the dynamic-table walk and require a terminator.
* Validate DT_SYMENT, DT_STRSZ and symbol-table alignment. Check every symbol name against the last valid terminator before building the hash. Retain a bounded compatibility fallback if DT_STRSZ is absent.
* Local C harness passes 23 parser cases (19 new) with GCC and Clang, including ASan/UBSan. Previous relocation tests pass. This is metadata hardening, not a confirmed game-specific compatibility fix.
* The CI manifest accepts the pinned upstream, previous exact overlays or already-patched files, with a new backup suffix.

## v0.9 changes

* Check compressed RELR relocation tables for alignment, length, bounds, cursor overflow and valid target addresses before writing any slot. Validate the whole compressed table before applying it, rejecting nonmonotonic/duplicate runs and self-overlapping table writes. Sparse bitmaps can end at the guest boundary without constructing invalid pointers.
* Protect signed code and the host key page from both RELA and RELR writes; legitimate relocations to non-executable read-only-data mappings (writable during relocation) remain allowed.
* Validate RELA, PLT and RELR table lengths and addresses; reuse those descriptors in load-hash diagnostics.
* Accept a clean pinned source or the exact v0.8 overlay when applying this version. Keep backups and reject unexpected revisions.
* The actual changed RELR walker and table parser passed 21 synthetic scenarios on GCC and Clang with ASan/UBSan. Prior parser and relocation harnesses passed again. These are host-side tests, not an Apple build or a game run.
* No new Jump Force-specific fix: its observed null dependency is still unresolved. The new RELR support primarily guards newer SDK layouts. The strict validation can reject unusual tables; device testing is needed.

## Previous changes retained

* Prefer DT_HASH's explicit symbol count, with a bounded fallback; retain v0.6's symbol-count fix.
* Handle R_AARCH64_NONE as a no-op without accessing its target or symbol.
* Allow only the supported RELA types to enter pointer relocation. Reject out-of-range/misaligned
  slots and symbol indices before using them. Unknown types fail explicitly rather than being
  written as ABS64. This may reject previously tolerated layouts; test each title.
* Do not write TLS relocation types 1028–1031 as ordinary symbol pointers. The default rejects
  them. Beta opt-in `DM_FUSION_GUEST_TLS=1` defers them to the linked guest SDK **only**
  if that SDK is known to initialize them. Isolated NROs still reject TLS. This is not a generic
  implementation of TLS. The approach was informed by S2Arm's relocation classification,
  https://github.com/jhaizhou-ops/S2Arm/blob/ddd30128fea9a55efb692217aa79cb83e2b28c87/runtime/src/reloc_class.h .
* Apply the same classification to startup relocation, NRO rebind, isolated NRO loading and
  load-hash logging. Deferred TLS slots are not normalized by the hash diagnostic.
* Build workflow based on the user's provided V6 YAML; NXFusion and Jump Force modes pin the
  source, apply the actual overlay and include its hash manifest with the output. Add explicit
  package version selection (auto or v<number>), leave memory mode selectable instead of forcing it.

## Windows / GitHub Actions

1. Extract the CI-Builder folder. Upload its contents (including `.github/workflows/build.yml`,
   `apply.py`, `manifest.json`, `overlay/`) to the root of your private builder repository. Replace
   the prior build.yml if desired; avoid leaving duplicate workflows. Keep your own existing secrets
   `GAME_ARCHIVE_URL` and, for encrypted inputs requiring keys, `KEYS_BASE64`. Do not share either.
2. Actions → NXFusion - v0.29 Native Source Builder (Beta) → Run workflow.
3. For Jump Force choose `nxnative-jump-force`, `a20`, title `0100183010F12000`, `game_version: v458752` (or auto; the dedicated mode selects v458752), `sonic_update: auto`, `program: auto`, `fps_mode: engine-default`,
   `memory_mode: engine-default`, `crimson_launcher: false`, correct game_format. Leave untested Metal
   and shader workarounds off. For older Jump Force updates select general nxfusion mode instead; they are not supported by the official 1.08 profile.
4. For another Switch/Switch 2 title select `nxfusion`, `a20`, the actual title ID (or leave blank for
   upstream detection), and correct input format. Start with auto version and engine defaults.
5. Optionally set preflight_only first to check the source and tools without game download. A full run
   needs an eligible Apple Silicon runner, Xcode/Metal matching the upstream chain, and space for your
   files. Runner access/billing may block the job. A successfully packed IPA still needs appropriate
   signing and real iPhone tests. Do not distribute private game builds.

## Local source setup

On Windows, extract the supplied upstream ZIP and apply from this package:

    py -3.12 .\apply.py "C:\path\to\nxnative-main"

The installer refuses different source hashes and backs up originals. A second invocation does not
rewrite files. This does not compile iOS on Windows. The optional full source ZIP already has the patch
applied. On an Apple Silicon Mac with upstream prerequisites installed, use the engine's real builder:

    python3 scripts/build_ipa_from_nsp.py /path/to/your/game --title-id 0100183010F12000 --platform ios -o /path/to/JumpForce.ipa

See upstream docs/development.md for prerequisites, supported inputs and build steps. No heap-check
skip is forced by this update. The original per-game bring-up instructions remain in docs/agents/.

## Verification and limits

v0.8 local GCC and Clang tests with address/undefined behavior sanitizers exercised the actual relocation
loops and parser. Four parser scenarios and fourteen symbol-count assertions passed on both compilers.
Overlay application, reapplication and source mismatch rejection passed against the uploaded archive.
Workflow YAML and Bash syntax validated. No Apple runtime compilation, GitHub job, or iPhone game
run was performed. Previous bespoke Jump Force crash probes are not included in this rebase. This
release does not claim to fix Jump Force's null allocator or prove the TLS path on a real game.
Jump Force v1.04's observed startup crash uses an ordinary RELATIVE slot; the new change is not a
verified root-cause correction. Test the newest owned update with this source; if it still fails,
collect a fresh gameapp.guest.log with exact build IDs, rather than applying an arbitrary allocator patch.

The supported target is the Nintendo Switch family, not every Nintendo platform. Profile counts are measured from the selected engine rather than hardcoded. No universal compatibility claim is made.

## v0.14: newer SDK relocation alignment

`dm/tools/mod_layout.py` now preserves NONE and guest-managed TLS relocations during 4 KB to 16 KB page relayout. TLS destination offsets move; TLS addends remain unchanged. Table bounds and descriptor width are checked. Guest TLS remains beta and opt-in at runtime, not a new default. Fourteen table-level regression tests and 56 desktop/reference tests pass; the existing C loader/relocation harnesses pass under GCC and Clang. Full rewriter integration is not run here (Capstone unavailable), and no Apple game execution has been tested. Read `RESEARCH-v0.14.md` at the distribution root for provenance and limitations.

## v0.15: build choices and Jump Force
`nxnative-jump-force` uses the NXFusion source with the restored build-gated Jump Force probe. Set `game_version` to `v196608` if that is the locally owned update. After rebuilding, collect the guest log lines beginning `NXFusion JF` along with the crash/backtrace. Do not interpret early nulls as failure without comparing the crash-time state. The probe does not modify the game.
`nx18-x2-release` now checks out exact X2.0.2 commit 672d855e36cf182402a01ad20d00730eec1712a0. This is an isolated reference build option for Switch and Switch 2 on supported A20 iPhones, not a merged runtime. The official NX18 release script is used and its own shader chain is retained. No hosted build or playtest was run here.

## v0.16 — compressed relocation page layout

The `dm/tools/mod_layout.py` rewriter now decodes DT_RELR into individual destination offsets, shifts each destination and implicit addend, and re-encodes the table with an updated DT_RELRSZ. The original algorithm shifted the explicit address but not the bitmap's interpretation across a moved-data boundary. The fix validates table and slot bounds, alignment, duplicate destinations and addend overflow. If the corrected encoding exceeds the original table capacity it fails rather than expanding into neighboring metadata. This is a synthetic regression, not evidence that a commercial game uses the failing layout. Eleven new table-level tests passed locally. Full NSO/NRO integration is included in CI and needs Capstone; Apple hardware validation is still pending. No graphics or Jump Force game-code fix is claimed. The v0.15 NX18 X2.0.2 alternative and Jump Force diagnostic remain intact. Use the existing Jump Force scanner and a fresh device log to establish its specific root cause.

## v0.17 — official Jump Force 1.08 integration

Pinned upstream: https://github.com/seedds/nxnative/commit/3aa687c2380c85d4ddd7cf6ce1a6b2745a9e4e67
Comparison: https://github.com/seedds/nxnative/compare/5e76f31a9b7418c1f7b80ce94f94a902a2274386...3aa687c2380c85d4ddd7cf6ce1a6b2745a9e4e67
The GitHub comparison reported 16 commits and no changed paths among the 13 overlay files. All 13 packaged overlay SHA-256 hashes match the manifest; the original source hash checks remain mandatory on CI. The newer upstream adds the official Jump Force 1.08 (v458752) profile, Unreal allocator/SSL and graphics changes. The official profile is checked in CI and dedicated mode selects v458752, rejects provisional fallback messages and validates the packed title/version. The old build-specific diagnostic remains gated to its original main build ID; it is not a 1.08 patch. Upstream reports Mac development-host opening/avatar creation and stationary tutorial tests, not iPhone, full combat, online or DLC verification. This update is not a verified iOS gameplay fix. The older 1.04 (v196608) input cannot use the new profile; obtain the update through your own legitimate game copy. No game data included. The archive is a CI package, not a complete local source distribution.

## v0.18 — release preparation

Keeps the same upstream commit and all 13 source modifications as v0.17. Adds an early package integrity test, a source-only GitHub Actions workflow with no game inputs or secrets, and private IPA build provenance (`build-report.json`). The supplied v0.17 run #8 succeeded in 31m 4s and reports all 13 source files applied, 34 Python tests and 44 Jump Force diagnostic assertions passed. Its excerpt does not establish game identity, selected version or device gameplay. This is build evidence, not a compatibility claim. The v0.18 workflow itself requires a new CI run.

Public release: distribute source, overlay, tests and documentation, with the upstream MIT notice. Keep the game-building repository private, and never upload game files, game keys, download secrets, commercial shader caches, or game IPAs to a public repository/release. The source-checks workflow can run in a public repository; the IPA builder intentionally refuses public repositories. Use separate public source and private build repositories.

Before uploading a new package, run `python verify_package.py` and `python tests/test_verify_package.py`. On Windows use `py -3` in place of `python` if needed. Record actual iPhone model, OS, game update, engine commit, boot, gameplay and stability for every compatibility claim.

## v0.19 — Switch and Switch 2 compatibility triage

Retains the v0.17/v0.18 engine pin and all 13 overlays. Generates a profile catalog and requested-title/version report from the actual checked-out engine. 0400-series IDs are only a family hint; neither a profile nor a listed version verifies the input build ID or device gameplay. General NXFusion/NXNative modes pass a standalone NUP directly to the CLI; mixed folders still go through upstream discovery. NX18 remains an isolated reference engine, not merged. The build report captures provisional-profile warnings, not raw private build logs. No new runtime support is claimed.

For a Switch 2 game, select nxfusion, actual target chip, nup for your standalone owned NUP, or zip for your supported dump, title ID if known, auto version and engine-default settings. Run preflight first if desired. Unknown titles may still receive provisional profiles; investigate failures individually. The catalog is included in private build outputs. Local inventory: `python compatibility.py catalog /path/to/engine output --title 0400000000000000 --version auto` (example ID only). Run `python tests/test_compatibility.py` before publishing.

## v0.20 — 1,000-title device testing target

The engine pin and all 13 source overlays are unchanged. This release adds a local playtest ledger, not new runtime compatibility. It tracks distinct titles, versions, device/OS, exact IPA digests and engine revision. The count starts empty. A tester-reported playable observation requires at least 30 minutes, working controls/audio/graphics and save/reload. Titles with conflicting crash reports are excluded from the conservative count. A 1,000-title synthetic regression tests counting capacity only. No independent gameplay verification is implied.

After building and testing your own game, place its private `build-report.json` next to the extracted package. Example (substitute actual title/device/OS and tick only checks actually performed):

    py -3 playtest.py record playtests.local.json build-report.json --title 0100183010F12000 --device "iPhone 18 Pro" --os "27.0" --outcome playable --minutes 30 --controls --audio --graphics --save-reload
    py -3 playtest.py summary playtests.local.json --commit 3aa687c2380c85d4ddd7cf6ce1a6b2745a9e4e67 --builder-version 0.20

Use `--outcome boots` or `--outcome crash` for partial results. Optional `--device` on summary limits it to one device model. Keep the ledger private unless reviewed and deliberately published. Never publish game files, logs with private data or keys. A passing 30-minute test is not a guarantee of full-game completion, online functionality, or every device.

## v0.21 — upstream runtime rebase

Pinned upstream: https://github.com/seedds/nxnative/commit/da369ef9ada79aa25fa128e0fb8da2711aedceb2
Comparison: https://github.com/seedds/nxnative/compare/3aa687c2380c85d4ddd7cf6ce1a6b2745a9e4e67...da369ef9ada79aa25fa128e0fb8da2711aedceb2

This update incorporates 26 upstream commits, including ten added profile files (some are programs of the same collection), updated shader/pipeline data, stencil rendering fixes and guest file-backed BSS handling. Three overlapping NXFusion overlay files were manually reconciled: dm/host/dm.h, dm/host/loader.c and dm/tools/patch_nso.py. The old upstream SHA-256 digests matched the previous manifest; new digests were calculated from the fetched upstream file text. The remaining overlay paths were unchanged in the comparison. Clean CI still checks every hash before copying. The patch rewriter now passes UE_CVARS to game stubs, required by the newer Jump Force combat timing fix. The upstream profile documents Mac offline combat and lighting tests; iPhone play remains unverified. New profiles include DREDGE, Sayonara Wild Hearts, Dicevaders, StarVaders, The Wolf Among Us Remastered, Assassin’s Creed The Ezio Collection and Tears of the Kingdom Switch 2 Edition. Profile inclusion is not device verification.

Test the updated workflow with preflight_only enabled first. Do not distribute commercial game IPAs or claim 1,000 playable titles. The previous v0.20 ledger observations remain historical; use --builder-version 0.21 and the new engine SHA for new tests.

## v0.22 — separate PC source-port workflow

The Nintendo engine and 13 overlays remain identical to v0.21. The new manual
`pc-port.yml` workflow builds an already iOS-ready C/C++ CMake app target or
an exported Xcode project/workspace. It verifies a device arm64 Mach-O and
packages an unsigned IPA. It does not translate Windows EXEs/DLLs, implement
Win32, convert DirectX, or port arbitrary game engines. Unity, Unreal and
Godot source projects require an iOS export/port first. A Windows game folder
without source is insufficient. No game licenses or developer accounts included.

### Try it

1. Upload the package contents to the root of your private GitHub repository.
   Preserve both `.github/workflows/build.yml` and `.github/workflows/pc-port.yml`.
2. Actions → NXFusion - v0.29 PC Source Port Builder (Beta) → Run workflow.
3. For the original bundled smoke example, leave `source_path` as
   `examples/pc-port-smoke`, `target` as `FusionSmoke`, `app_name` as
   `FusionSmoke.app`. Run preflight first; then start a new run with it off.
4. For your own authorized project, place source in an authorized tracked private repo subfolder (e.g. `ports/my-game`; `pc-source/` is ignored by Git)
   and enter its exact repository-relative CMake folder or .xcodeproj/.xcworkspace
   path, scheme/target and app bundle name. Include required dependencies and
   shared Xcode schemes. The workflow does not install game-specific SDKs.
5. On success download the artifact `NXFusion-PC-Source-Port`. The archive is
   unsigned and requires valid iOS signing; a build is not gameplay validation.
   Artifacts are uploaded only in private repositories.

Local preflight on Windows: `py -3 pc_port.py --source examples/pc-port-smoke --preflight`.
For a CMake project, the target must already support iOS, including graphics,
input and file paths. The example is original C game logic with a UIKit front
end, not a conversion of a commercial game. Python tests are runnable on Linux
and Windows; the actual Xcode build is pending Apple-runner validation.
Do not upload proprietary source/assets without authorization.

## v0.23 — Switch 2 reliability preview

Pinned upstream `efdac60a0a3c5d03c83af4bf2bbbf4cfc6629cac` (three commits beyond v0.22), including Metal shader cache and graphics fixes. The upstream comparison reported no overlapping changes in the original overlay paths. All 13 local overlay files and the PC source-port workflow remain in place. On a fresh runner the normal hash guards must still pass.

NUP selection now tolerates common archive metadata and README files, while preserving mixed game/DLC inputs and dump layouts. `switch2_profile_policy=warn` permits beta builds; `require-profile` rejects explicitly requested 0400-series titles or versions missing from the inventory and rejects provisional/unmatched logs. The 0400 ID family is a hint, not proof of platform or gameplay. Specify your actual game title ID for the strict option. Leave game version and FPS at engine-default/auto and use the actual device chip. Do not disable safety checks to force unsupported builds. A build, matching profile or valid IPA does not establish playable gameplay. No new iPhone device validation was performed; 100% Switch 2 compatibility is not claimed.


## v0.24 — Both Nintendo Switch generations

The upstream revision and 13 runtime overlays are unchanged from v0.23. The builder now accepts explicit nonnegative program indexes up to 4095 (upstream still validates whether the game contains that program), replacing the old 0–2 selector. `game_profile_policy` replaces `switch2_profile_policy`: `warn` permits beta titles from either generation, and `require-profile` checks both generations and requires a non-provisional profile ID in the build log, including auto-detected titles. Explicit multi-program inputs defer strict validation until the actual profile is selected. A missing warning is no longer sufficient for strict mode. This is a log-based check, not an independent build-ID or device test. Private failed builds can upload a small diagnostic JSON (stage category, profile status and ID) without copying raw logs, keys, game files or IPAs into that artifact. The PC source workflow remains separate. No new game playability or device support is claimed. Use engine-default FPS and memory while diagnosing compatibility, and supply your own authorized files privately.
