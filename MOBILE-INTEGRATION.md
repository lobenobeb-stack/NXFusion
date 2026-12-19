# NXFusion Mobile 6.1.0

## Play from the library

Tap a game tile to open today's board. The star button opens Fusion Arcade
in landscape. Use the controller menu to switch games, **Restart** to replay
the board, or **New board** for another puzzle. The arcade works offline
without importing anything.

| Game | Goal |
| --- | --- |
| Glow Grid | Switch off the stars. Tapping a cell flips it and each orthogonal neighbor. |
| Tile Drift | Slide tiles into the empty space to arrange 1 through 8 in order. |
| Echo Pairs | Remember the symbols and match eight pairs. |

Each game gets a board at midnight UTC. Your lowest daily move count stays on
your device. Tap the share icon to share a board code, then enter just that
code under **Enter code** on another device. Players solve the same puzzle
independently. There is no public score upload or live matchmaking.

Open the palette menu or **Settings → Fusion Core Lab** for Aurora, Ocean,
Graphite and Ember. Minimal background skips the pixel scene and the
landscape cover blur. The following previews come from the mobile BC1 decoder.

![Aurora, Ocean, Graphite and Ember library backgrounds](assets/mobile-scenes.png)

## NXFusion upstream

**Homebrew** includes playable arcade challenges and a separate list of
[homebrew candidates](upstream-games/catalog.json). The ten candidate entries
record projects under review. They do not include executable games or supply
profiles for the commercial host.

**Refresh catalog** contacts the public NXFusion repository on GitHub.
The app reads the main branch first and tries the homebrew branch if the
file is missing. The catalog supplies names, supported inventory formats,
review status and optional challenge codes. Refreshing never sends library
details or installs code. A failed update leaves the last valid list intact.
Select **Use bundled catalog** to discard the saved copy. Game profile refresh,
Studio pairing and the per-game Off, LAN and Internet controls remain separate.

## Runtime and performance

NXFusion translates three small original A64 move handlers to C++17
at build time. The guest calculates the cross flips, checks adjacency and
moves the sliding tiles, and compares packed pairs. Swift owns board generation,
presentation and scores. The texture runtime decodes the four 320 × 128 BC1
landscapes on demand. Settings also exposes event, texture and CPU diagnostics.
Imported games still use the pinned iBuilder host and its matching shader
bridge. The arcade does not establish Switch game compatibility.

The library snapshots favorites and play dates once per sort. The four
sort modes are compared with the original pinned implementation in
[bench_shelf.py](mobile/tests/bench_shelf.py). This measures preference reads
and sorting work on a synthetic collection. To run
the portable checks with Swift, C++17 and Python 3.11+, choose fresh directories.

```sh
python3 -m unittest discover -s mobile/tests
python3 -m unittest discover -s upstream-games
python3 mobile/prepare.py ../fusion-source
bash mobile/tests/arcade.sh ../fusion-source ../fusion-checks
```

## Game profiles and imports

Open **Game profiles** in the library to browse bundled profiles without an
account or network connection. Use **New in 6.0** for the 39 additions, then
filter by Switch 1 or Switch 2. The bookmark saves an entry in **Saved**.
**Favorites** and **Updates** filter your own library. **Last played** uses
the usual launch checks. You can switch it off in Settings.

## What changed in the catalog

