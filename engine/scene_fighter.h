/* Shared SNES 1v1 Arcade Fighting Engine (v1.0 — Solar Strike):
 * 60 fps Street Fighter II style combat: 48x48 Nano Banana 3 fighters with
 * 8 poses (stance, walk, crouch/block, jump-kick, jab punch, roundhouse kick,
 * Solar Wave fireball, rising flaming uppercut / Super), hold-away Guard with
 * chip damage & guard sparks, hitstop + screen shake, Best-of-3 rounds, 99s
 * timer, 3-stage CPU Arcade ladder + live 2P Versus mode, stereo BRR SFX,
 * 3-voice SPC700 music, and dual-slot journaled SRAM saves. */

#ifdef HAS_SCENE_SAVES
#ifndef PV
#include <snes/sram.h>
#endif
static u8 ft_journal[2][16];
static u16 ft_jslot, ft_saved, ft_saved_stage;

static u16 ft_valid_save(u8 *p) {
    if (p[0] != 67 || p[1] != 70 || p[2] != 1 || p[3] != FT_STAGES)
        return 0;
    if (p[5] >= FT_STAGES)
        return 0;
    return p[14] == sramChecksum(p, 14) && (p[14] ^ p[15]) == 255;
}

static void ft_read_saves(void) {
    u16 i, delta;
    ft_saved = ft_jslot = ft_saved_stage = 0;
#ifndef PV
    for (i = 0; i < 2; i++) {
        if (sramLoadOffset(ft_journal[i], 16, i << 4) != SRAM_OK || !ft_valid_save(ft_journal[i]))
            continue;
        delta = (ft_journal[i][4] - ft_journal[ft_jslot][4]) & 255;
        if (!ft_saved || (delta && delta < 128)) {
            ft_saved = 1;
            ft_jslot = i;
            ft_saved_stage = ft_journal[i][5];
        }
    }
#endif
}

static void ft_write_save(u16 st, u16 cleared) {
#ifndef PV
    u16 next = ft_saved ? (ft_jslot ^ 1) : 0;
    u8 *p = ft_journal[next];
    u16 i;
    for (i = 0; i < 16; i++) p[i] = 0;
    p[0] = 67; p[1] = 70; p[2] = 1; p[3] = FT_STAGES;
    p[4] = ft_saved ? ((ft_journal[ft_jslot][4] + 1) & 255) : 1;
    p[5] = (u8)st;
    p[6] = (u8)cleared;
    p[14] = sramChecksum(p, 14);
    p[15] = p[14] ^ 255;
    if (sramSaveOffset(p, 16, next << 4) == SRAM_OK) {
        ft_saved = 1;
        ft_jslot = next;
        ft_saved_stage = st;
    }
#else
    (void)st; (void)cleared;
#endif
}
#endif

#define FT_FLOOR   190
#define FT_MAX_HP  48

/* Fighter state [0 = P1, 1 = P2/CPU] */
static s16 ft_x[2], ft_y[2], ft_vx[2], ft_vy[2];
static u16 ft_face[2];   /* 0 = facing right, 1 = facing left */
static u16 ft_hp[2], ft_hp_max[2], ft_super[2], ft_wins[2];
static u16 ft_state[2];  /* 0=idle, 1=walk, 2=crouch, 3=jump, 4=punch, 5=kick, 6=wave, 7=uppercut, 8=hitstun, 9=ko */
static u16 ft_st_tick[2], ft_hit_done[2], ft_flash[2], ft_prev_pad[2], ft_block[2];
static u16 ft_parry[2], ft_buf[2], ft_buf_t[2];

/* Energy Wave projectiles (one per fighter) */
static u16 ft_pr_live[2], ft_pr_super[2];
static s16 ft_pr_x[2], ft_pr_y[2], ft_pr_vx[2];

/* Impact / Guard Spark FX */
static u16 ft_fx_tick, ft_fx_kind; /* 0=hit spark, 1=guard shield */
static s16 ft_fx_x, ft_fx_y;

/* Match / Round / VBlank state */
static u16 ft_stage, ft_round, ft_timer, ft_timer_sub, ft_round_cd, ft_ko_cd;
static u16 ft_vram_stage, ft_bg_phase, ft_bg_target;
static u16 ft_hud_dirty, ft_bar_dirty, ft_seg0, ft_seg1, ft_sseg, ft_dlg_idx, ft_dlg_dirty, ft_ai_cd, ft_gameover;
static u16 ft_sfx_pri, ft_sfx_v, ft_sfx_smp, ft_sfx_pitch, ft_sfx_vol;
static s16 ft_sfx_x;

