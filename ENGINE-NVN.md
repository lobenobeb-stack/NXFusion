# NVN engine validation

These changes are under development toward 1.0. Studio, Mobile and the default build settings stay unchanged.

## Texture uploads

The C++ entry point `fusion::unpack_nvn` accepts a single immutable 2D slice of BC1–5 data. Supply the NVN or NVN2 GOB ordering and each mip's actual width, height, byte offset, padded width in 64-byte GOBs and block height in GOBs. The mips must be in descending resolution with non-overlapping storage. Resolve arrays, sparse pages and host memory lifetime before calling it.

The Objective-C++ entry point `fusion::metal_nvn_texture` in `native/runtime_metal.h` uses this layout. Its scratch budget includes the linearized compressed chain and optional GPU conversion buffers. Its output budget covers the destination payload. Allow for driver allocations and CPU fallback memory separately. Call from an upload worker outside render encoding. Large transfers overlap two commands when two disjoint, 256-byte-aligned windows fit the same budget. Small uploads keep one window. Each command completes before the CPU reads or reuses its window. The API returns after all submitted work drains, including on error. Route 0 indicates failure, 1 native BC or CPU decoding, and 2 GPU ASTC conversion.

### Optional Windows-to-iPhone renderer hook

Use a clean checkout of `TIGamingTV/NXNativeWindows` at `e327bb3384121a619985fae5c620bebf0f4a98eb`. Run these commands from the NXFusion root with Python 3.12.

```sh
python -m ci.nvn_validation /path/to/NXNativeWindows
python -m fusioncore.nvn_gpu_patch /path/to/NXNativeWindows
```

The first command tests installation and restoration in a temporary checkout. The second edits the pinned renderer's packaged upload function. Rebuild the target and set `DM_FUSION_GPU_ASTC=1` in its runtime environment to request GPU conversion. Leave it unset for the default route. To restore the original source, run `python -m fusioncore.nvn_gpu_patch /path/to/NXNativeWindows --remove` and rebuild.

The patched renderer uses MetalFX rectangle offsets only when both the Apple SDK and the running OS support version 27. With SDK 26 or an older runtime, it uses the existing origin-based fallback and logs a warning for nonzero offsets.

On eligible devices without native BC support the hook handles linear-color BC1–3 and BC7 uploads targeting ASTC 4×4, with at least 1,024 blocks per slice. Its three GPU scratch buffers share a 4 MiB limit per conversion. The renderer still needs its own staging buffer. The BC7 kernel handles modes 4, 5 and 6. The existing CPU decoder handles other modes and blocks above the error threshold of 8. An invalid command or missing result triggers a full CPU retry for the slice. A failed software decode cancels the texture's queued copies. Dynamic texture writes retain their existing path. The separate Apple build still selects its texture variant independently.

## Metal pipeline and render pass

`fx_cached_compute091` checks an eight-entry in-memory cache before compiling. Its key includes the actual device, source and entry digest, OS and private directory. Concurrent callers reuse an in-progress build for the same key. Failed builds are removed. A resident hit reports route 3, distinct from the verified binary archive hit at route 2. Call `fx_clear_compute_cache()` on memory pressure. Existing callers retain their pipelines. The texture upload test requires correct GPU output, ASTC routing and resident reuse, including when disk storage is unavailable. It reports unverified archive hits separately from pixel correctness; the dedicated binary archive validation remains strict.

For a cropped color copy, create one `FXNvnColorPass` from a library compiled from `native/nvn_color.metal`. Supply a shader-readable 2D source such as the output of `metal_nvn_texture`, a separate linear RGBA8 render target, mip, top-left source origin and four selector bytes (R, G, B, A, zero and one use 0–5 respectively). The destination dimensions define the crop. The pass binds its texture, sampler and constants, then ends its encoder. The caller supplies a command buffer before enqueue, outside any active encoder, and owns submission, resource lifetime and completion. Use distinct tracked resources without aliased storage. This pass also accepts an explicit `FXNvnBlendMode`: replace, straight-source-alpha over a premultiplied destination, or premultiplied-source-alpha over a premultiplied destination. Alpha blending loads previously initialized RGBA8 destination contents and accumulates alpha with source-over factors. The old copy method still overwrites. Optional pipelines are cached per pass, and unavailable/unknown blend modes fail before encoding. GPU readback regression tests cover both modes and invalid mode rejection. This does not implement arbitrary NVN draws, guest blend-state decoding, depth or multisampling.

