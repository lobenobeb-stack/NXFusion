# NXFusion 0.67 — independent workspace and Windows application icon

## Installation (Windows x64)

Open `NXFusion-v067-Setup.exe`, confirm installation. This original C++ Windows installer embeds the release ZIP and creates an `NXFusion` shortcut on the current user's desktop. Installation is under `%LOCALAPPDATA%\NXFusion\Studio-067` (a unique suffix is used on reinstall, rather than overwriting files). No administrator privileges are requested. Your library preferences remain in `%LOCALAPPDATA%\NXFusionVisualStudio`.

Python 3.12 with Tkinter and its Windows `py` launcher is required. The launcher checks Pillow, LZ4 and Capstone, and installs missing Python packages if needed. No game engine checkout is downloaded or selected. The setup and launcher are unsigned; Windows may warn about an unknown publisher. The setup executable and app launcher were cross-compiled and structurally verified on Linux; actual Windows installation and execution were not tested here. Source ZIP and `Start-NXFusion.cmd` are alternatives.

## Independent workspace

- Default Build page uses only NXFusion's own preparation and inspection tools. The external checkout picker is not part of this interface.
- Inspect your authorized extracted ExeFS or Switch/Switch 2 dump. Program identity is checked against NPDM when available; selected update and RomFS must exist for a full dump. The module preparation path verifies NSO ranges, decompression and declared hashes, and reports relocations. NUP metadata checks do not extract or authenticate executable content.
- Original native compiler and GPU diagnostic IPA tools use your authorized iPhoneOS SDK, Clang and linker. They are **not game IPA builders**.
- The independent C++ texture processing, ASTC tools, and console collection from v0.66 are retained. A complete independent guest OS, shader translator, renderer and commercial game compiler have not been implemented. No game compatibility or device performance is claimed.
- Historical optional source-fork CLI modules and documentation remain for users who intentionally choose them; they still require their named external source. They are not used by the independent UI. The old game-build and LAN export buttons are removed from the independent UI because they need external runtime support.

## Tests

209 Python tests discovered, 206 passed, 3 optional Arm decoder tests skipped. Nine native C/C++ test targets passed. Seven UI pages and eleven themes smoke-tested using Xvfb. Windows x64 PE launcher and installer cross-compiled; embedded icon and installer archive verified. No actual Windows runtime execution, Apple hardware test, full game IPA or gameplay verification.

## Launcher source

`windows-launcher/launcher.cpp`, `installer.cpp`, `win32.hpp` and `build_pe.py` are included. The installer stores the source release ZIP in a Windows RCDATA resource, uses the local Windows PowerShell ZIP implementation to unpack it and creates a desktop shortcut using WScript.Shell. It installs for the current user and does not request elevation.
