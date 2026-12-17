/* Multi-level progression, upgrades, ranged combat and dual-slot journaled SRAM saves. */
#ifdef HAS_SCENE_SAVES
#ifndef PV
#include <snes/sram.h>
#endif
static u8 sc_journal[2][16];
static u16 sc_jslot, sc_saved, sc_saved_level, sc_saved_upgrades;

static u16 sc_valid_save(u8 *p) {
    if (p[0] != 67 || p[1] != 83 || p[2] != 1 || p[3] != SCENE_LEVELS)
        return 0;
    if (p[5] >= SCENE_LEVELS || p[6] > 15)
        return 0;
    return p[14] == sramChecksum(p, 14) && (p[14] ^ p[15]) == 255;
}

static void sc_read_saves(void) {
    u16 i, delta;
    sc_saved = sc_jslot = sc_saved_level = sc_saved_upgrades = 0;
#ifndef PV
    for (i = 0; i < 2; i++) {
        if (sramLoadOffset(sc_journal[i], 16, i << 4) != SRAM_OK || !sc_valid_save(sc_journal[i]))
            continue;
        delta = (sc_journal[i][4] - sc_journal[sc_jslot][4]) & 255;
        if (!sc_saved || (delta && delta < 128))
            sc_jslot = i;
        sc_saved = 1;
    }
    if (sc_saved) {
        sc_saved_level = sc_journal[sc_jslot][5];
        sc_saved_upgrades = sc_journal[sc_jslot][6];
    }
#endif
}

static void sc_write_save(u16 lv, u16 upg, u16 done) {
#ifndef PV
    u16 next = sc_jslot ^ 1, offset = next << 4, i;
    u8 *p = sc_journal[next];
    u8 seq = sc_saved ? (sc_journal[sc_jslot][4] + 1) & 255 : 1;
    for (i = 0; i < 16; i++)
        p[i] = 0;
    p[1] = 83;
    p[2] = 1;
    p[3] = SCENE_LEVELS;
    p[4] = seq;
    p[5] = lv;
    p[6] = upg;
    p[7] = done;
    p[0] = 67;
    p[14] = sramChecksum(p, 14);
    p[15] = p[14] ^ 255;
    if (sramSaveOffset(p + 1, 15, offset + 1) == SRAM_OK &&
        sramSaveOffset(p, 1, offset) == SRAM_OK) {
        sc_jslot = next;
        sc_saved = 1;
        sc_saved_level = lv;
        sc_saved_upgrades = upg;
    }
#endif
}
#endif

static s16 sc_shot_x, sc_shot_y, sc_shot_vx;
static u16 sc_shot_life, sc_shot_owner, sc_hud_dirty;
#ifdef HAS_HUD_FRAME
static u16 sc_gear_shown;
#endif

static void sc_load_level(u16 lv) {
    u16 i, base, cnt;
    scene_level = lv;
    sc_hud_dirty = 1;
    base = sc_lvl_base[lv];
    cnt = sc_lvl_count[lv];
    scene_live = scene_events = scene_taken = scene_actor = scene_player = 0;
    sc_shot_life = 0;
    for (i = 0; i < cnt; i++) {
        scene_x[i] = sc_w_origin_x[base + i];
        scene_y[i] = sc_w_origin_y[base + i];
        scene_phase[i] = sc_w_start[base + i];
        scene_left[i] = sc_w_ticks[sc_w_start[base + i]];
    }
    spawn(&players[0], 40);
    if (active == 2)
        spawn(&players[1], 72);
    camera = 0;
#ifdef HAS_SCENE_FX
    scene_fx_reset();
#endif
}

static void sc_world_reset(void) {
    u16 start_lv = 0;
    scene_upgrades = 0;
    scene_shots_fired = 0;
#ifdef HAS_SCENE_SAVES
    if (sc_saved && ((pad_keys[0] & KEY_X) || (pad_keys[1] & KEY_X))) {
        start_lv = sc_saved_level;
        scene_upgrades = sc_saved_upgrades;
    }
#endif
    hearts = SCENE_HEARTS + ((scene_upgrades & 4) ? 1 : 0);
    sc_load_level(start_lv);
}

