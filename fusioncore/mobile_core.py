"""Ahead-of-time guest programs linked into NXFusion Mobile."""
import struct
from pathlib import Path
from .aot import translate_region


def source():
    # Save the input, create an event, signal its write handle and clear its
    # read handle. Propagate each guest error through x0 before doing arithmetic.
    words = (
        0xaa0003e3, 0xd40008a1, 0xb5000160,  # mov x3,x0; svc 0x45; cbnz x0,ret
        0xaa0103e0, 0xd4000221, 0xb5000100,  # mov x0,x1; svc 0x11; cbnz x0,ret
        0xaa0203e0, 0xd4000241, 0xb50000a0,  # mov x0,x2; svc 0x12; cbnz x0,ret
        0x91000460, 0x9e670000, 0x4ea08400,  # add x0,x3,#1; fmov d0,x0; add v0.4s,v0.4s,v0.4s
        0x1e260000, 0xd65f03c0,              # fmov w0,s0; ret
    )
    code = struct.pack('<14I', *words)
    runtime = translate_region(code, kernel=True)
    return runtime.replace('int fusion_run(', 'int nxfusion_core_run(') + r"""
extern "C" int nxfusion_core_check(unsigned seed) {
    uint64_t out=0;
    const uint64_t arg=seed & 65535u;
    const int status=nxfusion_core_run(arg, 14, &out);
    if(status) return status;
    return out == ((seed & 65535u)+1)*2 ? 0 : 7;
}
"""


