#include "cetras/core.h"
#include <snes/sram.h>

u16 ct_saved;
static u8 journal[2][16];
static u8 magic[4];
static u16 slot, limit_a, limit_b;

void ct_save_setup(u8 m0, u8 m1, u8 m2, u8 m3, u16 limit0, u16 limit1) {
    magic[0] = m0;
    magic[1] = m1;
    magic[2] = m2;
    magic[3] = m3;
    limit_a = limit0;
    limit_b = limit1;
}

static u16 valid(u8 *p) {
    if (p[0] != magic[0] || p[1] != magic[1] || p[2] != magic[2] || p[3] != magic[3])
        return 0;
    if ((limit_a && p[5] >= limit_a) || (limit_b && p[6] >= limit_b))
        return 0;
    return p[14] == sramChecksum(p, 14) && (p[14] ^ p[15]) == 255;
}

u16 ct_save_load(void) {
    u16 i, delta;
    ct_saved = slot = 0;
    for (i = 0; i < 2; i++) {
        if (sramLoadOffset(journal[i], 16, i << 4) != SRAM_OK || !valid(journal[i]))
            continue;
        delta = (journal[i][4] - journal[slot][4]) & 255;
        if (!ct_saved || (delta && delta < 128)) {
            ct_saved = 1;
            slot = i;
        }
    }
    return ct_saved;
}

u8 ct_save_byte(u16 index) {
    return journal[slot][5 + index];
}

u16 ct_save_store(const u8 *payload, u16 count) {
    u16 next = ct_saved ? (slot ^ 1) : 0;
    u8 *p = journal[next];
    u16 i;
    for (i = 0; i < 16; i++)
        p[i] = 0;
    p[0] = magic[0];
    p[1] = magic[1];
    p[2] = magic[2];
    p[3] = magic[3];
    p[4] = ct_saved ? ((journal[slot][4] + 1) & 255) : 1;
    for (i = 0; i < count && i < CT_SAVE_PAYLOAD; i++)
        p[5 + i] = payload[i];
    p[14] = sramChecksum(p, 14);
    p[15] = p[14] ^ 255;
    if (sramSaveOffset(p, 16, next << 4) != SRAM_OK)
        return 0;
    ct_saved = 1;
    slot = next;
    return 1;
}
