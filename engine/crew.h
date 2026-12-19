/* The two player slots stay fixed. Rebind their ROM sources only at the title. */
static u16 crew_pick[2], crew_count, crew_last, crew_names, crew_dirty;
static u8 *crew_tops[2], *crew_motion[2], *crew_ext[2];

static void crew_unlocks(void) {
    u16 bits = collected_cards(), n = 0;
    while (bits) {
        n += bits & 1;
        bits >>= 1;
    }
    crew_count = n >= 4 ? 4 : (n >= 2 ? 3 : 2);
}

static void crew_stats(Actor *p, u16 i) {
    p->fraction = 0;
    p->spring = JUMP;
    p->bonus_step = 0;
#ifdef HAS_COMBAT_OVERHAUL
    /* Differentiate Lucien vs Josette from frame 1: Josette has agile higher jump! */
    if (crew_pick[i] == 1)
        p->spring = JUMP + 5;
#endif
    if (crew_pick[i] == 2) {
        p->spring = CREW_JUMP2;
        p->bonus_step = CREW_BONUS2;
    } else if (crew_pick[i] == 3) {
        p->spring = CREW_JUMP3;
        p->bonus_step = CREW_BONUS3;
    }
}

static void crew_bind(u16 i, u16 n) {
    crew_pick[i] = n;
    if (!n) {
        crew_tops[i] = ct_tops0;
        crew_motion[i] = ct_motion0;
        crew_ext[i] = ct_motionext0;
    } else if (n == 1) {
        crew_tops[i] = ct_tops1;
        crew_motion[i] = ct_motion1;
        crew_ext[i] = ct_motionext1;
    } else if (n == 2) {
        crew_tops[i] = ct_tops2;
        crew_motion[i] = ct_motion2;
        crew_ext[i] = ct_motionext2;
    } else {
        crew_tops[i] = ct_tops3;
        crew_motion[i] = ct_motion3;
        crew_ext[i] = ct_motionext3;
    }
    crew_stats(&players[i], i);
    crew_names = crew_dirty = 1;
}

static void crew_input(u16 i, u16 press) {
    u16 n = crew_pick[i];
    if (press & KEY_RIGHT)
        n = n+1 == crew_count ? 0 : n+1;
    else if (press & KEY_LEFT)
        n = n ? n-1 : crew_count-1;
    else
        return;
    crew_bind(i, n);
    note(i ? 4450 : 3960, 76);
}