/* Pose base tile IDs in 128x256 OBJ_SIZE16_L32 sheet (each pose = 48x48 = 6x6 tiles!) */
static const u16 ft_pose_tile[8] = {0, 6, 96, 102, 192, 198, 288, 294};

static void ft_sfx(u16 voice, u16 sample, u16 pitch, u16 vol, s16 sx) {
#ifdef HAS_ARCADE_SFX
    if (vol >= ft_sfx_pri) {
        ft_sfx_pri = vol;
        ft_sfx_v = voice;
        ft_sfx_smp = sample;
        ft_sfx_pitch = pitch;
        ft_sfx_vol = vol;
        ft_sfx_x = sx;
    }
#else
    (void)voice; (void)sample; (void)sx;
    note(pitch, vol);
#endif
}

static void ft_sfx_flush(void) {
#ifdef HAS_ARCADE_SFX
    if (ft_sfx_pri) {
        sfx_play(ft_sfx_v, ft_sfx_smp, ft_sfx_pitch, ft_sfx_vol, ft_sfx_x);
        ft_sfx_pri = 0;
    }
#endif
}

static void ft_oam(u16 id, s16 x, s16 y, u16 tile, u16 pal, u16 large, u16 flip) {
    u8 *m = oamMemory + (id << 2);
    u8 *hi = oamMemory + 512 + (id >> 2);
    u8 sh = (u8)((id & 3) << 1);
    u8 mask = (u8)(3 << sh);
    if (x < -31 || x > 255 || y < 0 || y >= 224) {
        m[1] = 224;
        return;
    }
    m[0] = (u8)(x & 255);
    m[1] = (u8)y;
    m[2] = (u8)(tile & 255);
    m[3] = (u8)(0x30 | ((pal & 7) << 1) | ((tile >> 8) & 1) | flip);
    *hi = (u8)((*hi & ~mask) | ((((x < 0) ? 1 : 0) | (large ? 2 : 0)) << sh));
}

/* Draw a 48x48 fighter cleanly with 6 OAM slots (1x 32x32 + 5x 16x16), mirrored when flip=0x40 */
static void ft_draw_fighter(u16 oam_base, s16 cx, s16 foot_y, u16 pose, u16 pal, u16 flip) {
    u16 base = ft_pose_tile[pose & 7];
    s16 lx = cx - 24;
    s16 ty = foot_y - 48;
    if (!flip) {
        ft_oam(oam_base + 0, lx,      ty,      base,      pal, 1, 0);
        ft_oam(oam_base + 1, lx + 32, ty,      base + 4,  pal, 0, 0);
        ft_oam(oam_base + 2, lx + 32, ty + 16, base + 36, pal, 0, 0);
        ft_oam(oam_base + 3, lx,      ty + 32, base + 64, pal, 0, 0);
        ft_oam(oam_base + 4, lx + 16, ty + 32, base + 66, pal, 0, 0);
        ft_oam(oam_base + 5, lx + 32, ty + 32, base + 68, pal, 0, 0);
    } else {
        ft_oam(oam_base + 0, lx + 16, ty,      base,      pal, 1, 0x40);
        ft_oam(oam_base + 1, lx,      ty,      base + 4,  pal, 0, 0x40);
        ft_oam(oam_base + 2, lx,      ty + 16, base + 36, pal, 0, 0x40);
        ft_oam(oam_base + 3, lx + 32, ty + 32, base + 64, pal, 0, 0x40);
        ft_oam(oam_base + 4, lx + 16, ty + 32, base + 66, pal, 0, 0x40);
        ft_oam(oam_base + 5, lx,      ty + 32, base + 68, pal, 0, 0x40);
    }
}

static void ft_start_round(void) {
    u16 i;
    ft_x[0] = 76;  ft_y[0] = FT_FLOOR; ft_face[0] = 0;
    ft_x[1] = 180; ft_y[1] = FT_FLOOR; ft_face[1] = 1;
    for (i = 0; i < 2; i++) {
        ft_vx[i] = ft_vy[i] = 0;
        ft_hp_max[i] = i ? ft_st_hp[ft_stage] : FT_MAX_HP;
        ft_hp[i] = ft_hp_max[i];
        ft_state[i] = 0;
        ft_st_tick[i] = 0;
        ft_hit_done[i] = 0;
        ft_flash[i] = 0;
        ft_block[i] = 0;
        ft_parry[i] = 0;
        ft_buf[i] = 0;
        ft_buf_t[i] = 0;
        ft_pr_live[i] = 0;
        ft_pr_super[i] = 0;
        players[i].x = ft_x[i];
        players[i].y20 = ft_y[i] * 20;
    }
    ft_timer = 99;
    ft_timer_sub = 0;
    ft_round_cd = 28;
    ft_ko_cd = 0;
    ft_fx_tick = 0;
    ft_ai_cd = 18;
    ft_bar_dirty = 1;
    ft_dlg_idx = ft_stage;
    ft_dlg_dirty = 1;
}

