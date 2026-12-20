#include "cetras/core.h"

void ct_oam(u16 id, s16 x, s16 y, u16 tile, u16 attr, u16 large) {
    u8 *m = oamMemory + (id << 2);
    u8 *hi = oamMemory + 512 + (id >> 2);
    u8 sh = (u8)((id & 3) << 1);
    u8 mask = (u8)(3 << sh);
    if (x < -31 || x > 255 || y < -31 || y >= 224) {
        m[1] = 224;
        return;
    }
    m[0] = (u8)(x & 255);
    m[1] = (u8)y;
    m[2] = (u8)(tile & 255);
    m[3] = (u8)(attr | ((tile >> 8) & 1));
    *hi = (u8)((*hi & ~mask) | ((((x < 0) ? 1 : 0) | (large ? 2 : 0)) << sh));
}

void ct_oam8(u16 id, s16 x, s16 y, u8 tile, u8 attr) {
    u8 *m = oamMemory + (id << 2);
    if (x < 0 || x > 248 || y >= 224) {
        m[1] = 224;
        return;
    }
    m[0] = (u8)x;
    m[1] = (u8)y;
    m[2] = tile;
    m[3] = attr;
}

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
