"""Compile an original A64 arithmetic and event round-trip into the iOS target."""
import struct
from .aot import translate_region


def source():
    # Save the input, create an event, signal its write handle and reset its
    # read handle. Propagate each guest error through x0 before doing arithmetic.
    words = (
        0xaa0003e3, 0xd40008a1, 0xb5000160,  # mov x3,x0; svc 0x45; cbnz x0,ret
        0xaa0103e0, 0xd4000221, 0xb5000100,  # mov x0,x1; svc 0x11; cbnz x0,ret
        0xaa0203e0, 0xd40002e1, 0xb50000a0,  # mov x0,x2; svc 0x17; cbnz x0,ret
        0x91000460, 0x9e670000, 0x4ea0bc00,  # add x0,x3,#1; fmov d0,x0; addp v0.4s,v0.4s,v0.4s
        0x1e260000, 0xd65f03c0,              # fmov w0,s0; ret
    )
    code = struct.pack('<14I', *words)
    runtime = translate_region(code, kernel=True)
    return runtime.replace('int fusion_run(', 'int nxfusion_core_run(') + r"""
extern "C" int nxfusion_core_check(unsigned seed) {
    uint64_t out=0;
    const uint64_t arg=(uint64_t(7)<<32) | (seed & 65535u);
    const int status=nxfusion_core_run(arg, 14, &out);
    if(status) return status;
    return out == (seed & 65535u)+8 ? 0 : 7;
}
"""
