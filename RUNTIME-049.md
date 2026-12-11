# NXFusion v0.49 — native texture and network foundations

## Native C++17

The offline decoder now accepts linear, tightly packed, largest-to-smallest BC1–BC5 mip chains, with strict decoded-memory limits and direct writes into a single output allocation. This does not handle Switch-specific tiled layouts, texture arrays, or BC6H/BC7. A separate C++ constant-color ASTC LDR 4x4 routine emits raw blocks and rejects mixed-color input. It is not a full ASTC encoder. Both are tested with original fixtures, and mip outputs are compared with the existing Python decoder.

On Windows, build from PowerShell using an installed C++ compiler and CMake:

```powershell
cmake -S native -B native-build -DCMAKE_BUILD_TYPE=Release
cmake --build native-build --config Release
ctest --test-dir native-build -C Release --output-on-failure
```

The existing `fusion_texture` single-image stdin/stdout binary protocol is unchanged. For tightly packed mip-chain data, add mip count and output budget (bytes): `fusion_texture bc1 5 7 3 168`. Input is binary BC data; output is concatenated RGBA8, not a file container. Use a binary-aware process API, not PowerShell text redirection.

## Metal kernel checks (Apple device required)

The new Objective-C++ harness compares the existing Metal BC1/BC3 decode and solid-color ASTC kernel output with the CPU reference, including odd dimensions and mixed-block rejection. It is a standalone verification tool, not part of the game runtime. Run on a Mac with an actual Metal device and Xcode:

```sh
xcrun clang++ -std=c++17 -fobjc-arc -fblocks -framework Foundation -framework Metal native/metal_texture_test.mm -o metal_texture_test
./metal_texture_test native/bc_decode.metal native/bc_astc_solid.metal
```

Not compiled or dispatched here: no Apple GPU or SDK available. A passing result would establish fixture-level GPU correctness only. Full nonconstant GPU ASTC encoding, tiled-layout conversion, runtime texture integration and A13–A16 game compatibility remain unfinished.

## Network

Open Network and choose a trusted source checkout. The new page checks for the documented `DM_NETWORK=lan` contract in that checkout's `docs/settings.md` and enables export of a **new** `env.txt` only if the setting is documented. It never overwrites existing settings or modifies an IPA. The reviewed Mac source pin documents the setting; the pinned local Windows fork's settings document does not. Source documentation is not proof of working networking.

If a supported runtime build is already installed, transfer the exported setting into that app's Documents settings according to its documentation. Enable LAN on both devices, permit local-network access, and use the game's own LAN menu. Keep LAN off when not needed. This update does not implement Nintendo Switch Online, internet matchmaking, remote relays, or account authentication. No network traffic or player identity is collected by this page.

Sources: https://github.com/seedds/nxnative/blob/d70a4b723c051c527ec66aaf9e5e4cc99d28067d/docs/settings.md ; https://github.com/TIGamingTV/NXNativeWindows/blob/e327bb3384121a619985fae5c620bebf0f4a98eb/docs/settings.md ; https://developer.apple.com/documentation/metal/mtldevice/supportsbctexturecompression

## Persona 3 Reload

The existing experimental exact-build gate remains intact. Preflight reports now include a documented virtual-region budget: a 62 GiB request cannot fit inside a 4.375 GiB alias range even without any other allocations. The reported upper bound is not a contiguous allocation guarantee. No automatic size patch or reservation bypass is added. Run the existing P3R preflight with your exact executable and reviewed source; a successful match still requires an actual IPA build and device testing.

## Local Windows builds

The v0.47/0.48 Windows integration is retained. See WINDOWS-BUILD.md. The source checkout, SDK, Metal and compiler tools remain external prerequisites. No game build was executed here. The UI now adds favorite sorting/filtering, search by title ID/version, compact card actions, and a dedicated network page while retaining the same settings location and all eleven themes.
