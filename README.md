For the independent iOS builder, see [NXFusion Mobile 6.3 development](mobile/core/README.md). This branch packages existing iOS apps and inspects Switch files. Commercial game conversion and gameplay remain unavailable.

# NXFusion v0.77 — Windows & Apple Silicon

Start with [UPDATE-077.md](UPDATE-077.md) for the current Studio, registered game build and GitHub Actions setup. Older notes below are retained for historical reference.

See [NVN engine validation](ENGINE-NVN.md) for the optional renderer changes, ARM64 and shader coverage, and hardware checks required before release.

# NXFusion v0.76 — Registered-profile engine integration

Current validation build: [UPDATE-076.md](UPDATE-076.md). The older releases below are historical.

# NXFusion v0.75.1 setup update

See [UPDATE-0751.md](UPDATE-0751.md) for the current installation workflow. [UPDATE-075.md](UPDATE-075.md) describes the existing engine and device limits. Older instructions below are historical.

# NXFusion v0.74 — Full Studio / Experimental Source Sync

See [UPDATE-074.md](UPDATE-074.md). Complete workspace with optional pinned December 9 source merge, existing build route, ASTC code and all previous features retained. Actual remote source merge and commercial gameplay remain unverified. Historical release notes follow.

---

# NXFusion v0.73 — Automatic Build Setup

See [BUILD-073.md](BUILD-073.md). The Build IPA button accepts an owned, unencrypted NUP or complete extracted dump with the title and update fields left blank/Auto. The selected build still uses the attributed managed upstream runtime; no new commercial-game runtime was implemented. Persona 3 Reload Switch 2 is not verified on Windows or iPhone. Historical release notes follow.

---

# NXFusion v0.72 — NUP Input Hotfix

See [INPUT-072.md](INPUT-072.md). Actual upstream game builds are now the primary Build Studio action. The independent mode remains analysis-only.

---

# NXFusion v0.71 — Optional Upstream Build Mode

See [UPSTREAM-071.md](UPSTREAM-071.md) for the new opt-in, managed source-fork build route. Independent Core is retained; upstream gameplay is not independently verified. Historical release notes follow.

---

# NXFusion v0.70 — Independent Kernel Events

**Current release:** [CORE-070.md](CORE-070.md). Original C++ kernel event subset, expanded A64 compiler, and updated diagnostic app. Independent commercial game execution remains unfinished. Historical notes follow.

---

# NXFusion v0.69 — Independent Switch 2 Input & AOT

**Current release:** [CORE-069.md](CORE-069.md). Direct verified unencrypted NUP ExeFS preparation, new C++ AOT instruction support, and improved game file selection. No mandatory external runtime. Full commercial game compilation remains unfinished. All earlier release notes below are historical.

---

# NXFusion v0.68 — Independent AOT Compiler

**Current release:** [CORE-068.md](CORE-068.md). Original C++ region compiler with control flow, checked guest memory, and diagnostic iOS app integration. No mandatory external runtime. Full commercial game compilation remains incomplete.

---

# NXFusion v0.67 — Independent Core Workspace

**Current release:** [CORE-067.md](CORE-067.md). The default interface does not require an external source checkout. Native game IPA compilation is not implemented in independent Core; previous source-fork build instructions below are historical and optional CLI-only. Windows launcher and installer have been cross-compiled, not run on Windows. Python 3.12 required.

---

# NXFusion 0.66 — Game Build Compatibility

Read-only game/profile verification, actual dump identity and executable ID checks, NUP metadata checks, and build-time rejection of known mismatches. See [GAME-COMPAT-066.md](GAME-COMPAT-066.md). The C++ engine and console library from 0.65 are retained. No universal gameplay guarantee.

# NXFusion 0.65 — Parallel C++ Texture Engine

Bounded parallel decoding in the custom native bridge, faster RGBA row copies, serial/parallel regression coverage, and a repeatable CPU benchmark. All 0.64 console UI and artwork features retained. See [CXX-065.md](CXX-065.md). This does not replace the external renderer or verify gameplay.

# NXFusion 0.64 — Console Collection & Artwork

New: a full-window horizontal game-cover carousel, cinematic local backdrops, favorite/search/sort controls, keyboard navigation, automatic dump and built-bundle icon discovery, and build output linking. See [UI-064.md](UI-064.md). Existing engine and build tools retained. No commercial artwork is bundled; actual gameplay and GPU support remain unverified.

# NXFusion 0.63 — Weekly Studio Update

- New dashboard, grouped scrollable Build page, build history, library sorting, collapsible console and retained 11 themes.
- Actual shipped ASTC shader compiler check added to Windows preflight; CPU route remains default.
- Toolchain-aware cache identity, isolated keyed inputs, small C++ BC2 optimization.
- 180 Python passes, 3 Arm decoder skips; 8/8 native targets passed. Independent Mesa ASTC checks and seven UI pages passed on Linux.
- External Windows compilation and iPhone gameplay remain unverified; no internet multiplayer or universal compatibility claim.
- Start with `Start-NXFusion.cmd`; see [RUNTIME-063.md](RUNTIME-063.md).

