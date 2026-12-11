# NXFusion independent game catalog

This update is deliberately **metadata-only**. It does not copy, download, import or execute the nxnative runtime, its game-specific patches, shader tables, binaries or commercial game assets. Existing production game-build workflows are not replaced. The independent CPU, memory and scheduler prototypes remain separate and are not made capable of playing games by this catalog.

The reference source is the public `seedds/nxnative` tree at `8f68e274ce3aefe4e42ac258663a9b24dfd2a88a`: https://github.com/seedds/nxnative/tree/8f68e274ce3aefe4e42ac258663a9b24dfd2a88a/dm/games . The embedded snapshot contains 555 program/profile IDs (514 Switch, 41 Switch 2), including 33 nonzero-index program IDs. They are not necessarily distinct commercial titles. The snapshot embeds the verified Switch 2 names; other names and exact executable build IDs require metadata synchronization. No upstream playtest status is counted as NXFusion evidence. The goal of 1,000 reference profiles is not a compatibility claim.

## Local commands

From the NXFusion source root, run:

```
py -3 -m fusioncore.independent_catalog snapshot --out catalog-pinned
py -3 -m fusioncore.independent_catalog sync --out catalog-named
py -3 -m fusioncore.independent_catalog sync --revision latest --all-builds --out catalog-latest
```

Use `python3` on macOS. The second command reads the pinned public Git tree and game metadata table, plus individual profile data for program IDs not named in the table. The third also downloads each small `game.tsv` metadata file to extract names, versions, and module build IDs; it may take longer or hit remote service limits. Only validated metadata fields are retained. The network importer fails on incomplete tree responses, identity mismatches or unreadable profiles; no partial catalog is silently presented as complete. The original pinned offline snapshot works without network access. Each export requires a fresh output directory, and contains `catalog.json`, `catalog.sqlite`, `title-ids.txt` and an offline searchable `index.html`. Open the HTML in a browser. Do not commit personal game content or private data.

## GitHub

The `NXFusion independent game catalog` workflow is triggered when catalog source changes on main. It runs offline Python tests, emits the pinned catalog, and uses an independent C ABI/C++17 validator to cross-check all 555 IDs. Manual dispatch can refresh the latest public metadata, optionally with `all_builds`. Download the catalog artifact after a successful run. No game files or secrets are required. This workflow does not build games or change the existing Mac or IPA builder.

## Validation and next steps

The Python standard library and SQLite hold structured data. The C/C++ audit checks sorted unique IDs and independently counts each platform and indexed programs. JavaScript/HTML provides local search without a backend server. There is no unsupported performance or playability claim. Next engineering milestones: link the scheduler into the AOT CPU execution loop, add module relocations and a guest service interface, validate graphics/audio on hardware, and record game-specific evidence by exact executable ID and independent engine revision. The existing production backend remains an option until a fully independent runtime is implemented and validated.
