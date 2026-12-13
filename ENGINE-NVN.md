# NVN engine validation

These changes are under development toward 1.0. Studio, Mobile and the default build settings stay unchanged.

## Texture uploads

The C++ entry point `fusion::unpack_nvn` accepts a single immutable 2D slice of BC1–5 data. Supply the NVN or NVN2 GOB ordering and each mip's actual width, height, byte offset, padded width in 64-byte GOBs and block height in GOBs. The mips must be in descending resolution with non-overlapping storage. Resolve arrays, sparse pages and host memory lifetime before calling it.

The Objective-C++ entry point `fusion::metal_nvn_texture` in `native/runtime_metal.h` uses this layout. Its scratch budget includes the linearized compressed chain and optional GPU conversion buffers. Its output budget covers the destination payload. Allow for driver allocations and CPU fallback memory separately. Call from an upload worker outside render encoding. Each strip completes before the CPU reads results or reuses buffers. Route 0 indicates failure, 1 native BC or CPU decoding, and 2 GPU ASTC conversion.

### Optional Windows-to-iPhone renderer hook

Use a clean checkout of `TIGamingTV/NXNativeWindows` at `e327bb3384121a619985fae5c620bebf0f4a98eb`. Run these commands from the NXFusion root with Python 3.12.

```sh
python -m ci.nvn_validation /path/to/NXNativeWindows
python -m fusioncore.nvn_gpu_patch /path/to/NXNativeWindows
```

The first command tests installation and restoration in a temporary checkout. The second edits the pinned renderer's packaged upload function. Rebuild the target and set `DM_FUSION_GPU_ASTC=1` in its runtime environment to request GPU conversion. Leave it unset for the default route. To restore the original source, run `python -m fusioncore.nvn_gpu_patch /path/to/NXNativeWindows --remove` and rebuild.

The patched renderer uses MetalFX rectangle offsets only when both the Apple SDK and the running OS support version 27. With SDK 26 or an older runtime, it uses the existing origin-based fallback and logs a warning for nonzero offsets.

On eligible devices without native BC support the hook handles linear-color BC1–3 and BC7 uploads targeting ASTC 4×4, with at least 1,024 blocks per slice. Its three GPU scratch buffers share a 4 MiB limit per conversion. The renderer still needs its own staging buffer. The BC7 kernel handles modes 4, 5 and 6. The existing CPU decoder handles other modes and blocks above the error threshold of 8. An invalid command or missing result triggers a full CPU retry for the slice. A failed software decode cancels the texture's queued copies. Dynamic texture writes and the separate Apple build retain their existing paths.

## Translation coverage

The independent ARM64 translator handles scalar single and double precision `FSQRT`, `FCMP` and `FCSEL`. Square root and comparison support normal finite inputs and signed zeros. Unsupported arithmetic inputs return status 6. Selection copies the chosen register bits. The translator does not emulate all FPCR modes or floating-point exceptions.

`fusioncore.shader.emit_msl` translates the project's scalar SSA operations to Metal compute source. Guest shader binary decoding is outside this interface. Bind input and output float arrays at indices 0 and 1, a 32-bit element count at 2 and live read-only float arrays at indices 3–30. Each array must contain at least the requested element count.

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

The SDK job compiles the patched renderer, shaders and bridge. Run the GPU tests separately to check actual sampling, strip reuse, BC7 output and compute bindings. Device stability, frame rates and game compatibility require separate measurements.