---

# NXFusion 0.62 — NVN Packaged Texture Integration

- Exact-source opt-in GPU ASTC hook at the existing Windows renderer packaged-texture call site; original CPU BC1–BC7 route remains default.
- Guarded source installation, rollback, renderer audit and LAN peer configuration.
- 177 Python passes, 3 Arm-specific skips; 8/8 native C/C++ tests passed. Five UI pages tested.
- Full external renderer compilation and iPhone execution not verified. No universal compatibility or performance claim.
- See [RUNTIME-062.md](RUNTIME-062.md).

---

# NXFusion 0.61 — GPU Dispatch & Fallback Bridge

- New C++ mip-chain GPU dispatch planner and Objective-C++ Metal bridge, using existing fused MSL shader.
- Opt-in GPU BC1–BC3 linear ASTC conversion with native BC priority and whole-texture CPU fallback.
- 12,675 padded-layout checks plus boundary tests; 8/8 native targets passed. 169 Python passes and 3 Arm decoder skips.
- Apple SDK and GPU execution unavailable; production NVN2, A13–A16 gameplay, multiplayer and universal compatibility remain unverified or incomplete.
- See [RUNTIME-061.md](RUNTIME-061.md). Existing UI and Windows build route retained.

---

# NXFusion 0.60 — Independent ASTC Verification

- Actual independent Mesa software ASTC decoding; corrected production C patch interpolation and exact-source upgrade guards.
- 1,024 endpoint/weight blocks, 3,072 additional C++-encoded BC blocks, nine partial mip fixtures independently checked.
- 169 Python passes, 3 Arm-specific skips; 7/7 native tests passed. Five Studio pages tested.
- Windows retains Arm decoder validation and local compilation; Linux adds opt-in `--mesa` verification.
- Full upstream renderer and iPhone gameplay not tested here; no universal compatibility or speed superiority claim.
- See [RUNTIME-060.md](RUNTIME-060.md).

---

# NXFusion 0.59 — Production Renderer Validation

- Added a fresh independent CPU corpus validation gate before installing the proposed production ASTC renderer optimization.
- 14 BC format variants, 1,792 planned synthetic cases per renderer, guarded padded upload checks, independent ASTC error comparisons.
- 162 Python tests passed, 3 skipped; 7/7 native C/C++ tests passed. The full upstream corpus run requires the actual checkout and an installed Arm decoder, neither available here.
- GPU integration, older-iPhone gameplay and online multiplayer remain incomplete or unverified. No universal compatibility claim.
- See [RUNTIME-059.md](RUNTIME-059.md). Existing Windows builder and interface retained.

---

# NXFusion 0.58 — Local Runtime Integration

- Experimental exact-source CPU ASTC weight-selection improvement for the Windows fork's production renderer; installed only with explicit approval.
- Local game compilation now performs actual configured-toolchain SDK, Mach-O and Metal probes before starting expensive game compilation.
- 152 Python tests passed, 3 skipped; 7/7 C/C++ tests passed. The C source insertion compiled and passed 500 synthetic block checks in a standalone harness.
- Full Windows game builds, Apple GPU execution, older-device gameplay and online services remain unverified or incomplete. No claim of universal compatibility.
- Existing game library, eleven themes, and local source-fork build route retained. See [RUNTIME-058.md](RUNTIME-058.md).

---

# NXFusion 0.57 — Texture Quality & Device Validation

- Native C++ and experimental Metal ASTC weight selection now minimizes peak channel error. On 1,000 synthetic blocks, 785 improved compared with v0.56, 215 were unchanged, and none regressed in predicted maximum channel error.
- Original iPhone diagnostic now covers six BC1–BC3 endpoint/gradient fixtures and emits a package-specific report. Build → GPU report checks the copied report against the original unsigned package and build metadata.
- 145 Python tests passed, 3 independent decoder tests skipped; 7/7 C/C++ CTest targets passed on Linux.
- Actual Metal execution, production custom NVN2 integration, Windows game IPA builds, older-iPhone gameplay and online multiplayer remain unverified or incomplete. These are source and synthetic test results, not a commercial gameplay benchmark.
- All eleven themes and the local Windows source-fork build route are retained. See [RUNTIME-057.md](RUNTIME-057.md).

---

# NXFusion 0.56 — GPU Verification & Memory Optimization

New: direct padded-row C++ ASTC conversion, uniform-block fast path, and a standalone original iPhone GPU diagnostic IPA source/build option. See [RUNTIME-056.md](RUNTIME-056.md) for scope and hardware verification.

