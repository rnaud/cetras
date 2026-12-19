/* Sweeper finale. X values below are screen pixels while camera is locked.
 * Six large objects replace two civilians, two car halves and a guard plus
 * one extra object. Their tile slots are distinct from player cache cells. */
#define ARENA (DISTANCE - 256)
#define ENTER 1
#define BELL 2
#define RUSH 3
#define STALL 4
#define BACK 5
#define WRECK 6
#define RETRY 7
#define DONE 8
#define SIXTH (GUARD_TOP + 4)
u16 boss, life, clock_b, gleam, hit_wait, drop, target, contacts, last_hit;
u16 skin, part, prompt, shown_life, warning;
s16 bx;
const u16 cells[] = {384, 392, 396, 448, 456, 460};

static void swap_pose(u8 *src, u16 dest);
static void costume(u16 n) {
    skin = n;
    part = 0;
}

#ifdef HAS_CONVOY
/* Arena profiles follow the order of the district data, independently of stage order. */
#define RAILCAR 1
#define TANK 2
#define AIRSHIP 3
#define LOCOMOTIVE 4
#define PUMP 5
#define WALKER 6
u16 cycle_b, height_b;
#endif
#ifdef HAS_COMPONENT
u16 component_life, component_hits, component_player, component_bonus;
u16 component_flash, component_dirty, stun;
#endif
#ifdef HAS_ASSAULT
#include "assault.h"
#ifdef HAS_SEQUENCE
#include "sequence.h"
#endif
#endif

static void start_boss(void) {
#ifdef HAS_COMPONENT
    component_life = COMPONENT_HP ? COMPONENT_HP + (level << 1) : 0;
    component_hits = component_player = component_flash = component_dirty = stun = 0;
    /* The bonus stays on the scorecard after a retry and pays only once. */
    rise[0] = rise[1] = 0;
#endif
    if (boss == RETRY) {
#ifdef HAS_COMBAT_OVERHAUL
        hearts = active == 2 ? 5 : 3;
#else
        hearts = 3;
#endif
        spawn(&players[0], ARENA + 54);
        spawn(&players[1], ARENA + 90);
    }
#ifdef HAS_CONVOY
    cycle_b = height_b = 0;
#endif
#ifdef HAS_ASSAULT
    reset_attack();
#ifdef HAS_SEQUENCE
    seq_action = seq_index = seq_period = 0;
#endif
    if (ATTACK_KIND == DIVE)
        height_b = 44;
#endif
    boss = ENTER;
    life = BOSS_HP;
    clock_b = gleam = hit_wait = drop = target = contacts = last_hit = 0;
    shown_life = prompt = 0xffff;
    bx = 256;
    guard = -1;
    immunity = flash = 0;
    car = -96;
    shots[0].speed = shots[1].speed = shots[2].speed = 0;
#ifdef HAS_COMBAT_OVERHAUL
    ov_component_broken = 0;
    ov_shots[0].speed = ov_shots[1].speed = ov_shots[2].speed = ov_shots[3].speed = 0;
    ov_fire_cd[0] = ov_fire_cd[1] = 0;
#endif
#ifdef HAS_VEHICLE
    /* A driver keeps camera <= axle - 32. The parking limit guarantees
     * everyone has already left the car when the arena locks. */
    nearby = 0;
#endif
    costume(0);
    note(1800, 110);
}

/* One damage event per brush pass even with both feet in contact.
 * A drop commits to one position for its whole arc. */
static void hazard(void) {
    u16 i;
    s16 x;
    if (immunity)
        return;
    for (i = 0; i < active; i++) {
#ifdef HAS_CONVOY
        if (boss == RUSH && FIGHT == AIRSHIP) {
            if (players[i].y20 > (FLOOR - 20) * 20)
                continue;
        } else
#endif
        if (players[i].y20 <= (FLOOR - 17) * 20)
            continue;
        x = players[i].x - ARENA;
        if (boss == RUSH) {
            if (x < bx + 4)
                continue;
        } else if (drop < 34 || x < target - 13 || x > target + 13)
            continue;
#ifdef HAS_ASSAULT
        if (ATTACK_KIND) {
            hit_in_arena(i);
            return;
        }
#endif
        struck = i;
        immunity = 78;
        note(440, 108);
        if (!--hearts) {
            boss = RETRY;
            gleam = drop = 0;
            shots[0].speed = shots[1].speed = 0;
        }
        return;
    }
}

