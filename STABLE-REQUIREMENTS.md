# NXFusion 1.0 acceptance criteria

**Status — blocked.** No stable package has been approved. All evidence must
identify the same source commit, toolchain, engine revision and package SHA-256.
A new engine or shader chain invalidates the affected compatibility results.

| Area | Evidence required before stable | Open work |
| --- | --- | --- |
| Independent CPU and guest OS | Compare translated results, faults, register state and memory with reference traces for every supported instruction and service. Run authorized homebrew through the independent loader without an external engine. | The translator handles bounded regions. FP exceptions, additional services, larger images and broader linking need work. |
| Independent GPU | Validate NVN and NVN2 command streams, shader output, synchronization, texture layouts and recovery against reference images on each supported backend. | Vulkan currently runs buffer-only compute. HLSL source needs DXIL and D3D12 execution. Metal requires Apple GPU checks. |
| Studio | Install, upgrade, launch, import, build, reopen and uninstall on Windows 11 x64 and ARM64 and supported macOS systems. Verify signatures and notarization where applicable. | PE structure and DMG integrity alone cannot verify installation. Intel support is scoped to the launcher. |
| Mobile | Verify signed builder and player, engine upgrades, interrupted installs, physical and touch input, first frame, sustained playback and save/configuration continuity. Include target phone and OS in each report. | The independent Core check covers arithmetic and guest events. The existing game path still depends on iBuilder. A13 through A20 coverage is unverified. |
| Compatibility | Publish game version, device, backend, settings, frame-time distribution, thermal state, memory and observed crashes for each supported combination. Verify 30, 40 or 60 FPS individually before advertising a target. | No gameplay or frame-rate claim follows from synthetic workloads. |
| Recovery and release | Exercise local crash reporting, corrupt cache recovery, offline startup, failed updates and rollback with backed-up saves. Validate all candidates, checksums, notices and release notes. | Native platform and device evidence remains outstanding. |

The readiness workflow checks same-commit CI jobs. A green CI result is only
one part of this checklist. Missing, skipped, failed or unrelated evidence
cannot establish a stable release. Retain development version numbers until
every applicable row has been reviewed.

## Reproducing the shared runtime checks

Run the tests from the repository root using Python 3.12 and the dependencies
in requirements.txt. Install Clang, CMake and a C++17 toolchain. The Vulkan
test also uses the Vulkan SDK headers and loader, a compute device or Mesa
software ICD, and glslangValidator.

```sh
cmake -S native -B native-build
cmake --build native-build
ctest --test-dir native-build --output-on-failure
python -m unittest discover -s tests -t .
python -m unittest discover -s mobile/tests
python -m unittest ci.test_release_gate085
python -m ci.check_shaders
python -m ci.run_vulkan
```

Use `python -m fusioncore shader-ir input.json --backend vulkan --out output.comp`
to emit GLSL. The other compute targets are `metal` and `d3d12`. Desktop shaders
use 64 threads per workgroup. Buffers occupy slots 0–30 and textures start at
32. The Vulkan execution test accepts a trusted, build-time shader with source,
destination and count bindings only. HLSL uses mad for multiply-add. Confirm
precision on target hardware before relying on fused arithmetic.

Studio keeps local crash reports in the diagnostics folder inside
NXFusionVisualStudio under LOCALAPPDATA or ~/.local/share. Python exception
reports omit values and messages. Native fault traces can include local source
paths. Review reports before sharing. No automatic upload is performed.
