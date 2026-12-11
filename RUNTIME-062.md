# NXFusion 0.62 — NVN packaged texture integration

## What changed

The pinned Windows source fork already supplies native BC sampling and CPU BC1–BC7 conversion (including BC1/2/3/7 to ASTC, signed channel formats and HDR BC6H). Keep this broader production renderer as the default. The reviewed file is `dm/gfx/nvn/nvn_mtl.m`, Git blob `b9fef5ebae837e52bcf5a628c7b3605e101bc401` at revision `e327bb3384121a619985fae5c620bebf0f4a98eb` of [TIGamingTV/NXNativeWindows](https://github.com/TIGamingTV/NXNativeWindows).

The new exact-source transformer `fusioncore/nvn_gpu_patch.py` inserts an Objective-C/Metal GPU helper at the real `pkg_upload_` function and wraps the existing per-slice `bc_soft_decode` call. It does not change the NVN texture descriptor, residency, staging layout, dirty-page tracking, or original blit scheduling. It uses the existing C++ project's fused MSL kernel, adjusting BC interpolation rounding to match the reviewed production CPU decoder. All other call sites, including dynamic copies, are unchanged. No separate C++ library is linked into the production renderer by this patch; the existing C++ library and standalone Objective-C++ bridge are retained.

The hook is default OFF. When explicitly enabled, it only considers BC1/BC2/BC3 linear LDR uploads already mapped to ASTC4x4 by the existing CPU renderer, on Apple GPU family 3 or later without native BC support. It rejects small levels, oversized scratch (>16 MiB payload), bad pitches, and invalid dimensions. It uses a separate Metal command queue, checks command completion and every per-block error flag (maximum predicted channel error 8), then copies ASTC block rows into the original staging buffer. Otherwise the original CPU conversion runs unchanged. The limit is relative to decoded BC pixels in the kernel, not a proof of whole-game appearance. Dispatch and synchronization overhead may outweigh acceleration. No guarantee of a speedup.

The installer reads the original pinned Git object, verifies its blob and unique call-site anchors, refuses unrelated modifications, and atomically writes the new source. The restore action returns only this one reviewed file to its original bytes; it does not revert the CPU ASTC patch or other files. The audit identifies the generated GPU hook, not a compiled or executed runtime.

## Windows steps

1. Extract the release and open `Start-NXFusion.cmd`.
2. On Build, run **Renderer audit**, then **Install GPU upload hook (test)** on the reviewed Windows source checkout. You can also run `py -3.12 -m fusioncore.nvn_gpu_patch "C:\path\to\NXFusion-Windows-047"` from the release folder.
3. Run **Windows compiler preflight** and **Build IPA (local)** for a game with a matching profile. If the new source fails to compile, select **Restore GPU renderer source** and rebuild. The same rollback is available with `--remove` on the command above.
4. Test the rebuilt IPA with its default CPU route first. Only for a controlled GPU test on an older device, add `DM_FUSION_GPU_ASTC=1` to its existing `Documents/env.txt` without deleting other settings. Fully restart. The hook uses the runtime's environment; an unsupported launcher may not pass this variable. Look for `NXFusion GPU ASTC: packaged upload succeeded; CPU fallback retained` in the guest log; absence of this line does not establish GPU use. Remove the setting to return to CPU-only conversion. No need to force `DM_BC_SOFT` on modern devices.

## Networking

Network page now exports `DM_LAN_PEERS` for supported runtimes documenting that setting and `DM_NETWORK=lan`. Only explicitly entered private or link-local IPv4 addresses are accepted; duplicate addresses are removed. The addresses must be on the actual local network. No files overwritten, no new server, no automatic network connection. See [upstream LAN documentation](https://github.com/seedds/nxnative/blob/d70a4b723c051c527ec66aaf9e5e4cc99d28067d/docs/settings.md). The pinned Windows fork has not been demonstrated to implement LAN; the configuration gate still blocks unsupported checkouts. Internet matchmaking and Nintendo online services remain unimplemented.

## Verified here

- 177 Python passes, three Arm-specific decoder skips (180 total); independent Mesa software decoding checks ran.
- 8/8 C/C++ CTest targets passed.
- New source-transform, guard, rollback, audit and LAN configuration tests use original synthetic fixtures, not a full external renderer compile.
- Five Studio pages smoke-tested under Linux/Xvfb.

The real source was reviewed through GitHub, but the full upstream checkout, Windows compilation environment, Apple SDK and GPU were unavailable locally. The new hook is a production call-site source patch, not a validated production GPU implementation. A13–A16 gameplay, actual multiplayer, all-game compatibility and relative performance remain unverified. No external repository modified.
