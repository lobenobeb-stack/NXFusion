# Independent bounded module linking

Adds `fusioncore.aot_link_next` on top of the reviewed NSO loader, AArch64 RELA records and original C++ AOT compiler. Supports one or two small modules in the existing 64 KiB guest arena: disjoint page mappings, explicit named exports and imports, per-module RELATIVE relocations, ABS64/GLOB_DAT/JUMP_SLOT across modules, writable data/BSS patches, shared register/memory state and indirect calls to translated instructions. Entry is the first instruction of the first module. Direct branches must stay inside their own module. Unsupported layouts, duplicate names, unresolved symbols, invalid code pointers and overlapping/oversized mappings are refused. No host symbols or pointers are looked up. Dynamic table discovery, full NSO text/data, ELF dependency resolution, TLS, FP/SIMD, commercial game runtime and graphics remain incomplete. The existing commercial game builder is unchanged.

Install with `py -3.12 <extracted ZIP folder>/install.py` from the NXFusion checkout at the relocation-stage revision. The installer checks the exact three prerequisite Git blob hashes. Commit the three added files. Run `python -m unittest tests.test_aot_link_next -v`. The integrated test compiles two linked original synthetic code modules via the real translator, calls across modules through a relocated jump slot, and checks result/wraparound/instruction budget. Local testing of this package exercises link logic using the actual previous loader/relocation source; actual full compiler execution is required in the repository CI. No Apple SDK or physical device used here.

## Desktop execution

With Clang++ or G++ on PATH, run an authorized bounded MOD0 program from
the repository root using the independent Core.

```sh
python -m fusioncore aot-run main --provider sdk --argument 35 --budget 100000
```

Omit the provider for a self-contained module. Use `--raw` for a closed
little-endian A64 region up to 16 KiB. Add `--kernel-events` to enable the
supported guest event calls. The runner compiles generated C++ in a temporary
directory, executes it in a separate desktop process and returns guest X0.
Only use trusted inputs. The process has the user's permissions. A fault or
timeout exits with an error and produces no success record. This command
does not launch full games or generate code on iOS.
