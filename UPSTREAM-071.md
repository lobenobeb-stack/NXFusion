# NXFusion 0.71 — Optional upstream game compilation

The independent Core remains the default, and still cannot compile commercial games. This release exposes a separate, optional real source-fork compiler route so registered upstream game profiles can be used without a manual engine folder picker. It is not a new independent commercial runtime.

## Use

1. Install the source distribution or Windows installer. Python 3.12 is required. For upstream builds install Git and configure the required native Windows compiler, authorized iPhoneOS SDK and Apple Metal tools, as described in WINDOWS-BUILD.md and the downloaded source's win/README.md. Apple Silicon Mac builds require the matching Xcode and dependencies. No SDK is distributed.
2. In Studio → Build, select your own unencrypted NUP file or complete extracted game dump, enter its actual title ID and numeric update, and choose a separate output folder.
3. Choose **Build game IPA (upstream)** and approve the first-use source fetch. The source is stored under the NXFusion user-data directory, upstream-runtimes/<commit>. On Windows this is %LOCALAPPDATA%/NXFusionVisualStudio/upstream-runtimes/<commit>. The installer and independent workflow do not fetch this source.
4. NXFusion checks the installed runtime's exact profile and game input before invoking its existing local compiler. Configure missing dependencies if the tool check fails. No automatic provisional profile, game download, key retrieval or cloud upload. An output IPA, if successfully built and structurally validated, still needs legitimate signing and device testing.

## Attribution and limits

Windows: TIGamingTV/NXNativeWindows, e327bb3384121a619985fae5c620bebf0f4a98eb. Apple Silicon Mac: seedds/nxnative, d70a4b723c051c527ec66aaf9e5e4cc99d28067d. Both are existing reviewed source pins, not a claim to include all the latest upstream profiles. Licenses remain in the fetched source. A modified managed checkout is rejected, not overwritten. No NX2Apple application is required. See https://github.com/TIGamingTV/NXNativeWindows and https://github.com/seedds/nxnative for upstream status. The community list at https://heyflorin.github.io/nx-game-list/ is a reference, not a guarantee that a game or version is present in these older pins. Switch 2 Mac gameplay reports must not be confused with iPhone gameplay. A capture-only build may require an additional shader capture step; it is not a playable-game result. No game files or commercial artwork are included.

Six focused tests cover source setup/reuse with mocks, rejecting modified source, exact registered version selection, compiler routing with mocks, and input/audit rejection. Full Python regression: 250 discovered, 247 passed, 3 skipped. Neither the upstream source fetch nor actual compilation of a commercial game has been executed in this environment. Windows and iPhone execution remain unverified.