static void arena_actor(u16 i) {
    Actor *p = &players[i];
    Shot *s = &shots[i];
    u16 damage;
#ifdef HAS_COMPONENT
    if (p->action_ticks)
        p->action_ticks--;
#endif
    move_actor(p, pad_keys[i]);
#ifdef HAS_ASSAULT
    if (ATTACK_KIND == DIVE || ATTACK_KIND == SURGE
#ifdef HAS_SEQUENCE
        || (ATTACK_KIND == SEQUENCE && seq_action != SEQ_RAM && seq_action != SEQ_PUSH)
#endif
    ) {
        if (depth >= 10 && p->grounded && !(ticks & 1))
            p->x--;
        if (p->x > ARENA + bx - 18)
            p->x = ARENA + bx - 18;
    } else {
#endif
    /* The active brush sweeps under a jumping player. On recoil
     * leave standing room for both characters in front of the cab. */
    if (boss == RUSH
#ifdef HAS_CONVOY
        && FIGHT != AIRSHIP
#endif
        && p->x > ARENA + bx + 12)
        p->x = ARENA + bx + 12;
    if ((boss == STALL || boss == BACK) && p->x > ARENA + bx - 20)
        p->x = ARENA + bx - 20;
#ifdef HAS_ASSAULT
    }
#endif
    if (p->x < ARENA + 28)
        p->x = ARENA + 28;
    if (p->x > ARENA + 130)
        p->x = ARENA + 130;
    if (boss == WRECK || boss == ENTER)
        return;
#ifdef HAS_COMBAT_OVERHAUL
    {
        u16 si;
        if (ov_fire_cd[i])
            ov_fire_cd[i]--;
        if (!ov_fire_cd[i] && (p->held & KEY_Y)) {
            Shot *slot = 0;
            u16 idx = 0;
            if (!shots[i].speed) { slot = &shots[i]; idx = 0; }
            else if (!ov_shots[i << 1].speed) { slot = &ov_shots[i << 1]; idx = 1; }
            else if (!ov_shots[(i << 1) + 1].speed) { slot = &ov_shots[(i << 1) + 1]; idx = 2; }
            if (slot) {
                s16 sy = p->y20 / 20 - ((p->grounded && (p->held & KEY_DOWN)) ? 11 : 18);
                s16 rs = 0;
                u16 pwr = 1;
                s16 spd = 6;
                u16 cd = 7;
#ifdef CREWPAL_SIZE
                if (crew_pick[i] == 0) cd = 6;
#endif
                if (ammo[i]) {
                    ammo[i]--;
                    spd = 8;
                    cd = 5;
                    pwr = 2;
                    ov_sfx(7, SFX_ZAP, 0x1500, 76, p->x - ARENA);
                } else if (spread[i]) {
                    spread[i]--;
                    spd = 7;
                    cd = 14;
                    pwr = 3;
                    add_shake(3, 1);
                    ov_sfx(6, SFX_BOOM, 0x1100, 102, p->x - ARENA);
                } else {
                    ov_sfx(7, SFX_ZAP, 0x1280, 70, p->x - ARENA);
                }
                if (p->held & KEY_UP) {
                    rs = (FIGHT == AIRSHIP) ? 4 : 3;
                    p->angled = 1;
                    p->action_ticks = 10;
                } else {
                    p->angled = 0;
                    p->action_ticks = 8;
                }
                slot->x = p->x;
                slot->y = sy;
                slot->speed = p->face ? -spd : spd;
                if (idx == 0) {
                    rise[i] = rs;
                    ov_main_pwr[i] = pwr;
                } else {
                    u16 oi = (i << 1) + (idx - 1);
                    ov_rise[oi] = rs;
                    ov_power[oi] = pwr;
                }
                ov_fire_cd[i] = cd;
            }
        }
        for (si = 0; si < 3; si++) {
            s16 rs;
            u16 pwr;
            if (si == 0) {
                s = &shots[i];
                rs = rise[i];
                pwr = ov_main_pwr[i] ? ov_main_pwr[i] : 1;
            } else {
                u16 oi = (i << 1) + (si - 1);
                s = &ov_shots[oi];
                rs = ov_rise[oi];
                pwr = ov_power[oi] ? ov_power[oi] : 1;
            }
            if (!s->speed)
                continue;
            s->x += s->speed;
            if (rs && s->y > FLOOR - height_b - 46)
                s->y -= rs;
            if (s->x < ARENA || s->x >= DISTANCE || s->y < 8) {
                s->speed = 0;
                continue;
            }
#ifdef HAS_ASSAULT
            if ((ATTACK_KIND == DIVE
#ifdef HAS_SEQUENCE
                 || (ATTACK_KIND == SEQUENCE && seq_action == SEQ_TROOPS)
#endif
                ) && intercept_trooper(s))
                continue;
#endif
            if (s->x >= ARENA + bx + 14 && s->x < ARENA + bx + 90 &&
                s->y <= FLOOR - height_b && s->y > FLOOR - height_b - 56) {
                s->speed = 0;
                if (hit_wait)
                    continue;
                hit_wait = 4;
                gleam = 2;
                contacts++;
                last_hit = i + 1;
#ifdef HAS_COMPONENT
                if (component_life && s->x < ARENA + bx + 28 &&
                    s->y >= FLOOR - height_b - 52 && s->y < FLOOR - height_b - 32) {
                    component_hits++;
                    component_player = last_hit;
                    component_flash = 9;
                    damage = pwr;
                    if (rockets[i]) {
                        rockets[i]--;
                        damage += 3;
                    }
                    if (component_life > damage) {
                        component_life -= damage;
                        ov_sfx(7, SFX_CLANG, 0x1600, 88, bx + 16);
                        note(3650, 85);
                    } else {
                        component_life = drop = 0;
                        component_dirty = 1;
                        ov_component_broken = 1;
                        stun = COMPONENT_STUN;
#ifdef HAS_ASSAULT
                        if (ATTACK_KIND)
                            clear_attack();
#endif
                        if (!component_bonus) {
                            component_bonus = 500;
                            bonus += 500;
                        }
#ifdef HAS_SEQUENCE
                        if (ATTACK_KIND == SEQUENCE) {
                            height_b = 0;
                            boss = STALL;
                            clock_b = 0;
                            costume(2);
                        } else
#endif
                        if (boss == RUSH
#ifdef HAS_ASSAULT
                            && ATTACK_KIND != DIVE && ATTACK_KIND != SURGE
#endif
                        ) {
                            boss = STALL;
                            clock_b = 0;
                            costume(2);
                        }
                        add_shake(14, 3);
                        add_hitstop(3);
                        ov_sfx(6, SFX_ROAR, 0x0D00, 124, bx + 20);
                        note(290, 120);
                    }
                    continue;
                }
#endif
                damage = (boss == STALL ? 2 : 1) + ov_component_broken + (pwr > 1 ? pwr - 1 : 0);
                if (FIGHT == TANK && boss == STALL)
                    damage += 3;
                if (FIGHT == WALKER && life < BOSS_HP / 3)
                    damage++;
#ifdef HAS_COMPONENT
                if (stun && damage < 3)
                    damage = 3;
#endif
                if (rockets[i]) {
                    damage += 3;
                    rockets[i]--;
                }
                if (life <= damage) {
#ifdef HAS_ASSAULT
                    clear_attack();
                    height_b = 0;
#endif
#ifdef HAS_COMPONENT
                    component_life = stun = component_flash = 0;
                    component_dirty = 1;
#endif
                    life = 0;
                    boss = WRECK;
                    clock_b = drop = 0;
                    shots[0].speed = shots[1].speed = 0;
                    ov_shots[0].speed = ov_shots[1].speed = ov_shots[2].speed = ov_shots[3].speed = 0;
                    add_shake(24, 3);
                    add_hitstop(3);
                    ov_sfx(6, SFX_BOOM, 0x0800, 127, bx + 32);
                    note(320, 117);
                    return;
                } else {
                    life -= damage;
                    ov_sfx(7, SFX_CLANG, damage >= 3 ? 0x1400 : 0x1100, 86, bx + 24);
                    note(damage >= 2 ? 2700 : 1250, 68);
#ifdef HAS_ASSAULT
                    if (ATTACK_KIND == DIVE || ATTACK_KIND == SURGE)
                        engage_phase();
#endif
                }
            }
        }
    }
    return;
#endif
    if (!s->speed && (p->held & KEY_Y)) {
        s->x = p->x;
        s->y = p->y20 / 20 - 18;
#ifdef HAS_CONVOY
        if (FIGHT == AIRSHIP && (p->held & KEY_UP))
#ifdef HAS_ASSAULT
            s->y -= ATTACK_KIND == DIVE ? height_b : 28;
#else
            s->y -= 28;
#endif
#endif
#ifdef HAS_COMPONENT
        /* Hold the launch angle until the round reaches the high lane. */
        rise[i] = component_life && (p->held & KEY_UP) ? 3 : 0;
        if (rise[i]) {
            p->angled = 1;
            p->action_ticks = 10;
        }
#endif
        s->speed = p->face ? -6 : 6;
    }
    if (!s->speed)
        return;
    s->x += s->speed;
#ifdef HAS_COMPONENT
    if (rise[i] && s->y > FLOOR - height_b - 42)
        s->y -= 3;
#endif
    if (s->x < ARENA || s->x >= DISTANCE)
        s->speed = 0;
#ifdef HAS_ASSAULT
    else if ((ATTACK_KIND == DIVE
#ifdef HAS_SEQUENCE
              || (ATTACK_KIND == SEQUENCE && seq_action == SEQ_TROOPS)
#endif
             ) && intercept_trooper(s))
        return;
#endif
    else if (s->x >= ARENA + bx + 14 && s->x < ARENA + bx + 90 &&
#ifdef HAS_CONVOY
             s->y <= FLOOR - height_b && s->y > FLOOR - height_b - 56
#else
             s->y > FLOOR - 56
#endif
    ) {
        s->speed = 0;
        if (hit_wait)
            return;
        hit_wait = 10;
        gleam = 2;
        contacts++;
        last_hit = i + 1;
#ifdef HAS_COMPONENT
        /* The upper-left cell is centred at (16,22) in a 96x64 pose.
         * Intercept before the hull, including shots fired during a jump. */
        if (component_life && s->x < ARENA + bx + 28 &&
            s->y >= FLOOR - height_b - 52 && s->y < FLOOR - height_b - 32) {
            component_hits++;
            component_player = last_hit;
            component_flash = 9;
            damage = 1;
            if (rockets[i]) {
                rockets[i]--;
                damage += 3;
            }
            if (component_life > damage) {
                component_life -= damage;
                note(3650, 85);
            } else {
                component_life = drop = 0;
                component_dirty = 1;
                stun = COMPONENT_STUN;
#ifdef HAS_ASSAULT
                if (ATTACK_KIND)
                    clear_attack();
#endif
                if (!component_bonus) {
                    component_bonus = 500;
                    bonus += 500;
                }
                /* Cancel a charge so it cannot resume on top of a player. */
#ifdef HAS_SEQUENCE
                if (ATTACK_KIND == SEQUENCE) {
                    height_b = 0;
                    boss = STALL;
                    clock_b = 0;
                    costume(2);
                } else
#endif
                if (boss == RUSH
#ifdef HAS_ASSAULT
                    && ATTACK_KIND != DIVE && ATTACK_KIND != SURGE
#endif
                ) {
                    boss = STALL;
                    clock_b = 0;
                    costume(2);
                }
                note(290, 120);
            }
            return;
        }
#endif
        damage = boss == STALL ? 2 : 1;
#ifdef HAS_CONVOY
        if (FIGHT == TANK && boss == STALL)
            damage = 5;
        if (FIGHT == PUMP && drop
#ifdef HAS_ASSAULT
            && !ATTACK_KIND
#endif
        )
            damage += 2;
        if (FIGHT == WALKER && life < BOSS_HP / 3)
            damage++;
#ifdef HAS_COMPONENT
        if (stun && damage < 2)
            damage = 2;
#endif
        if (rockets[i]) {
            damage += 3;
            rockets[i]--;
        }
#endif
        if (life <= damage) {
#ifdef HAS_ASSAULT
            clear_attack();
            height_b = 0;
#endif
#ifdef HAS_COMPONENT
            component_life = stun = component_flash = 0;
            component_dirty = 1;
#endif
            life = 0;
            boss = WRECK;
            clock_b = drop = 0;
            shots[0].speed = shots[1].speed = 0;
            note(320, 117);
        } else {
            life -= damage;
            note(damage == 2 ? 2700 : 1250, 68);
#ifdef HAS_ASSAULT
            if (ATTACK_KIND == DIVE || ATTACK_KIND == SURGE)
                engage_phase();
#endif
        }
    }
}

