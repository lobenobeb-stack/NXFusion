# NXFusion Apple texture route validation (0.90)

Adds an explicit renderer-facing `fx_metal_texture_gpu_policy` API with an
`allow_native_bc` parameter. Existing `fx_metal_texture` and
`fx_metal_texture_gpu` retain their signatures and automatic native-BC preference.
No hardware support is fabricated. With native BC deliberately disabled,
immutable linear BC1–BC3 can use the existing GPU ASTC path, or exact CPU RGBA
fallback if the GPU path is unavailable or exceeds its budget. This allows
BC-capable Macs to exercise fallback routes in the GPU test. BC4/5 and sRGB
remain on their existing supported paths. The optional GPU harness validates
actual Metal texture sampling, route selection and budget fallback. The added
portable C++ policy test covers all 32 boolean combinations.

The installer also includes the additive 0.89 Apple SDK/GPU workflow if missing.
Existing differing workflow files are preserved and installation stops for review.
The workflow requires its configured Xcode/Metal tools, and GPU execution may
require a paid larger runner. Neither GPU execution nor iPhone gameplay is
certified by installing this update. The real commercial game backend still
uses the pinned upstream engine; this update changes the original NXFusion
texture bridge, not upstream NVN/NVN2 rendering. Windows development is deferred.
