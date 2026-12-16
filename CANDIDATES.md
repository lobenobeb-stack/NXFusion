# NXFusion Studio candidate notes

These development packages retain the existing component versions. Check
`candidate-report.json` for the exact source commit, build host, files and
validation performed. In an extracted artifact run `shasum -a 256 -c SHA256SUMS`
on macOS, or compare `Get-FileHash .\NXFusion-v077-Setup.exe -Algorithm SHA256`
with the installer line in SHA256SUMS on Windows.

## Studio and mobile

- Windows x64 and ARM64 builds each include a native setup EXE, a ZIP containing that same installer,
  a Studio payload and a complete tracked-source archive. The installer is unsigned.
- The macOS workflow targets Apple Silicon and universal Studio launcher DMGs for macOS 26.6+.
  Intel launch support does not extend to native game builds.
  The app has no Developer ID or notarization. Both launchers use Python 3.12 with
  Tk. See LAUNCHER-WORKBENCH.md for build setup and recovery.
- NXFusion Mobile is built by the separate Mobile workflow. The two Apple test
  IPAs here are standalone diagnostics for iOS 26+. All device packages require
  authorized signing and provisioning. No games, keys or proprietary SDKs ship.
- Studio's Network page supports local pairing and compatibility lookups.
  Confirm build requests at the computer. Host sockets depend on runtime
  support and game protocols. No official matchmaking service is included.

## What changed

The queue reopens paused. Review the saved paths and target before restarting.
The launchers check dependencies, detect conflicting package records and check
completed work files before reuse. Cache checking adds disk reads. Back up
user files as usual. A fresh build can need space for both old and new work.

The independent translator adds AArch64 vector interleave, transpose and
extract operations. FusionLinkTest exercises an original two-module program.
FusionGPU checks synthetic texture upload and sampling. Its report includes
120 timed BC3 uploads with readback across two layouts. Times include CPU work,
synchronization and validation. See DEVICE-GPU-VERIFY.md to check a phone report.

The CPU comparison runs six balanced trials per case against the pinned
NXNative untile routine, the NXFusion overlay and independent strip decoding.
Both full-frame paths use the same scalar BC3 decoder. The streaming path
uses SSSE3 for complete BC3 blocks on supported x64 processors and portable
C++ for partial blocks and other CPUs. See `stream_decoder`. Synthetic startup
includes input generation and the first decode. Staging excludes the input
and destination buffers. Compare hardware and compiler fields before
interpreting timings. These measurements do not predict game FPS.

Registered builds still rely on the pinned upstream engine and local tools.
The independent translator covers a subset of guest instructions and services.
This candidate does not certify any title, device stability or full gameplay.
