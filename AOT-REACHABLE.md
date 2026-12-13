# Independent compiler: automatic reachable-code selection

NXNative and NX18 use native translation, per-build executable/profile knowledge,
shader preparation, and a host runtime. NXFusion retains its reviewed existing
build routes while independently expanding its bounded ARM64 compiler. No source
code from either comparison project was used for this implementation.

This stage traverses direct ARM64 control flow from the entry point, includes
both sides of conditional branches and direct-call return continuations, and
excludes unreachable words from translation. It can now discover the closed code
ranges of a single supported dynamic NSO without asking for explicit offsets.
The MOD0 inline pointer and header are forbidden destinations. Indirect jumps
and calls fail closed rather than guessing targets; all reachable instructions
must still pass the existing translator. A return remains checked at runtime.

Usage: `python -m fusioncore aot-source region.bin --reachable --out region.cpp`
or `python -m fusioncore aot-dynamic-reachable module.nso --out region.cpp`.
The old explicit/dense mode is unchanged. Original fixtures test branches, calls,
loops, metadata, rejected exits and actual generated C++ execution. This is an
independent compiler improvement within the existing 16 KiB text and bounded
memory model, not general binary analysis or proof of commercial game support.
No commercial input, game keys, or upstream runtime implementation is included.
Full NSO scale, indirect control flow, operating-system services, GPU shader
translation and game-device performance remain separate work.

## Guarded local indirect branches

Automatic discovery also handles the narrow adjacent ADR Xn, target / BR or
BLR Xn pattern. It discovers a module-relative aligned target, selects the
call continuation for BLR, rejects excluded metadata or unselected ADR
predecessors, and emits a runtime equality check against the actual register
before taking the indirect branch. This preserves a checked failure if another
incoming control-flow edge bypasses ADR. Both normal and fast dispatch work
with this option, including one bounded dynamic NSO. Raw `--reachable` enables
it automatically; explicitly selected code ranges retain their existing
semantics. General jump tables, mutable function pointers, and cross-module
automatic indirect discovery remain unsupported. Tests use original synthetic
fixtures and generated C++ execution, not commercial games.
