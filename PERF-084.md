# NXFusion v0.84 — direct selector decoding

The native runtime BC4/BC5 UNORM path writes palette lookups directly to padded R8/RG8 output, replacing the v0.83 temporary channel arrays. Native BC, BC1–3, signed formats, mip validation and worker policy remain unchanged. No game engine pin changed.

The local test compares every visible crop and surrounding padding against the existing RGBA reference decoder, covering 16,384 synthetic cases per compiler. Optional timing alternates v0.83/v0.84 with identical inputs and checks final output equality. The separate GitHub workflow records measured CPU benchmark results on Linux, Windows and macOS; it does not claim gameplay acceleration.

The managed Mac upstream renderer at e8d2567d3dd701c332b00a2ec93dfd542aecb2df still requires GPU BC support. These direct channel helpers cannot independently implement that renderer's compressed texture sampling, copies, aliasing and readback. Do not remove its device capability check to claim older iPhone support. Real game runtime integration and device validation remain separate tasks.
