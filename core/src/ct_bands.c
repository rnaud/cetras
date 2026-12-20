#include "cetras/core.h"
#include <snes/hdma.h>

/* Mode 1 HDMA: per entry one line-count byte then two bytes (CGADSUB, COLDATA). */
u8 ct_bands[3 * CT_BANDS_MAX + 1];
static u16 fade;

void ct_bands_init(u8 channel) {
    ct_bands[0] = 0;
    hdmaSetup(channel, 1, 0x31, ct_bands);
    hdmaEnable(channel);
}

u16 ct_bands_on(void) {
    return ct_bands[0] != 0;
}

void ct_bands_off(void) {
    if (ct_bands[0]) {
        ct_bands[0] = 0;
        REG_CGADSUB = 0;
        REG_COLDATA = 0xe0;
    }
}

void ct_fade_reset(void) {
    fade = 0;
}

void ct_fade_step(u16 ticks) {
    if (fade < ticks)
        fade++;
}

void ct_fade_commit(u16 ticks) {
    if (fade < ticks) {
        u8 bright = (fade * 15) / ticks;
        if (bright < 1)
            bright = 1;
        REG_INIDISP = bright;
    } else if (fade == ticks) {
        REG_INIDISP = 0x0f;
        fade++;
    }
}