# Original A64 move handlers. Store the instructions next to their assembly
# so generating the app needs no cross-assembler or executable game inputs.
MOVES = (
    # x0 = game << 56 | other << 52 | tap << 48 | board
    0xd378fc03,  # lsr x3, x0, #56
    0xf1000c7f,  # cmp x3, #3
    0x54000583,  # b.lo original
    0xd370cc01,  # ubfx x1, x0, #48, #4
    0x92407c00,  # and x0, x0, #0xffffffff
    0x540002a1,  # b.ne orbit
    # Circuit Walk. Keep a mask of unvisited tiles below the current index.
    0xd2800022,  # mov x2, #1
    0x9ac12042,  # lsl x2, x2, x1
    0xea02001f,  # tst x0, x2
    0x54000200,  # b.eq stop
    0xd350fc03,  # lsr x3, x0, #16
    0x92400464,  # and x4, x3, #3
    0x92400425,  # and x5, x1, #3
    0xd342fc66,  # lsr x6, x3, #2
    0xd342fc27,  # lsr x7, x1, #2
    0xeb050084,  # subs x4, x4, x5
    0xda845484,  # cneg x4, x4, mi
    0xeb0700c6,  # subs x6, x6, x7
    0xda8654c6,  # cneg x6, x6, mi
    0x8b060084,  # add x4, x4, x6
    0xf100049f,  # cmp x4, #1
    0x54000081,  # b.ne stop
    0x8a220000,  # bic x0, x0, x2
    0x92403c00,  # and x0, x0, #0xffff
    0xaa014000,  # orr x0, x0, x1, lsl #16
    # stop:
    0xd65f03c0,  # ret
    # Orbit Shift. Rotate four two-bit tiles around a pivot in the top-left 3x3.
    # orbit:
    0xf1002c3f,  # cmp x1, #11
    0x54ffffc2,  # b.hs stop
    0x92400422,  # and x2, x1, #3
    0xf1000c5f,  # cmp x2, #3
    0x54ffff60,  # b.eq stop
    0xd37ff821,  # lsl x1, x1, #1
    0x9ac12402,  # lsr x2, x0, x1
    0xd3482443,  # ubfx x3, x2, #8, #2
    0xd3400444,  # ubfx x4, x2, #0, #2
    0xaa040863,  # orr x3, x3, x4, lsl #2
    0xd34a2c44,  # ubfx x4, x2, #10, #2
    0xaa042063,  # orr x3, x3, x4, lsl #8
    0xd3420c44,  # ubfx x4, x2, #2, #2
    0xaa042863,  # orr x3, x3, x4, lsl #10
    0xd281e1e5,  # mov x5, #0xf0f
    0x9ac120a5,  # lsl x5, x5, x1
    0x8a250000,  # bic x0, x0, x5
    0x9ac12063,  # lsl x3, x3, x1
    0xaa030000,  # orr x0, x0, x3
    0xd65f03c0,  # ret
    # original:
    0xd370cc01,  # ubfx x1, x0, #48, #4
    0xd374dc02,  # ubfx x2, x0, #52, #4
    0xd378fc03,  # lsr x3, x0, #56
    0x9240bc00,  # and x0, x0, #0xffffffffffff
    0xb4000203,  # cbz x3, glow
    0xf100047f,  # cmp x3, #1
    0x54000320,  # b.eq drift
    # Echo Pairs. Compare two three-bit glyphs, return their selection mask.
    0x8b010423,  # add x3, x1, x1, lsl #1
    0x8b020444,  # add x4, x2, x2, lsl #1
    0x9ac32405,  # lsr x5, x0, x3
    0x9ac42406,  # lsr x6, x0, x4
    0xca0600a5,  # eor x5, x5, x6
    0x924008a5,  # and x5, x5, #7
    0xd2800000,  # mov x0, #0
    0xb50004a5,  # cbnz x5, done
    0xd2800023,  # mov x3, #1
    0x9ac12064,  # lsl x4, x3, x1
    0x9ac22065,  # lsl x5, x3, x2
    0xaa050080,  # orr x0, x4, x5
    0xd65f03c0,  # ret
    # Glow Grid. Flip a cross without wrapping over the left or right edge.
    # glow:
    0xd2800023,  # mov x3, #1
    0x9ac12063,  # lsl x3, x3, x1
    0xca030000,  # eor x0, x0, x3
    0xca031000,  # eor x0, x0, x3, lsl #4
    0xca431000,  # eor x0, x0, x3, lsr #4
    0x9200e864,  # and x4, x3, #0x7777777777777777
    0x9203e865,  # and x5, x3, #0xeeeeeeeeeeeeeeee
    0xca040400,  # eor x0, x0, x4, lsl #1
    0xca450400,  # eor x0, x0, x5, lsr #1
    0x92403c00,  # and x0, x0, #0xffff
    0xd65f03c0,  # ret
    # Tile Drift. Compute Manhattan distance from tap to gap on a 3x3 grid.
    # drift:
    0xd2800063,  # mov x3, #3
    0x9ac30824,  # udiv x4, x1, x3
    0x9ac30845,  # udiv x5, x2, x3
    0x9b038486,  # msub x6, x4, x3, x1
    0x9b0388a7,  # msub x7, x5, x3, x2
    0xeb050084,  # subs x4, x4, x5
    0xda845484,  # cneg x4, x4, mi
    0xeb0700c6,  # subs x6, x6, x7
    0xda8654c6,  # cneg x6, x6, mi
    0x8b060084,  # add x4, x4, x6
    0xf100049f,  # cmp x4, #1
    0x54000121,  # b.ne done
    # Move one four-bit tile, leaving nonadjacent taps unchanged.
    0xd37ef421,  # lsl x1, x1, #2
    0xd37ef442,  # lsl x2, x2, #2
    0x9ac12404,  # lsr x4, x0, x1
    0x92400c84,  # and x4, x4, #15
    0x9ac12085,  # lsl x5, x4, x1
    0xca050000,  # eor x0, x0, x5
    0x9ac22085,  # lsl x5, x4, x2
    0xaa050000,  # orr x0, x0, x5
    # done:
    0xd65f03c0,  # ret
)


def arcade_source():
    code = struct.pack(f'<{len(MOVES)}I', *MOVES)
    runtime = translate_region(code, fast_dispatch=True)
    return runtime.replace('int fusion_run(', 'int nxfusion_move_run(') + r"""
extern "C" int nxfusion_arcade_move(uint32_t game, uint64_t board,
                                    uint32_t tap, uint32_t other, uint64_t *out) {
    if (!out || game > 4 || tap >= 16 || other >= 16) return 4;
    if (game == 0 && (board >> 16)) return 4;
    if (game == 1 && (tap >= 9 || other >= 9 || (board >> 36)
        || ((board >> (4 * other)) & 15))) return 4;
    if (game == 2 && (tap == other || (board >> 48))) return 4;
    if (game == 3 && (board >> 20)) return 4;
    if (game == 4 && (board >> 32)) return 4;
    const auto arg = (uint64_t(game) << 56) | (uint64_t(other) << 52)
                   | (uint64_t(tap) << 48) | board;
    return nxfusion_move_run(arg, 40, out);
}
""" + (Path(__file__).resolve().parents[1] / "native/arcade_board.h").read_text(encoding="utf-8")