static void boss_step(void) {
    if (boss == RETRY)
        return;
    if (immunity)
        immunity--;
    if (gleam)
        gleam--;
    if (hit_wait)
        hit_wait--;
    ticks++;
#ifdef HAS_COMPONENT
    if (component_flash)
        component_flash--;
    if (stun) {
        arena_actor(0);
        if (active == 2)
            arena_actor(1);
        if (stun)
            stun--;
#ifdef HAS_SEQUENCE
        if (!stun && ATTACK_KIND == SEQUENCE && boss < WRECK)
            sequence_begin();
#endif
        return;
    }
#endif
    clock_b++;
#ifdef HAS_ASSAULT
#ifdef HAS_SEQUENCE
    if (ATTACK_KIND == SEQUENCE && boss >= BELL && boss <= BACK) {
        sequence_step();
        arena_actor(0);
        if (active == 2)
            arena_actor(1);
        if (seq_action == SEQ_TROOPS)
            check_volley();
        else
            sequence_contact();
        if (drop)
            hazard();
        return;
    }
#endif
    if (ATTACK_KIND && boss >= BELL && boss <= BACK) {
#ifdef HAS_CHARGE
        if (ATTACK_KIND == CHARGE)
            charge_step();
        else
#endif
            assault_step();
        arena_actor(0);
        if (active == 2)
            arena_actor(1);
        check_volley();
#ifdef HAS_CHARGE
        if (ATTACK_KIND == CHARGE && boss == RUSH)
            charge_contact();
#endif
        if (drop)
            hazard();
        return;
    }
#endif
#ifdef HAS_CONVOY
    if (FIGHT == AIRSHIP
#ifdef HAS_ASSAULT
        && !ATTACK_KIND
#endif
    )
        height_b = boss == STALL || boss == WRECK ? 8 : 26 + ((ticks >> 2) & 7);
    if (boss == BACK && clock_b == 1)
        cycle_b++;
    if (boss == BELL && clock_b == 2 && ((FIGHT == RAILCAR && (cycle_b & 1)) ||
        FIGHT == LOCOMOTIVE || (FIGHT == WALKER && life * 2 < BOSS_HP)))
        clock_b = 19;
#endif
    if (boss == ENTER) {
        if (part == 6)
            bx -= 2;
        if (bx == 160) {
#ifdef HAS_SEQUENCE
            if (ATTACK_KIND == SEQUENCE)
                sequence_begin();
#endif
#ifdef HAS_CHARGE
            if (ATTACK_KIND == CHARGE)
                charge_begin(0);
#endif
            boss = BELL;
            clock_b = 0;
        }
    } else if (boss == BELL) {
        if (clock_b == 1 || clock_b == 24)
            note(5300, 110);
        if (clock_b == BOSS_BELL) {
            boss = RUSH;
            clock_b = 0;
            costume(1);
            note(355, 105);
        }
    } else if (boss == RUSH && clock_b == BOSS_RUSH) {
        boss = STALL;
        clock_b = 0;
        costume(life * 2 < BOSS_HP ? 2 : 0);
        note(620, 110);
    } else if (boss == STALL) {
        if (bx < 70)
            bx += 6;
        if (clock_b == BOSS_STALL) {
            boss = BACK;
            clock_b = 0;
        }
    } else if (boss == BACK) {
        if (bx < 160)
            bx += 2;
        if (
#ifdef HAS_CONVOY
            (clock_b == 34 && (life * 2 < BOSS_HP || FIGHT == TANK || FIGHT == AIRSHIP ||
                                FIGHT == PUMP || FIGHT == WALKER)) ||
            (FIGHT == PUMP && clock_b == 72 && life * 2 < BOSS_HP)
        ) {
            target = players[active == 2 && (cycle_b & 1)].x - ARENA;
#else
            clock_b == 34 && life * 2 < BOSS_HP) {
            target = players[0].x - ARENA;
#endif
            drop = 1;
            note(4110, 92);
        } else if (drop && ++drop > 36)
            drop = 0;
        if (clock_b == BOSS_REVERSE) {
            drop = 0;
            boss = BELL;
            clock_b = 0;
        }
    } else if (boss == WRECK) {
        if (clock_b == 28) {
            costume(3);
            note(640, 100);
        }
        if (clock_b == 108)
            costume(4);
        if (clock_b >= 116 && part == 6) {
            boss = DONE;
            return;
        }
    }
    if (boss == RUSH)
        bx = rush_path[clock_b];
    arena_actor(0);
    if (active == 2)
        arena_actor(1);
    if (boss == RUSH || drop)
        hazard();
#ifndef HAS_SCORE
    if (!(ticks & 15) && !gleam && !immunity && clock_b > 1 && clock_b != 24 && clock_b != 34)
        note(score[(ticks >> 4) & (NOTES - 1)], 42);
#endif
}

