# NXFusion Mobile 6.3.1 · Development

A local project library and build tool for iPhone and iPad, iOS 17 or later. This target uses the independent NXFusion core. Five shared-source games ship with the app. No third-party engine or game downloads are required. It keeps the 6.2 bundle ID. Install with authorized Apple signing and provisioning. Save a backup before replacing an earlier development build.

## Building a game

Choose **Library → Build IPA from native games**. Select Glow Grid, Tile Drift, Echo Pairs, Circuit Walk or Orbit Shift. **Play** runs the linked port in NXFusion. **Build IPA** packages the native player with a game-specific bundle identifier and launch setting. Use **Share latest IPA** to save the file and sign it before installation. Installs have separate saves. This route does not translate arbitrary imported programs.

## Importing from Files

Tap **Import from Files** and select up to 32 files or folders. Projects run one at a time. Tap a finished row for the log and exports. Swipe right to pin a project or left to remove the report and any generated file. NXFusion stores reports and exports locally, excluded from iCloud backup. Imports leave the originals in place.

| Input | Result |
| --- | --- |
| NRO or a readable PFS0 package with one .nro | Check the module ID, size and SHA-256 against the five linked game profiles. Open **Play or build IPA** on an exact match. |
| NSP or XCI | Bounded PFS0 or HFS0 directory inspection. Archives remain unopened. |
| NSO, ExeFS folder or a package containing a readable main NSO | Compare build prefixes. Attempt partial C++ translation of the entry region. |
| Native iPhoneOS .app, its containing folder or .xcarchive | Package the existing app as an IPA. Use Save IPA to keep a copy in Files. |

The packager requires a single thin ARM64 iOS executable. It rejects links, nonregular files, excessive nesting and ZIP32 overflow. It copies existing files without signing them. A successful export does not establish installability.

The independent A64 compiler accepts raw or LZ4 text. It follows direct branches, compare-and-branch, register-wide immediates, PC-relative addresses, immediate adds and subtracts without flag updates, NOP and RET X30. Translation covers up to 512 reachable instructions in the first 64 KiB. Generated C++ has a step limit and explicit status returns. It does not implement linking, graphics or the system services needed to run a commercial game. NSPs with NCA archives, including forwarders, have no game export path. A filename alone cannot identify a game.

## Profiles

The 734 entries include 664 Switch and 70 Switch 2 program profiles. Some games have several programs. The catalog contains identification data only. Search by name, program ID or main build prefix. A prefix must match a single program before a hint appears. The data comes from [public metadata](https://github.com/seedds/nxnative/tree/f1cc3fddc2e9ead5bb4ae9455068f0da9cf9ab4a/dm/games) under its [MIT license](../profiles/nxnative-LICENSE.txt), plus one previously recorded Jump Force diagnostic. No upstream executable code is used. Run `python3 mobile/core/compatibility.py` to regenerate the catalog offline or add `--refresh` to check the pinned metadata online.

## Build and verify

On macOS with Xcode 26.6 and Python 3.12, run these commands from the repository root.

```sh
bash mobile/tests/builder.sh
python3 mobile/core/build.py /tmp/nxfusion-core
python3 mobile/core/simulator.py /tmp/nxfusion-screens
```

The simulator check requires Apple silicon and an installed iPhone runtime. The [device workflow](../../.github/workflows/core-mobile.yml) also repackages the actual device app, compares all files and verifies its ad hoc signature. Physical device installation, Files provider behavior and performance still need testing.
