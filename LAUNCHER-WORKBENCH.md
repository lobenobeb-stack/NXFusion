# NXFusion Studio launcher workbench

The desktop launcher now starts in an artwork gallery with built-first ordering,
search, built/unbuilt filters, details and real build/open-output actions. The
existing cinematic console view remains available as Console Mode. Existing
themes, artwork, library records, diagnostics and backend paths are preserved.

Use **Build → Add to queue** for each game, then **Queue → Start / resume**.
Move or remove pending entries and pause after the active build. On failure
the batch pauses and **Retry failed** moves the last failed item to the front.

Studio saves the source and output paths, optional title ID, version and
target in `build-queue/queue.json` beside the local library. A single Studio
instance holds the queue lock. After an interruption, the active item returns
to the front. Review each restored job and reselect local keys if required.
The queue never saves key selections, credentials or work functions. Cancel
review to leave the job paused. To discard a saved job choose Remove.

A restart runs the current pinned build route from preflight, including
game identity, profile and tool checks. Auto can select a different update
if the input changed. A completed build still needs device testing. There
is no forced interruption of an active compiler or partial-stage resume.

Design inspiration: NX2Apple's documented artwork library and staged build
workbench (https://nxnative.dev/community/nx2apple). No upstream launcher code
or assets were copied.

## Guided build automation

Package folders now use the pinned engine's metadata reader before profile
selection on Windows and Mac. Auto chooses a registered available update;
an explicit title/version is checked against metadata. Individual package
selection is accepted only when its folder contains one package; otherwise
select the dedicated game folder to include updates and DLC. Setup still
requires authorized Apple tools and local game files. Windows Guided setup
combines existing SDK and optional Metal archive selection with real probes.
Windows and Mac hash paths and contents of completed shared work files.
Before reuse Studio checks them against the prior successful build. Changed,
unreadable, legacy and unfinished caches stay in separate directories. This
requires extra disk reads on large builds. Keyed builds stay isolated. Export to iPhone verifies the completed report and IPA, copies
it privately with a checksum manifest, and does not sign/install it.
A shared-shell framework export/import route is not implemented; a standalone
IPA cannot be loaded as an in-app game framework. No hardware/gameplay
claims. Tests mock package-reader invocation; real package and iPhone
validation remain necessary.

## Setup repair and signed-device installation

A missing or recreated Windows Python environment, unreadable dependency stamp,
or mismatched dependency list now triggers installation of the reviewed dependencies
again. On macOS the Build page offers Install signed iOS app. Select an existing
signed iOS device .app, enter the paired device identifier, and confirm. It checks
ARM64 device metadata and the existing code signature, then calls Apple's
`xcrun devicectl device install app`. Xcode and appropriate provisioning are
required; Studio never modifies signing, device trust or entitlements. This
is not automatic signing or direct Windows installation. The unit tests mock
Apple tools; physical-device installation remains unverified.