## Translation coverage

The independent static recompiler now accepts NEON integer `MUL/MLA/MLS`, signed and unsigned min/max, `CMGT/CMEQ/CMHI/CMGE/CMHS/CMTST`, `BSL/BIT/BIF` and vector `FADD/FSUB/FMUL/FDIV`. It computes all lanes before writing the destination, including when the destination aliases a source. Unsupported floating-point lanes reject the operation as a whole. The registered-game build still uses its pinned backend.

The independent ARM64 translator handles scalar single and double precision `FSQRT`, `FCMP` and `FCSEL`. Square root and comparison support normal finite inputs and signed zeros. Unsupported arithmetic inputs return status 6. Selection copies the chosen register bits. The translator does not emulate all FPCR modes or floating-point exceptions.

`fusioncore.shader.emit_msl` translates the project's scalar SSA operations to Metal compute source. Guest shader binary decoding is outside this interface. Bind input and output float arrays at indices 0 and 1, a 32-bit element count at 2 and live read-only float arrays at indices 3–30. Each array must contain at least the requested element count. For a `texel` operation, bind a float-compatible 2D texture at the specified texture slot (0–15) and choose a channel (0–3). The thread index traverses mip zero in row-major order. Reads past its last row return zero. Live reads from one slot share a single fetch. Explicit SSA comparisons (lt/le/eq/ne/ge/gt) return 0 or 1, and select chooses between two defined operands based on a nonzero condition. Floor, ceil, trunc and mix are also supported. The generated GPU fixture covers both outcomes of a signed comparison/select. These are explicit IR operations, not decoded guest shader instructions.

### Independent SIMD memory translation

The original A64 compiler now decodes S/D/Q register-pair stack saves and
restores, B/H/S/D/Q immediate and register-offset memory transfers, and
S/D/Q literal loads from initialized mapped NSO segments. The generated
C++ checks complete guest memory spans, page permissions, register-offset
scaling and SP alignment before changing memory or registers, then applies
writeback. Narrow loads clear upper vector bytes. Both normal and fast
dispatch use these helpers. The fixtures check original assembler-verified
encodings, stack round trips, literal loads, rejected reserved forms, and
atomic failure across unmapped/read-only pages. This extends the bounded
independent compiler; it does not replace the mobile or commercial-game
backend, establish general NSO support, or prove gameplay.

## Reproduce the CPU comparison

Use a checkout of `seedds/nxnative` at `e8d2567d3dd701c332b00a2ec93dfd542aecb2df` on Linux or macOS with Clang. The commands operate on temporary clones.

```sh
python -m ci.production_graphics_check --engine /path/to/nxnative --out comparison
python -m ci.nvn_benchmark --engine /path/to/nxnative --trials 6 --frames 50 --out comparison/cpu-frames.json
```

Both builds compile the same C++ harness and pinned C sources with `-O3 -DNDEBUG`. Only the second build applies NXFusion's production texture copy. Each trial uses a fresh process, and the execution order alternates. Three seeded BC3 images cycle through both NVN address layouts. Copy time measures only deswizzling. Synthetic CPU frames include deswizzling and the same software BC3 rasterizer in both builds. Startup measures entry to first decoded image, including fixture generation. Peak RSS is the benchmark process high-water mark before writing outputs. The test compares every output block and every RGBA byte across variants. CI publishes samples in the `nvn-comparison-Linux` and `nvn-comparison-macOS` artifacts and fails on incorrect output. Timing is descriptive and has no pass threshold.

### Local results

Linux x86-64, Clang 19.1.7, commit `0d0e374`, six trials of 50 frames per variant and case. Each pair shows NXNative followed by the NXFusion overlay. The upstream texture suite passed 7,474 checks for each variant. All 13,238,802 decoded pixels and the underlying BC3 blocks matched.

