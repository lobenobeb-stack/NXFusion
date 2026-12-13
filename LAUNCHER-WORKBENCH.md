# NXFusion Studio launcher workbench

The desktop launcher now starts in an artwork gallery with built-first ordering,
search, built/unbuilt filters, details and real build/open-output actions. The
existing cinematic console view remains available as Console Mode. Existing
themes, artwork, library records, diagnostics and backend paths are preserved.

The Build page queues the existing confirmed Windows/iOS or Mac build
closures, including each item's selected source, target, update and output.
Start/resume explicitly begins a sequential batch. Reorder or remove pending
items; pause after the current build; a failed build pauses the batch.
Queue state lives in memory and is discarded on close, not serialized with
key paths. Completion means the backend returned successfully, not gameplay
verification. Existing package/profile restrictions and signing requirements
are unchanged. Active build cancellation and cross-session resume are not
implemented.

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
The queue can retry the last failed item during the current session.
Windows non-keyed shared cache reuse is restricted to validated work; suspect
incomplete work is preserved, not blindly resumed. Keyed builds remain
isolated. Export to iPhone verifies the completed report and IPA, copies
it privately with a checksum manifest, and does not sign/install it.
A shared-shell framework export/import route is not implemented; a standalone
IPA cannot be loaded as an in-app game framework. No hardware/gameplay
claims. Tests mock package-reader invocation; real package and iPhone
validation remain necessary.
