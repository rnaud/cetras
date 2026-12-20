#include "cetras/core.h"

/* ct_oam and ct_oam8 are in ct_sprite_fast.asm. */

void ct_oam_hide(u16 id) {
    oamMemory[(id << 2) + 1] = 224;
}

void ct_oam_park(u16 count, u16 large) {
    u16 i;
    for (i = 0; i < count; i++) {
        oamMemory[(i << 2) + 1] = 224;
        oamSetSize(i, i < large);
    }
}
