# NXFusion Studio 0.99.0 candidate notes

Windows and Mac Studio now share a version. Mobile and individual game updates use separate numbers. Check
`candidate-report.json` for the exact source commit, build host, files and
validation performed. In an extracted artifact run `shasum -a 256 -c SHA256SUMS`
on macOS, or compare `Get-FileHash .\NXFusion-0.99.0-Setup.exe -Algorithm SHA256`
with the installer line in SHA256SUMS on Windows.

## Studio and mobile

- Windows x64 includes a native setup EXE, a ZIP containing that same installer,
  a Studio payload and a complete tracked-source archive. The installer is unsigned.
- On Apple Silicon, extract `NXFusion-0.99.0-Mac-Studio.zip` and open
  `Start-NXFusion.command` in its folder. Install Python 3.12 with Tk from
  python.org first, or use Homebrew python@3.12 and python-tk@3.12.
- The separate DMG job targets Apple Silicon macOS 13+ for the launcher.
  Its app uses ad hoc signing without Developer ID or notarization. The launcher
  target does not change the pinned game compiler requirements. Game builds
  still need Xcode 27.2, matching Metal tools and the target SDK. The Mac game
  target is macOS 26.6. See LAUNCHER-WORKBENCH.md for setup and recovery.
- NXFusion Mobile is built by the separate Mobile workflow. The two Apple test
  IPAs here are standalone diagnostics for iOS 26+. All device packages require
  authorized signing and provisioning. No games, keys or proprietary SDKs ship.
- Studio's Network page supports local pairing and compatibility lookups.
  Confirm build requests at the computer. Host sockets depend on runtime
  support and game protocols. No official matchmaking service is included.

## Build progress and recovery

The percentage covers the current input check or RomFS image. Each image can
have a different total. A verified image is only one step in building a game.
The original compiler still handles executable translation, shaders and packaging.

Studio reads raw and Zstandard NUP data in chunks of up to 1 MiB and uses
the pinned LZ4B block reader. The decoder, metadata, file cache and compiler
need additional memory. The Windows warning below 512 MiB of available RAM
is advisory. Close unused applications if the system is paging heavily.

After interrupting an extraction started in 0.99.0, retry the same input.
The shared build cache keeps a separate partial image under `nup-resume`.
Studio checks saved entries against the package hashes and can reuse part of
a raw file. A partially written compressed entry starts again at its beginning.
Private builds keep checkpoints in their own jobs. Old incomplete work folders
stay separate. The work drive needs free space for the remaining image, tools
and later steps. A validated package still requires device testing.

The Windows adapter continues to use the pinned NX2Apple build driver. These
changes do not resolve the documented Persona 3 Reload iOS memory reservation.

## Other changes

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

## Desktop library

Studio opens in the new Library on Windows and macOS. The first launch still
uses the existing dependency checks. Windows can ask to install Python or Git
in a console. Subsequent launches use the graphical setup window on standard
Python 3.12 installations. For repair, run `Start-NXFusion.cmd` or check
`%LOCALAPPDATA%\NXFusionVisualStudio\studio-launch.log`.

- Choose **Add game** to register a local file, folder or existing IPA or Mac
  app. Expand **Artwork and game settings** for local artwork and overrides.
- Use **Ctrl+F** or **Command+F** to search, arrow keys to move, **F** to
  favorite a selected game, and **Enter** to open the corresponding action.
  **Ctrl+O** or **Command+O** opens the import dialog.
- **Builds** uses the registered-profile backend. Windows creates an iPhone
  IPA. Apple Silicon macOS offers a Mac application or iPhone IPA. Use
  **Advanced tools** for manual options, SDK setup and independent diagnostics.
- **Tools → Network & mobile** opens the existing pairing screen. The new
  library does not publish your games, art or build history.
- **Tools → Use classic Studio** restores the sidebar. Use **New layout**
  to switch back. Both views share the same library and queue.

The [library screenshot](docs/nxfusion-library.png) shows test entries and
generated fallback artwork in a Linux Tk session. The sample titles and
output files are fixtures and provide no evidence of gameplay.