static void ft_load_stage(u16 st) {
    ft_stage = st;
    scene_level = st;
    ft_round = 1;
    ft_wins[0] = ft_wins[1] = 0;
    ft_super[0] = ft_super[1] = 0;
    ft_start_round();
    ft_hud_dirty = 1;
    if (st != ft_vram_stage) {
        ft_bg_target = st;
        ft_bg_phase = 3;
    }
}

static void ft_reset(void) {
    scene_events = 0;
    scene_taken = 0;
    scene_upgrades = 0;
    scene_live = 1;
    scene_shots_fired = 0;
    ft_gameover = 0;
    ft_sfx_pri = 0;
    hearts = 3;
    camera = 0;
    horizon = 0;
    ft_load_stage(0);
}

static void ft_draw(void) {
}

static void ft_apply_hit(u16 def, u16 atk, u16 dmg, s16 push, u16 heavy) {
    u16 blocked;
    /* Just-Frame Clockwork Parry (L/R): 0 damage, +6 Overclock Super, 14f counter stun on attacker! */
    if (ft_parry[def] && ft_state[def] != 8 && ft_state[def] != 9) {
        ft_parry[def] = 0;
        if (ft_super[def] < 16) {
            ft_super[def] += 6;
            if (ft_super[def] > 16) ft_super[def] = 16;
        }
        ft_state[atk] = 8;
        ft_st_tick[atk] = 14;
        ft_vx[atk] = ft_face[def] ? -4 : 4;
        ft_fx_kind = 1;
        ft_fx_x = (ft_x[0] + ft_x[1]) >> 1;
        ft_fx_y = ft_y[def] - 28;
        ft_fx_tick = 14;
        ft_bar_dirty = 1;
#ifdef HAS_ARCADE_SFX
        add_hitstop(4);
#endif
        ft_sfx(4, SFX_CLANG, 0x1E00, 122, ft_fx_x);
        return;
    }
    blocked = ft_block[def] && ft_y[def] >= FT_FLOOR && ft_state[def] != 8 && ft_state[def] != 9;
    if (blocked) {
        u16 chip = dmg > 2 ? 1 : 0;
        if (ft_hp[def] > chip + 1) ft_hp[def] -= chip;
        ft_vx[def] = ft_face[atk] ? -2 : 2;
        ft_fx_kind = 1;
        ft_fx_x = (ft_x[0] + ft_x[1]) >> 1;
        ft_fx_y = ft_y[def] - 28;
        ft_fx_tick = 10;
        ft_bar_dirty = 1;
        ft_sfx(4, SFX_CLANG, 0x1A00, 102, ft_fx_x);
        return;
    }
    if (ft_hp[def] > dmg) ft_hp[def] -= dmg;
    else ft_hp[def] = 0;
    if (ft_super[atk] < 16) {
        ft_super[atk] += (heavy ? 4 : 2);
        if (ft_super[atk] > 16) ft_super[atk] = 16;
    }
    ft_flash[def] = 8;
    ft_vx[def] = ft_face[atk] ? -push : push;
    if (heavy && ft_y[def] >= FT_FLOOR) ft_vy[def] = -4;
    ft_state[def] = ft_hp[def] ? 8 : 9;
    ft_st_tick[def] = ft_hp[def] ? (heavy ? 18 : 11) : 60;
    ft_fx_kind = 0;
    ft_fx_x = ft_x[def] + (ft_face[atk] ? 8 : -8);
    ft_fx_y = ft_y[def] - 28;
    ft_fx_tick = 12;
    ft_bar_dirty = 1;
    scene_events++;
#ifdef HAS_ARCADE_SFX
    add_hitstop(heavy ? 4 : 2);
    add_shake(heavy ? 10 : 5, heavy ? 2 : 1);
#endif
    ft_sfx(5, SFX_BOOM, heavy ? 0x0900 : 0x0D00, heavy ? 126 : 112, ft_fx_x);
    if (!ft_hp[def]) {
        ft_ko_cd = 52;
        if (def == 1) {
            ft_wins[0]++;
            scene_taken++;
            ft_dlg_idx = FT_STAGES; /* K.O. - P1 WINS */
        } else {
            ft_wins[1]++;
            ft_dlg_idx = FT_STAGES + 1; /* K.O. - FOE WINS */
        }
        ft_dlg_dirty = 1;
        ft_sfx(6, SFX_ROAR, 0x0780, 127, 128);
    }
}

