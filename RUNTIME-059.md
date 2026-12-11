# NXFusion 0.59 — Production Renderer Validation

The new validator runs against the exact reviewed NXNativeWindows revision. It compiles the pinned original CPU decoder and the proposed v0.58 CPU ASTC optimization separately using a user-selected native C compiler. It does not change source during validation. The audit first checks the seven reviewed renderer files, and pinned source objects are checked against expected Git blob IDs.

## Validation and installation

In Studio, choose Build → CPU renderer validation for a read-only check. Choose Build → Validate & install for an independently verified installation. Select the local engine checkout and a trusted, installed Arm astcenc executable. The tool does not download or execute a decoder automatically. It requires a native C compiler, e.g. Clang; the default is clang or cc on PATH. A different compiler can be selected from the CLI:

```powershell
py -3.12 -m fusioncore renderer-validate "$HOME\Downloads\NXFusion-Windows-047" --out "$HOME\Downloads\NXFusion-Reports" --compiler "C:\Program Files\LLVM\bin\clang.exe" --decoder "C:\Tools\astcenc.exe"
```

To validate and install in the same operation, replace `renderer-validate` with `renderer-install-validated`. These commands require the actual local checkout and tools. The original explicitly experimental installer is retained for controlled development use only. The validation-gated route refuses to install if independent decoding is absent or any check fails. Exact source matching and no-overwrite guards remain active. Reports are stored in a new `renderer-validation-*` directory in the selected output folder. No game assets are required.

## Checks

- 128 deterministic blocks for each of 14 BC format variants (1,792 blocks per renderer), including zero, all-ones and known red BC1 fixtures.
- Actual production `bc_soft_block`, `bc_soft_out_block` and `bc_soft_decode` calls; padded upload-row and trailing-canary checks.
- Raw software decoded pixels and non-ASTC outputs must stay byte-identical.
- Linear/sRGB paired format bytes must match; this is not a GPU sRGB test.
- Independent Arm decoder compares 512 ASTC blocks per renderer (BC1/2/3/7 linear variants); the known red fixture must decode correctly and no block's peak absolute channel error may increase. This stringent criterion can reject a candidate; it is not a promise the proposed patch will pass.
- A successful independent CPU corpus run is a bounded source-level verification, not a production game or GPU guarantee. Report status `cpu_corpus_passed_decoder_required` is not approval. The validated install runs the check again rather than trusting a prior JSON report.

## Executed verification in this release

Linux: 162 Python tests passed, 3 skipped (independent Arm decoder unavailable); 7/7 native C/C++ test targets passed. Five Studio pages smoke-tested. New validation logic tests include rejection of raw, non-ASTC and independently decoded regressions, rejection of a decoder that returns zero pixels for a red test fixture, and refusal to install on validation failure. These tests exercise the comparator and gate using synthetic/mock records, not the full upstream source.

The full pinned source checkout and independent decoder were not available in this environment. The production corpus harness has not been compiled with that full source here. The runtime patch remains experimental until independent source validation succeeds and device builds are checked. Custom GPU ASTC integration, actual Windows game compilation, A13–A16 gameplay, online multiplayer and universal compatibility remain unverified or incomplete. The existing upstream CPU fallback and original GPU diagnostic remain available. No performance superiority claim is made. No change is pushed to GitHub.
