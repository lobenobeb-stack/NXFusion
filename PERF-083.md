# NXFusion 0.83 — direct channel texture fallback

The existing C++ software BC4/BC5 UNORM fallback now writes R8/RG8 directly from the decoded alpha channels into the final padded mip allocation. No temporary RGBA `Block` is needed for those formats. Existing validation, output budgets, native BC, BC1–BC3, ASTC path and parallel row scheduling are retained. This is the original texture subsystem; the managed upstream game renderer does not automatically use it on every build.

`fusion_channels083_test` compares the new helper to the existing decoder over 16,384 synthetic block/crop cases including sentinel padding. Existing `parallel_texture` tests exercise whole odd-sized padded mip chains against serial mode. Run the optional benchmark with `fusion_channels083_test benchmark` (Windows: `native-build/Release/fusion_channels083_test.exe benchmark`). Compare medians on the same host and toolchain; this does not establish game FPS or actual A13–A16 gameplay.

Upstream checked December 11, 2026: 586 registered profile directories (539 Switch, 47 Switch 2), no new profiles beyond the v0.82 pin. The profile watcher remains separate from executable and device validation. No additional playable title is claimed. Private build and device benchmarks are necessary; no changes to commercial game inputs or upstream pin.