- C++ and experimental Metal two-mode ASTC encoder: 321/1000 synthetic blocks improved predicted peak error, no regressions against the previous candidate; 16-byte blocks retained.
- Content-addressed Windows build cache, isolated dirty-engine jobs, input mutation detection and exact IPA/report verification with ZIP payload CRC checks.
- 135 Python tests passed, 3 independent decoder tests skipped; 7/7 native CTest targets passed on Linux.
- Real GPU and Windows/iPhone execution remain unverified. No production GPU ASTC integration or universal compatibility claim.
- All 11 existing themes, game library, and local source-fork Windows build route retained. See [RUNTIME-056.md](RUNTIME-056.md).

---

# NXFusion 0.54 — Renderer Compatibility

- Native BC4/BC5 UNORM channel support, compact R8/RG8 fallback and direct decode from padded rows.
- Read-only renderer source audit in the Studio and Windows build reports.
- Actual pinned Windows fork contains integrated CPU BC1–BC7 conversion and CPU ASTC; this is not the separate experimental GPU kernel.
- 128 Python tests passed, 3 independent-decoder tests skipped; 7/7 native CTest targets passed on Linux.
- Apple hardware, independent ASTC decoder, optional upstream C test and real game builds remain unverified.
- Existing themes and local Windows build route retained. See [RUNTIME-054.md](RUNTIME-054.md).

---

# NXFusion 0.53 — Native Renderer Interface

- C-callable C++17 texture preparation library for linear BC1–BC3 mip chains, including padded rows and explicit staging/output limits.
- Objective-C++ adapter selects native BC on supported Metal devices and otherwise RGBA8; experimental ASTC is opt-in, and sRGB metadata is retained.
- Optional Apple-only CMake targets for Metal compilation and GPU sampling/compute tests. Not run locally.
- Linux: 124 Python tests passed, 3 skipped; 6/6 native CTest targets passed, including a real C caller of the C++ library.
- Existing UI, themes, game library, and Windows compilation route retained. The external game renderer is not patched, and gameplay on older iPhones is unverified.
- See [RUNTIME-053.md](RUNTIME-053.md) for build instructions and the remaining production integration requirements.

---

# NXFusion 0.52 — Metal Texture Upload Bridge

- Validated C++17 ASTC/RGBA mip upload layout and exact RGBA fallback.
- Experimental Objective-C++ Metal upload bridge with explicit ASTC opt-in and synthetic GPU sampling/readback harness.
- Additional independent decoder fixtures for BC1–BC3 edge mips. No Arm decoder available locally; independent verification skipped.
- 124 Python tests passed, three skipped; five native CTest targets passed on Linux. Metal code, NVN2 integration and device gameplay remain unverified.
- Existing visual studio, themes and local Windows build integration retained. See [ASTC-052.md](ASTC-052.md) for test commands and limitations.

---

# NXFusion 0.51 — Adaptive Texture Engine

- Whole-chain C++17 ASTC/RGBA fallback with strict output budget, native CLI and JSON mip layout.
- Fused BC1–BC3 → ASTC Metal compute kernel source and expanded Apple-only comparison harness; not compiled or dispatched here.
- Independent Arm astcenc verification command and error reporting. Real decoder tests were skipped because the decoder is unavailable; mock adapter tests passed.
- 124 Python tests passed, two skipped; 4/4 native CTest targets passed. Existing visual studio and local Windows build integration retained. No verified older-iPhone gameplay or commercial game IPA.
- See [ASTC-051.md](ASTC-051.md) for commands and limitations. Earlier release notes below are historical.

---

# NXFusion 0.50 — ASTC Coding Update

- C++17 experimental nonconstant BC1–BC3 to ASTC 4x4 encoder with bounded input and quality rejection, plus Python CLI and Metal Shading Language kernel.
- Extended Objective-C++ GPU comparison harness; all 117 local Python regression tests and three native CTest targets passed on Linux. No independent ASTC decoder, Metal compilation/dispatch, Windows game build, or device gameplay verified.
- Existing Windows build route, game library, 11 themes and network settings retained. No full GPU ASTC runtime integration or new device compatibility claim.
- See [ASTC-050.md](ASTC-050.md) for implementation details, test commands and limitations. Earlier release notes below are historical.

---

# NXFusion 0.49 — Runtime & Network Studio

- Native C++ mip-chain decoding with bounded allocations, direct output, and exact solid-color ASTC blocks; standalone experimental Apple GPU verification harness.
- LAN configuration export gated by the selected source checkout's documented contract. No Nintendo online service or internet matchmaking implementation.
- Persona 3 Reload documented address-budget report; existing exact-build experimental patch retained, not verified against the real executable or device.
- Compact library cards, favorites, search by name/title ID/version and a Network page. All 11 themes and previous local Windows build integration preserved.
- 114 Python regression tests and two native CTest targets passed on Linux; GUI page/theme smoke test passed. Metal harness not compiled or executed. No new playable commercial game or device support confirmed.
- See [RUNTIME-049.md](RUNTIME-049.md) for setup and limitations. Earlier release notes below are historical.