The data bundle contains 651 Switch 1 and 65 Switch 2 profiles. All 677
previous game tables were retained. The [39 additions](mobile/profiles/catalog.json)
come from [nxnative](https://github.com/seedds/nxnative/tree/9f59267eda5fd6016e9987ccd9efe05566e543d0/dm/games)
under its [MIT license](mobile/profiles/nxnative-LICENSE.txt). Only the
game.tsv configuration files are included. The importer refused Mewgenics
because the host lacks its graphics setting. Atelier Lydie & Suelle DX has
an additional upstream code patch that is outside this data update.

The build uses the matched iBuilder 0.2.6 host, shader bridge and translator.
The linked NXFusion Core diagnostic runs a bounded A64 event and arithmetic
test. It does not certify a commercial game. Profile counts include no games,
firmware, keys or claims of tested gameplay. The weekly upstream review reports
newer commits for review. Optional online updates remain under your control.

## Getting the device build

Mobile pull requests and changes merged into main run [the mobile workflow](https://github.com/lobenobeb-stack/NXFusion/actions/workflows/mobile-nxfusion.yml).
Choose a successful run and download **NXFusion-Mobile-device**. Check the
version in the ZIP before installing. The 6.1 file is NXFusion-Mobile-6.1.0.ipa.
The draft-release step runs only when explicitly selected on a manual dispatch.

If hosted Apple runners are unavailable, the same build can run on an Apple
Silicon Mac with Xcode 27 or an Intel Mac with Xcode 26.6. Both require
Rust 1.100.0 and its aarch64-apple-ios target,
Python 3.11+, CMake, XcodeGen and ldid. Use a new output directory.

```sh
RUSTUP_TOOLCHAIN=1.100.0 bash mobile/build-device.sh ./NXFusion-6.1-device release
```

The release input verifies the upstream IPA and its components by digest.
The optional upstream archive URL has previously returned 404. The device
build checks all new tables with the pinned Rust renderer and reads the
completed IPA back to validate its name, version, shader chain and catalog.
Use your authorized signing method and back up your saves first. The bundle ID
remains org.nxfusion.mobile. No signing credentials are needed by CI.

---

# NXFusion Mobile 0.5.0 candidate

The iPhone and iPad library now has separate Switch 1 and Switch 2 filters.
Settings counts bundled profiles in the background. The verified 0.2.6 release
contains 625 Switch 1 and 52 Switch 2 profiles, including Persona 3 Reload.
These are configuration tables. Device performance and gameplay remain unverified.
Online profile updates remain opt-in. The application ID stays org.nxfusion.mobile.

Use the mobile-nxfusion workflow with the **release** input and Xcode 27.
The overlay pins the iBuilder 0.2.6 source, IPA, host, bridge and shader header.
The release path checks the packaged host separately from its build metadata
and verifies both binaries again during packaging. The optional archive path
retains upstream manifest checks. Its archive URL returned 404 during validation.
The current nxnative main branch uses a different shader chain. Keep the
matched 802d58183c87 translator and host together. Existing games may need
a shader rebuild. Back up saves before testing on a device.

## Historical notes for previous versions

# NXFusion Mobile 0.3.0 integration candidate — December 12, 2026

Additive update for NXFusion commit `cf08623d6b64f7cf46879f58a43b9ea62dbe6372`. It preserves the desktop app, existing compiler research, and earlier mobile prototypes. It fetches an isolated, exact iBuilder source revision on an Apple Silicon build runner and builds its real Rust/Swift/C/C++ pipeline with NXFusion's app name, app-specific identifier, and a device capability/Persona 3 status card. Internal target and pipeline names remain attributed to iBuilder. This is an upstream-based mobile edition, not an independent game runtime.

## Use from PowerShell

Extract the update ZIP. From the extracted directory run `py -3.12 install.py "$HOME\Downloads\NXFusion-Current"`.
Then go to the NXFusion-Current repo, review `git status`, stage only `mobile`, `.github/workflows/mobile-nxfusion.yml` and `MOBILE-INTEGRATION.md`, commit and push. The workflow is manually dispatched, and produces only the mobile application's IPA, not a commercial game. In Actions select **NXFusion Mobile - device IPA candidate**. The runner requires Apple Silicon and Xcode 27, and may incur build-minute costs. If every build and verification step succeeds, retrieve the IPA from its draft release; no Actions artifact upload is used. Re-sign with your authorized signing method. After installation, supported game conversions run on-device. Do not upload game dumps or keys. The app has a separate application ID, so existing iBuilder data is not migrated automatically.

## Engine research and constraints

* [iBuilder exact revision](https://github.com/Absenti/iBuilder/tree/acb2e6e5737026c09f892f3b49e7573c482dbb88): 0.2.2, published December 12. Uses matching Rust translator, prebuilt host and shader bridge archive. Source package notes report Xcode 27 is required for the release build; exact release gameplay not tested.
* [iBuilder engine input pin](https://github.com/Absenti/iBuilder/blob/acb2e6e5737026c09f892f3b49e7573c482dbb88/sidestore/engine-inputs.env): SHA-256 pinned archive. The upstream fetch script also verifies the manifest and chain. No chain overrides used.
* [Latest reviewed nxnative](https://github.com/seedds/nxnative/commit/fdbc3d0d49537524a6e18fb760927bca8e132545): Vulkan mapped-buffer lifetime fix and additional game profile. Not a Persona 3 or NVN2 compatibility fix. Latest shader chain is `297be8ad2fb8`; mobile translator is `1c374d88f11f`. A direct swap is unsafe. Port the Rust translator and rebuild host + bridge + archive together before adopting newer chain. `pins.json` records both rather than changing the shipped chain string.
* [Latest reviewed NX2Apple](https://github.com/LNPANDY/NX2Apple/commit/1e09b00a8f1f3e5d682e341be52c19348c4b8f2b): adapter main still pins nxnative `12809b7d...`. No verified new Persona 3 iPhone fix.
* [Persona 3 Reload profile and notes](https://github.com/seedds/nxnative/tree/fdbc3d0d49537524a6e18fb760927bca8e132545/dm/games/040091C0232EE000): version v262144; partial Mac opening shader set tested, full 32,293 shader library and final iOS build not completed in upstream notes. Unreal reserves 62 GiB of virtual address space against an iPhone alias window of 4.375 GiB. The reservation is not equivalent to 62 GiB physical RAM. The pinned mobile nxnative tree did not have this profile at the reviewed path. The archive is separately checked on the build runner. Do not transplant the profile or bypass memory checks. ASTC does not solve address-space reservation.
* [Texture and memory routes](https://github.com/Absenti/iBuilder/blob/acb2e6e5737026c09f892f3b49e7573c482dbb88/docs/ENGINE.md): inherited native BC preference, older-GPU BC decode/ASTC fallback. The exact current host's fallback implementation needs device tests; the added SwiftUI card reports the actual Metal capability, not a performance or compatibility guarantee. No original NXFusion ASTC kernel is substituted into the binary. Do not force ASTC on native-BC GPUs without evidence.

## Validation and publication boundary

Portable overlay tests use synthetic source fixtures and check source anchors, separate bundle ID, privacy recipient reset, pin mismatch refusal, and profile reporting. Upstream source anchors were reviewed via GitHub. The full upstream tree was not downloadable in this execution environment; the actual iOS SDK build and device execution must be validated on the runner and phone. The build workflow refuses the wrong chain via upstream checks. No direct GitHub write or release has been performed. The workflow retains upstream LICENSE and NOTICE and adds them as draft release assets. Review all transitive license obligations before publication. No game, keys, SDK binaries, fonts or third-party binary inputs are included in this update ZIP. A successful app IPA is not proof that any particular game can be built or played.

## NXFusion controller presets

The existing per-game touch editor gains Standard, Compact, Fighting and Racing
presets. The selected orientation's control groups are resized and repositioned
using the existing host-compatible layout geometry; nonstandard presets shrink
toward a valid fit and refuse to replace a layout when no fit is found. The other
orientation and opacity are retained. Players may further drag, pinch or resize
controls and use the existing Save or default-for-all-games action. The game reads
the same `touch_layout.json` schema at launch. No physical-controller mapping is
changed. This does not add a second stick or alter the upstream input protocol.
The mobile build workflow compiles and tests the real Swift geometry and JSON
round-trip before packaging; physical-device touch response remains to be tested.

### Controller layout safety and undo

Presets now validate both editor geometry and the rounded coordinates that will
be persisted to JSON. Nonfinite scale and invalid safe-area inputs are rejected.
The preset editor keeps a one-step undo snapshot for each orientation separately,
preserving the other orientation and opacity. Undo restores the layout from
before the last successful preset selection in the current editor session.
The Swift fixtures exercise additional small and large screen dimensions,
round-trip fit, invalid inputs and orientation-specific undo. CI also parses
the actual modified SwiftUI editor; this is not full iOS app type checking
or physical-device input validation.

## Mobile 0.4.0 candidate

The existing attributed on-device Rust/Swift build pipeline remains intact.
Profile refresh is now exposed in main Settings, with opt-in network access
and existing validation/cache behavior. The compatibility card reports the
installed and reviewed shader chains and bundled game-profile count.

December 13 review: nxnative 3886f9fb13ee4eefca904d7d52aa7b17dc6380bf
reports Luigi's Mansion 2 HD ARM32 gameplay on M4 Pro. Its shader chain is
7cf731e5827a. NX2Apple ee669d76d012880d39549927ffc80b41fd2d5406 pins
fdbc3d0d49537524a6e18fb760927bca8e132545. iBuilder main remains the pinned
0.2.2 revision. These are reviewed references, not installed new binaries.
Do not replace the 1c374d88f11f host or translator separately.

The new weekly/on-demand review records upstream revisions and shader chains
without installing engine code. Mobile PRs now build an app-only IPA candidate
with read-only repository permissions; a manual draft is a separate job
after artifact checksum verification. IPA filenames follow the version pin.
Hardware compatibility and commercial gameplay remain unverified.