static u16 sc_max_hearts(void) {
    return SCENE_HEARTS + ((scene_upgrades & 4) ? 1 : 0);
}

static void sc_world_step(s16 leader) {
    u16 i, bit, before, phase, effect, mask, who, base, cnt, goal, req, dist;
    Actor *p;
    base = sc_lvl_base[scene_level];
    cnt = sc_lvl_count[scene_level];
    goal = sc_lvl_goal[scene_level];
    req = sc_lvl_req[scene_level];
    dist = sc_lvl_dist[scene_level];

    /* Optional ranged combat shot (always enabled or unlocked via "shot" upgrade bit 3). */
    if (!sc_shot_life && scene_use
#ifndef SCENE_COMBAT_ALWAYS
        && (scene_upgrades & 8)
#endif
    ) {
        u16 shooter = (scene_use & 1) ? 0 : 1;
        sc_shot_owner = shooter + 1;
        sc_shot_x = players[shooter].x + (players[shooter].face ? -12 : 12);
        sc_shot_y = (players[shooter].y20 / 20) - 14;
        sc_shot_vx = players[shooter].face ? -5 : 5;
        sc_shot_life = 36;
        scene_shots_fired++;
        note(3400, 74);
    }
    if (sc_shot_life) {
        sc_shot_x += sc_shot_vx;
        sc_shot_life--;
        if (sc_shot_x < 8 || sc_shot_x > dist - 8)
            sc_shot_life = 0;
    }

    before = scene_events;
    scene_live = 0;
    if (immunity)
        immunity--;
    bit = 1;
    for (i = 0; i < cnt; i++, bit <<= 1) {
        u16 idx = base + i;
        if ((before & bit) || (before & sc_w_requires[idx]) != sc_w_requires[idx] ||
            (before & sc_w_until[idx]))
            continue;
        scene_live |= bit;
        phase = scene_phase[i];
        if (!scene_left[i]) {
            phase = sc_w_next[phase];
            scene_phase[i] = phase;
            scene_left[i] = sc_w_ticks[phase];
        }
        scene_left[i]--;
        scene_x[i] += sc_w_dx[phase];
        scene_y[i] += sc_w_dy[phase];
        effect = sc_w_effect[phase];

        /* Projectile hit against defeatable ("stomp") enemies. */
        if (effect == 6 && sc_shot_life) {
            s16 dx = sc_shot_x - scene_x[i];
            s16 dy = sc_shot_y - scene_y[i];
            if (dx >= -sc_w_width[idx] && dx <= sc_w_width[idx] && dy >= -18 && dy <= 18) {
                sc_shot_life = 0;
                scene_actor = i + 1;
                scene_player = sc_shot_owner;
                scene_events |= bit;
                scene_live ^= bit;
                if (sc_w_counts[idx])
                    scene_taken++;
                if (sc_w_grants[idx]) {
                    scene_upgrades |= sc_w_grants[idx];
                    if ((sc_w_grants[idx] & 4) && hearts < sc_max_hearts())
                        hearts++;
                }
                note(2600, 90);
                continue;
            }
        }

        if (!effect || (effect == 1 && immunity))
            continue;
        mask = sc_w_layer[idx];
        if (effect == 3 || effect == 5)
            mask &= scene_use;
        if ((mask & 1) && (players[0].x - scene_x[i] >= -sc_w_width[idx] &&
            players[0].x - scene_x[i] <= sc_w_width[idx] &&
            players[0].y20 - (scene_y[i] + 16) * 20 >= -(sc_w_height[idx] * 20) &&
            players[0].y20 - (scene_y[i] + 16) * 20 <= sc_w_height[idx] * 20))
            who = 1;
        else if (active == 2 && (mask & 2) &&
            (players[1].x - scene_x[i] >= -sc_w_width[idx] &&
             players[1].x - scene_x[i] <= sc_w_width[idx] &&
             players[1].y20 - (scene_y[i] + 16) * 20 >= -(sc_w_height[idx] * 20) &&
             players[1].y20 - (scene_y[i] + 16) * 20 <= sc_w_height[idx] * 20))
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
                if (sc_w_counts[idx])
                    scene_taken++;
                if (sc_w_grants[idx]) {
                    scene_upgrades |= sc_w_grants[idx];
                    if ((sc_w_grants[idx] & 4) && hearts < sc_max_hearts())
                        hearts++;
                }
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
        } else {
            if (effect == 3 || effect == 5)
                scene_use &= ~who;
            scene_events |= bit;
            scene_live ^= bit;
            if (effect == 7) {
                if (hearts < sc_max_hearts())
                    hearts++;
                note(4800, 88);
            } else if (effect == 4 || effect == 5) {
                note(3800, 80);
            } else {
                scene_taken++;
                note(3000 + (scene_taken << 8), 84);
            }
            if (sc_w_grants[idx]) {
                scene_upgrades |= sc_w_grants[idx];
                if ((sc_w_grants[idx] & 4) && hearts < sc_max_hearts())
                    hearts++;
                note(5200, 96);
            }
        }
    }

    if (scene_taken >= goal && (scene_events & req) == req &&
        (!sc_lvl_exit[scene_level] || leader >= dist - 20)) {
        if (scene_level + 1 < SCENE_LEVELS) {
            u16 next_lv = scene_level + 1;
#ifdef HAS_SCENE_SAVES
            sc_write_save(next_lv, scene_upgrades, (1u << next_lv) - 1);
#endif
            note(5600, 98);
            sc_load_level(next_lv);
        } else {
            grade = hearts >= sc_max_hearts() ? 3 : 2;
#ifdef HAS_SCENE_SAVES
            sc_write_save(scene_level, scene_upgrades, (1u << SCENE_LEVELS) - 1);
#endif
            result_dirty = clear = 1;
            hud = CLEARMAP_ADDR;
            note(6144, 100);
        }
    }
}

