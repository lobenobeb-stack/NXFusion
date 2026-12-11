# NXFusion v0.74 — Full Studio / Experimental Source Sync

This is the complete v0.73 workspace plus a separate opt-in Windows source-sync build path. The default Build IPA path is unchanged. The new button is **Experimental Dec 9 source-sync build** in Build Studio. It fetches full Git histories of the pinned Windows fork and December 9 upstream revision, creates an isolated two-parent Git merge, and stops on conflicts, missing required files, dirty trees, or failed build checks. It never overwrites the existing backend. A clean merge is not proof that a game runs. The actual remote merge has not been performed or tested here.

- Windows fork: TIGamingTV/NXNativeWindows, e327bb3384121a619985fae5c620bebf0f4a98eb.
- Upstream: seedds/nxnative, d70a4b723c051c527ec66aaf9e5e4cc99d28067d.
- Complete NUP/dump, authorized Apple SDK, compiler, Metal tools and Git still required for game builds. No game files included. Leave title and version blank/Auto for automatic detection.
- ASTC CPU encoding, BC fallback conversion, C++ texture bridge, Metal shaders and experimental GPU hooks remain included. The standalone ASTC tests passed; the new merged game renderer and GPU execution are unverified. The exact-source GPU hook is not automatically applied to a different source revision.
- Console library, custom artwork, eleven themes, original compiler/kernel experiments, and existing diagnostics retained. Independent commercial game compilation remains incomplete.

Verification: 268 Python tests discovered, 265 passed, 3 optional decoder tests skipped; 5 focused source-sync tests passed using local miniature Git repositories and mocked routing. Fresh native CMake Release build, 10/10 CTest passed. No actual Windows installation, remote merge, Apple GPU execution or commercial gameplay test. The installer is unsigned and cross-compiled; Python 3.12 required.