---

# NXFusion 0.48 — C++ Texture Compatibility

- Portable native C++17 BC1–BC5 UNORM decoder and Python CLI integration. Real RGBA8 output, strict bounds, edge cropping and optional offline CPU ASTC route. See [NATIVE-CXX.md](NATIVE-CXX.md).
- Native C++ aligned free-range estimation for memory diagnostics. The Persona 3 Reload runtime patch is unchanged and remains experimental.
- 107 local Python tests passed, including 150 C++/Python differential fixtures; native CMake/CTest and GUI page smoke tests passed on Linux. Windows/macOS CI is configured but not run here. See TEST-RESULTS.txt.
- Existing local Windows source-fork build integration, game library and all 11 themes retained. No new verified game IPA, GPU ASTC runtime integration, A13–A16 support or universal compatibility. Use [WINDOWS-BUILD.md](WINDOWS-BUILD.md) for local game build setup.

Earlier release notes below are historical.

---

# NXFusion 0.47 — Local Windows Build Integration

**Start here: [WINDOWS-BUILD.md](WINDOWS-BUILD.md).**

- Local Windows compiler route using a separately pinned, attributed NXNativeWindows source fork (TIGamingTV/NXNativeWindows, commit e327bb3384121a619985fae5c620bebf0f4a98eb). The Mac runtime remains separate. No NX2Apple executable and no mandatory cloud service.
- Windows engine setup, tool check, profile catalog and local IPA build integrated into the existing library UI and CLI. Unknown version builds require explicit approval. Output checked structurally; no game or device test performed here.
- Real source CLI options reviewed against the pinned script. Stable work cache and single-worker default, dependency preflight, build logs and reports. The Windows engine and licensed tools are obtained separately. 99 local tests passed, including simulated driver outputs, not commercial builds.
- All 11 themes and existing library data retained. ASTC, Persona 3 Reload and device compatibility remain experimental. No universal support or performance claim.

Previous release notes below are historical.

---

# NXFusion 0.46 — Build Pipeline

- Optional private GitHub Actions source-fork build on the documented `xcode-27` Apple Silicon runner, with Xcode 27.2 selection, Metal tool checks, pinned runtime checkout, dependency installation, SHA-256 verified HTTPS NUP staging, actual source compilation invocation, IPA structural validation and private short-retention artifact. See CLOUD-BUILD.md. This route is controlled from Windows but **compiles on macOS**; not a local Windows compiler. Runner workflow parsed and private guard inspected, not executed. A hosted runner may lack GPU access, disk, supported tools or sufficient quota. No guarantee of a game IPA.
- Expanded independent AArch64 straight-line leaf translator: MADD/MSUB (including MUL/MNEG aliases), UDIV with defined zero-divisor semantics, 32/64-bit arithmetic. Tested on original instruction fixtures using native C execution. Not a complete ARM64 translator or integrated game runtime.
- Local 88 Python tests passed; native C++ checks passed. All existing themes, game art, library settings, and experimental P3R/ASTC paths retained. No new GPU ASTC or NVN2 implementation; no actual device or commercial game test.

Previous release notes are historical, not setup instructions for 0.46.

---

# NXFusion 0.45 — Build Reliability

## New in 0.45

- **Find iOS compiler** (Build page) or `fusioncore toolchain-auto` tests actual compiler/linker pairs in explicitly selected trusted folders. Tests same-directory pairs first, then mixed pairs; stops at the first actual freestanding iOS object+link pass. Search is bounded to 256 directories, two child levels, eight pairs. No downloads, SDK acquisition, or NX2Apple executable calls. A probe timeout stops each stalled compiler/linker invocation after 45 seconds; full build commands are unaffected.
- The selector records every attempt, the selected path if any, and the actual probe output. It cannot select tools that do not exist or produce a valid device executable. It does not prove SDK/Metal compatibility or a game build. On this Linux host, Swift Clang compiled the ARM64 object but its downstream LLD 17 rejected iOS linking; the new selector correctly reported blocked. Stock LLVM Mach-O LLD is a candidate to test, not a verified replacement here. See https://lld.llvm.org/MachO/index.html and https://forums.swift.org/t/simplifying-linux-to-darwin-cross-compilation-by-re-enabling-ld64-lld/76674 .
- IPA structural validation now rejects contradictory device/simulator platform declarations, missing LC_MAIN, symbolic links, and encrypted ZIP members. This intentionally restricts the current validator to modern thin arm64 iOS apps; it is not a code-signature or gameplay verifier.
- CI workflow now specifies Windows, macOS and Linux Python test runs (native C++ check on Linux/macOS). The matrix has not run remotely here. Local validation: 81 Python tests passed (including synthetic successful and failed candidate-selection fixtures), native C++ checks passed, GUI smoke test passed on Linux with a virtual display. Real local compiler selection remained blocked, as noted above.
- Existing library, artwork, 11 themes and source-fork route preserved; branch name `nxfusion/runtime-0.45`. Existing source and user settings are not overwritten. No new NVN2 runtime, ASTC runtime, or commercial game execution improvements. Windows full game compiler is still unfinished. No performance or compatibility comparison against NXNative has been established.

