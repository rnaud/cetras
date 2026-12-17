/* A fixed street encounter. Keep the full line of sight above the
 * 32-row low pose. Only the next surviving position can block travel. */
#define WALL_LANE (FLOOR - 36)
u16 wall_no, wall_cd, wall_left, wall_beat, wall_live, wall_fired, wall_flash;
u16 wall_part, wall_dirty, wall_restore, wall_drawn;
s16 wall_shot[4];
#ifdef DEBATE_SIZE
/* The barrier owns slots 1/2/9/10 and 14. After its defeat, four
 * gesture bodies take the first four slots. Restore the throw pose in
 * slot 14 and borrow only the meal and officer head strips. */
const u16 debate_heads[] = {128, 176, 204, 220};
u16 heads_dirty;
#endif

static void reset_wall(void) {
    u16 i;
    wall_x = wall_posts[0];
    wall_hp = WALL_COUNT ? 14 : 0;
    wall_cd = 60;
    wall_no = wall_left = wall_beat = wall_live = wall_fired = wall_flash = 0;
    for (i = 0; i < 4; i++)
        wall_shot[i] = 0;
    /* Preserve the actual contents of VRAM through a title reset. */
}

/* The earlier meal, officer and throw poses are out of view during this swap.
 * Retain the direction of a partial transfer until the camera reverses. */
static void plan_wall(u16 restore) {
    if (restore == 1 && !wall_dirty)
        return;
    if (restore == wall_restore && wall_ready)
        return;
    if (restore != wall_restore) {
        wall_restore = restore;
        wall_ready = 0;
        wall_part = 0;
    }
    if (telemetry[30] >= 1024 || blanked || transition)
        return;
#ifdef HAS_SIDECAR
    if (telemetry[121])
        return;
#endif
    telemetry[133] = wall_part < 8 ? 256 : 128;
}

static void commit_wall(void) {
    u16 tile, offset;
    if (wall_part < 8) {
        tile = (wall_part < 4 ? 132 : 4) + ((wall_part & 3) << 4);
        offset = wall_part << 8;
    }
#ifdef DEBATE_SIZE
    else if (wall_part >= 12) {
        tile = debate_heads[wall_part - 12];
        offset = 2048 + ((wall_part - 12) << 7);
    }
#endif
    else {
        tile = 200 + ((wall_part - 8) << 4);
        offset = 2048 + ((wall_part - 8) << 7);
    }
    wall_dirty = 1;
    wall_ready = 0;
#ifdef DEBATE_SIZE
    if (wall_restore == 2 && (wall_part < 8 || wall_part >= 12)) {
        heads_dirty = 1;
        dmaCopyVram(ct_debate + offset, ACTORS_ADDR + (tile << 4), telemetry[133]);
    } else
#endif
    if (wall_restore)
        dmaCopyVram(ct_actors + (tile << 5), ACTORS_ADDR + (tile << 4), telemetry[133]);
    else
        dmaCopyVram(ct_wall + offset, ACTORS_ADDR + (tile << 4), telemetry[133]);
    wall_part++;
#ifdef DEBATE_SIZE
    if (heads_dirty) {
        if (wall_part < 16)
            return;
        heads_dirty = wall_restore == 2;
    } else
#endif
    if (wall_part < 12)
        return;
    wall_ready = wall_dirty = wall_restore != 1;
    wall_part = 0;
}

static void wall_damage(s16 x, u16 damage) {
    impact = x;
    impact_y = FLOOR;
    flash = 6;
    if (wall_hp > damage) {
        wall_hp -= damage;
        wall_flash = 4;
        note(1180, 52);
    } else {
        defeated++;
        alarm_patrol(wall_x);
        wall_hp = wall_left = wall_flash = wall_beat = 0;
        wall_cd = 60;
        wall_no++;
        flash = 12;
        note(180, 122);
    }
}

static u16 wall_hit(Shot *s, u16 damage) {
    if (wall_x > camera + 255 || s->y < FLOOR - 42 || s->y > FLOOR - 2 || !wall_ready)
        return 0;
    s->speed = 0;
    wall_damage(s->x, damage);
    return 1;
}

static void wall_step(void) {
    u16 j;
#if defined(HAS_CONVOY) || WALL_COUNT > 1
    /* Leave time to stream the next barrier once the preceding officer
     * has left the screen. Backtracking never replenishes its health. */
    if (!wall_hp && wall_no < WALL_COUNT && camera >= wall_posts[wall_no] - 340) {
        wall_x = wall_posts[wall_no];
        wall_hp = 14;
    }
#endif
    if (wall_live)
        for (j = 0; j < 4; j++) {
            if (!wall_shot[j])
                continue;
            wall_shot[j] -= 3;
            if (wall_shot[j] < camera || wall_shot[j] > camera + 255) {
                wall_shot[j] = 0;
                wall_live--;
            }
        }
    if (!wall_hp || wall_x > camera + 255 || !wall_ready)
        return;
    if (wall_flash)
        wall_flash--;
    wall_beat = (wall_beat + 1) & 7;
    if (wall_cd) {
        if (--wall_cd == 36)
            note(1790, 92);
    } else {
        wall_left = 4;
        wall_cd = 150;
    }
    if (wall_left && !wall_beat) {
        wall_shot[--wall_left] = wall_x - 26;
        wall_fired++;
        wall_live++;
        note(708, 78);
    }
}