| Layout and size | Median copy µs | CPU frames/s | Median frame ms | p95 frame ms | Median startup ms | Median peak RSS MiB |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| NVN 513×259 | 7.06 / 3.29 | 2934.1 / 2941.0 | 0.335 / 0.332 | 0.367 / 0.383 | 2.39 / 2.42 | 3.07 / 3.08 |
| NVN 1920×1080 | 114.49 / 59.19 | 164.4 / 162.8 | 5.852 / 5.735 | 6.880 / 7.005 | 31.02 / 31.84 | 20.00 / 20.00 |
| NVN2 513×259 | 7.71 / 2.93 | 2746.4 / 2786.5 | 0.344 / 0.341 | 0.501 / 0.474 | 2.73 / 2.56 | 3.07 / 3.08 |
| NVN2 1920×1080 | 121.91 / 59.02 | 162.0 / 167.8 | 5.882 / 5.785 | 7.816 / 6.497 | 30.74 / 32.17 | 19.99 / 20.00 |

The copy stage took less time in all four local cases. CPU frame rates and startup varied in both directions. These tests cover a single texture path. Game FPS, app launch time, GPU accuracy, power use and device stability still need matched physical-device runs.

## Reproduce validation

```sh
cmake -S native -B checked -DCMAKE_BUILD_TYPE=Release -DFUSION_WINDOWS_SOURCE=/path/to/NXNativeWindows
cmake --build checked --config Release --parallel 3
ctest --test-dir checked -C Release --output-on-failure
python -m unittest discover -s tests -t .
```

Omit `FUSION_WINDOWS_SOURCE` for the standalone tests without the upstream decoder comparison. The Linux Studio tests need a display such as Xvfb. On an Apple Silicon Mac with Xcode, Metal tools and a GPU, run the additional checks below.

```sh
python -m ci.nvn_validation /path/to/NXNativeWindows --apple-sdk
python -m ci.apple_graphics089 --out dist/apple-graphics
cmake -S native -B metal-build -DCMAKE_BUILD_TYPE=Release -DFUSION_APPLE_METAL_TESTS=ON
cmake --build metal-build --config Release --parallel 3
ctest --test-dir metal-build -C Release --output-on-failure -R '^metal_' --no-tests=error
```

The SDK job compiles the patched renderer, shaders and bridge. It probes the runner for an Apple family 3+ GPU and explicitly reports a skip if absent. The GPU tests check sampling, overlapping strips, BC7 output, compute bindings and the color pass. Device stability, frame rates and game compatibility require separate measurements.

## NX18 X2.0.2 integration