### Windows use

Extract the ZIP and open `Start-NXFusion.cmd`. On the Build page, choose **Find iOS compiler**, select your trusted LLVM installation folder (not the Downloads folder containing arbitrary executables), and optionally add another installation. Inspect `selection-report.json` and `build.log` in the chosen output folder. If a pair passes, use **Native IPA smoke test** with the selected pair and your authorized iPhoneOS SDK. A passing smoke test is an original app, not a game. CLI example (replace the sample path with your actual installation):

```powershell
py -3.12 -m fusioncore toolchain-auto --root "C:\Program Files\LLVM\bin" --out "$HOME\Downloads\NXFusion-Jobs"
```

Previous release notes below are historical, not setup instructions for v0.45.

---

# NXFusion 0.44 — Runtime Validation Lab

Original library and theme UI, independent NSO preparation and diagnostics, and an optional clearly labeled Apple Silicon source-fork build route. **No NX2Apple or nspb_qt backend is called.** The standalone Windows game translator and runtime remain unfinished; module preparation is not an IPA build.


## New in 0.44: measured improvements, no false game-build claims

- Fixed LLVM driver selection: keep the selected `ld64.lld` entry-point name rather than resolving it to generic `lld`. Tool errors now retain the last eight diagnostic lines and classify unsupported iOS linking versus wrong driver selection. Actual local Clang arm64 iOS object compilation passed; actual Mach-O linking remained blocked because this Swift LLD 17 build explicitly refuses iOS. A successful compiler probe does not prove game support.
- Relative relocation research: `fusioncore.reloc.rebase_relative` applies ELF64 RELATIVE and RELR to a private decoded image copy with BSS support, validates mapped addends and data/BSS write targets, refuses symbol-dependent or unsupported relocations, and leaves the original input unchanged. Tested on synthetic fixtures only; not connected to game execution or advertised as a general loader. The full NVN2 runtime and GPU ASTC converter are unchanged.
- P3R source experiment now requires a read-only preflight against the user's exact original extracted module, using the reviewed upstream matcher. An isolated temporary image is deleted after checking; the persistent job report retains the result, not the decoded image. Source installation through the UI/CLI is blocked if the candidate does not match. Raw module matches still need rewriter/relayout validation and a device test. Capstone and the original executable were unavailable in this test environment; the actual game matcher was NOT verified here.
- The UI and all 11 themes remain. No NX2Apple backend was added. Runtime source setup uses `nxfusion/runtime-0.44`, with the existing upstream attribution intact.

### Use the new preflight

Run from the extracted 0.44 directory, using your existing reviewed local reference checkout (or a fresh clean 0.44 runtime branch):

```powershell
py -3.12 -m fusioncore p3r-check-experiment "$HOME\Downloads\NXFusion-P3R-Fix" --module "$HOME\Downloads\040091C0232EE000_build\extract\v262144\ExeFS\main" --out "$HOME\Downloads\NXFusion-Jobs"
```

Or choose **Build → Set up runtime source**, then **P3R source experiment** and select the new clean branch and original `main` executable. The check runs first and refuses installation on mismatch. Do not upload game executables or decoded images. The older 0.43 installation command below is historical and does not include the required 0.44 arguments.

**Validation:** 72 Python tests passed on Linux, including twelve added checks for data relocation, source immutability, unsupported operations and linker invocation/error reporting. Native C++ checks and a Tk UI smoke test passed. The toolchain probe correctly reports a blocked linker, not a successful IPA. No device benchmark, GPU dispatch or actual game build was performed. This is better-tested infrastructure, not demonstrated performance or compatibility superiority over another engine.

## New in 0.43: real, narrowly scoped engine experiments