/* One 512-byte cell per VBlank. Defer when both hero poses change.
 * Slots 24,26,27,28,30,31 are restored before Start can reset the street. */
static void commit_boss(void) {
#ifdef HAS_COMPONENT
    u16 cell;
#endif
    if (telemetry[30] >= 1024)
        return;
#ifdef HAS_COMPONENT
    if (component_dirty && part && skin < 3) {
        swap_pose(ct_machine + ((skin * 6) << 9), ACTORS_ADDR + (384 << 4));
        component_dirty = 0;
    } else
#endif
    if (part < 6) {
        if (!part) {
            if (skin == 0)
                dmaCopyCGram(ct_machinepal, 160, 32);
            if (skin == 4)
                dmaCopyCGram(ct_colors + 320, 160, 32);
        }
#ifdef HAS_COMPONENT
        cell = skin * 6 + part;
        if (!part) {
            component_dirty = 0;
            if (component_life && skin < 3)
                cell = 30 + skin;
        }
        swap_pose(ct_machine + (cell << 9), ACTORS_ADDR + (cells[part] << 4));
#else
        swap_pose(ct_machine + ((skin * 6 + part) << 9), ACTORS_ADDR + (cells[part] << 4));
#endif
        part++;
    }
    if (prompt != warning) {
        prompt = warning;
        dmaCopyVram(ct_warnings + prompt * 24, HUDMAP_ADDR + 130, 24);
    }
    if (boss == DONE) {
        if (shown_life != 0xffff)
            dmaCopyVram(ct_hudmap + 288, HUDMAP_ADDR + 144, 32);
        shown_life = 0xffff;
    } else if (shown_life != life) {
        shown_life = life;
        dmaCopyVram(ct_life + (life << 5), HUDMAP_ADDR + 144, 32);
    }
}

