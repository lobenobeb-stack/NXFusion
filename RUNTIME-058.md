# NXFusion 0.58 — Local Runtime Integration

## Actual production source experiment
The Windows runtime fork has a CPU BC1–BC7 decoder and CPU ASTC encoder. This release adds an **opt-in** modification to the production `dm/gfx/tex/bc_soft.c` ASTC fitting loop, rather than replacing the entire renderer. The last fitting pass chooses interpolation weights by lowest predicted peak channel error, breaking ties with squared error. Earlier endpoint fitting, BC1's existing direct path, other texture formats, and Metal upload paths remain unchanged. The change may add CPU work; it is not an FPS improvement claim.

From the Studio choose Build → CPU ASTC renderer experiment, or run:

```powershell
py -3.12 -m fusioncore renderer-install-experiment "$HOME\Downloads\NXFusion-Windows-047"
```

Only the exact reviewed source blob at commit `e327bb3384121a619985fae5c620bebf0f4a98eb` is eligible. Existing edits are refused, and the already-installed exact change is recognized. The source modification is uncommitted; dirty-engine builds do not reuse a shared cache. To reverse only this exact change, after confirming there are no other edits to that file (`git diff -- dm/gfx/tex/bc_soft.c`), use `git restore -- dm/gfx/tex/bc_soft.c` inside the source checkout. This restores the current Git index version, so do not use it if the change has been staged or committed. The renderer audit distinguishes the exact experimental modification from unrecognized edits. The base runtime retains its MIT license.

## Real local compiler preflight
Build → Windows compiler preflight (or `py -3.12 -m fusioncore windows-preflight <engine-folder> --out <report-folder>`) reads the selected runtime's actual toolchain configuration and attempts:

1. Discovery of Clang, Mach-O LLD, Metal, metallib and the authorized iPhoneOS SDK.
2. Objective-C/Metal framework object compilation targeting iOS ARM64.
3. iOS-device Mach-O linking against the SDK and validation of device platform and entry-point commands.
4. Metal compute shader AIR compilation and metallib linking.

Local game builds now run this preflight after the upstream dependency check and before hashing/extracting game inputs. A failure stops the expensive build and records the stage, actual compiler output and `preflight.json`. This is a stricter readiness check, not a proof of game compilation; if a working installation fails the probe, send the report so the mismatch can be diagnosed. The standalone probe is original source, no game files or credentials are needed. It makes no cloud requests. An authorized SDK and installed tools are required. The preflight itself does not test any GPU.

## Verification and limits
Linux: 152 of 155 Python tests passed, three independent ASTC decoder tests skipped; 7/7 native C/C++ CTest targets passed. The experimental C patch was compiled in an original miniature C harness and checked on 500 synthetic RGBA/RGB blocks (8,000 texels); all selected weights attained the minimum predicted peak/squared error tuple for their given endpoints. Full external source compilation was not performed: the container could not fetch the source checkout. Preflight tests use simulated compiler results, not Windows or Apple hardware. No independent ASTC decoder or device testing was available. Custom GPU ASTC integration, older-iPhone gameplay, online service compatibility, universal game compatibility and superiority over NXNative remain unverified or incomplete. The separate GPU diagnostic is retained. No Nintendo online authentication or matchmaking is implemented.