static u16 ft_cpu_pad(void) {
    u16 pad = 0;
    s16 dist = ft_x[1] - ft_x[0];
    s16 ad = dist < 0 ? -dist : dist;
    u16 ai = ft_st_ai[ft_stage];
    if (ft_ai_cd) {
        ft_ai_cd--;
    }
    /* Block incoming attacks / projectiles reactively based on AI level */
    if ((ft_pr_live[0] || (ft_state[0] >= 4 && ft_state[0] <= 7 && ad < 54)) && ((ticks & 7) < ai + 1)) {
        return ft_face[1] ? KEY_RIGHT : KEY_LEFT;
    }
    if (ad > 50) {
        pad |= ft_face[1] ? KEY_LEFT : KEY_RIGHT;
        if (!ft_ai_cd && !ft_pr_live[1] && ad > 92 && ((ticks & 15) < ai + 2)) {
            pad |= KEY_X;
            ft_ai_cd = 52 - (ai << 3);
        }
    } else if (!ft_ai_cd) {
        u16 roll = ticks & 7;
        if (roll < 3) pad |= KEY_Y;
        else if (roll < 6) pad |= KEY_B;
        else if (ft_y[0] < FT_FLOOR - 12 || ft_super[1] >= 16) pad |= KEY_A;
        else pad |= KEY_DOWN;
        ft_ai_cd = 38 - (ai << 2);
    }
    return pad;
}

static void ft_finish_frame(void) {
    u16 i;
    {
        u16 hide = (title || clear || blanked || ft_bg_phase) ? 1 : 0;
        if (!hide) {
            for (i = 0; i < 2; i++) {
                u16 pose = 0;
                u16 pal = ft_flash[i] ? 7 : (i == 0 ? 0 : ft_st_pal[ft_stage]);
                if (ft_state[i] == 1) pose = (ticks & 8) ? 1 : 0;
                else if (ft_state[i] == 2 || ft_state[i] == 8 || ft_state[i] == 9) pose = 2;
                else if (ft_state[i] == 3) pose = 3;
                else if (ft_state[i] >= 4 && ft_state[i] <= 7) pose = ft_state[i];
                ft_draw_fighter(i * 6, ft_x[i], ft_y[i], pose, pal, ft_face[i] ? 0x40 : 0);
            }
            for (i = 0; i < 2; i++) {
                if (ft_pr_live[i]) {
                    u16 ppal = ft_pr_super[i] ? 6 : (i == 0 ? 4 : 5);
                    ft_oam(12 + i, ft_pr_x[i] - 16, ft_pr_y[i] - 16,
                           ft_pr_super[i] ? 396 : 384, ppal, 1, ft_pr_vx[i] < 0 ? 0x40 : 0);
                } else {
                    oamMemory[((12 + i) << 2) + 1] = 224;
                }
            }
            if (ft_fx_tick) {
                ft_oam(14, ft_fx_x - 16, ft_fx_y - 16,
                       ft_fx_kind ? 392 : 388, ft_fx_kind ? 5 : 6, 1, (ft_fx_tick & 2) ? 0x40 : 0);
            } else {
                oamMemory[(14 << 2) + 1] = 224;
            }
            for (i = 15; i < 32; i++) oamMemory[(i << 2) + 1] = 224;
        } else {
            for (i = 0; i < 32; i++) oamMemory[(i << 2) + 1] = 224;
        }
    }
#ifndef PV
    oam_update_flag = 1;
#endif
    if (ft_bar_dirty) {
        u16 s0 = 0, s1 = 0, v0 = ft_hp[0] * 9, v1 = ft_hp[1] * 9;
        if (ft_hp[0]) {
            s0 = 1;
            while (s0 < 9 && v0 > ft_hp_max[0]) { v0 -= ft_hp_max[0]; s0++; }
        }
        if (ft_hp[1]) {
            s1 = 1;
            while (s1 < 9 && v1 > ft_hp_max[1]) { v1 -= ft_hp_max[1]; s1++; }
        }
        ft_seg0 = s0;
        ft_seg1 = s1;
        ft_sseg = ft_super[0] >= 16 ? 2 : (ft_super[0] >= 8 ? 1 : 0);
    }
    ft_sfx_flush();
    telemetry[66] = scene_events;
    telemetry[67] = ft_hp[1];
    telemetry[68] = scene_taken;
    telemetry[69] = ft_wins[0];
    telemetry[70] = active;
    telemetry[71] = ft_gameover;
    telemetry[102] = ft_stage;
    telemetry[103] = scene_upgrades;
#ifdef HAS_SCENE_SAVES
    telemetry[104] = ft_saved;
#else
    telemetry[104] = 0;
#endif
    telemetry[105] = scene_shots_fired;
}

