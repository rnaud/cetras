/* Scene v1. Positions are world-space sprite centres. A phase owns
 * its last movement, collision and display tick before the next starts.
 * Effect codes: 0 none, 1 hurt, 2 take, 3 use, 4 trigger, 5 use_trigger,
 * 6 stomp (defeatable enemy), 7 heal. */
#ifndef SCENE_REQUIRE
#define SCENE_REQUIRE 0
#endif
#ifndef SCENE_IMMUNITY
#define SCENE_IMMUNITY 75
#endif
#ifndef SCENE_DAMAGE
#define SCENE_DAMAGE 1
#endif
#ifndef SCENE_BOUNCE
#define SCENE_BOUNCE 48
#endif

#if !defined(HAS_SCENE_WORLD) && !defined(HAS_SCENE_SHMUP) && !defined(HAS_SCENE_RUNGUN) && !defined(HAS_SCENE_TOPDOWN) && !defined(HAS_SCENE_KART) && !defined(HAS_SCENE_FIGHTER) && !defined(HAS_SCENE_PLATFORMER) && !defined(HAS_SCENE_RPG)
static void scene_reset(void) {
    u16 i;
    hearts = SCENE_HEARTS;
    scene_live = scene_events = scene_taken = scene_actor = scene_player = 0;
#if defined(SCENE_CAM_MODE) && SCENE_CAM_MODE == 2 && defined(SCENE_CAM_LOCK)
    camera = SCENE_CAM_LOCK;
#elif defined(SCENE_CAM_MIN)
    camera = SCENE_CAM_MIN;
#endif
    for (i = 0; i < SCENE_COUNT; i++) {
        scene_x[i] = sc_origin_x[i];
        scene_y[i] = sc_origin_y[i];
        scene_phase[i] = sc_start[i];
        scene_left[i] = sc_ticks[sc_start[i]];
    }
}

static u16 scene_contact(u16 i, Actor *p) {
    s16 d;
    d = p->x - scene_x[i];
    if (d < -sc_width[i] || d > sc_width[i])
        return 0;
    d = p->y20 - (scene_y[i] + 16) * 20;
    return d >= -(sc_height[i] * 20) && d <= sc_height[i] * 20;
}
#endif

#if !defined(HAS_SCENE_SHMUP) && !defined(HAS_SCENE_RUNGUN) && !defined(HAS_SCENE_TOPDOWN) && !defined(HAS_SCENE_KART) && !defined(HAS_SCENE_FIGHTER) && !defined(HAS_SCENE_PLATFORMER) && !defined(HAS_SCENE_RPG)
static void scene_hurt(u16 who) {
    struck = who - 1;
    immunity = SCENE_IMMUNITY;
    hearts = hearts > SCENE_DAMAGE ? hearts - SCENE_DAMAGE : 0;
    note(750, 94);
}
#endif

