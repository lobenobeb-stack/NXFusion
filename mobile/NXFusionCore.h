#pragma once
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif
int nxfusion_core_check(unsigned seed);
// 0 = Glow Grid, 1 = Tile Drift, 2 = Echo Pairs, 3 = Circuit Walk, 4 = Orbit Shift. Returns zero on success.
int nxfusion_arcade_start(uint32_t game, uint32_t seed, uint64_t *out);
int nxfusion_arcade_move(uint32_t game, uint64_t board, uint32_t tap, uint32_t other, uint64_t *out);
#ifdef __cplusplus
}
#endif