The reusable root `build.yml` template uses the already pinned NX18 revision
[`672d855e`](https://github.com/kencalx/NX18/tree/672d855e36cf182402a01ad20d00730eec1712a0).
Based on its [front-end contract](https://github.com/kencalx/NX18/blob/672d855e36cf182402a01ad20d00730eec1712a0/docs/frontends.md),
the pinned release route now invokes the read-only identification mode before
packing. NXFusion rejects inconsistent title/version metadata, reports the
selected build/profile without retaining private paths or names in its JSON
summary, and never treats compressed input with an unknown build ID as verified.
The standalone legacy and default engine routes are unchanged. This integrates
the public interface, not a wholesale copy of NX18's runtime. The upstream
iPhone target requires A20-class hardware; it is not a solution for A13–A16.
The template is separate from the installed private-IPA workflow.

### Independent guest thread lifecycle

The portable C++ cooperative scheduler supports explicit deferred creation
(`create(context, false)`), `start(id)` and `close_unstarted(id)`. A dormant
thread never executes until started; closing it releases its slot without
executing the guest entry point. A scheduler with only dormant threads reports
no runnable progress and can be resumed after an external start or close.
Existing immediately-ready creation remains the default. Regression tests
exercise 10,000 create/close cycles, stale IDs, deferred starts and finite
timers alongside dormant threads.

This is an original implementation inspired by the documented close-before-start
lifecycle issue in [NX18 thread notes](https://github.com/kencalx/NX18/blob/672d855e36cf182402a01ad20d00730eec1712a0/docs/reference/threads.md).
It is not an import of NX18's host pthread scheduler, does not implement
multi-reference thread handles, and does not change the registered-game runtime.

### Indexed textured geometry

The independent color bridge also exposes `drawIndexed` with explicit XY/UV
vertices, 16-bit indices, source mip, channel mapping and a destination
scissor. It expands at most 192 validated indices to a bounded inline vertex
buffer, rejects invalid indices/nonfinite coordinates and encodes a triangle
list with tracked, separate textures. It loads the initialized render target,
preserving pixels outside the scissor and geometry. The Metal readback fixture
checks a clipped quad and rejects malformed geometry before encoding.
This fixed-shader overwrite path is an independent primitive, not a guest
command-stream decoder or general vertex/fragment shader translator.

### Windows build integration

The existing Studio Windows source setup offers an optional GPU texture hook
for a new pinned checkout. The equivalent CLI setup option is `--gpu-astc`.
Local builds automatically request the GPU conversion only when the source
audit recognizes the reviewed hook. The CLI build option `--no-gpu-astc`
retains the stock runtime setting. Explicitly requesting the GPU route on an
unrecognized checkout fails closed. GPU-enabled builds use isolated work
directories and pass the setting through the pinned Windows driver's
`--env-file` interface. NXFusion verifies that the produced IPA actually
contains the requested setting and both linked renderer string markers before marking it structurally valid. A second source audit rejects changes to the reviewed files during compilation. Marker presence is limited linkage evidence, not a GPU execution test. This
does not prove that the shader ran on the phone; runtime capability checks
and the original CPU fallback remain in place.

### Independent indexed alpha blending and CPU dispatch

The indexed color pass accepts replace, straight-alpha and premultiplied-alpha
modes, using immutable Metal pipelines and the existing scissor, mip, index
and vertex checks. The old indexed API still selects replace. The readback
fixture tests source-over compositing with an untouched border and rejects
unsupported modes. Both copy and indexed paths now refuse heap-backed
textures to avoid potential aliased storage. This is a fixed-shader subset,
not full NVN/NVN2 graphics command compatibility.

The independent raw ARM64 translator supports an optional
`aot-source --fast-dispatch` path. Adjacent straight-line instructions
fall through their dispatch cases instead of returning to the main loop.
Every instruction still consumes budget, every valid PC remains a checked
entry point, and control transfers or nonadjacent code return to dispatch.
Differential tests compare the old and new paths for 1,968 argument/budget
combinations, including branches, calls, memory faults, sparse ranges and
kernel events. The Apple-target fixture checks ARM64 object generation.
No speedup is claimed until measured, and linked-image translation and the
working commercial-game backend remain unchanged.

### Linked-image dispatch and depth tests

Fast dispatch is now available in the bounded NSO linker and dynamic
reachable-code route, not only raw instruction regions. The CLI exposes
`--fast-dispatch` alongside `--reachable`. The linker still checks each
module's exact dispatch addresses; fallthrough is never emitted across
module boundaries or metadata gaps. Differential execution tests compare
both implementations on a relocated cross-module call and its return,
with different instruction budgets.

The independent indexed Metal bridge also supports a separate initialized
Depth32Float attachment, uniform normalized depth per draw, less,
less-equal, greater, greater-equal and always comparisons, and optional
depth writes. It retains blending and scissor validation. Immutable depth
pipelines and states are reused; the GPU fixture verifies that farther
geometry cannot overwrite a nearer depth-writing draw. This is not a
general per-vertex depth, stencil, guest command-stream or NVN2 shader
implementation. Existing production game backends are not replaced.

### Automatic imported-call linking

The independent bounded NSO linker can now discover reachable code and
relocation-backed ADRP/LDR/BR or BLR sequences across one or two modules
without hand-written code ranges. Imported destinations must be validated
JUMP_SLOT relocations and selected aligned text addresses. The generated
runtime compares the actual loaded target against the link-time address
before dispatch; modifying the slot cannot silently call another target.
The existing two-module test IPA now uses automatic linking with fast
dispatch. Pull requests touching the AOT path run the host execution and
iOS SDK packaging workflow. CLI: `python -m fusioncore aot-auto-link main --provider sdk --out linked.cpp --fast-dispatch`.
Still bounded to the existing 64 KiB arena, 4096 instructions, two modules
and limited MOD0 relocations. No commercial boot or general rtld support.

### Validated indexed command batches

The independent Metal color bridge accepts up to sixteen decoded draw
descriptors and sixteen source texture bindings per batch. It validates
every descriptor, resource reference, vertex/index, pipeline and depth
state before opening one render encoder. It preserves draw order and
the initialized attachments, reuses unchanged pipeline/depth/texture
bindings, and copies bounded vertex data into the encoder. Existing
single-draw calls use the same validation and submission path. Invalid
later draws do not leave earlier draws encoded. The GPU readback fixture
checks source binding, ordered alpha compositing, depth behavior, untouched
borders and rejection of malformed later draws. The decoded descriptors
are an original host API, not Nintendo's binary command format. This
reduces render-pass setup by construction for a valid batch; measured
gameplay speed, guest command decoding and full NVN/NVN2 are unverified.

### Programmable indexed fragment shader subset

The original scalar shader IR supports a fragment stage with four output
channels, interpolated UV inputs and one sampled 2D source. The indexed
Metal bridge accepts a trusted generated fragment library on the same
device, with no silent fallback when its indexed pipeline fails. The Apple
SDK workflow compiles generated MSL; the GPU fixture checks rendered
pixel values. Existing fixed and compute APIs remain available.
CLI: `python -m fusioncore shader-ir input.json --stage fragment --out shader.metal`.
This is original programmable IR lowering, not NVN/NVN2 binary instruction
decoding or commercial game boot.

### Original Maxwell fragment instruction decoding

An independent front end now translates bounded raw Switch 1 Maxwell
instruction bundles to the existing programmable Metal fragment shader
ABI. The supported subset is unconditional full-quad register MOV,
finite normal/zero MOV32I, unmodified FP32 register FADD and FMUL,
unconditional EXIT and canonical NOP. The host supplies explicit
register bindings to UV/one sampled texture and four output registers.
The decoder skips scheduling words, validates all instructions including
padding after EXIT, tracks register definition/aliasing and refuses
unsupported predication, modifiers, undefined registers and malformed
blocks. It does not decode the shader program header, control section,
attribute instructions, texture instructions, memory, branches, FP
exception semantics or Switch 2 Ampere shaders. The original synthetic
encoded block now feeds the existing Apple Metal SDK and pixel readback
fixture instead of a hand-authored fragment SSA graph.
CLI: `python -m fusioncore shader-maxwell-fragment block.bin --bindings registers.json --out program.metal`.
Encoding research: the reviewed MIT-licensed Ryujinx instruction tables
and operand descriptions bundled by nxnative at
https://github.com/seedds/nxnative/tree/e8d2567d3dd701c332b00a2ec93dfd542aecb2df/dm/third_party/ryujinx/src/Ryujinx.Graphics.Shader
were consulted for opcode field facts. The lowering and validation are
original. No guest shader binaries or upstream implementation copied.
This is a narrow shader-machine-code front end, not commercial-game
support or exact GPU emulation; production upstream shader routes remain.

### Original NVN2 Ampere fragment instruction subset

A separate 128-bit decoder now accepts a bounded extracted Switch 2
fragment instruction region with explicitly supplied register bindings.
It handles unpredicated MOV register/immediate, FADD/FMUL register and
immediate forms, register FFMA, unconditional EXIT and NOP, with strict
checks on modifiers, scale, register definitions, scheduling boundaries
and unsupported instructions. Both architectures share the original
register-to-SSA lowering. Each uses its own synthetic machine-code
fixture to compile MSL with macOS and iOS SDKs and to exercise the
existing GPU color readback test when a GPU runner is available.
CLI: `python -m fusioncore shader-ampere-fragment block.bin --bindings registers.json --out program.metal`.
Encoding field research: nxnative's pinned Ryujinx AmpereOp,
InstEmitAmpere and InstEmitAmpereAlu at e8d2567d3dd701c332b00a2ec93dfd542aecb2df.
This is a narrow original decoder, not complete NVN2 resource handling,
shader containers, control flow, or standalone commercial game execution.
The existing production backend remains unchanged.
