# NXFusion 0.92 — cached texture bridge

Adds the renderer-facing `fx_cached_texture092` API, connecting the 0.91 binary archive to the 0.90 texture bridge. Native BC and CPU-only requests skip shader creation. Missing or invalid compute pipelines fall back to exact CPU conversion, subject to the existing budget checks. A separate cache route and texture route distinguish archive hits from actual GPU uploads. Existing APIs stay unchanged.

The Apple SDK workflow links the cache and integrated bridge for macOS and iOS. The optional GPU job exercises first-use archive creation, strict archive hits, texture sampling, and invalid-source CPU fallback. The standalone 0.91 cache workflow remains available. Neither workflow certifies commercial games or installs this bridge into the upstream renderer. Windows is unchanged. Use only trusted bundled shaders and a private application cache directory.

Install from the repository root with Python 3.12. The installer includes 0.89–0.91, preserves existing changes, and refuses conflicts. If an existing earlier SDK validator is present, its known original contents are upgraded in place. No paid GPU jobs are started automatically.
