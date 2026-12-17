/* Challenge records live beyond the two Story slots. Each 16-byte record
 * includes both scores so a reset can only lose the latest improvement. */
#define ARCADE_RUN 1
#define BOSS_RUN 2
static u16 ending_delay, shield_active;
static u16 tour_choice, run_mode, run_points, run_end, score_saved;
static u16 best[3], best_seq, best_slot, score_dirty, shield_dirty;
static u8 records[2][16], digits[10];

static void read_records(void) {
    u16 i, delta;
    u8 *p;
    best[1] = best[2] = best_seq = best_slot = 0;
    for (i = 0; i < 2; i++) {
        p = records[i];
        if (sramLoadOffset(p, 16, 32 + (i << 4)) != SRAM_OK ||
            p[0] != 82 || p[1] != 1 || p[2] != TOTAL_DISTRICTS || !p[3] ||
            (p[4] ^ p[8]) != 255 || (p[5] ^ p[9]) != 255 ||
            (p[6] ^ p[10]) != 255 || (p[7] ^ p[11]) != 255 ||
            (p[3] ^ p[12]) != 255 || p[13] || p[14] != sramChecksum(p, 14) ||
            (p[14] ^ p[15]) != 255)
            continue;
        delta = (p[3] - best_seq) & 255;
        if (best_seq && (!delta || delta >= 128))
            continue;
        best_seq = p[3];
        best_slot = i;
        best[1] = p[4] | (p[5] << 8);
        best[2] = p[6] | (p[7] << 8);
    }
}

static void save_record(void) {
    u16 next = best_slot ^ 1, offset = 32 + (next << 4), i, value;
    u8 *p = records[next];
    p[0] = 82;
    p[1] = 1;
    p[2] = TOTAL_DISTRICTS;
    p[3] = best_seq == 255 ? 1 : best_seq + 1;
    for (i = 1; i <= 2; i++) {
        value = i == run_mode ? run_points : best[i];
        p[2+i*2] = value;
        p[3+i*2] = value >> 8;
    }
    for (i = 4; i < 8; i++)
        p[i+4] = p[i] ^ 255;
    p[12] = p[3] ^ 255;
    p[13] = 0;
    p[14] = sramChecksum(p, 14);
    p[15] = p[14] ^ 255;
    readback[0] = 0;
    if (sramSaveOffset(readback, 1, offset) != SRAM_OK ||
        sramLoadOffset(readback, 1, offset) != SRAM_OK || readback[0] ||
        sramSaveOffset(p+1, 15, offset+1) != SRAM_OK ||
        sramLoadOffset(readback, 16, offset) != SRAM_OK || readback[0])
        return;
    for (i = 1; i < 16; i++)
        if (readback[i] != p[i])
            return;
    if (sramSaveOffset(p, 1, offset) != SRAM_OK ||
        sramLoadOffset(readback, 1, offset) != SRAM_OK || readback[0] != 82)
        return;
    best[run_mode] = run_points;
    best_slot = next;
    best_seq = p[3];
    score_saved = 1;
}

/* Store tens of points. The sixth digit stays zero on the BG3 map. */
static void format_points(u16 value, u16 end) {
    u16 count = 5;
    while (count--) {
        digits[--end] = 117 + value % 10;
        value /= 10;
    }
}

static void display_points(u16 dest, u16 i, u16 pal) {
    u16 end = i + 5;
    REG_VMAIN = 0x80;
    REG_VMADDL = dest;
    REG_VMADDH = dest >> 8;
    for (; i < end; i++) {
        REG_VMDATAL = digits[i];
        REG_VMDATAH = pal;
    }
}

/* Called once on district clear or defeat. Never award skipped rescues. */
static void tally_run(u16 won) {
    u16 earned = bonus / 10 + rescued * 50 + defeated * 5;
    if (boss)
        earned += BOSS_HP - life;
    if (won)
        earned += 100 + hearts * 20;
    run_points = earned > 65535u - run_points ? 65535u : run_points + earned;
    run_end = won ? (stage_index + 1 == TOTAL_DISTRICTS ? 2 : 0) : 1;
    score_dirty = 1;
}

static void prepare_record(void) {
    if (run_end && run_points > best[run_mode])
        save_record();
    format_points(run_points, 5);
    format_points(best[run_mode], 10);
    hud = CLEARMAP_ADDR;
    score_dirty = 2;
}

static void commit_record(void) {
    u16 page = (run_mode - 1) * 3 + run_end;
    dmaCopyVram(ct_scorecards + (page << 9), CLEARMAP_ADDR + 160, 512);
    display_points(CLEARMAP_ADDR + 8*32 + 16, 0, 0x24);
    display_points(CLEARMAP_ADDR + 9*32 + 16, 5, 0x20);
    /* Remove the Story prompt. The panel has its own continuation label. */
    dmaCopyVram(ct_clearmap, CLEARMAP_ADDR + 25*32, 64);
    dmaCopyVram(ct_clearmap, CLEARMAP_ADDR + 32 + 22, 20);
    score_dirty = 0;
}
