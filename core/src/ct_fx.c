#include "cetras/core.h"

u16 ct_shake_ticks, ct_shake_mag, ct_hitstop_ticks;

void ct_shake(u16 ticks, u16 magnitude) {
    if (ticks > ct_shake_ticks) ct_shake_ticks = ticks;
    if (magnitude > ct_shake_mag) ct_shake_mag = magnitude;
}

void ct_hitstop(u16 ticks) {
    if (ticks > ct_hitstop_ticks) ct_hitstop_ticks = ticks;
}

void ct_scroll_commit(s16 bg1_x, u16 bg2_x, u16 allow_shake) {
    if (ct_shake_ticks && allow_shake) {
        s16 sx = (ct_shake_ticks & 1) ? (s16)ct_shake_mag : -(s16)ct_shake_mag;
        s16 sy = (ct_shake_ticks & 2) ? (s16)ct_shake_mag : -(s16)ct_shake_mag;
        ct_shake_ticks--;
        if (!ct_shake_ticks) ct_shake_mag = 0;
        bgSetScrollX(0, (u16)(bg1_x + sx));
        bgSetScrollX(1, (u16)(bg2_x + (sx >> 1)));
        bgSetScrollY(0, (u16)sy);
        bgSetScrollY(1, (u16)(sy >> 1));
    } else {
        bgSetScrollX(0, bg1_x);
        bgSetScrollX(1, bg2_x);
        bgSetScrollY(0, 0);
        bgSetScrollY(1, 0);
    }
}