static void sc_world_draw(void) {
    u16 i, bit, phase, index, hide, base, cnt, goal, maxh;
    hide = title || clear;
    base = sc_lvl_base[scene_level];
    cnt = sc_lvl_count[scene_level];
    goal = sc_lvl_goal[scene_level];
    maxh = sc_max_hearts();
    bit = 1;
    index = 72;
    for (i = 0; i < 10; i++, bit <<= 1) {
        if (i < cnt) {
            phase = scene_phase[i];
            if (!hide && (scene_live & bit)) {
                big(10 + i, scene_x[i] - camera - 16, scene_y[i] - 16,
                    sc_w_slot[phase], sc_w_pal[phase], sc_w_dx[phase] < 0);
            } else {
                oamMemory[((10 + i) << 2) + 1] = 224;
            }
            telemetry[index++] = scene_x[i];
            telemetry[index++] = scene_y[i];
            telemetry[index++] = phase - sc_w_start[base + i] + 1;
        } else {
            oamMemory[((10 + i) << 2) + 1] = 224;
            telemetry[index++] = 0;
            telemetry[index++] = 0;
            telemetry[index++] = 0;
        }
    }
    for (i = 0; i < 4; i++) {
        if (!hide && i < hearts && i < maxh)
#ifdef HAS_HUD_FRAME
            sprite(20 + i, 128 + i * 8, 16, ICON + 16, 4, 0);
#else
            sprite(20 + i, 174 + i * 9, 9, ICON + 16, 4, 0);
#endif
        else
            oamMemory[((20 + i) << 2) + 1] = 224;
    }
    for (i = 0; i < 9; i++) {
        if (!hide && i < goal)
#ifdef HAS_HUD_FRAME
            sprite(24 + i, 216 + i * (goal > 3 ? 6 : 8), 16, ICON + 1,
                   i < scene_taken ? 4 : 5, 0);
#else
            sprite(24 + i, 180 + i * (goal > 6 ? 7 : 10), 19, ICON + 1,
                   i < scene_taken ? 4 : 5, 0);
#endif
        else
            oamMemory[((24 + i) << 2) + 1] = 224;
    }
#ifdef HAS_SCENE_WEAPON
    if (!hide && sc_shot_life) {
        if (sc_shot_vx < 0) {
            sprite(41, sc_shot_x - camera + 4, sc_shot_y - 4, ICON + 17, 2, 1);
            sprite(42, sc_shot_x - camera - 4, sc_shot_y - 4, ICON + 18, 2, 1);
            sprite(43, sc_shot_x - camera - 12, sc_shot_y - 4, ICON + 19, 2, 1);
        } else {
            sprite(41, sc_shot_x - camera - 12, sc_shot_y - 4, ICON + 17, 2, 0);
            sprite(42, sc_shot_x - camera - 4, sc_shot_y - 4, ICON + 18, 2, 0);
            sprite(43, sc_shot_x - camera + 4, sc_shot_y - 4, ICON + 19, 2, 0);
        }
    } else {
        oamMemory[(41 << 2) + 1] = 224;
        oamMemory[(42 << 2) + 1] = 224;
        oamMemory[(43 << 2) + 1] = 224;
    }
#else
    if (!hide && sc_shot_life)
        sprite(41, sc_shot_x - camera - 4, sc_shot_y - 4, ICON + 1, 4, 0);
    else
        oamMemory[(41 << 2) + 1] = 224;
#endif
    telemetry[66] = scene_events;
    telemetry[67] = scene_live;
    telemetry[68] = scene_taken;
    telemetry[69] = scene_actor;
    telemetry[70] = scene_player;
    telemetry[71] = !hearts;
    telemetry[102] = scene_level;
    telemetry[103] = scene_upgrades;
#ifdef HAS_SCENE_SAVES
    telemetry[104] = sc_saved;
#else
    telemetry[104] = 0;
#endif
    telemetry[105] = scene_shots_fired;
}

