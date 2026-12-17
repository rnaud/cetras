/* Two alternating 16-byte v1 records. Byte zero is the commit marker.
 * An interrupted overwrite must never pair a new prefix with an old XOR. */
#ifdef PV
#define SRAM_OK 0
static u8 sramChecksum(u8 *data, u16 size) {
    u8 check = 0;
    while (size)
        check ^= data[--size];
    return check;
}

static u8 sramLoadOffset(u8 *data, u16 size, u16 offset) {
    consoleLoadSramWithOffset(data, size, offset);
    return SRAM_OK;
}

static u8 sramSaveOffset(u8 *data, u16 size, u16 offset) {
    consoleCopySramWithOffset(data, size, offset);
    return SRAM_OK;
}
#else
#include <snes/sram.h>
#endif
u8 journal[2][16], readback[16];
u16 journal_slot, saved_game, resume_game;

static u16 valid_progress(u8 *p) {
    u16 mask;
    if (p[0] != 67 || p[1] != 84 || p[2] != 1 || p[3] != TOTAL_DISTRICTS ||
        !p[5] || p[5] > TOTAL_DISTRICTS || p[9] > 2)
        return 0;
    mask = (1 << p[5]) - 1;
    /* Every district gate requires all civilians. Reject hybrid v1 saves
     * whose damaged count would otherwise pass the format's weak XOR. */
    return p[6] == mask && !(p[7] & ~mask) && p[8] == checkpoint_totals[p[5] - 1] &&
           !(p[10] | p[11] | p[12] | p[13]) &&
           p[14] == sramChecksum(p, 14) && (p[14] ^ p[15]) == 255;
}

static void read_progress(void) {
    u16 i, delta;
    saved_game = journal_slot = resume_game = 0;
    for (i = 0; i < 2; i++) {
        if (sramLoadOffset(journal[i], 16, i << 4) != SRAM_OK || !valid_progress(journal[i]))
            continue;
        delta = (journal[i][4] - journal[journal_slot][4]) & 255;
        if (!saved_game || (delta && delta < 128))
            journal_slot = i;
        saved_game = 1;
    }
}

static void checkpoint(void) {
    u16 next = journal_slot ^ 1, offset = next << 4, i;
    u8 *p = journal[next];
    p[0] = 67;
    p[1] = 84;
    p[2] = 1;
    p[3] = TOTAL_DISTRICTS;
    p[4] = saved_game ? journal[journal_slot][4] + 1 : 1;
    p[5] = stage_index + 1;
    p[6] = completed;
    p[7] = album;
    p[8] = rescued_total;
    p[9] = level;
    p[10] = p[11] = p[12] = p[13] = 0;
    p[14] = sramChecksum(p, 14);
    p[15] = p[14] ^ 255;
    if (!valid_progress(p))
        return;
    /* Invalidate the inactive slot before touching its payload, even when
     * it contains an older valid record. Leave the active slot untouched. */
    readback[0] = 0;
    if (sramSaveOffset(readback, 1, offset) != SRAM_OK ||
        sramLoadOffset(readback, 1, offset) != SRAM_OK || readback[0])
        return;
    if (sramSaveOffset(p + 1, 15, offset + 1) != SRAM_OK ||
        sramLoadOffset(readback, 16, offset) != SRAM_OK || readback[0])
        return;
    for (i = 1; i < 16; ++i)
        if (readback[i] != p[i])
            return;
    if (sramSaveOffset(p, 1, offset) != SRAM_OK ||
        sramLoadOffset(readback, 1, offset) != SRAM_OK || readback[0] != 67)
        return;
    saved_game = 1;
    journal_slot = next;
}

static void restore_progress(void) {
    u8 *p = journal[journal_slot];
    stage_index = p[5] - 1;
    completed = p[6];
    album = p[7];
    rescued_total = p[8];
    level = p[9];
    resume_game = 0;
}
