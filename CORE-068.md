# NXFusion 0.68 — Independent AOT compiler

The default Studio workspace and Windows launcher do not select or download NXNativeWindows or NX2Apple. The original independent ARM64 compiler now lowers bounded, closed raw instruction regions to C++17 ahead of time. Each accepted instruction is translated into C++ operations; unsupported instructions and direct branches outside the selected region are rejected before generating source. The generated code has a private 4 KiB little-endian guest memory arena and a caller-specified instruction budget. Registers and flags start at defined synthetic-test values; this is not a Horizon OS ABI implementation.

## Use

Install `NXFusion-v068-Setup.exe` (Windows x64, Python 3.12 required), or extract the source ZIP and run `Start-NXFusion.cmd`. The installer is unsigned, cross-compiled on Linux and not executed on Windows. It creates the desktop shortcut with the existing NXFusion icon. Existing library and appearance preferences remain in the same location.

Studio → Build → AOT compiler test IPA generates C++ from an original ARM64 loop and stack-memory fixture, compiles it with the selected trusted Clang and authorized iPhoneOS SDK, and links the UIKit host. The test app should display 42 when its input is 39. The real object compilation and host execution passed here; the linked iOS IPA and device execution have not been tested because no Apple SDK/device is available.

To generate C++ for your own small original raw ARM64 instruction region:

```powershell
py -3.12 -m fusioncore aot-source region.bin --out region.cpp
```

The region must be a nonempty multiple of four bytes and at most 16 KiB. Compile the emitted C++ with your C++17 compiler. Its entry point is `extern "C" int fusion_run(uint64_t arg, uint64_t budget, uint64_t *out)`. Return codes: 0 success, 1 instruction budget exhausted, 2 guest memory invalid, 3 invalid program counter, 4 invalid output pointer (null). The output is written only on successful return. Use only a valid host output pointer. The generated code is not a security sandbox for arbitrary untrusted software.

## Instruction support

- MOVZ/MOVN/MOVK; ADD/SUB immediate or shifted register, with optional NZCV flags; non-flag-setting AND/ORR/EOR shifted register; MADD/MSUB; UDIV; NOP.
- B/BL, B.cond, CBZ/CBNZ, TBZ/TBNZ, RET X30. Internal return targets are checked through the generated dispatch table.
- Unsigned immediate integer loads/stores, 1/2/4/8 bytes; guest stack pointer support, private bounds-checked memory, 32-bit register zero extension.

Reference: Arm A64 general instructions and conditional branches: https://support.arm.com/documentation/100076/0100/A64-Instruction-Set-Reference/A64-General-Instructions?lang=en and https://support.arm.com/documentation/102374/0104/Program-flow---loops-and-decisions/Conditional-branch-instructions .

## Verification

221 Python tests discovered: 218 passed, 3 skipped (Arm astcenc not installed). Twelve new compiler tests passed, including actual host C++ compilation/execution and real ARM64 iOS Mach-O object generation. Nine native C/C++ CTest targets passed. Independent Mesa decoder tests passed. Seven UI pages and eleven themes rendered under Xvfb. Windows PE launcher/installer cross-compilation and embedded resource inspection performed; no Windows execution.

## Remaining limits

Commercial Switch/Switch 2 game compilation is not complete. The compiler does not implement general guest virtual memory, full A64/SIMD ISA, module linking/import resolution at runtime, Horizon OS services, GPU command replay/shader translation, audio, save handling, or multiplayer. The previous optional external-runtime CLI tools are retained as historical alternatives but are not used by the new compiler. No commercial games, game IPAs or device compatibility are verified. No external engine is disguised as NXFusion's original code.
