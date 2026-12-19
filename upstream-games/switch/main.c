// NXFusion original Nintendo Switch builds. Compile separately for each profile.
#include <switch.h>
#include <stdio.h>
#include <stdint.h>
#include <time.h>
#include "NXFusionCore.h"

#if APP_ID < 5
extern uint64_t nx_guest(uint64_t input);
int nxfusion_arcade_move(uint32_t game, uint64_t board, uint32_t tap,
                         uint32_t other, uint64_t *out) {
    *out = nx_guest((uint64_t)game<<56 | (uint64_t)other<<52 | (uint64_t)tap<<48 | board);
    return 0;
}
#include "arcade_board.h"

typedef struct {
    uint64_t board, matched;
    int cursor, first, second, moves;
} Round;

static void reset(Round *r, uint32_t seed) {
    *r = (Round){.first=-1, .second=-1};
    nxfusion_arcade_start(APP_ID, seed, &r->board);
}
static int won(Round r) {
    switch (APP_ID) {
        case 0: return !r.board;
        case 1: return r.board == 0x87654321;
        case 2: return r.matched == 0xffff;
        case 3: return !(r.board & 0xffff);
        default: return r.board == 0xffaa5500;
    }
}
static void tap(Round *r) {
    int cell = r->cursor;
    uint64_t result;
    if (APP_ID == 2) {
        if (r->matched & (1u<<cell)) return;
        if (r->second != -1) r->first = r->second = -1;
        if (r->first == -1) { r->first = cell; return; }
        if (r->first == cell) return;
        nxfusion_arcade_move(2, r->board, cell, r->first, &result);
        if (result) { r->matched |= result; r->first = -1; }
        else r->second = cell;
    } else {
        int gap = 0;
        if (APP_ID == 1) {
            while (gap < 9 && ((r->board >> (gap*4)) & 15)) ++gap;
            if (gap == 9) return;
        }
        nxfusion_arcade_move(APP_ID, r->board, cell, gap, &result);
        if (r->board == result) return;
        r->board = result;
    }
    r->moves++;
}
static char tile(Round r, int i) {
    switch (APP_ID) {
        case 0: return (r.board >> i) & 1 ? '*' : '.';
        case 1: return " 12345678"[(r.board >> (4*i)) & 15];
        case 2: return (r.matched & (1u<<i)) || r.first == i || r.second == i
            ? 'A' + ((r.board >> (3*i)) & 7) : '?';
        case 3: return i == (int)(r.board >> 16) ? '@' : (r.board >> i) & 1 ? 'o' : '.';
        default: return '1' + ((r.board >> (2*i)) & 3);
    }
}
static void play(uint64_t keys) {
    static Round r;
    static uint32_t seed;
    const int side = APP_ID == 1 ? 3 : 4;
    if (!seed) {
        seed = (uint32_t)(time(NULL)/86400)%999999 + 1;
        reset(&r, seed);
    }
    if (keys & HidNpadButton_Y) { seed = seed%999999+1; reset(&r,seed); }
    if (keys & HidNpadButton_X) reset(&r,seed);
    if (keys & HidNpadButton_Left && r.cursor%side) --r.cursor;
    if (keys & HidNpadButton_Right && r.cursor%side < side-1) ++r.cursor;
    if (keys & HidNpadButton_Up && r.cursor >= side) r.cursor -= side;
    if (keys & HidNpadButton_Down && r.cursor < side*(side-1)) r.cursor += side;
    if ((keys & HidNpadButton_A) && !won(r)) tap(&r);
    static const char *rules[] = {
        "Turn off every star. A flips a cross.",
        "Slide 1-8 into order. Leave the gap at bottom right.",
        "Find all eight pairs of letters.",
        "Move @ to each adjacent o once. Dots are closed.",
        "A rotates a 2x2 block clockwise from its top left. Make rows 1-4."
    };
    printf("   NX1-%d-%u   /   %d moves\n\n   %s\n\n", APP_ID, seed, r.moves, rules[APP_ID]);
    for (int i = 0; i < side*side; ++i) {
        if (i%side == 0) printf("\n\n             ");
        printf(i == r.cursor ? "  [%c]  " : "   %c   ", tile(r, i));
    }
    printf("\n\n\n   %s\n\n   D-pad  Move     A  Select     X  Restart     Y  New board\n",
           won(r) ? "Board cleared!" : "              ");
}
#else
static void play(uint64_t held) {
    if (APP_ID == 5) {
        static const char *buttons[] = {"A","B","X","Y","L stick","R stick","L","R","ZL","ZR","+","-","Left","Up","Right","Down"};
        printf("   Press a controller button. Hold several to test a combination.\n\n");
        for (int i=0; i<16; i++) {
            printf("    %s %-8s", held & (1u<<i) ? "[*]" : "[ ]", buttons[i]);
            if (i%4==3) printf("\n\n");
        }
    } else {
        static int color;
        static const int colors[] = {41,42,44,47,40};
        if (held & HidNpadButton_A) color = (color+1)%5;
        printf("   A  Change test color\n\n\033[%dm", colors[color]);
        for (int row=0; row<30; ++row) printf("%76s\n", " ");
        printf("\033[0m");
    }
}
#endif

int main(void) {
    padConfigureInput(1, HidNpadStyleSet_NpadStandard);
    PadState pad;
    padInitializeDefault(&pad);
    consoleInit(NULL);
    bool dirty = true;
    while (appletMainLoop()) {
        padUpdate(&pad);
        uint64_t down = padGetButtonsDown(&pad);
        if (down & HidNpadButton_Plus) break;
        if (dirty || down || padGetButtonsUp(&pad)) {
            consoleClear();
            printf("\033[36m\n   NXFUSION    /    %s    /    +  Exit\033[0m\n\n", APP_TITLE);
            play(APP_ID == 5 ? padGetButtons(&pad) : down);
            dirty = false;
        }
        consoleUpdate(NULL);
    }
    consoleExit(NULL);
    return 0;
}