- **Persona 3 Reload:** upstream d70a4b7 documents a 62 GiB reservation at `main+0x1825f04`; the user reported the generic matcher says `no engine region option`. The optional source patch (`Build → P3R source experiment`) is restricted to build `d6c415c3d1ff71490b10784f46ec5c2a`. It only attempts the documented call or return site, verifies the direct branch reaches the named allocation import through the upstream PLT matcher, and requires a compatible paired size-store sequence. It reuses upstream's existing observation gate, not a blanket memory bypass. If it cannot match, the rewriter stops. This is an **unverified candidate**, not a crash fix confirmed on the game. Install only in a clean NXFusion branch at the pinned source revision. Source file bytes are verified against Git and the original game is not edited. No source fork runtime was built here.
- **ASTC:** original CPU encoder for constant-color BC1–BC3 blocks (LDR void extent) and a Metal kernel for solid RGBA8 blocks. Mixed-color blocks are refused; the existing external astcenc offline route remains. The Metal kernel is not yet compiled or dispatched on Apple GPU hardware; no integration into NVN2 runtime. BC4/5 decode remains independent; BC6H/BC7 are unsupported.
- **Windows tools:** `Build → Toolchain probe` actually invokes Clang and the Mach-O linker, validates an arm64 iOS object and attempts a freestanding iOS executable. The optional CLI Metal compiler/metallib checks build the solid ASTC kernel. These probes are separate from the original IPA smoke test and do not compile a game. In this Linux environment Clang passed and the installed LLD 17 rejected the iOS platform. No complete independent Windows game compiler is implemented.
- **NVN2:** the pinned upstream renderer remains the reference implementation. No new full NVN2 binary translation, GPU ASTC runtime integration, or older-device guarantee is claimed. Keep the original runtime's license and credits. No NX2Apple backend used.

### Windows next steps

From the extracted folder, reuse your original `NXFusion-P3R-Fix` checkout and create a fresh 0.43 branch:

```powershell
py -3.12 -m fusioncore engine-setup --dest "$HOME\Downloads\NXFusion-Runtime-043" --from-checkout "$HOME\Downloads\NXFusion-P3R-Fix"
py -3.12 -m fusioncore p3r-install-experiment "$HOME\Downloads\NXFusion-Runtime-043"
```

The patch has not been tested against your executable. A successful install is NOT a successful game build. The optional direct Mac fork route can attempt a full build with that trusted checkout; Windows still lacks the game compiler. The toolchain probe is the recommended Windows next step. Select trusted installed Clang and Mach-O LLD, not the app's game executable. For a command-line probe, supply actual paths:

```powershell
py -3.12 -m fusioncore toolchain-probe --clang "C:\tools\clang.exe" --linker "C:\tools\ld64.lld.exe" --out "$HOME\Downloads\NXFusion-Jobs"
```

The independent ASTC fixture can be generated with no external encoder:

```powershell
py -3.12 -m fusioncore astc-solid examples\red.bc1 --format bc1 --width 4 --height 4 --out red.astc
```