#if !defined(HAS_SCENE_WORLD) && !defined(HAS_SCENE_SHMUP) && !defined(HAS_SCENE_RUNGUN) && !defined(HAS_SCENE_TOPDOWN) && !defined(HAS_SCENE_KART) && !defined(HAS_SCENE_FIGHTER) && !defined(HAS_SCENE_PLATFORMER) && !defined(HAS_SCENE_RPG)
static void scene_step(s16 leader) {
    u16 i, bit, before, phase, effect, mask, who;
    Actor *p;
    before = scene_events;
    scene_live = 0;
    if (immunity)
        immunity--;
    /* Snapshot dependencies so order cannot trigger a chain in one tick.
     * Ties between players go to P1. One use press operates one item. */
    bit = 1;
    for (i = 0; i < SCENE_COUNT; i++, bit <<= 1) {
        if ((before & bit) || (before & sc_requires[i]) != sc_requires[i]
#ifdef SCENE_UNTIL
            || (before & sc_until[i])
#endif
        )
            continue;
        scene_live |= bit;
        phase = scene_phase[i];
        if (!scene_left[i]) {
            phase = sc_next[phase];
            scene_phase[i] = phase;
            scene_left[i] = sc_ticks[phase];
        }
        scene_left[i]--;
        scene_x[i] += sc_dx[phase];
        scene_y[i] += sc_dy[phase];
        effect = sc_effect[phase];
        if (!effect || (effect == 1 && immunity))
            continue;
        mask = sc_layer[i];
        if (effect == 3 || effect == 5)
            mask &= scene_use;
        if ((mask & 1) && scene_contact(i, &players[0]))
            who = 1;
        else if (active == 2 && (mask & 2) && scene_contact(i, &players[1]))
            who = 2;
        else
            continue;
        p = &players[who - 1];
        if (effect == 6) {
            if (!p->grounded && p->velocity > 0 && p->y20 <= (scene_y[i] + 14) * 20) {
                scene_actor = i + 1;
                scene_player = who;
                p->velocity = -SCENE_BOUNCE;
                scene_events |= bit;
                scene_live ^= bit;
#ifdef SCENE_COUNTS
                if (sc_counts[i])
                    scene_taken++;
#endif
                note(2600, 90);
            } else if (!immunity) {
                scene_actor = i + 1;
                scene_player = who;
                scene_hurt(who);
                if (!hearts)
                    return;
            }
            continue;
        }
        scene_actor = i + 1;
        scene_player = who;
        if (effect == 1) {
            scene_hurt(who);
            if (!hearts)
                return;
        } else if (effect == 4 || effect == 5) {
            if (effect == 5)
                scene_use &= ~who;
            scene_events |= bit;
            scene_live ^= bit;
            note(3800, 80);
        } else if (effect == 7) {
            if (hearts < SCENE_HEARTS)
                hearts++;
            scene_events |= bit;
            scene_live ^= bit;
            note(4800, 88);
        } else {
            if (effect == 3)
                scene_use &= ~who;
            scene_events |= bit;
            scene_live ^= bit;
            scene_taken++;
            note(3000 + (scene_taken << 8), 84);
        }
    }
    if (scene_taken >= SCENE_GOAL && (scene_events & SCENE_REQUIRE) == SCENE_REQUIRE &&
        (!SCENE_EXIT || leader >= DISTANCE - 20)) {
        grade = hearts == SCENE_HEARTS ? 3 : 2;
        result_dirty = clear = 1;
        hud = CLEARMAP_ADDR;
        note(6144, 100);
    }
}

static void scene_draw(void) {
    u16 i, bit, phase, index, hide, pal;
    hide = title || clear;
    bit = 1;
    index = 72;
    for (i = 0; i < SCENE_COUNT; i++, bit <<= 1) {
        phase = scene_phase[i];
#ifdef SCENE_PALETTES
        pal = sc_pal[phase];
#else
        pal = 2;
#endif
        big(10 + i, scene_x[i] - camera - 16,
            !hide && (scene_live & bit) ? scene_y[i] - 16 : 224,
            sc_slot[phase], pal, sc_dx[phase] < 0);
        telemetry[index++] = scene_x[i];
        telemetry[index++] = scene_y[i];
        telemetry[index++] = phase - sc_start[i] + 1;
    }
    for (i = 0; i < 3; i++)
        sprite(20 + i, 180 + i * 10, !hide && i < hearts ? 9 : 224, ICON + 16, 4, 0);
    for (i = 0; i < SCENE_GOAL; i++)
        sprite(23 + i, 180 + i * (SCENE_GOAL > 6 ? 7 : 10), hide ? 224 : 19, ICON + 1,
               i < scene_taken ? 4 : 5, 0);
    telemetry[66] = scene_events;
    telemetry[67] = scene_live;
    telemetry[68] = scene_taken;
    telemetry[69] = scene_actor;
    telemetry[70] = scene_player;
    telemetry[71] = !hearts;
}
#endif
