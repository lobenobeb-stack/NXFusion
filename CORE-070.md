# NXFusion 0.70 — Independent kernel events and compiler

This update adds a small original, freestanding C++17 kernel event implementation to the existing closed-region A64-to-C++ compiler. The default independent path still uses no external game runtime. NUP/ExeFS preparation, console-style UI, eleven themes and graphics prototypes are retained.

## Implementation

- `native/guest_kernel.hpp`: 32 event objects, 64 typed handle slots, monotonic non-reused handle IDs, reference-counted event lifetime. Supports create (0x45), signal (0x11), clear (0x12), close (0x16), and zero-time wait (0x18). Wait validates the entire handle array against the guest arena before returning a signaled index. Invalid handles, full tables and timeouts have distinct guest results. Nonzero waits are not supported because there is no scheduler; they return execution status 5, not guest success. ExitProcess (0x07) ends the bounded test program with zero. This is a limited model, not a full Horizon kernel or Switch 2 ABI verification.
- `fusioncore/aot.py`: register-indirect BR/BLR/RET, local ADR, flag-setting logical operations and conditional-select variants. Checked dispatch rejects invalid program counters. The SVC subset is explicit opt-in (`--kernel-events`). Other SVCs are rejected during translation. Original test fixture source is `examples/kernel_events.s`.
- `fusioncore/iosbuild.py`: the diagnostic IPA now uses the event fixture, including create, timeout, signal, successful poll, clear and close. It returns 42 on input 39. This is an original test app, not a commercial game.

Public interface references: https://switchbrew.org/wiki/SVC and https://switchbrew.org/wiki/Error_codes. Implementation is original and does not copy Nintendo firmware or the external runtime source.

## Run

Extract the installer ZIP and run the unsigned Setup executable. Python 3.12 is required. Alternatively extract the source ZIP and open NXFusion.exe. In Studio → Build → AOT compiler test IPA, select trusted compiler/linker tools and an authorized iPhoneOS SDK. A real Apple SDK and a device are necessary to verify the linked application. The independent NUP and extracted dump workflow still prepares modules only.

## Verification

244 Python tests discovered: 241 passed, 3 skipped (optional Arm decoder). Ten of ten native C/C++ CTest targets passed. Eight new Python tests cover actual compiled event sequences, invalid handles, budget limits, unsupported calls, indirect branches, logical flags, and iOS ARM64 object generation. The original event fixture returned 42 on the Linux host. The generated object was verified as ARM64 Mach-O; it was not linked or executed on iOS. Windows executables are cross-compiled, not run on Windows. No commercial games were tested.

## Remaining work

Full A64/SIMD coverage, executable module linking, general virtual memory and scheduling, IPC/service manager, filesystems, NVN/NVN2 graphics commands and shader translation, audio, controller services, commercial game packaging and actual iOS execution remain incomplete. There is no measured superiority over NXNative. Optional historical external backend commands remain separate and are not called by this independent workflow.
