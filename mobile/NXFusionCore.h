#pragma once
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif
int nxfusion_core_check(unsigned seed);
// 0 = Glow Grid, 1 = Tile Drift, 2 = Echo Pairs. Returns zero on success.
int nxfusion_arcade_move(uint32_t game, uint64_t board, uint32_t tap, uint32_t other, uint64_t *out);
#ifdef __cplusplus
}
#endif
