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
