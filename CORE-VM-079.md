# NXFusion v0.79 — Independent guest virtual-memory foundation

Builds on Runtime Memory Expansion. Adds a portable C++17 fixed page map, with transactional map/protect/unmap, zero-on-map and unmap, overflow checks and permissions across page boundaries. This manages offsets within an existing backing array, not host mappings or a complete Horizon VM. No scheduler or executable guest pages.

`fusioncore.aot.translate_region(..., paged_memory=True)` emits an opt-in 64 KiB guarded guest arena: page 0 and page 8 unmapped, page 1 read-only, pages 2–7 and 9–15 read/write. The stack begins at 64 KiB. The default remains the existing 4 KiB read/write arena and ABI. All translated integer accesses and zero-time kernel handle-array reads respect page permissions. Faults retain existing execution status 2, or the guest invalid-pointer result for the event call. The standalone page manager supports map/protect/unmap; these operations are not exposed as Horizon SVCs yet. No claims of actual game compatibility or speedup.

## Validation

The native CMake target `fusion_guest_vm_test` is included in existing native CI. `tests.test_aot_vm079` checks generated code and executes synthetic instructions on hosts with C++ compilers; native Windows tests remain available, and translated execution is skipped on Windows in these Python tests. The existing runtime memory tests are also executed by the installer. No Apple hardware or commercial games tested by this patch.

## Production builds

The upstream macOS and private GitHub game builders are unchanged; they continue to use their verified pinned upstream implementation. No source, game, or SDK is downloaded by the installer. The current independent runtime is a diagnostic/development path, not a replacement commercial-game runtime.