static void draw_boss(void) {
    s16 y = FLOOR - 64, x = bx;
#ifdef HAS_SEQUENCE
    s16 shell_x;
#endif
    u16 pal = 2;
#ifdef HAS_CONVOY
    y -= height_b;
#endif
    /* Small local recoil keeps the outline readable under sustained hits. */
    if (gleam)
        x += 2;
    warning = boss - 1;
    if (boss == BELL && clock_b >= BOSS_BELL - 16)
        warning = 2;
    if (boss == RETRY)
        warning = 7;
    if (drop)
        warning = 5;
#ifdef HAS_COMPONENT
    if (boss == BELL && warning == 1 && component_life)
        warning = 8;
    if (component_flash && !drop && (boss == STALL || boss == BACK || warning == 8))
        warning = 9;
    if (stun)
        warning = 10;
#endif
    if (boss == WRECK) {
        warning = 6;
        if (clock_b < 28 && (clock_b & 2))
            x += 3;
    }
    if (boss == DONE || skin == 4 || (boss == ENTER && part < 6))
        y = 224;
#ifdef HAS_ASSAULT
#ifdef HAS_SEQUENCE
    if (ATTACK_KIND == SEQUENCE)
        draw_sequence();
    else
#endif
#ifdef HAS_CHARGE
    if (ATTACK_KIND == CHARGE)
        draw_charge();
    else
#endif
    if (ATTACK_KIND)
        draw_assault();
#endif
    big(CIVILIAN, x, y, 24, pal, 0);
    big(CIVILIAN + 1, x + 32, y, 26, pal, 0);
    big(CAR_OAM, x + 64, y, 27, pal, 0);
    y += 32;
    if (y > 224)
        y = 224;
    big(CAR_OAM + 1, x, y, 28, pal, 0);
    big(27, x + 32, y, 30, pal, 0);
    big(SIXTH, x + 64, y, 31, pal, 0);
    y = 224;
    if (boss == BELL && (clock_b & 4))
        y = FLOOR - 18;
    if (boss == RUSH)
        y = FLOOR - 9;
#ifdef HAS_ASSAULT
    if ((ATTACK_KIND == DIVE || ATTACK_KIND == SURGE) && y != 224)
        y = FLOOR - (ATTACK_KIND == DIVE ? 40 : 16);
#endif
    if (boss == WRECK && clock_b < 70)
        y = FLOOR - 22 - (clock_b & 31);
#ifdef HAS_SEQUENCE
    if (ATTACK_KIND == SEQUENCE && (boss == RUSH || boss == BELL)) {
        if (seq_action == SEQ_STOMP)
            y = FLOOR - height_b - 12;
        else if (y != 224 && (seq_action == SEQ_BURST || seq_action == SEQ_PULSE))
            y = FLOOR - 40;
        else if (y != 224 && (seq_action == SEQ_VENT || seq_action == SEQ_SHELL))
            y = FLOOR - 54;
    }
#endif
    sprite(25, x + 9, y, ICON + 19, 4, 0);
    sprite(35, target - 4, drop ? FLOOR - 6 : 224, ICON + 2, 4, 0);
    y = drop ? FLOOR - 8 - drop_height[drop] : 224;
#ifdef HAS_SEQUENCE
    if (ATTACK_KIND == SEQUENCE && drop && drop < 33) {
        /* The reticle stays locked while the shell crosses the arena. */
        shell_x = target + (((bx - (s16)target) * (33 - (s16)drop)) >> 5);
        y -= 33 - drop;
    } else
        shell_x = target;
    sprite(36, shell_x - 4, y, ICON + 18, 4, 0);
#else
    sprite(36, target - 4, y, ICON + 18, 4, 0);
#endif
#ifdef HAS_COMPONENT
    if (component_flash)
        sprite(37, x + 12, FLOOR - height_b - 46, ICON + 19, 4, 0);
    else
#endif
        sprite(37, x + 22, gleam ? FLOOR - 30 : 224, ICON + 19, 4, 0);
}
