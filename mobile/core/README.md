# NXFusion Core 6.2

This standalone iOS 17+ app uses the NXFusion A64 translator, guest event kernel and BC1 texture decoder. The bundle ID is `org.nxfusion.core`. Mobile 6.1 remains a separate app with its existing library and settings. This edition has no iBuilder dependency. There is no general Switch emulator, Nintendo service connection or NSP-to-IPA conversion here.

## On a phone

- Open Games to play the daily challenge, pin a game or share an NX1 board code. Use Enter code inside a game to join the same board, including one shown on Switch.
- Choose Export IPA, then Save to Files. The app shares an embedded copy built from the same game source. The five exports have separate bundle IDs, distinct NXFusion display names and a fixed title. They contain no imported files or personal save data. Each IPA requires authorized signing for installation.
- Homebrew Apps contains Input Monitor and Display Check. Open Switch file reads local NRO metadata or a PFS0 directory. A matching NRO must have the right module ID, size and SHA-256. It opens the built-in equivalent, with the same game rules where applicable.
- Bloxicon 1.5.1 b12 has a filename-based inspection profile. Its identity and runtime compatibility are unverified. Launch and export are unavailable. No game file, key or credential is included.
- Settings allows changing the backdrop, testing the core and refreshing the [Switch feed](../../upstream-games/switch/). The update is optional and sends no game identifier. Diagnostics stay local unless you share the text report.

## Build

On macOS with Xcode, its iOS SDK, and Python 3.12, run the following from the repository root.

```sh
python3 mobile/core/build.py /tmp/nxfusion-core
```

The [workflow](../../.github/workflows/core-mobile.yml) compiles the Swift model and executes translated moves before building for arm64. The packager checks the core symbols, builds all six bundles and verifies each ad hoc signature. The build requires no third-party engine checkout or downloaded game. See [Switch builds](../../upstream-games/switch/README.md) for the corresponding homebrew programs.

For additional local profile coverage, run the profile test executable from the workflow with the generated Switch directory as its second argument. On Apple hosts this also checks the actual SHA-256 using CryptoKit. The large NSP used by the tests is a synthetic sparse file.

## Limits

The checks cover build outputs, data validation and game logic. Physical Switch and iOS gameplay, installation, gamepad mapping and the Files share sheet still need on-device testing. An optional update only adds recognition data for existing handlers. It cannot install additional executable code.