static void ft_step(void) {
    u16 i, pad, fresh;
#ifndef PV
    while (REG_HVBJOY & 0x80) {
    }
#endif
    ticks++;
    if (ft_gameover) {
        if (pad_keys[0] & KEY_START) ft_reset();
        return;
    }
#ifdef HAS_ARCADE_SFX
    if (hitstop_ticks) {
        hitstop_ticks--;
        return;
    }
#endif
    if (ft_fx_tick) ft_fx_tick--;

    /* Round start banner countdown */
    if (ft_round_cd) {
        ft_round_cd--;
        goto draw_all;
    }

    /* K.O. celebration -> next round or next stage */
    if (ft_ko_cd) {
        ft_ko_cd--;
        for (i = 0; i < 2; i++) {
            if (ft_y[i] < FT_FLOOR) {
                ft_y[i] += ft_vy[i];
                ft_vy[i]++;
                if (ft_y[i] >= FT_FLOOR) { ft_y[i] = FT_FLOOR; ft_vy[i] = 0; }
            }
            ft_x[i] += ft_vx[i];
            if (ft_vx[i] > 0) ft_vx[i]--;
            else if (ft_vx[i] < 0) ft_vx[i]++;
            if (ft_x[i] < 28) ft_x[i] = 28;
            if (ft_x[i] > 228) ft_x[i] = 228;
        }
        if (!ft_ko_cd) {
            if (ft_wins[0] >= 2) {
                if (ft_stage + 1 < FT_STAGES) {
                    scene_upgrades |= (1u << ft_stage);
#ifdef HAS_SCENE_SAVES
                    ft_write_save(ft_stage + 1, 0);
#endif
                    ft_load_stage(ft_stage + 1);
                } else {
                    scene_upgrades |= (1u << ft_stage);
                    grade = ft_wins[1] == 0 ? 3 : 2;
#ifdef HAS_SCENE_SAVES
                    ft_write_save(ft_stage, 1);
#endif
                    result_dirty = clear = 1;
                    hud = CLEARMAP_ADDR;
                    return;
                }
            } else if (ft_wins[1] >= 2) {
                if (hearts > 1) {
                    hearts--;
                    ft_wins[0] = ft_wins[1] = 0;
                    ft_start_round();
                } else {
                    hearts = 0;
                    ft_gameover = 1;
                    ft_dlg_idx = FT_STAGES + 2;
                    ft_dlg_dirty = 1;
                }
            } else {
                ft_round++;
                ft_start_round();
            }
        }
        goto draw_all;
    }

    /* Match timer (60 frames per second) */
    if (++ft_timer_sub >= 60) {
        ft_timer_sub = 0;
        if (ft_timer > 0) {
            ft_timer--;
            ft_bar_dirty = 1;
            if (!ft_timer) {
                u16 winner = (ft_hp[0] >= ft_hp[1]) ? 0 : 1;
                ft_wins[winner]++;
                ft_ko_cd = 42;
                ft_dlg_idx = winner == 0 ? FT_STAGES : (FT_STAGES + 1);
                ft_dlg_dirty = 1;
            }
        }
    }

    /* Auto-face opponent when grounded & neutral */
    if (ft_y[0] >= FT_FLOOR && ft_state[0] <= 2) ft_face[0] = (ft_x[0] > ft_x[1]) ? 1 : 0;
    if (ft_y[1] >= FT_FLOOR && ft_state[1] <= 2) ft_face[1] = (ft_x[1] > ft_x[0]) ? 1 : 0;

    for (i = 0; i < 2; i++) {
        u16 opp = i ^ 1;
        pad = (i == 0 || active > 1) ? pad_keys[i] : ft_cpu_pad();
        fresh = pad & ~ft_prev_pad[i];
        ft_prev_pad[i] = pad;
        if (ft_flash[i]) ft_flash[i]--;
        if (ft_parry[i]) ft_parry[i]--;
        if (ft_buf_t[i]) {
            ft_buf_t[i]--;
            if (!ft_buf_t[i]) ft_buf[i] = 0;
        }
        if (fresh & (KEY_A | KEY_X | KEY_B | KEY_Y | KEY_L | KEY_R)) {
            ft_buf[i] = fresh & (KEY_A | KEY_X | KEY_B | KEY_Y | KEY_L | KEY_R);
            ft_buf_t[i] = 6;
        }
        /* Just-Frame Parry trigger on L or R when neutral/crouching */
        if (ft_state[i] <= 2 && ft_y[i] >= FT_FLOOR && (fresh & (KEY_L | KEY_R))) {
            ft_parry[i] = 10;
            ft_state[i] = 2;
            ft_sfx(4, SFX_CLANG, 0x1700, 74, ft_x[i]);
        }

        /* Holding AWAY from opponent enables Guard/Block */
        ft_block[i] = 0;
        if (ft_state[i] <= 2 && ft_y[i] >= FT_FLOOR) {
            if ((!ft_face[i] && (pad & KEY_LEFT)) || (ft_face[i] && (pad & KEY_RIGHT)))
                ft_block[i] = 1;
        }

        if (ft_state[i] >= 4) {
            /* Active attack or hitstun state */
            if (ft_st_tick[i]) ft_st_tick[i]--;
            /* Hit-Confirm 3-Hit Chain Cancel: Jab(Y) -> Kick(B) -> Wave(X) / Uppercut(A)! */
            if (ft_hit_done[i] && (ft_state[i] == 4 || ft_state[i] == 5) && ft_y[i] >= FT_FLOOR) {
                if ((ft_state[i] == 4 && (fresh & KEY_B)) || (fresh & (KEY_X | KEY_A))) {
                    ft_st_tick[i] = 0;
                    ft_state[i] = 0;
                    ft_buf[i] = fresh & (KEY_B | KEY_X | KEY_A);
                    ft_buf_t[i] = 4;
                }
            }
            if (ft_state[i] == 4 || ft_state[i] == 5 || ft_state[i] == 7) {
                /* Active strike window */
                if (!ft_hit_done[i] && ft_st_tick[i] >= 4 && ft_st_tick[i] <= 12) {
                    s16 reach = (ft_state[i] == 5) ? 46 : (ft_state[i] == 7 ? 38 : 38);
                    s16 dx = ft_face[i] ? (ft_x[i] - ft_x[opp]) : (ft_x[opp] - ft_x[i]);
                    s16 dy = ft_y[i] - ft_y[opp];
                    if (dy < 0) dy = -dy;
                    if (dx >= -6 && dx <= reach && dy <= 40) {
                        u16 dmg = (ft_state[i] == 7) ? 9 : (ft_state[i] == 5 ? 6 : 4);
                        ft_hit_done[i] = 1;
                        ft_apply_hit(opp, i, dmg, ft_state[i] == 4 ? 3 : 5, ft_state[i] != 4);
                    }
                }
            } else if (ft_state[i] == 6 && !ft_hit_done[i] && ft_st_tick[i] == 10) {
                /* Launch Solar Wave Fireball! */
                ft_hit_done[i] = 1;
                if (!ft_pr_live[i]) {
                    ft_pr_live[i] = 1;
                    ft_pr_super[i] = (ft_super[i] >= 16) ? 1 : 0;
                    if (ft_pr_super[i]) {
                        ft_super[i] = 0;
                        ft_bar_dirty = 1;
                    }
                    ft_pr_x[i] = ft_x[i] + (ft_face[i] ? -22 : 22);
                    ft_pr_y[i] = ft_y[i] - 28;
                    ft_pr_vx[i] = ft_face[i] ? (ft_pr_super[i] ? -5 : -4) : (ft_pr_super[i] ? 5 : 4);
                    scene_shots_fired++;
                    ft_sfx(3, SFX_ZAP, ft_pr_super[i] ? 0x1600 : 0x1300, 114, ft_pr_x[i]);
                }
            }
            if (!ft_st_tick[i]) {
                ft_state[i] = (ft_y[i] < FT_FLOOR) ? 3 : 0;
            }
        } else {
            /* Neutral / Walk / Crouch / Jump (with 6-frame attack input buffer!) */
            u16 trig = fresh | (ft_buf_t[i] ? ft_buf[i] : 0);
            if (ft_y[i] >= FT_FLOOR) {
                if (trig & KEY_A) {
                    /* Rising Solar Uppercut (or Mega Super Uppercut when Super full!) */
                    u16 is_sup = (ft_super[i] >= 16);
                    ft_buf[i] = ft_buf_t[i] = 0;
                    if (is_sup) { ft_super[i] = 0; ft_bar_dirty = 1; }
                    ft_state[i] = 7;
                    ft_st_tick[i] = 20;
                    ft_hit_done[i] = 0;
                    ft_vy[i] = is_sup ? -9 : -7;
                    ft_vx[i] = ft_face[i] ? -2 : 2;
                    scene_shots_fired++;
                    ft_sfx(3, SFX_ROAR, is_sup ? 0x1400 : 0x1100, 118, ft_x[i]);
                } else if (trig & KEY_X) {
                    ft_buf[i] = ft_buf_t[i] = 0;
                    ft_state[i] = 6;
                    ft_st_tick[i] = 18;
                    ft_hit_done[i] = 0;
                    ft_vx[i] = 0;
                } else if (trig & KEY_B) {
                    ft_buf[i] = ft_buf_t[i] = 0;
                    ft_state[i] = 5;
                    ft_st_tick[i] = 16;
                    ft_hit_done[i] = 0;
                    ft_vx[i] = 0;
                    ft_sfx(3, SFX_ZAP, 0x0E00, 86, ft_x[i]);
                } else if (trig & KEY_Y) {
                    ft_buf[i] = ft_buf_t[i] = 0;
                    ft_state[i] = 4;
                    ft_st_tick[i] = 12;
                    ft_hit_done[i] = 0;
                    ft_vx[i] = 0;
                    ft_sfx(3, SFX_ZAP, 0x1200, 80, ft_x[i]);
                } else if (fresh & KEY_UP) {
                    ft_state[i] = 3;
                    ft_vy[i] = -8;
                    ft_vx[i] = (pad & KEY_RIGHT) ? 2 : ((pad & KEY_LEFT) ? -2 : 0);
                    ft_sfx(3, SFX_ZAP, 0x1500, 70, ft_x[i]);
                } else if (pad & KEY_DOWN) {
                    ft_state[i] = 2;
                    ft_vx[i] = 0;
                } else if (pad & KEY_RIGHT) {
                    ft_state[i] = 1;
                    ft_vx[i] = 2;
                } else if (pad & KEY_LEFT) {
                    ft_state[i] = 1;
                    ft_vx[i] = -2;
                } else {
                    ft_state[i] = 0;
                    ft_vx[i] = 0;
                }
            } else {
                /* Airborne jump-kick attack */
                if ((fresh & (KEY_Y | KEY_B)) && !ft_hit_done[i]) {
                    s16 dx = ft_x[opp] - ft_x[i];
                    s16 dy = ft_y[opp] - ft_y[i];
                    if (dx < 0) dx = -dx;
                    if (dy < 0) dy = -dy;
                    if (dx < 42 && dy < 44) {
                        ft_hit_done[i] = 1;
                        ft_apply_hit(opp, i, 5, 4, 1);
                    }
                }
            }
        }

        /* Physics integration + arena bounds */
        ft_x[i] += ft_vx[i];
        if (ft_state[i] == 8 && (ticks & 1)) {
            if (ft_vx[i] > 0) ft_vx[i]--;
            else if (ft_vx[i] < 0) ft_vx[i]++;
        }
        if (ft_y[i] < FT_FLOOR || ft_vy[i] < 0) {
            ft_y[i] += ft_vy[i];
            if (ticks & 1) ft_vy[i]++;
            if (ft_y[i] >= FT_FLOOR) {
                ft_y[i] = FT_FLOOR;
                ft_vy[i] = 0;
                ft_hit_done[i] = 0;
                if (ft_state[i] == 3) ft_state[i] = 0;
            }
        }
        if (ft_x[i] < 28) ft_x[i] = 28;
        if (ft_x[i] > 228) ft_x[i] = 228;
        players[i].x = ft_x[i];
        players[i].y20 = ft_y[i] * 20;
    }

    /* Fighter pushbox separation so fighters never overlap */
    if (ft_y[0] >= FT_FLOOR - 14 && ft_y[1] >= FT_FLOOR - 14) {
        s16 gap = ft_x[1] - ft_x[0];
        if (gap >= 0 && gap < 28) {
            s16 push = (28 - gap) >> 1;
            ft_x[0] -= push; ft_x[1] += push;
        } else if (gap < 0 && gap > -28) {
            s16 push = (28 + gap) >> 1;
            ft_x[0] += push; ft_x[1] -= push;
        }
        if (ft_x[0] < 28) ft_x[0] = 28;
        if (ft_x[0] > 228) ft_x[0] = 228;
        if (ft_x[1] < 28) ft_x[1] = 28;
        if (ft_x[1] > 228) ft_x[1] = 228;
    }

    /* Energy Wave Projectiles + Clashing! */
    if (ft_pr_live[0] && ft_pr_live[1]) {
        s16 d = ft_pr_x[0] - ft_pr_x[1];
        if (d >= -20 && d <= 20) {
            ft_pr_live[0] = ft_pr_live[1] = 0;
            ft_fx_kind = 0;
            ft_fx_x = (ft_pr_x[0] + ft_pr_x[1]) >> 1;
            ft_fx_y = ft_pr_y[0];
            ft_fx_tick = 12;
            ft_sfx(4, SFX_BOOM, 0x1100, 108, ft_fx_x);
        }
    }
    for (i = 0; i < 2; i++) {
        u16 opp = i ^ 1;
        if (!ft_pr_live[i]) continue;
        ft_pr_x[i] += ft_pr_vx[i];
        if (ft_pr_x[i] < 8 || ft_pr_x[i] > 248) {
            ft_pr_live[i] = 0;
            continue;
        }
        {
            s16 dx = ft_pr_x[i] - ft_x[opp];
            s16 dy = ft_pr_y[i] - (ft_y[opp] - 24);
            if (dx >= -18 && dx <= 18 && dy >= -24 && dy <= 24) {
                u16 sup = ft_pr_super[i];
                ft_pr_live[i] = 0;
                ft_apply_hit(opp, i, sup ? 12 : 6, sup ? 6 : 4, 1);
            }
        }
    }

draw_all:
    ft_finish_frame();
}

