# NXFusion v0.73 — Automatic Build Setup

## Build workflow

1. Extract the installer ZIP and launch its Windows setup. Python 3.12 is required. The installer is unsigned and was cross-compiled, not executed on Windows.
2. Open Studio > Build, choose your own unencrypted `.nup` file or the original extracted game directory containing `base/` and `updates/`.
3. Choose a separate output directory. Leave Advanced options collapsed for automatic title and update detection.
4. Click Build IPA and confirm use of the attributed upstream runtime. The existing pinned runtime is fetched automatically if needed. Git, compatible Apple/Metal tools, SDK and native compiler remain required.
5. Read the five actual build stages. An IPA is reported only after existing structural checks pass; signing and device testing are separate.

## What changed

- Actual program identity is obtained from the selected game's NPDM, not its filename. Both Switch and Switch 2 title families are supported by the input reader. An explicitly provided title is a constraint, not an override of detected identity.
- NUPs with placeholder base packages can select an update that declares executable modules and RomFS. The detector checks NPDM hashes and refuses conflicting base/update IDs. Extracted dump folders can also be detected automatically.
- Auto picks the profile's recommended version if it is among input candidates, otherwise the newest matching registered version. No registered candidate means the build stops. Explicit versions must exist. It does not invent a profile, obtain updates, or repair missing game assets.
- Candidate versions indicate declared/present input data, not independently verified full RomFS integrity. The native build performs additional checks. The UI logs the chosen update; selection of a library game resets update selection to Auto (manual override is available in Advanced options). Changing the source through Browse/Folder clears an old title override.
- Build stage labels reflect real stages rather than fake percentages. The prior independent analysis and GPU diagnostics remain separate.

## Persona 3 Reload (Switch 2)

The known title ID is `040091C0232EE000`; a previously examined update is `v262144`. These are identifiers for diagnosis, not a guarantee that the pinned Windows runtime has a corresponding profile. No manual entry is required for a valid NUP/dump. If your container contains only executable data, it cannot produce a playable game IPA; use your own complete dump with its game-data filesystem. A placeholder base is not itself an error if a valid update supplies the required data.

The upstream project reports opening and Iwatodai Station tested using a Mac development build; that is not an iPhone or Windows gameplay test. The Windows backend has not been updated to add the missing Persona 3 Reload profile or its runtime fixes in this release. See https://github.com/seedds/nxnative for the upstream status. No claims of playable Persona 3 Reload, universal compatibility, or independent commercial-game compilation are made.

## Verification

- 263 Python tests discovered, 260 passed, 3 optional decoder tests skipped; 19 focused input/build-routing tests passed (including 9 new automatic-selection tests).
- Existing native C/C++ regression targets: 10/10 passed (unchanged native implementation).
- Linux/Xvfb interface checks: Build IPA button, optional title ID, automatic update defaults, advanced toggle, and small-window visibility passed.
- Synthetic fixtures only for game input and mocked compiler routing. Real Windows installation, full compilation and iPhone gameplay have not been verified.
