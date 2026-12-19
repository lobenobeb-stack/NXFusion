# NXFusion-owned game upstream

This independent registry is maintained by NXFusion, separate from NXNative's title-ID catalog. It tracks homebrew candidates without inventing Nintendo title IDs or implying that a game is playable. Bloxicon is the first binary-analysis target. Its authorization, exact format, title/build identities and source availability must be checked before porting.

## Publish an arcade challenge

The optional top-level `challenges` array in `catalog.json` holds one to twelve
unique board codes from [Fusion Arcade](../MOBILE-INTEGRATION.md). Share a
board in the app and copy its code into the array. A code uses `NX1-<game>-<seed>`
with game 0 for Glow Grid, 1 for Tile Drift or 2 for Echo Pairs and a decimal
seed from 1 through 999999. Keep the existing board algorithm for NX1 codes.
The mobile client can only open these built-in games. The local file inspector
continues to operate on `entries` alone.

## Inspect a local, authorized input

From the repository root:

    python upstream-games/inspect_game.py list
    python upstream-games/inspect_game.py inspect bloxicon /path/to/Bloxicon.nsp
    python upstream-games/inspect_game.py inspect 2048-flagbrew /path/to/2048.nro

The inspector reads header metadata and a SHA-256 fingerprint, never decrypts or extracts content, and writes no game files. The output is a private diagnostic record, not a runtime game.tsv. A PFS0 package inventory cannot establish the identity of encrypted contents. NROs use their own module build ID and do not require a commercial title ID.

## Port routes

Prefer an authorized source port when source and license permit; replace Switch-specific services, graphics, audio, controls and filesystem APIs with platform equivalents. Otherwise, analyze the supported local executable format and implement the missing runtime services. Do not force an unsupported NRO into the existing NSO pipeline. For NSP, use the existing authorized input workflow only when the actual executable identities and required runtime support are verified. Never mark a game supported from metadata alone.

No game binaries, assets, keys, copied profiles or automatic downloads are included. All candidates are untested; existing production build policies remain unchanged. License review, engine integration, signed iOS installation and real device gameplay validation remain required.