**Test scope:** 60 Python tests passed on Linux (new gate tests use mock upstream functions and synthetic instructions, ASTC tests compare encoded bytes, toolchain test invokes real tools). No actual game executable was available here. No iPhone, Metal execution or game IPA validation. Research: [upstream P3R profile](https://github.com/seedds/nxnative/blob/d70a4b723c051c527ec66aaf9e5e4cc99d28067d/dm/games/040091C0232EE000/README.md), [upstream memory notes](https://github.com/seedds/nxnative/blob/main/docs/reference/memory.md), [Arm ASTC encoder](https://github.com/ARM-software/astc-encoder), [LLVM linker](https://github.com/llvm/llvm-project/tree/main/lld). NX2Apple's documented BC1–3 ASTC work was researched as a reference, not included as a dependency. See earlier release notes below for historical status.

## New in v0.42: maintain our own source branch

This release chooses the maintained-fork approach rather than claiming a complete independent translator. The reference is [NXNative commit d70a4b7](https://github.com/seedds/nxnative/tree/d70a4b723c051c527ec66aaf9e5e4cc99d28067d), the source base discussed for Persona 3 Reload. Keep its license and attribution. No upstream engine code is included in this ZIP: the setup command creates a separate local checkout. Do not remove the upstream license or publish commercial game data.

- **Build → Set up runtime source** creates `NXFusion-Runtime-042` under a selected folder, on branch `nxfusion/runtime-0.42`. It fetches only the pinned commit, checks its identity and keeps the license. It can reuse your existing local reference checkout without fetching the large repository again. It never overwrites an existing destination. This creates a source branch for future engine work, not a new implementation of the upstream renderer.
- **Engine catalog** reads actual `game.tsv` profiles from the chosen runtime checkout. It records revision, branch, dirty state and declared builds; profile presence is not verified gameplay.
- **P3R memory probe** checks the full 128-bit build-ID prefix and decodes a bounded instruction window around the documented `main+0x1825f04` reservation site. It is a read-only diagnostic requiring Capstone. It does not patch the game, reduce the reservation, or fix the crash. The original game executable stays untouched. Keep the diagnostic and decoded images private.
- Existing independent module preparation, original IPA smoke test, optional direct Mac source compiler, game library, artwork and all 11 themes remain. No NX2Apple backend. Windows full game compilation, NVN2 translation from scratch and GPU ASTC transcoding are not implemented. The maintained upstream base includes its own renderer and runtime; those are not original NXFusion implementations.

### Windows: reuse the checkout you already fetched

From the extracted v0.42 folder, after installing its requirements:

```powershell
py -3.12 -m fusioncore engine-setup --dest "$HOME\Downloads\NXFusion-Runtime-042" --from-checkout "$HOME\Downloads\NXFusion-P3R-Fix"
py -3.12 -m fusioncore engine-status "$HOME\Downloads\NXFusion-Runtime-042"
py -3.12 -m fusioncore engine-catalog "$HOME\Downloads\NXFusion-Runtime-042" --out engine-catalog.json
```

If you do not have a local checkout, omit `--from-checkout` to fetch the pinned revision from GitHub. For local edits work in the new branch and commit your own changes; the original reference remains unchanged. Do not use a public repository for commercial game input files. To run the read-only P3R diagnostic:

```powershell
py -3.12 -m fusioncore p3r-probe "$HOME\Downloads\040091C0232EE000_build\extract\v262144\ExeFS\main" --out "$HOME\Downloads\P3R-reservation-042"
```

The output folder must be new. Share only relevant text from `reservation-probe.json` if requesting debugging; do not share decoded game images or private paths unnecessarily. Use the existing **Build IPA (Mac fork)** route with a trusted checkout on Apple Silicon and compatible Xcode. This update does not provide a Windows game IPA compiler or host a Mac runner for you.

**Validation:** 44 Python tests passed in Linux, including five source-management tests using a synthetic local Git repository; native C++ policy checks passed. The actual upstream network fetch, Capstone diagnostic against the game, Mac compilation and gameplay have not been tested here. Capstone is included in the requirements but was not installed in this test environment. No claims of additional playable games or superior performance.

## New in 0.41: executable and linker analysis

- Preparation now reads MOD0 dynamic metadata and inventories ELF64 RELA, PLT and RELR records for each module. The per-module JSON includes known relocation counts, imported symbol names, unknown types, and a diagnostic when metadata is unsupported or invalid. This is read-only: imports are NOT resolved, relocations are NOT applied, and no guest code is executed. A missing or invalid MOD0 does not turn a prepared image into a validated executable. The scanner has explicit entry budgets and checks mapped slot starts and table ranges; this is not a complete relocation-write validator.
- The independent ARM64 leaf translator now additionally handles ADD/SUB shifted-register operations and non-flag-setting logical shifted-register operations with 32/64-bit unsigned semantics, including logical/arithmetical shifts and rotates where applicable. It remains limited to straight-line leaf functions. Native host comparisons exercise synthetic operands; no game code was translated or tested.
- The v0.41 test suite passed 39 tests in Linux. A freestanding arm64 iOS object was compiled successfully. A real attempt to link a minimal original iOS executable was rejected by the installed ld64.lld (iOS platform unsupported); no IPA was produced by that attempt. Apple SDK and device testing are still required. No 100% compatibility claim.
- Keep all 11 themes and local library data from previous versions. Windows users can run Prepare modules in Studio, then inspect module.json for relocation_inventory. The native smoke test is still an original app, not a game.

## Earlier v0.40 engine development lab

- `fusioncore/a64.py` translates a strictly bounded ARM64 leaf-function subset (MOVZ/MOVN/MOVK, ADD/SUB immediate, NOP, RET) into C. Unsupported instructions, SP arithmetic, uninitialized registers, and reserved/callee-preserved register writes are rejected. No commercial game translation or ABI support.
- `fusioncore/iosbuild.py` provides a standalone Clang + Mach-O LLD compile/link/package pipeline for an ORIGINAL test app, with live logs and IPA validation. Windows or macOS may supply trusted local executables and an authorized iPhoneOS SDK; no NX2Apple backend or Apple SDK is bundled. The app displays the translated fixture result (42). Full link/package and device installation are untested here; translated C was cross-compiled to an actual arm64 iOS Mach-O object on Linux.
- `fusioncore/texture.py` decodes linear BC1–BC5 UNORM blocks to RGBA8 and can invoke a separately installed Arm astcenc to produce offline ASTC 4×4 for BC1–BC3 color data. No GPU ASTC encoding, Switch swizzle handling, BC6H/BC7, mip chain parsing, or runtime integration. The ASTC executable is not bundled or tested here; container dimensions/length validation is not a visual fidelity test. Reference: https://github.com/ARM-software/astc-encoder (use the official releases, follow its license).
- `native/bc_decode.metal` is a prototype BC1/BC3 compute decoder to RGBA8. Metal compilation, GPU execution, and host integration remain untested.
- `fusioncore/shader.py` emits Metal compute source from a small independent scalar SSA IR. It is NOT an NVN2 binary decoder or game shader translator. No Metal compiler is available in this test environment.

### Try the original native compiler test

In Studio, open **Build → Native IPA smoke test**. Select your trusted Clang executable, Mach-O `ld64.lld` executable, and local authorized iPhoneOS SDK folder. The output is an original test application, not an IPA of the selected game. Real valid signing and an iPhone are required to install and test it. All build steps have a live console and per-job log/report.

Command-line equivalent (replace these example paths with your actual installed paths):

```powershell
py -3.12 -m fusioncore smoke-ipa --clang "C:\tools\llvm\bin\clang.exe" --linker "C:\tools\llvm\bin\ld64.lld.exe" --sdk "C:\SDKs\iPhoneOS26.0.sdk" --out "$HOME\Downloads\NXFusion-Jobs"
```

### Texture and shader development commands

```powershell
py -3.12 -m fusioncore shader-ir examples\multiply.json --out multiply.metal
py -3.12 -m fusioncore texture examples\red.bc1 --format bc1 --width 4 --height 4 --out red.png
# Optional: select your own trusted installed astcenc executable
py -3.12 -m fusioncore texture examples\red.bc1 --format bc1 --width 4 --height 4 --astcenc "C:\tools\astcenc.exe" --out red.astc
```

The latter command is offline CPU encoding, not GPU ASTC conversion. The examples are original synthetic test inputs. Do not publish game modules, shaders, caches, or private logs.

## Start on Windows

Extract the full ZIP and double-click `Start-NXFusion.cmd`. It uses Python 3.12 and installs prebuilt Pillow and LZ4 wheels if missing. Or from the extracted directory:

```powershell
py -3.12 -m pip install --only-binary=:all: -r requirements.txt
py -3.12 studio.py
```

## Appearance and library

Eleven presets include the original six plus Switch, Switch 2, Re:Zero (ice-crystal inspired), Anime Sakura and Anime Night. These contain original abstract procedural background art, not official Nintendo or anime imagery. Set any local PNG/JPEG/WebP wallpaper, cover or icon; adjust dimming/blur and custom accent. Selecting a preset resets the wallpaper and accent to its defaults; set a custom image afterward. Library and settings are retained in `%LOCALAPPDATA%\NXFusionVisualStudio`. No games, copyrighted art, keys or SDK files are bundled or fetched.

## Windows build preparation

1. Select a legally obtained, already extracted game executable or its ExeFS directory (the update folder containing ExeFS also works).
2. Enter the actual title ID and `v<number>` version, then click **Prepare modules**.
3. View live logs and click Open output. Each job gets its own directory with build.log, build-report.json, module.json files and decoded image.bin files. Keep these private.

The independent core now decompresses LZ4 NSO sections, checks lengths and declared SHA-256 segment hashes, checks module size/layout, records build IDs and memory images, and looks for the Unreal address-option string in rodata. BSS is recorded but not materialized. ZBIC input is explicitly refused. The 512 MiB per-module / 1 GiB combined budgets may refuse large modules. Title ID and version are user labels, not independently authenticated. It does not rewrite or execute the module, translate shaders, extract a game container, or build a playable IPA on Windows.

For the earlier Persona 3 Reload update:

```powershell
$src = "$HOME\Downloads\040091C0232EE000_build\extract\v262144\ExeFS"
py -3.12 -m fusioncore prepare "$src" --title-id 040091C0232EE000 --version v262144 --out "$HOME\Downloads\NXFusion-Jobs"
```

## Optional Apple Silicon source fork (not independent runtime)

Install the trusted local NXNative-derived source fork and its dependencies as documented by that project. This package does not download or bundle that fork, Xcode, Apple SDKs or toolchains. Use an Apple Silicon Mac with compatible Xcode and Metal tools. Click **Build IPA (Mac fork)** and choose that checkout and an authorized package/dump directory, existing build folder, or NUP. A raw main is insufficient. The launcher calls its existing `scripts/build_ipa_from_nsp.py`, checks Apple tools, streams real logs, and checks any output for an arm64 iOS Mach-O and basic archive structure. No compiler, shader, or heap-check bypass flags are passed. An IPA still requires valid signing and device testing. Actual Apple compilation is not tested here. Reference CLI reviewed at https://github.com/seedds/nxnative/blob/d70a4b723c051c527ec66aaf9e5e4cc99d28067d/scripts/build_ipa_from_nsp.py . Retain upstream license/credits in your fork.

## Tests and limits

`py -3.12 -m unittest discover -s tests -v` — 17 Python tests passed in Linux (synthetic compressed-module decode, SHA mismatch refusal, container refusal, IPA platform validation, themes, library, diagnostics). Native C++ region/texture-policy checks also passed. GUI theme/page switching passed under a Linux virtual display. The v0.40 suite passed 30 tests on Linux, including translated C execution and arm64 iOS object compilation; native C++ checks and GUI pages/themes also passed. Windows GUI, Apple game compilation, full smoke IPA link/package, Persona 3 Reload startup correction, ASTC transcoding, and physical device gameplay are not verified. No claim of better performance than other engines. No manual graphics, resolution, FPS or HDR settings.

The original independent-core roadmap is in CORE-README.md; the old roadmap predates the new preparation stage. No commercial game assets should be published with this source.
