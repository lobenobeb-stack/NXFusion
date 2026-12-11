# NXFusion v0.79 — Persona 3 Reload iOS compatibility path

Automatically selects the exact Switch 2 title 040091C0232EE000 / v262144 on the pinned Apple backend. Other games, Windows and Mac-app builds are unchanged. No workflow checkbox. Requires the previously installed P3R update or applies its integration anchors on the original 556-profile builder.

A private, isolated checkout uses the exact-build memory-region matcher. Its observed call and register must fit the reviewed upstream contract (registers 1–28 except 18). The source fingerprint includes the fallback module. Full shaders are explicitly requested; external ExeFS mods are removed from this build's environment. Before accepting a package, check the original module IDs as before and independently inspect main.fixups.tsv and main.obs.tsv for the expected return address, build ID and unique emitted UE region gate. No automatic patching of unknown builds. No physical memory override or GPU residency fix is asserted.

Run the usual private GitHub Apple runner with ios and the registered title/version. A structured IPA is not a playable game. The gate is verified in generated metadata only; actual game code and device boot remain untested here. If the matcher fails, the build stops. If the full shader build fails, consult compiler output. The device log classifier (`python -m fusioncore.p3r_device079 path/to/local.log`) reports explicit memory-region, shader, memory-pressure and GPU fault indicators; it does not determine playability.

Local tests use synthetic rewrite metadata and disposable source checkouts. Real Apple toolchain validation, all shaders, GPU memory limits and startup/gameplay need device testing. Keep game files and keys private.
