# NXFusion 0.37.3 Orion — GitHub update

This is an additive source package plus a replacement for `.github/workflows/build.yml`. It uses the exact NX2Apple source revision pinned in `orion/install_nxfusion.py` (fcb0de9e603fc980a9439c10b64234a7ef4a151a), including the original ordered legacy GPU patch series. It does not apply the older NXFusion 0.36 runtime overlays to that engine. Upstream MIT credits are in `orion/UPSTREAM-LICENSE.txt` and the upstream checkout. The desktop source installer retains the Orion layout, log batching, reusable stage rows and Mac target.

## Upload to GitHub

Extract the ZIP. Copy its contents into the root of your existing repository, preserving folders (including hidden `.github`). Back up your old `.github/workflows/build.yml` first. The new `build.yml` replaces the old game workflow; this is intentional, and its old engine selector, NX18 routes and specialized overrides are not carried over. The additional `orion-desktop.yml` does not replace your old desktop workflow. If you want both game pipelines, rename the new file to `orion-build.yml` instead, keeping the old one. Do not delete your older source files or secrets. Upload/commit the files as a single change with your repository-owner account.

## Game workflow (private repository only)

Copy the same files to the private builder repo. Keep your own `GAME_ARCHIVE_URL` secret as a private direct HTTPS download URL and `KEYS_BASE64` when your encrypted game input needs your own console keys. Never commit game files, keys, tokens, or private artifacts to public GitHub. For a ZIP use a single game folder containing base/update/DLC, a supported dump directory, or a single NUP; omit private keys from the ZIP and supply them separately. A single NSP/XCI/NSZ/XCZ is automatically placed in a dedicated directory. Choose the matching `game_format`; use the optional SHA-256 for source validation.

Actions → NXFusion v0.37.3 Orion - Private Game Builder → Run workflow. Start with `preflight_only: true`. This checks the pinned source, patch hashes, engine sync, CLI and tool availability but is not a real compile or playtest. When it passes, set `preflight_only: false` with your title ID, version (auto is recommended initially), input format, chip, and platform. For Jump Force use `0100183010F12000`; the official newer profile may require a different game update than you own. For A13–A16, the iOS build receives the same experimental preset as Orion. Use `mac-app` to request an Apple Silicon Mac game output. Mac builds require a compatible Mac to play. `ios` yields an unsigned IPA for normal sideloading; signing is not included. Runner labels are inherited from the existing workflow; availability/billing and Xcode 27.2 must be verified on GitHub. Hosted virtual Mac GPU limitations may prevent titles requiring runtime shader capture; a suitable physical self-hosted Mac may be required. The runner may take substantial disk space. Do not disable the integrity checks.

Successful private runs upload the IPA or a ZIP containing the macOS app, with SHA256.txt and build-report.json, for 3 days. They do not upload the source game or keys as separate files. The temporary workspace is cleaned after the job; do not use an untrusted self-hosted runner. The package checks ZIP structure/CRC and output existence, not signing or gameplay.

## Desktop release

Actions → NXFusion v0.37.3 Orion - Desktop Source Release. Runs tests, checks branding anchors against actual pinned upstream, and packages the source-based Windows/Mac installer ZIP plus checksum. It does not compile an EXE or DMG or publish a release automatically. Attach the resulting ZIP to your beta release. The existing old desktop workflow is unchanged; it will continue producing the old desktop version unless separately updated.

## Verification

13 existing installer tests and 6 new helper tests passed locally on Linux. Both YAML files parsed successfully. The workflows have not executed on GitHub; actual Qt runtime, engine sync in CI, IPA compilation, Mac builds and physical device gameplay remain unverified. No repo files were changed remotely.
