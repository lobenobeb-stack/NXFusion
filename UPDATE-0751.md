# NXFusion v0.75.1 — Guided Tool Setup

This update retains the v0.75 Full Studio source, twelve themes, custom backgrounds, library, native C/C++ experiments, legacy engine button and pinned Windows backend. The installer uses a new application directory. Keep `%LOCALAPPDATA%\NXFusionVisualStudio` to preserve your games, preferences and engine cache.

## Windows x64 setup

1. Extract the Windows ZIP and run `NXFusion-v0751-Setup.exe`. This installer is unsigned and cross-compiled; its source is included in the source ZIP. Alternatively extract the source ZIP and open `Start-NXFusion.cmd`.
2. On launch, missing Python 3.12 and Git installations are offered through Windows Package Manager (official IDs `Python.Python.3.12` and `Git.Git`). Internet access, winget availability and normal installer approval are required. Studio's Python packages are installed in a private virtual environment, not global Python. If winget is unavailable, install from the respective official providers and restart.
3. Open Build > Setup all tools. The existing pinned v0.75 adapter is prepared and its download helpers install missing supported LLVM, .NET SDK and zstd dependencies. Existing detected installations are reused. Real iOS ARM64 compiler, Mach-O linker and Metal shader probes must pass before a build.
4. If Apple tools are missing, Apple downloads opens the official Metal tools page. Obtain the Apple Windows Metal tools archive under the applicable terms and select Import Metal ZIP; the adapter handles bounded staged extraction. Alternatively Select Metal points to an existing installation. Select SDK points to your authorized local iPhoneOS SDK folder. SDK and Metal installations already detected by the adapter can be reused. No Apple tool binaries or SDK are redistributed, and no SDK is automatically downloaded from a third-party mirror. Some games may need optional shader tools from the official Vulkan SDK (https://vulkan.lunarg.com/); consult the setup report.
5. Once setup probes pass, select your own supported game and target and click Build IPA. Successful setup does not establish game compatibility or gameplay.

Setup writes setup.log and setup-report.json under `%LOCALAPPDATA%\NXFusionVisualStudio\tool-setup-history`. A new Metal import has a unique directory; older installations are preserved. No security settings are changed; no keys, games, firmware, Apple SDK or Apple compiler binaries ship with this package.

Reference: https://github.com/LNPANDY/NX2Apple/blob/1ea228dcc56cdb562c116db4017e73fc51cd1950/frontend-qt/README.md . Apple downloads: https://developer.apple.com/metal/tools/ . Winget documentation: https://learn.microsoft.com/windows/package-manager/winget/install . See UPDATE-075.md for existing backend attribution and device limits.

## Validation

Python: 284 tests discovered, 260 passed, 24 optional tests skipped, including all eight new guided setup tests. The new tests use fixtures/mocks for Windows tool installation and archive-import dispatch. The installer is cross-compiled; actual Windows installation, downloads, Apple SDK/Metal execution and commercial game compilation have not been performed here. This is a first-run provisioning update, not a fully offline dependency bundle. A14–A16 targeting is experimental for registered Switch 1 games only. A13 remains disabled. No universal compatibility or performance claim.
