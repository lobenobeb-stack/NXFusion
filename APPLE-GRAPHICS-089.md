# Apple graphics validation (0.89)

This additive update leaves existing engines, game builds, GUI and Windows support untouched. It checks the existing BC1/3 decode, solid ASTC and fast ASTC kernels with both SDKs, compiles and links the actual original Objective-C++/C++ texture bridge, and builds the existing Metal test executables. It does not translate arbitrary NVN/NVN2 shaders or replace nxnative's game renderer.

The SDK workflow runs automatically for native changes on main and can be dispatched manually. The GPU job is opt-in because larger runners may incur charges and require access. A passed GPU job validates synthetic fixtures on that Mac only. It does not certify A13–A16 iPhone gameplay or the fallback path on a BC-incompatible GPU. No commercial files or keys are needed. This does not change the existing release gate; review the new workflow evidence before releasing.

The pinned Xcode/runner configuration matches the existing macOS validation workflow. If that image or toolchain is unavailable, the workflow fails rather than silently changing the engine lock.

References: https://developer.apple.com/documentation/metal/building-a-shader-library-by-precompiling-source-files and https://docs.github.com/en/actions/reference/runners/larger-runners.