static u16 wall_contact(Actor *p) {
    u16 j;
    s16 d;
    if ((p->grounded && (p->held & KEY_DOWN) && p->y20 == FLOOR * 20) ||
        p->y20 <= WALL_LANE * 20 || p->y20 > (WALL_LANE + 40) * 20)
        return 0;
    for (j = 0; j < 4; j++) {
        d = p->x - wall_shot[j];
        if (wall_shot[j] && d >= -6 && d <= 6) {
            wall_live--;
            wall_shot[j] = 0;
            return 1;
        }
    }
    return 0;
}

static void draw_wall(void) {
    u16 j, pose, pal, attr, cap, *out, restore;
    s16 x;
    telemetry[128] = wall_x;
    telemetry[129] = wall_hp;
    telemetry[130] = wall_cd <= 36 ? wall_cd : 0;
    telemetry[131] = wall_fired;
    telemetry[132] = wall_live;
    telemetry[134] = wall_ready;
    telemetry[135] = 0;
    telemetry[136] = telemetry[28] >= LOW_START;
    telemetry[137] = active == 2 && telemetry[29] >= LOW_START;
    if (wall_drawn) {
        if (wall_drawn == 2 && (!wall_hp || title || room || clear || !wall_ready ||
                              wall_x - camera > 299 || wall_x - camera < -32)) {
            for (j = 95; j < 105; j++)
                oamMemory[(j << 2) + 1] = 224;
        }
        oamMemory[105 * 4 + 1] = oamMemory[106 * 4 + 1] = oamMemory[107 * 4 + 1] =
            oamMemory[108 * 4 + 1] = oamMemory[109 * 4 + 1] = 224;
        wall_drawn = 0;
    }
    if (camera < WALL_SWAP && !wall_dirty)
        return;
    restore = 1;
    if (!title && camera >= WALL_SWAP) {
#ifdef HAS_CONVOY
        if (wall_hp && camera >= wall_x - 340)
            restore = 0;
#ifdef DEBATE_SIZE
        else {
            for (j = 0; j < DEBATE_COUNT; j++)
                if (camera >= debate_start[j] - 340 && camera <= debate_start[j] + 160)
                    restore = 2;
        }
#endif
#else
        if (wall_hp && (!wall_no || camera >= wall_x - 340))
            restore = 0;
#ifdef DEBATE_SIZE
        else if (wall_no && camera < DEBATE_END)
            restore = 2;
#endif
#endif
    }
    if (!wall_ready || restore != wall_restore)
        plan_wall(restore);
    if (room || title || clear
#ifdef HAS_FINALE
        || boss
#endif
    )
        return;
    if (wall_live) {
        wall_drawn = 1;
        for (j = 0; j < 4; j++)
            if (wall_shot[j])
                sprite(106 + j, wall_shot[j] - camera - 4, WALL_LANE - 4, ICON + 18, 4, 0);
    }
    x = wall_x - camera;
    if (!wall_hp || !wall_ready || restore || x > 299 || x < -32)
        return;
    wall_drawn = 2;
    pose = wall_cd > 118 && wall_beat < 3;
    telemetry[135] = pose + 1;
    pal = wall_flash & 2 ? 7 : 6;
#ifdef HAS_TRAFFIC_LAYER
    /* Mode 1 places priority 2 between the high traffic tiles and the
     * ordinary street. A rider passing a gun must remain visible. */
    attr = 0x2000 | (pal << 9);
#else
    attr = 0x3000 | (pal << 9);
#endif
    cap = pose ? 232 : 200;
    if (x >= 44 && x <= 243) {
        /* Fully visible. Preserve the size bits and the neighboring HUD. */
        oamMemory[535] &= ~0x40;
        oamMemory[536] = 2;
        oamMemory[537] = 0;
        oamMemory[538] &= ~1;
        out = (u16 *)(oamMemory + 95 * 4);
        out[0] = ((FLOOR - 32) << 8) + x - 44;
        out[1] = attr + (pose ? 4 : 132);
        out[2] = out[0] + 32;
        out[3] = out[1] + 4;
        out[4] = out[2] - 4096;
        out[5] = attr + cap;
        out[6] = out[4] + 8;
        out[7] = out[5] + 1;
        out[8] = out[4] + 16;
        out[9] = out[5] + 2;
        out[10] = out[4] + 24;
        out[11] = out[5] + 3;
        out[12] = out[4] + 2048;
        out[13] = out[5] + 16;
        out[14] = out[12] + 8;
        out[15] = out[13] + 1;
        out[16] = out[12] + 16;
        out[17] = out[13] + 2;
        out[18] = out[12] + 24;
        out[19] = out[13] + 3;
    } else {
        big(95, x - 44, FLOOR - 32, pose ? 1 : 9, pal, 0);
        big(96, x - 12, FLOOR - 32, pose ? 2 : 10, pal, 0);
#ifdef HAS_TRAFFIC_LAYER
        oamMemory[95 * 4 + 3] &= ~0x10;
        oamMemory[96 * 4 + 3] &= ~0x10;
#endif
        cap_row(97, x - 12, FLOOR - 48, cap, attr, 0);
        cap_row(101, x - 12, FLOOR - 40, cap + 16, attr, 0);
    }
    if (wall_cd <= 36 && (wall_cd & 4))
        sprite(105, x - 28, WALL_LANE - 4, ICON + 19, 4, 0);
}
