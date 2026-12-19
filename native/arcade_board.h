// Deterministic NX1 challenge generator shared by the Switch and mobile builds.
// The caller supplies nxfusion_arcade_move (A64 on Switch, translated on iOS).
#include <stdint.h>
static unsigned fusion_pick(uint32_t *rng, unsigned count) {
    *rng ^= *rng << 13;
    *rng ^= *rng >> 17;
    *rng ^= *rng << 5;
    return *rng % count;
}

#ifdef __cplusplus
extern "C"
#endif
int nxfusion_arcade_start(uint32_t game, uint32_t seed, uint64_t *out) {
    if (!out || !seed || seed > 999999 || game > 4) return 4;
    uint64_t board = 0;
    if (game == 0) {
        for (unsigned i = 0; i < 6; ++i)
            if (nxfusion_arcade_move(0, board, fusion_pick(&seed, 16), 0, &board)) return 1;
        if (!board && nxfusion_arcade_move(0, 0, 5, 0, &board)) return 1;
    } else if (game == 1) {
        board = 0x87654321;
        unsigned gap = 8, last = 9;
        for (unsigned step = 0; step < 18; ++step) {
            unsigned choices[4], count = 0;
            for (unsigned i = 0; i < 9; ++i) {
                if (last == i) continue;
                unsigned delta = gap > i ? gap-i : i-gap;
                if (delta == 3 || (delta == 1 && gap/3 == i/3)) choices[count++] = i;
            }
            unsigned tap = choices[fusion_pick(&seed, count)];
            if (nxfusion_arcade_move(1, board, tap, gap, &board)) return 1;
            last = gap;
            gap = tap;
        }
        if (board == 0x87654321 && nxfusion_arcade_move(1, board, 7, 8, &board)) return 1;
    } else if (game == 2) {
        unsigned tiles[16];
        for (unsigned i = 0; i < 16; ++i) tiles[i] = i%8;
        for (unsigned i = 15; i > 0; --i) {
            unsigned j = fusion_pick(&seed, i+1);
            unsigned tmp = tiles[i]; tiles[i] = tiles[j]; tiles[j] = tmp;
        }
        for (unsigned i = 0; i < 16; ++i) board |= (uint64_t)tiles[i] << (3*i);
    } else if (game == 3) {
        // Select a contiguous portion of a simple path, then rotate or reflect it.
        static const uint8_t paths[][16] = {
            {0,1,2,3,7,11,15,14,13,12,8,4,5,6,10,9},
            {1,0,4,5,9,8,12,13,14,15,11,10,6,2,3,7},
            {4,0,1,5,6,2,3,7,11,15,14,10,9,13,12,8},
            {3,2,1,0,4,8,12,13,9,5,6,7,11,15,14,10}
        };
        const uint8_t *path = paths[fusion_pick(&seed, 4)];
        unsigned count = 10 + fusion_pick(&seed, 6);
        unsigned offset = fusion_pick(&seed, 17-count);
        unsigned transform = fusion_pick(&seed, 16);
        for (unsigned i = 0; i < count; ++i) {
            unsigned cell = path[offset + ((transform & 8) ? count-1-i : i)];
            if (transform & 1) cell = cell/4 + cell%4*4;
            if (transform & 2) cell ^= 3;
            if (transform & 4) cell ^= 12;
            if (!i) board = (uint64_t)cell << 16;
            else board |= (uint64_t)1 << cell;
        }
    } else {
        board = 0xffaa5500;
        // Each inverse turn can be undone by one clockwise tap.
        for (unsigned step = 0; step < 5; ++step) {
            unsigned pivot = fusion_pick(&seed, 9);
            for (unsigned turn = 0; turn < 3; ++turn)
                if (nxfusion_arcade_move(4, board, pivot + pivot/3, 0, &board)) return 1;
        }
        if (board == 0xffaa5500 && nxfusion_arcade_move(4, board, 5, 0, &board)) return 1;
    }
    *out = board;
    return 0;
}
