# NXFusion v0.66 — Switch and Switch 2 game build checks

This release adds actual input/profile checks to the Windows builder. It does not import compatibility ratings as proof of gameplay, add a new emulator, or install profiles copied from a different engine revision.

## Use

Open Start-NXFusion.cmd, choose a game, set its actual title ID and numeric update (e.g. v262144), and select Studio → Build → Check game compatibility. The report is game-compat.json in a new job folder. The same checks run automatically before Windows game builds.

CLI:

```powershell
py -3.12 -m fusioncore windows-game-check "C:\Games\MyGame" --engine "C:\NXFusion-Windows-047" --title-id 040091C0232EE000 --version v262144
```

The example title/version identifies the Persona 3 Reload Switch 2 example discussed previously; the pinned Windows revision lacks that profile, so this is a diagnostic example, not a working build recipe.

## Checks

- Uses the selected engine's actual game.tsv, registered module IDs, recommended package version and shader-source versions.
- For extracted base/exefs and updates/<decimal-version> folders, reads NPDM program identity and NSO build identifiers, checks required module presence and selected RomFS directory. An existing directory is not proof of complete or valid RomFS content.
- For NUP v1, verifies bounded metadata, file length, TOC checksum and declared base/update versions. Metadata is not trusted as proof of game identity; the underlying runtime still validates the package contents. TOCs over 128 MiB are deferred to the runtime.
- Blocks NUP/dump inputs without an installed profile; the selected upstream runtime can only survey provisional profiles from NSP-style package inputs. The package-folder route remains subject to the runtime's existing extraction and validation.
- Compares exact registered module IDs with available extracted ExeFS after compilation. When extraction is not available, the report contains no module-check evidence; successful structural IPA validation alone does not verify gameplay.
- Multi-program titles and missing shader-source versions generate warnings. No automatic replacement of games, profile files, user updates or keys.

## Source reference and limitations

Reviewed runtime revision: e327bb3384121a619985fae5c620bebf0f4a98eb, TIGamingTV/NXNativeWindows. The game.tsv and pack_dump.py/pack_nup.py/build_ipa_from_nsp.py conventions are taken from this revision. The broader nx-game-list project is useful as a reference, but its newer NXNative or NX2Apple reports do not prove compatibility with this older Windows fork. A missing game profile requires an appropriate compatible runtime update and testing; copying another runtime's profile does not resolve this.

The C++ engine is unchanged from 0.65, including parallel texture decoding; nine existing compiled native tests reran successfully. Python regression run: 203 tests, 200 passed, 3 skipped (optional Arm decoder). New game-check tests: 12/12 passed using synthetic NPDM, NSO and NUP fixtures. The interface was smoke tested on Linux. No commercial game was built or run, no Apple GPU was available, and Windows/iPhone gameplay remains unverified. Compatibility checks prevent some incorrect builds; they do not fix arbitrary runtime crashes or guarantee that every game works.
