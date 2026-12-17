/* Two district patterns share the same pressure, attack, vent and reset clock.
 * Coordinates are relative to the locked arena. Boss states keep their public
 * numbers so the score, checkpoint code and older tools can follow a fight. */
#define DIVE 1
#define SURGE 2
u16 attack_phase, attack_clock, wind, volley_count, surge_ticks, depth;
u16 trooper_y, trooper_hits, trooper_age, arena_hits;
#ifdef HAS_SEQUENCE
#define SEQUENCE 4
s16 volley[6];
#else
s16 volley[2];
#endif
s16 trooper_x, sentry_shot, sentry_speed;

static void clear_attack(void) {
    volley[0] = volley[1] = sentry_shot = trooper_y = trooper_age = 0;
#ifdef HAS_SEQUENCE
    volley[2] = volley[3] = volley[4] = volley[5] = 0;
#endif
    depth = surge_ticks = drop = 0;
}

static void reset_attack(void) {
    clear_attack();
    attack_phase = attack_clock = volley_count = trooper_hits = arena_hits = 0;
    wind = 54;
}

static void engage_phase(void) {
    u16 phase = life * 100 <= BOSS_HP * 32 ? 2 : (life * 100 <= BOSS_HP * 68);
    if (phase <= attack_phase)
        return;
    attack_phase = phase;
    wind = 54 - phase * 6;
    boss = BELL;
    attack_clock = clock_b = 0;
    clear_attack();
    costume(phase == 2 ? 2 : 0);
    if (ATTACK_KIND == DIVE) {
        /* The 40-pixel trooper starts four pixels below the warning row. */
        trooper_y = 84;
        trooper_x = phase == 1 ? 74 : 62;
    } else
        surge_ticks = 130;
    note(4280, 112);
}

static void hit_in_arena(u16 i) {
    if (immunity || boss == RETRY)
        return;
    struck = i;
    arena_hits++;
    immunity = 78;
    note(440, 108);
    if (!--hearts) {
        boss = RETRY;
        clear_attack();
        gleam = component_flash = 0;
        shots[0].speed = shots[1].speed = 0;
    }
}

/* A descending soldier is a live target. It lands, aims once at the
 * lead player, then runs off the left edge. The shot keeps its direction. */
static void reinforce(void) {
    if (trooper_y) {
        trooper_age++;
        if (trooper_age < 72) {
            /* Meet the original trajectory at age 36 and keep its landing beat. */
            trooper_y += trooper_age <= 36 ? 1 : 2;
            if (!(trooper_age & 3))
                trooper_x += attack_phase == 1 ? -1 : 1;
        } else {
            trooper_y = FLOOR;
            if (trooper_age == 90) {
                sentry_shot = trooper_x;
                sentry_speed = players[0].x > ARENA + trooper_x ? 3 : -3;
                note(1220, 80);
            }
            if (trooper_age >= 100) {
                trooper_x -= 2;
                if (trooper_x < -15)
                    trooper_y = 0;
            }
        }
    }
    if (sentry_shot) {
        sentry_shot += sentry_speed;
        if (sentry_shot <= 0 || sentry_shot >= 256)
            sentry_shot = 0;
    }
}

static u16 intercept_trooper(Shot *s) {
    s16 dx = s->x - ARENA - trooper_x;
    if (!trooper_y || dx < -10 || dx > 10 || s->y > trooper_y || s->y < trooper_y - 37)
        return 0;
    trooper_y = s->speed = 0;
    trooper_hits++;
    note(2540, 94);
    return 1;
}

