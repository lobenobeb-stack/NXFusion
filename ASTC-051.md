# NXFusion 0.51 — adaptive texture pipeline

C++17 now chooses a single output format for an entire tightly packed, linear BC1–BC3 UNORM color mip chain. It tries the existing experimental single-mode ASTC 4x4 encoder first; if any block fails the modeled channel-error threshold, it discards that output and decodes every mip into RGBA8. The output budget is checked before allocation, and the old ASTC allocation is released before allocating RGBA. The budget is for output payload only (source bytes and scratch are extra). This is a standalone offline library and CLI, not yet used by the commercial game runtime. BC4/5 remain available through the separate decoder; sRGB, signed formats, BC6H/7, tiled images, arrays, cubemaps and HDR are not implemented here.

## Native Windows build

From the extracted source folder, with CMake and a C++17 compiler installed:

```powershell
cmake -S native -B native-build -DCMAKE_BUILD_TYPE=Release
cmake --build native-build --config Release
ctest --test-dir native-build -C Release --output-on-failure
```

For Visual Studio's multi-config generator, the helper is `native-build\Release\fusion_adaptive.exe`. With a single-config generator it is directly in `native-build`. Binary stdin/stdout are used; avoid PowerShell 5's text redirection for binary data. This original example produces a raw mip payload and prints the JSON layout:

```powershell
$env:FUSION_ADAPTIVE_EXE = (Resolve-Path .\native-build\Release\fusion_adaptive.exe).Path
py -3.12 -c "import os,subprocess,pathlib; p=subprocess.run([os.environ['FUSION_ADAPTIVE_EXE'],'bc1','4','4','1','64','2'],input=pathlib.Path('examples/gradient.bc1').read_bytes(),capture_output=True,check=True); print(p.stderr.decode()); pathlib.Path('gradient.raw').write_bytes(p.stdout)"
```

The helper reports format, per-mip offsets, byte counts and estimated error. Its output is not an ASTC container, because it may instead be RGBA8. To produce a standard single-image `.astc` file, use the existing `astc-fast` command documented in ASTC-050.md.

## Independent format verification (optional dependency)

Obtain the official Arm ASTC Encoder from https://github.com/ARM-software/astc-encoder/releases. The selected decoder must be a trusted executable. Then run:

```powershell
$encoder = (Resolve-Path .\native-build\Release\fusion_astc.exe).Path
py -3.12 -m fusioncore astc-fast examples\gradient.bc1 --format bc1 --width 4 --height 4 --encoder $encoder --out gradient.astc --max-error 2
py -3.12 -m fusioncore astc-verify examples\gradient.bc1 gradient.astc --format bc1 --width 4 --height 4 --decoder 'C:\Tools\astcenc.exe' --max-error 2
```

Replace the example decoder path with the actual executable. The verifier calls `astcenc -dl` to decode linear LDR ASTC, compares decoded RGBA channels to the BC reference, reports mean and maximum error per channel, and returns a nonzero exit code if the threshold is exceeded. Header validation alone does not establish ASTC correctness. Set `FUSION_ASTCENC` to the installed decoder and `FUSION_ASTC_EXE` to the compiled helper to run the optional independent solid and gradient regression fixtures. No independent decoder was available in the Linux development environment; the invocation and comparison logic were tested with simulated decoder outputs, and the two real-decoder tests were skipped.

## Fused Metal compute experiment

`native/astc_fast.metal` now includes `fusion_bc_astc_fast`, which reads BC1, BC2 or BC3 directly, decodes and encodes one 4x4 block per thread, and writes the ASTC block and its modeled error. It avoids the full RGBA staging image needed by the two-kernel path. It does not automatically select or upload a Metal texture. The host must validate dimensions, lengths, format and all error flags before using output. No output from unverified kernels should be used by a game.

On a Mac with Xcode and a Metal-capable GPU:

```sh
xcrun clang++ -std=c++17 -fobjc-arc -fblocks -framework Foundation -framework Metal native/metal_texture_test.mm -o metal_texture_test
./metal_texture_test native/bc_decode.metal native/bc_astc_solid.metal native/astc_fast.metal
```

The extended harness compares fused BC1–BC3 output with the CPU encoder for partial edge blocks, including error flags. It has not been compiled or dispatched here; Apple hardware, independent decoder verification, texture upload/sampling, layout and NVN2 runtime integration remain necessary. No device or commercial game compatibility improvement has been verified.
