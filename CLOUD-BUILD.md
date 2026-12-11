# Private cloud build (Windows browser, Apple Silicon compilation)

This optional workflow runs the pinned, attributed NXNative-derived source runtime on a hosted Mac, not an independent Windows compiler. It is a new, unexecuted workflow. It does not install or call the NX2Apple application. The runtime base requires Xcode 27.2; GitHub documents that version on its `xcode-27` ARM64 runner. Availability, billing, disk, shader tool compatibility, and GPU-backed runtime checks may prevent a successful build. Do not use a public repository, publish game assets, or share keys. Use only input you are authorized to process and store on the service. The workflow handles a prepared NUP file only; raw NSO, NSP, XCI and arbitrary archives are not accepted by this route.

1. Create a **private** GitHub repository with the contents of this NXFusion source distribution (including `.github/workflows/private-ipa.yml`). Do not add any game data, secrets, or SDK files to Git. If uploading via browser, ensure the hidden `.github` directory is included.
2. For an authorized, privately stored prepared NUP, calculate its SHA-256 locally in PowerShell:
   ```powershell
   (Get-FileHash -Algorithm SHA256 -LiteralPath 'C:\path\to\game.nup').Hash
   ```
3. In the repository's Settings → Secrets and variables → Actions, create `GAME_NUP_URL` (a private direct HTTPS download URL for that file) and `GAME_NUP_SHA256` (the hash). Do not paste either into public logs, issues, or source. The downloader refuses non-HTTPS transfers, enforces a size/disk budget, and checks the hash. It does not verify the NUP format itself; the upstream parser must accept it.
4. Actions → NXFusion private iOS source-fork build → Run workflow. Enter the actual title ID and exact version. This may consume paid runner minutes; review your budget first. The standard runner may be too small for large games or Metal/heap checks, and earlier billing limitations will not be bypassed.
5. If the run succeeds, the private artifact contains a structurally checked unsigned IPA. Keep it private, sign it legitimately, and test on your own device. A successful archive does not establish playable compatibility. The artifact expires after one day. On failure, inspect the failed step in the Actions log. No compiler, heap or shader validation bypass flags are passed.

Source references:
- https://github.com/seedds/nxnative/blob/d70a4b723c051c527ec66aaf9e5e4cc99d28067d/README.md
- https://github.com/actions/runner-images/blob/main/images/macos/xcode-27-arm64-Readme.md
- https://docs.github.com/en/actions/reference/runners/github-hosted-runners
