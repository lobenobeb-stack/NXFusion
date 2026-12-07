# NXFusion 0.32 Beta — local Mac games

The Mac Games tab builds local game bundles using the pinned upstream nxnative `mac-app` route. Existing private iPhone builds are unchanged. Use your own authorized game files. Do not distribute compiled commercial games or keys. The game engine is external, not bundled into the launcher. No game compatibility is certified by this update.

## Prepare the Mac once

The pinned upstream README requires macOS 26.6+, Xcode 27.2 with Metal toolchain, Homebrew, and native ARM64 Python 3.12 or newer. See https://github.com/seedds/nxnative/tree/efdac60a0a3c5d03c83af4bf2bbbf4cfc6629cac for requirements. Install Xcode and Homebrew through their official sites first and select the correct Xcode developer directory. Use Terminal on the M3 Mac:

```sh
xcodebuild -downloadComponent MetalToolchain
brew install xcodegen zstd glslang python@3.12
mkdir -p "$HOME/NXFusionEngine"
git clone https://github.com/seedds/nxnative.git "$HOME/NXFusionEngine/nxnative"
git -C "$HOME/NXFusionEngine/nxnative" checkout --detach efdac60a0a3c5d03c83af4bf2bbbf4cfc6629cac
"$(brew --prefix python@3.12)/bin/python3.12" -m venv "$HOME/NXFusionEngine/venv"
"$HOME/NXFusionEngine/venv/bin/python" -m pip install lz4 'capstone>=5,<6' fonttools nsz zbic 'backports.zstd; python_version < "3.14"'
```

For NXFusion overlay builds, from the extracted NXFusion 0.32 source root (not the engine directory), run:

```sh
python3 verify_package.py
python3 apply.py "$HOME/NXFusionEngine/nxnative"
```

The local builder checks the engine HEAD pin, not every local modification. Only use a trusted checkout. The original upstream route also works without NXFusion overlays in principle; neither Mac route has been playtested here. A real game can fail at shader capture, translation, compilation or playback. Read the pinned upstream documentation for supported game formats and additional dependencies.

## Build and play

1. Install the NXFusion desktop DMG from your own successful 0.32 CI build. Or install desktop dependencies and run `python3 studio.py` from source.
2. Select Mac Games. Enter the full engine folder and venv Python executable paths (expand your home directory or use `~/NXFusionEngine/nxnative` and `~/NXFusionEngine/venv/bin/python`).
3. Choose your owned game file or folder. Enter your own local key file path only if the engine requires it. Set the optional title ID and update version if needed. Keys are not saved in the library or sent to GitHub.
4. Click Build for Mac. Private build output and logs are under `~/Library/Application Support/NXFusion/mac-builds/`. Open local build folder to inspect logs. Do not share logs without reviewing them for sensitive information. A build is not a playtest.
5. On success, the .app is added to the library. Select it and click Play on Mac. macOS security checks still apply. Existing trusted .app bundles can be imported with the Mac Games or Import tab.

The Windows launcher remains an iPhone build front end and cannot play these Mac apps. No automatic graphics-setting injection or FPS claims. For signing and notarization of the *desktop launcher*, the owner needs appropriate Apple Developer credentials; this patch does not configure them. The public release should contain only NXFusion software, not game bundles.