static void resume_screen(void);
static void ft_vblank(void) {
    u16 k;
    if (title || clear || blanked) {
#ifndef PV
        while (REG_HVBJOY & 0x80) {
        }
#endif
        return;
    }
    if (ft_bg_phase) {
        u16 st = ft_bg_target;
        if (ft_bg_phase == 3) {
            setScreenOff();
            dmaCopyVram(ft_bgs[st], STREET_ADDR, 8192);
            ft_bg_phase = 2;
        } else if (ft_bg_phase == 2) {
            dmaCopyVram(ft_bgs[st] + 8192, STREET_ADDR + 4096, 8192);
            dmaCopyVram(ft_maps[st], STREETMAP_ADDR, 2048);
            dmaCopyCGram(ct_lvlpal + st * 256, 0, 256);
            ft_bg_phase = 1;
        } else {
            ft_vram_stage = st;
            ft_bg_phase = 0;
            resume_screen();
        }
        return;
    }
    if (ft_hud_dirty) {
        ft_hud_dirty = 0;
#ifdef LVLHUD_SIZE
        dmaCopyVram(ct_lvlhud + ft_stage * 16, HUDMAP_ADDR + 32 + 19, 16);
#endif
#ifdef LVLPAL_SIZE
        dmaCopyCGram(ct_lvlpal + ft_stage * 256, 0, 256);
#endif
    }
    if (ft_dlg_dirty) {
        ft_dlg_dirty = 0;
#ifdef LVLDLG_SIZE
        dmaCopyVram(ct_lvldlg + ft_dlg_idx * 56, HUDMAP_ADDR + 26 * 32 + 2, 56);
#endif
    }
    if (ft_bar_dirty) {
        u16 t10 = 0, t1 = ft_timer;
        ft_bar_dirty = 0;
        while (t1 >= 10) { t1 -= 10; t10++; }
        REG_VMAIN = 0x80;
        /* P1 9-tile solid life bar (row 2, cols 4..12 — drains inward toward center!) */
        REG_VMADDL = (HUDMAP_ADDR + 64 + 4) & 255;
        REG_VMADDH = (HUDMAP_ADDR + 64 + 4) >> 8;
        for (k = 0; k < 9; k++) {
            u16 lit = (k >= 9 - ft_seg0);
            REG_VMDATAL = lit ? 19 : 18;
            REG_VMDATAH = lit ? 0x24 : 0x2C;
        }
        /* Live 2-digit 99s golden countdown clock (row 2, cols 15..16) */
        REG_VMADDL = (HUDMAP_ADDR + 64 + 15) & 255;
        REG_VMADDH = (HUDMAP_ADDR + 64 + 15) >> 8;
        REG_VMDATAL = (u8)(117 + t10); REG_VMDATAH = 0x24;
        REG_VMDATAL = (u8)(117 + t1);  REG_VMDATAH = 0x24;
        /* FOE 9-tile solid life bar (row 2, cols 19..27 — drains inward toward center!) */
        REG_VMADDL = (HUDMAP_ADDR + 64 + 19) & 255;
        REG_VMADDH = (HUDMAP_ADDR + 64 + 19) >> 8;
        for (k = 0; k < 9; k++) {
            u16 lit = (k < ft_seg1);
            REG_VMDATAL = lit ? 19 : 18;
            REG_VMDATAH = lit ? 0x24 : 0x2C;
        }
        /* Overclock Super Gauge (row 2, cols 29..30) */
        REG_VMADDL = (HUDMAP_ADDR + 64 + 29) & 255;
        REG_VMADDH = (HUDMAP_ADDR + 64 + 29) >> 8;
        for (k = 0; k < 2; k++) {
            REG_VMDATAL = (k < ft_sseg) ? 19 : 18;
            REG_VMDATAH = (k < ft_sseg) ? 0x28 : 0x2C;
        }
    }
}
