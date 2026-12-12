# Bounded automatic NSO dynamic metadata discovery

Discovers the NSO header's rodata-relative dynstr/dynsym extents, MOD0 pointer and dynamic table. Reads supported ELF64 RELA and PLT RELA records and resolves referenced global symbols through the existing two-module linker. The strict subset rejects unknown dynamic tags, weak/local referenced symbols, TLS, IFUNC, initialization functions and unsupported relocation types. Caller still supplies ordered module bytes. No automatic module loading, general runtime linker or commercial gameplay is provided. The MOD0 pointer is inline in text; the existing compiler cannot translate mixed code and metadata as a whole. This patch links images only, not execution of dynamic modules. The original strict loader behavior remains unchanged unless explicitly opted in.

References: https://switchbrew.org/wiki/NSO0 and https://switchbrew.org/wiki/MOD and https://switchbrew.org/wiki/Rtld .

Extract outside the repository, run install.py from the repository root, commit only the five listed files. Run `python -m unittest tests.test_aot_dynamic_next -v`. Tests use original synthetic NSO fixtures, not commercial binaries. Local tests use exact prior loader/linker/relocator source and a minimal TranslationError definition, not the complete repository. Run full CI after installation.
