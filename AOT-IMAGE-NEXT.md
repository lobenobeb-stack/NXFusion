# NXFusion independent executable-image milestone

This patch adds a bounded NSO0 segment loader and connects it to the original A64-to-C++ translator in `fusioncore/aot.py`. It handles small closed modules with text, read-only data, writable data and zero-filled BSS. It supports raw LZ4 blocks and verifies segment SHA-256 hashes when requested by the header. Text and read-only data pages are protected against guest writes. Guest addresses stay offsets inside a 64 KiB arena with a guarded stack; host pointers are never exposed. ADR, ADRP and integer literal LDR/LDRSW work in image mode. Existing `translate_region` calls keep their old semantics.

Limits: NSO version 0, classic flags only, text begins at module offset zero and is at most 16 KiB, file at most 128 KiB, mapped segments fit below guest page 8, nonempty page-aligned segments, no declared dynamic symbol/string tables, no dynamic linker, relocations, imports, TLS, SIMD or general game execution. Unsupported instructions are rejected. This is not a production NSO loader and does not replace the managed nxnative game build. It does not change any GPU restrictions. The format layout was checked against https://switchbrew.org/wiki/NSO0 and the original project's existing header survey.

## Install and test

Extract outside the repository. From the existing NXFusion checkout, run `py -3.12 <extracted-folder>/install.py` and commit the four files listed by the assistant. The installer checks reviewed source anchors and refuses conflicts. Run `python -m unittest tests.test_aot_image_next -v`. The nine portable loader tests were executed locally using a stub for the project's existing exception class only. Eight additional integration tests exercise the actual translator and generated native code; they require the full checkout and a Unix C++ compiler, and have not been run here. The existing Mac validation workflow discovers the tests automatically.

## Example API for your own small self-contained module

```python
from pathlib import Path
from fusioncore.aot_image import translate_nso
source = translate_nso(Path('fixture.nso').read_bytes())
Path('fixture.cpp').write_text(source)
```

The emitted C++ exposes the existing `fusion_run` ABI. This example is not a commercial game port or IPA generator. Use only executable code you are authorized to process.