static void sc_world_vblank(void) {
    if (title || clear || blanked)
        return;
#ifdef HAS_HUD_FRAME
    if (sc_hud_dirty || sc_gear_shown != scene_upgrades) {
        sc_gear_shown = scene_upgrades;
        REG_VMAIN = 0x80;
        REG_VMADDL = (HUDMAP_ADDR + 64 + 21) & 255;
        REG_VMADDH = (HUDMAP_ADDR + 64 + 21) >> 8;
        /* Flippers (bit 0 -> pal 2 cyan), Harpoon (bit 3 -> pal 1 gold),
         * Jump Fin (bit 1 -> pal 0 pearl), Heart Gem (bit 2 -> pal 2 aqua); locked -> pal 3 recessed */
        REG_VMDATAL = 11;
        REG_VMDATAH = (scene_upgrades & 1) ? 0x28 : 0x2C;
        REG_VMDATAL = 12;
        REG_VMDATAH = (scene_upgrades & 8) ? 0x24 : 0x2C;
        REG_VMDATAL = 13;
        REG_VMDATAH = (scene_upgrades & 2) ? 0x20 : 0x2C;
        REG_VMDATAL = 15;
        REG_VMDATAH = (scene_upgrades & 4) ? 0x28 : 0x2C;
    }
#endif
    if (!sc_hud_dirty)
        return;
    sc_hud_dirty = 0;
#ifdef LVLHUD_SIZE
#ifdef HAS_HUD_FRAME
    dmaCopyVram(ct_lvlhud + scene_level * 44, HUDMAP_ADDR + 32 + 4, 22);
    dmaCopyVram(ct_lvlhud + scene_level * 44 + 22, HUDMAP_ADDR + 64 + 4, 22);
#else
    dmaCopyVram(ct_lvlhud + scene_level * 24, HUDMAP_ADDR + 34, 24);
#endif
#endif
#ifdef LVLDLG_SIZE
    dmaCopyVram(ct_lvldlg + scene_level * 56, HUDMAP_ADDR + 26 * 32 + 2, 56);
#endif
#ifdef LVLPAL_SIZE
    dmaCopyCGram(ct_lvlpal + scene_level * 256, 0, 256);
#endif
}