static void assault_step(void) {
    u16 t, i, shot;
    attack_clock++;
    if (attack_clock == 1)
        note(5300, 110);
    if (attack_clock <= wind) {
        /* Recover toward home even if a phase changed during the dive. */
        if (bx < 160)
            bx++;
        if (ATTACK_KIND == DIVE && height_b < 44)
            height_b++;
    } else {
        t = attack_clock - wind;
        if (t == 1) {
            boss = RUSH;
            clock_b = 0;
            costume(life * 100 <= BOSS_HP * 56 ? 2 : 1);
        }
        if (t == 56) {
            boss = STALL;
            clock_b = 0;
            note(1650, 105);
        }
        if (t == 106) {
            boss = BACK;
            clock_b = 0;
        }
        if (ATTACK_KIND == DIVE) {
            if (t <= 50) {
                if (height_b > 8)
                    height_b--;
                if (t <= 26 + attack_phase * 9)
                    bx--;
            } else if (t >= 106) {
                if (height_b < 44)
                    height_b++;
                if (bx < 160)
                    bx++;
            }
        }
        if (t == 1 || (t == 25 && attack_phase)) {
            shot = t == 1 ? 0 : 1;
            volley[shot] = bx + 4;
            volley_count++;
            note(910, 88);
        }
        if (ATTACK_KIND == SURGE && t == 38) {
            surge_ticks = 95;
            target = players[active == 2 && (cycle_b & 1)].x - ARENA;
            drop = 1;
            note(4110, 98);
        } else if (drop && ++drop > 36)
            drop = 0;
        if (t == 150) {
            boss = BELL;
            attack_clock = clock_b = 0;
            cycle_b++;
        }
    }
    if (ATTACK_KIND == DIVE)
        reinforce();
    if (surge_ticks) {
        surge_ticks--;
        if (surge_ticks < 18)
            depth = surge_ticks;
        else if (depth < 18)
            depth++;
    }
    for (i = 0; i < 2; i++) {
        if (volley[i] > 3)
            volley[i] -= 3;
        else
            volley[i] = 0;
    }
}

#ifdef HAS_CHARGE
#include "charge.h"
#endif
static void check_volley(void) {
    u16 i, j;
    s16 x, y, dx;
    if (immunity || stun || boss >= WRECK)
        return;
    for (i = 0; i < active; i++) {
        x = players[i].x - ARENA;
        y = players[i].y20;
        if (ATTACK_KIND == DIVE
#ifdef HAS_SEQUENCE
            || ATTACK_KIND == SEQUENCE
#endif
#ifdef HAS_CHARGE
            || (ATTACK_KIND == CHARGE && follow == HIGH_PAIR)
#endif
        ) {
            if ((players[i].grounded && (players[i].held & KEY_DOWN)) || y <= (FLOOR - 36) * 20)
                continue;
        } else if (y <= (FLOOR - 12) * 20)
            continue;
        for (j = 0; j < 3; j++) {
            dx = j < 2 ? volley[j] : sentry_shot;
            if (!dx)
                continue;
            dx = x - dx;
            if (dx >= -7 && dx <= 7) {
                if (j < 2)
                    volley[j] = 0;
                else
                    sentry_shot = 0;
                hit_in_arena(i);
                return;
            }
        }
    }
}

static void draw_assault(void) {
    s16 y = FLOOR - (ATTACK_KIND == DIVE ? 36 : 12);
    u16 i, walk, flip;
    if (boss < WRECK && !drop && !stun) {
        if (boss == STALL)
            warning = 13;
        if (boss == BACK)
            warning = ATTACK_KIND == DIVE ? 16 : 4;
        if (boss == BELL && attack_clock < wind - 24) {
            if (trooper_y)
                warning = 15;
            else if (surge_ticks)
                warning = 14;
        }
        if ((boss == BELL && attack_clock >= wind - 24) || boss == RUSH)
            warning = ATTACK_KIND == DIVE ? 11 : 12;
    }
    for (i = 0; i < 2; i++)
        sprite(43 + i, volley[i] - 4, volley[i] ? y - 4 : 224, ICON + 18, 4, 0);
    sprite(45, sentry_shot - 4, sentry_shot ? FLOOR - 40 : 224, ICON + 18, 4, 0);
    if (trooper_y) {
        walk = trooper_age < 100 ? 0 : ((trooper_age >> 3) & 3);
        flip = trooper_age >= 100 || players[0].x < ARENA + trooper_x;
        big(47, trooper_x - 16, trooper_y - 32, 17 + walk, 6, flip);
        cap_row(48, trooper_x - 16, trooper_y - 40, 256 + (walk << 4), 0x3c00, flip);
    } else {
        for (i = 47; i <= 51; i++)
            oamMemory[(i << 2) + 1] = 224;
    }
    sprite(46, trooper_x - 4, trooper_y && trooper_age >= 72 && trooper_age < 90 ?
           FLOOR - 49 : 224, ICON + 19, 4, 0);
}
