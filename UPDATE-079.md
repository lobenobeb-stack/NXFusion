# NXFusion v0.79 — macOS reliability update (candidate)

This update preserves the v0.78 Apple Silicon engine pin and exact Xcode/Metal validation, the existing Studio and the Windows backend. It does not bypass title/profile validation or compiler checks.

## Changes

- Shared work directories are reusable only after a structurally validated build. Incomplete, interrupted, unmarked and invalid caches are moved aside, not erased. The marker is removed before compilation so an interrupted build is isolated on the next attempt. Old preserved caches can occupy significant disk space; inspect them before manually removing them.
- Keyed builds continue using private per-job work directories.
- Storage is checked before game compilation; less than 512 MiB available is rejected, and an input-size-plus-10-GiB estimate is advisory only. Actual required capacity varies by title and extraction.
- Recreated Python environments reinstall dependencies instead of trusting a stale receipt.
- Failure reports include build phase, broad failure category, elapsed time and local key-path redaction. Error categories are diagnostic hints, not a proven root cause. No automatic retry of unknown compiler or runtime failures.
- Mac installer metadata, output DMG and artifact names are versioned to 0.79. The macOS validation workflow runs on main pushes and v0.79 tags.

## Validation

New helper regression tests cover cache recovery, marker invalidation, storage handling and error categorization. The installer runs those tests and `git diff --check`, rolling back its source edits on failure. The existing macOS workflow still validates native compiler/linker/Metal probes, unit tests, upstream CPU tests, a diagnostic IPA and DMG packaging. Full Apple Silicon builds and actual commercial-game execution require fresh validation; no new game profile, GPU performance, older-device support or gameplay compatibility is claimed by this patch.

## Release

Only use the new DMG artifact from a successful `NXFusion macOS native validation and DMG` run. Do not publish game files, keys or private build outputs.
