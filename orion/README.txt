NXFUSION 0.37.3 BETA — ORION EDITION
=====================================
Original NXFusion logo and Galaxy colors. Orion introduces a persistent left
sidebar, a dedicated Import view with individual file tiles, separate Build
Options and Build Activity views, a persistent command/status area, and
automatic navigation to active builds. Existing input/validation/build handlers,
library/settings features, and shader engine are preserved. Library and settings
retain their upstream widgets inside the new workspace. The new sidebar and
section headings are English; existing translated control labels remain.

WINDOWS — INSTALL OR UPGRADE
1. Close the app and finish/cancel any active builds.
2. Extract all files into the folder containing your existing Nebula Legacy, Nebula or Galaxy Edition
   installer, replacing only the installer files. Or use a new folder for a
   separate installation. Do not remove NXFusion-source, state, game data,
   your existing tools, or .gui-venv.
3. Double-click Install NXFusion.cmd. First install needs Git, Python 3.12
   and internet. It downloads the pinned upstream source, validates and
   applies the desktop changes, and opens the Qt frontend. It will refuse
   unrelated local edits rather than overwrite them.
4. Later, open Launch NXFusion.cmd. Use the upstream dependency panel as needed.
   Select Import games in the sidebar, add your own NSP, XCI or NUP and
   update/DLC, and select an output drive with sufficient free space.
   The Windows target remains iOS/iPadOS.

MACOS — SOURCE EDITION (APPLE SILICON ONLY)
1. On a Mac with Apple Silicon, install native ARM64 Python 3.12, Git / Apple
   command-line tools, and full Xcode. Upstream recommends Xcode 27.2 for NVN
   game shader builds (check the pinned upstream README for exact OS/toolchain
   requirements). Open the Xcode application once and finish its setup.
2. Extract the ZIP into a writable folder, e.g. Documents/NXFusion.
3. Double-click Install NXFusion.command. If the archive extractor removed
   executable permissions, open Terminal in the extracted folder and run:
       bash 'Install NXFusion.command'
4. Select the Xcode/tool paths in Settings if necessary, then complete the
   engine/dependency setup using the original frontend.
5. Import your own compatible game. The target defaults to This Mac; select
   the output folder and Build. The upstream mac-app target creates a native
   .app. Open the resulting app from Finder, or the game library when present.
   Switch to iPhone/iPad in Builds if you want to export an IPA instead.
6. Use Launch NXFusion.command (or bash 'Launch NXFusion.command') afterward.

This is a macOS source launcher with the upstream native Mac game target, not
an already compiled or signed .app/DMG installer. Native Mac builds and Mac
playback require a compatible Mac; a Windows PC cannot launch the Mac output.
No Intel Mac support is claimed. Only compatible and properly prepared owned
games are expected to work. iPhone and Mac gameplay are not guaranteed.

RESPONSIVENESS
- Reuses stage-row widgets while their stage names and order are unchanged;
  updates status and detail only when needed.
- Batches log repaints at 100 ms and stage refreshes at 120 ms; keeps stale
  shader warnings immediate and flushes on completion/export/copy/close.
- Static gradients, no animated particles or animated backgrounds.
- Desktop UI overhead improvements only: no claimed game FPS increase.

LEGACY GPU COMPATIBILITY (A13–A16, EXPERIMENTAL)
The pinned NX2Apple source already contains four production engine patches:
  0038 — CPU BC decompression
  0081 — automatic no-BC GPU detection, GPU BC1–3 to ASTC, BC4–5 compute
         decoding, and CPU fallback for other compressed formats
  0055 — adaptive GPU memory-pressure convergence
  0056 — optional static NVN mip-level skipping
This installer checks their exact Git blob hashes and the ordered patch series
before modifying the frontend. It does not apply the same patches twice.
Complete the upstream engine/dependency setup so these patches are included
in the synchronized engine. The integrity check is not a runtime test.

In the sidebar, choose Build options and enable "Legacy GPU compatibility (A13–A16, experimental)".
The original queued-build and refresh handling for the older-device toggle
is reused. The normal iOS env-file generator now adds these values when ON:
  DM_TEX_BC_CPU=1
  DM_NO_BC_ASTC=all
  DM_BC6H_RGB9E5=1
  DM_NVN_TEX_MIP_SKIP=1
The last setting reduces texture detail in supported NVN titles; it can
reduce memory usage but is not a universal performance improvement.
The ASTC/HDR settings select the existing upstream fallback options; native
BC detection stays automatic. The preset does not set DM_TEST_NO_BC or force
newer GPUs onto the fallback path. The standard mode adds none of these
values. Mac app builds do not receive the iOS preset. The English labels
are updated; other locale labels retain the upstream wording.

For a legacy iPhone, import a compatible owned game, select iOS/iPadOS and
One game IPA, enable the preset, and build a fresh IPA. Sideload normally.
Use iOS 26 or later as required by upstream; this package does not lower the
OS target or bypass device restrictions. Verify startup, graphics, audio,
controls, saves and sustained gameplay. Keep the original IPA for rollback.
A13–A16 runtime playability depends on the game, Metal feature support,
available memory, and the iOS version. No device compatibility is guaranteed.

VALIDATION
13 automated installer tests passed using fixture repositories and widget
doubles: upgrade from Source/Galaxy/Nebula/Nebula Legacy, navigation, retained handlers, idempotence, original logo,
palette, log batching, stage row reuse, Mac shell syntax, legacy preset
on/off behavior, English labels, and rejection of changed/missing patches.
Full Qt desktop runtime, real engine synchronization, game compilation and
physical device playback were not tested here. The source installer fetches
upstream code on your PC; it is not a compiled binary and includes no games.
No online gaming changes. This is a local source update; no GitHub push.

DISK SPACE
The original engine disk-space checks remain active; the persistent build action
area displays their messages. If a game requires 25.5 GB and the selected drive
has 9.8 GB free, select a different drive or free sufficient space before building.
Do not bypass this check.


UPSTREAM AND ATTRIBUTION
https://github.com/LNPANDY/NX2Apple
Pinned commit fcb0de9e603fc980a9439c10b64234a7ef4a151a
Original MIT license is retained (see UPSTREAM-LICENSE.txt). Credits to
seedds, jhaizhou, LNPANDY and contributors. NXFusion desktop branding does not
rename internal iOS package identities, compiler paths or engine protocols.
Logo from lobenobeb-stack/NXFusion/assets/nxfusion.png (Git blob
2132cf72ec7c282785f2d30882a24b9c40696a8b). No online gaming changes.
