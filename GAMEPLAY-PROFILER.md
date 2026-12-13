# NXFusion gameplay performance profiler

The reviewed Windows runtime at e327bb3384121a619985fae5c620bebf0f4a98eb,
dm/gfx/nvn/hle_nvn.c, already exposes a per-frame TSV via DM_NVN_TSV.
The fields @presented_ms and @gpu_ms are recorded eight frames late and
carry the original frame number. This profiler joins them accordingly.
A negative-one presented interval is a discarded frame; zero or absent
intervals are unknown. The CPU submission interval is not on-screen FPS.
The optional ordinary guest log adds upstream periodic memory/thermal
summaries. No private paths or raw log lines are copied to reports.

Set DM_NVN_TSV to a writable output path using the reviewed runtime's
diagnostic environment mechanism. Capture overhead can affect timings;
use the same capture method on both engines. This change does not yet
automatically collect traces from a running mobile game.

Example metadata JSON (replace every fixture value with the actual test):
```json
{
  "title_id": "0100000000000000",
  "version": "v0",
  "device": "test-device",
  "os": "test-os",
  "resolution": "1280x720",
  "scene": "same-route",
  "settings_id": "settings-v1",
  "target_fps": 60,
  "capture_kind": "gameplay",
  "engine": "NXFusion",
  "revision": "actual-revision",
  "outcome": "completed"
}
```

Use Studio > Diagnostics > Import gameplay trace, or the CLI:
```sh
python -m fusioncore gameplay-profile frame.tsv --metadata capture.json --log guest.log --out report.json
python -m fusioncore gameplay-compare nxnative.tsv nxfusion.tsv --baseline-metadata baseline.json --candidate-metadata candidate.json --out comparison.json
```

Use separate captures on the same physical device, exact title/update,
scene, resolution, settings, OS and target FPS. Start at a repeatable
point, use the same warmup and capture length; repeat under equivalent
thermal and power conditions. Report crashes and boot failures, not only
successful captures. The default warmup discards 120 submitted frames.
A report requires 300 contiguous measured submission frames and at least
95% known presentation coverage to be eligible for comparison, with at
least 285 positive presentation intervals. The interval-derived FPS is
withheld if discarded or missing intervals prevent a complete interval
series. P95 and P99 use nearest-rank percentiles. Counts over a fixed
target are not upstream's adaptive per-frame hold-time drop definition.
The optional memory summary is whole-log only, not a continuous peak
measurement. Reports are user-supplied observations, not authenticated
device proof. A single comparison never certifies an engine or release.
