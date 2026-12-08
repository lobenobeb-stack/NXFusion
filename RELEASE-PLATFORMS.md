# NXFusion Orion 0.37.3 — platform release

Merge this update into the root of the existing Orion GitHub repository, keeping the directory names including `.github`. It includes the latest Windows fixture and ZIP test fixes; it does not replace game workflows or old source overlays.

1. Commit the files to main. Go to Actions → NXFusion Orion - Windows and macOS Release → Run workflow.
2. Wait for the test matrix, pinned upstream verification, and both platform packaging jobs to succeed. If a job fails, inspect its log. The workflow never downloads games and has read-only repository permissions.
3. Download the two Actions artifacts and extract each artifact ZIP. The contained Windows EXE and macOS DMG are the release assets. Create a prerelease tag (v0.37.3-beta, or a new tag if that tag is already published) and attach both installers and the two SHA256 text files.

## What the downloads are

* Windows x64 setup EXE: copies the Orion source installer files into `%LOCALAPPDATA%\NXFusion\Orion-0.37.3` and runs the existing source installer with installed Python 3.12 (`py -3.12`). Git for Windows required. Reopening setup is safe for the existing installed source revision; existing unrelated changes are still rejected by the installer. Use `Launch NXFusion.cmd` in that user folder after initial setup.
* Apple Silicon DMG: drag `NXFusion.app` to Applications, open it to start Orion's original installer in Terminal. Source and state live in `~/Library/Application Support/NXFusion/Orion-0.37.3`, not in the app bundle. Requires native Python 3.12, Git and internet; full compatible Xcode and tools are needed for game building. The launcher is ad-hoc signed, not notarized.

These are install/launch wrappers for the real Orion source frontend, not standalone frozen game compilers. They fetch the pinned upstream checkout and Python dependencies on first setup. Existing installations in other directories are not automatically migrated. Windows EXE is unsigned; do not claim Microsoft/Apple certification. Release only original launcher/source artifacts, never game packages, keys, private build outputs or logs. Retain upstream MIT credits and third-party notices. Native installers, GPU compatibility and actual games require verification on their target platforms.
