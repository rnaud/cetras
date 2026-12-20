/* Fighting game kit for CETRAS: 1v1 rounds on a locked arena, built on core/.
 *
 * Two 48x48 fighters (CPU or a second player), guard and parry, energy
 * waves, a super gauge, best-of-3 rounds with a 99 s clock, a CPU ladder
 * of FT_STAGES opponents with their own arena art, and journaled saves.
 *
 * The generated project.h supplies the asset symbols and the per-stage
 * tables (tools/scene_fighter.py). Everything else comes from core. */
#include "cetras/core.h"
#include "project.h"

/* Kit settings (scene.fighter in game.json); defaults are the values used before they became data. */
#ifndef FT_JUMP
#define FT_JUMP 8
#endif

/* Sample ids loaded at boot (0 is the tone, 1..3 the score instruments). */
#define SFX_BOOM 4
#define SFX_ZAP 5
#define SFX_CLANG 6
#define SFX_ROAR 7

/* Game state read by the test harness (cetras/telemetry.h). */
u16 telemetry[CT_TELEMETRY_WORDS];
u16 scene_level, scene_upgrades, scene_shots_fired;
u16 scene_events, scene_live, scene_taken, scene_use;

typedef struct {
    s16 x, y20;
    u16 held, grounded;
} Pilot;
static Pilot players[2];
static u16 title, clear, paused, hearts, active, ticks, grade, win_clock;
static u16 hud, shown, label, result_dirty, reload, blanked;
static s16 camera;
static u16 horizon;

/* Genre: 1v1 arcade fighting (v1.0, Solar Strike).
 * 60 fps Street Fighter II style combat: 48x48 Nano Banana 3 fighters with
 * 8 poses (stance, walk, crouch/block, jump-kick, jab punch, roundhouse kick,
 * Solar Wave fireball, rising flaming uppercut / Super), hold-away Guard with
 * chip damage & guard sparks, hitstop + screen shake, Best-of-3 rounds, 99s
 * timer, 3-stage CPU Arcade ladder + live 2P Versus mode, stereo BRR SFX,
 * 3-voice SPC700 music, and dual-slot journaled SRAM saves. */

#ifdef HAS_SCENE_SAVES /* scene.saves: one journal record, stage reached + cleared flag */
static u16 ft_saved_stage;

static void ft_read_saves(void) {
    ft_saved_stage = ct_save_load() ? ct_save_byte(0) : 0;
}

static void ft_write_save(u16 st, u16 cleared) {
    u8 payload[2];
    payload[0] = (u8)st;
    payload[1] = (u8)cleared;
    if (ct_save_store(payload, 2))
        ft_saved_stage = st;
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

/* Impact / Guard / Parry Spark FX (OAM 14..17!) */
static u16 ft_fx_tick, ft_fx_kind; /* 0=hit spark, 1=guard shield, 2=parry burst */
static s16 ft_fx_x, ft_fx_y;

/* Combo counter, stateful footsie AI, & 16-bit LFSR */
static u16 ft_combo[2], ft_ai_act, ft_rng;

/* Per-move ROM frame-data LUTs (0=Jab, 1=Kick, 2=Wave, 3=Uppercut) */
static const u8 ft_mv_dur[4]   = {14, 21, 24, 28};
static const u8 ft_mv_ahi[4]   = {10, 15, 15, 24};
static const u8 ft_mv_alo[4]   = {7,  11, 15, 16};
static const u8 ft_mv_dmg[4]   = {4,  6,  6,  9};
static const u8 ft_mv_push[4]  = {3,  5,  4,  5};
static const u8 ft_mv_bstun[4] = {6,  10, 12, 14};
static const u8 ft_mv_reach[4] = {38, 46, 0,  38};
static const u8 ft_prorate[6]  = {16, 14, 12, 10, 8, 6};

static u16 ft_rand(void) {
    u16 b = (u16)(((ft_rng >> 0) ^ (ft_rng >> 2) ^ (ft_rng >> 3) ^ (ft_rng >> 5)) & 1);
    ft_rng = (u16)((ft_rng >> 1) | (b << 15));
    return ft_rng;
}

/* Match / Round / VBlank state */
static u16 ft_stage, ft_round, ft_timer, ft_timer_sub, ft_round_cd, ft_ko_cd;
static u16 ft_vram_stage, ft_bg_phase, ft_bg_target;
static u16 ft_hud_dirty, ft_bar_dirty, ft_seg0, ft_seg1, ft_sseg, ft_dlg_idx, ft_dlg_dirty, ft_ai_cd, ft_gameover;

/* Pose base tile IDs in 128x256 OBJ_SIZE16_L32 sheet (each pose = 48x48 = 6x6 tiles!) */
static const u16 ft_pose_tile[8] = {0, 6, 96, 102, 192, 198, 288, 294};

/* ct_oam with this kit's attributes (priority 3, flip byte 0 or 0x40) and
 * its stricter cull: entries above the top edge (y < 0) are hidden too. */
#define FT_OAM(id, x, y, tile, pal, large, flip)                                     \
    do {                                                                             \
        if ((y) < 0)                                                                 \
            oamMemory[((id) << 2) + 1] = 224;                                        \
        else                                                                         \
            ct_oam(id, x, y, tile, CT_OBJ_ATTR(pal, 3, flip), large);                \
    } while (0)

/* Draw a 48x48 fighter cleanly with 6 OAM slots (1x 32x32 + 5x 16x16), mirrored when flip=0x40 */
static void ft_draw_fighter(u16 oam_base, s16 cx, s16 foot_y, u16 pose, u16 pal, u16 flip) {
    u16 base = ft_pose_tile[pose & 7];
    s16 lx = cx - 24;
    s16 ty = foot_y - 48;
    if (!flip) {
        FT_OAM(oam_base + 0, lx,      ty,      base,      pal, 1, 0);
        FT_OAM(oam_base + 1, lx + 32, ty,      base + 4,  pal, 0, 0);
        FT_OAM(oam_base + 2, lx + 32, ty + 16, base + 36, pal, 0, 0);
        FT_OAM(oam_base + 3, lx,      ty + 32, base + 64, pal, 0, 0);
        FT_OAM(oam_base + 4, lx + 16, ty + 32, base + 66, pal, 0, 0);
        FT_OAM(oam_base + 5, lx + 32, ty + 32, base + 68, pal, 0, 0);
    } else {
        FT_OAM(oam_base + 0, lx + 16, ty,      base,      pal, 1, 0x40);
        FT_OAM(oam_base + 1, lx,      ty,      base + 4,  pal, 0, 0x40);
        FT_OAM(oam_base + 2, lx,      ty + 16, base + 36, pal, 0, 0x40);
        FT_OAM(oam_base + 3, lx + 32, ty + 32, base + 64, pal, 0, 0x40);
        FT_OAM(oam_base + 4, lx + 16, ty + 32, base + 66, pal, 0, 0x40);
        FT_OAM(oam_base + 5, lx,      ty + 32, base + 68, pal, 0, 0x40);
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
        ft_combo[i] = 0;
        players[i].x = ft_x[i];
        players[i].y20 = ft_y[i] * 20;
    }
    ft_timer = 99;
    ft_timer_sub = 0;
    ft_round_cd = 28;
    ft_ko_cd = 0;
    ft_fx_tick = 0;
    ft_ai_cd = 16;
    ft_ai_act = 0;
    if (!ft_rng) ft_rng = 0xACE1;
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
    ct_sfx_cancel();
    hearts = 3;
    camera = 0;
    horizon = 0;
    ft_load_stage(0);
}

static void ft_apply_hit(u16 def, u16 atk, u16 dmg, s16 push, u16 heavy, u16 bstun) {
    u16 blocked, at_wall;
    /* Just-Frame Clockwork Parry (L/R): 0 damage, +6 Overclock Super, 14f counter stun on attacker! */
    if (ft_parry[def] && ft_state[def] < 8) {
        ft_parry[def] = 0;
        if (ft_super[def] < 16) {
            ft_super[def] += 6;
            if (ft_super[def] > 16) ft_super[def] = 16;
        }
        ft_state[atk] = 8;
        ft_st_tick[atk] = 14;
        ft_vx[atk] = ft_face[def] ? -4 : 4;
        ft_fx_kind = 2;
        ft_fx_x = (ft_x[0] + ft_x[1]) >> 1;
        ft_fx_y = ft_y[def] - 28;
        ft_fx_tick = 14;
        ft_bar_dirty = 1;
        ct_hitstop(4);
        ct_sfx(4, SFX_CLANG, 0x1E00, 122, ft_fx_x);
        return;
    }
    at_wall = (ft_face[atk] && ft_x[def] <= 34) || (!ft_face[atk] && ft_x[def] >= 222);
    blocked = (ft_block[def] || ft_state[def] == 10) && ft_y[def] >= FT_FLOOR && ft_state[def] != 8 && ft_state[def] != 9;
    if (blocked) {
        u16 chip = dmg > 2 ? 1 : 0;
        if (ft_hp[def] > chip + 1) ft_hp[def] -= chip;
        ft_state[def] = 10; /* Dedicated BLOCKSTUN state! */
        ft_st_tick[def] = bstun;
        if (at_wall) {
            ft_vx[atk] = ft_face[atk] ? push : -push; /* SF2 Corner Pushback Transfer! */
            ft_vx[def] = 0;
        } else {
            ft_vx[def] = ft_face[atk] ? -3 : 3;
        }
        ft_fx_kind = 1;
        ft_fx_x = (ft_x[0] + ft_x[1]) >> 1;
        ft_fx_y = ft_y[def] - 28;
        ft_fx_tick = 10;
        ft_bar_dirty = 1;
        ct_hitstop(heavy ? 3 : 2);
        ct_sfx(4, SFX_CLANG, 0x1A00, 102, ft_fx_x);
        return;
    }
    /* Combo counter + damage proration & hitstun scaling */
    if (ft_state[def] == 8) {
        if (ft_combo[atk] < 5) ft_combo[atk]++;
    } else {
        ft_combo[atk] = 0;
    }
    dmg = (u16)((dmg * ft_prorate[ft_combo[atk]]) >> 4);
    if (!dmg) dmg = 1;
    if (ft_hp[def] > dmg) ft_hp[def] -= dmg;
    else ft_hp[def] = 0;
    if (ft_super[atk] < 16) {
        ft_super[atk] += (heavy ? 4 : 2);
        if (ft_super[atk] > 16) ft_super[atk] = 16;
    }
    ft_flash[def] = 8;
    if (at_wall) {
        ft_vx[atk] = ft_face[atk] ? push : -push; /* Corner pushback onto attacker */
        ft_vx[def] = 0;
    } else {
        ft_vx[def] = ft_face[atk] ? -push : push;
    }
    if (heavy && ft_y[def] >= FT_FLOOR) {
        s16 jv = (s16)(ft_combo[atk] >= 2 ? -2 : -4);
        ft_vy[def] = jv;
    }
    ft_state[def] = ft_hp[def] ? 8 : 9;
    {
        u16 hstun = heavy ? 18 : 11;
        u16 dec = (u16)(ft_combo[atk] << 1);
        hstun = hstun > dec + 6 ? (u16)(hstun - dec) : 6;
        ft_st_tick[def] = ft_hp[def] ? hstun : 64;
    }
    ft_fx_kind = 0;
    ft_fx_x = ft_x[def] + (ft_face[atk] ? 8 : -8);
    ft_fx_y = ft_y[def] - 28;
    ft_fx_tick = 12;
    ft_bar_dirty = 1;
    scene_events++;
    ct_hitstop(!ft_hp[def] ? 7 : (heavy ? 4 : 2));
    ct_shake(!ft_hp[def] ? 14 : (heavy ? 10 : 5), heavy || !ft_hp[def] ? 2 : 1);
    ct_sfx(5, SFX_BOOM, heavy ? 0x0900 : 0x0D00, heavy ? 126 : 112, ft_fx_x);
    if (!ft_hp[def]) {
        ft_ko_cd = 56;
        if (def == 1) {
            ft_wins[0]++;
            scene_taken++;
            ft_dlg_idx = FT_STAGES; /* K.O. - P1 WINS */
        } else {
            ft_wins[1]++;
            ft_dlg_idx = FT_STAGES + 1; /* K.O. - FOE WINS */
        }
        ft_dlg_dirty = 1;
        ct_sfx(6, SFX_ROAR, 0x0780, 127, 128);
    }
}

static u16 ft_cpu_pad(void) {
    s16 dist = ft_x[1] - ft_x[0];
    s16 ad = dist < 0 ? -dist : dist;
    u16 ai = ft_st_ai[ft_stage];
    u16 toward = ft_face[1] ? KEY_LEFT : KEY_RIGHT;
    u16 away = ft_face[1] ? KEY_RIGHT : KEY_LEFT;
    /* Hit-confirm chain cancel when CPU Jab connects! */
    if (ft_state[1] == 4 && ft_hit_done[1] && (ft_rand() & 7) < ai + 2) {
        return KEY_B;
    }
    if (ft_state[1] == 5 && ft_hit_done[1] && (ft_rand() & 7) < ai + 1) {
        return (ft_super[1] >= 16) ? KEY_A : KEY_X;
    }
    /* Jump forward over incoming P1 projectile at mid-range */
    if (ft_pr_live[0] && ft_y[1] >= FT_FLOOR) {
        s16 pd = ft_x[1] - ft_pr_x[0];
        if (pd < 0) pd = -pd;
        if (pd >= 40 && pd <= 72 && (ft_rand() & 7) < ai + 2) {
            ft_ai_act = 0;
            ft_ai_cd = 12;
            return KEY_UP | toward;
        }
    }
    /* Reactive continuous guard commitment (8..12f — no 8f flicker, fun aggressive footsies!) */
    if (ft_ai_act != 3 && (ft_pr_live[0] || (ft_state[0] >= 4 && ft_state[0] <= 7 && ad < 54))) {
        if ((ft_rand() & 15) < ai + 1) {
            ft_ai_act = 3;
            ft_ai_cd = (u16)(6 + (ai << 1));
        }
    }
    if (!ft_ai_cd) {
        u16 r = ft_rand() & 15;
        if (ad > 92) {
            if (!ft_pr_live[1] && r < ai + 4) { ft_ai_act = 6; ft_ai_cd = 18; }
            else { ft_ai_act = 1; ft_ai_cd = 18 - (ai << 1); }
        } else if (ad > 48) {
            if (r < 7) { ft_ai_act = 1; ft_ai_cd = 14; }
            else if (r < 10) { ft_ai_act = 2; ft_ai_cd = 10; } /* Footsie backstep shimmy */
            else if (r < 13) { ft_ai_act = 5; ft_ai_cd = 16; } /* Mid-range poke kick */
            else { ft_ai_act = 6; ft_ai_cd = 20; }
        } else {
            if (r < 5) { ft_ai_act = 4; ft_ai_cd = 14 - ai; }
            else if (r < 9) { ft_ai_act = 5; ft_ai_cd = 18 - ai; }
            else if (r < 12 && (ft_y[0] < FT_FLOOR - 12 || ft_super[1] >= 16)) { ft_ai_act = 7; ft_ai_cd = 22; }
            else if (r < 14) { ft_ai_act = 3; ft_ai_cd = 10; }
            else { ft_ai_act = 2; ft_ai_cd = 10; }
        }
    } else {
        ft_ai_cd--;
    }
    if (ft_ai_act == 1) return toward;
    if (ft_ai_act == 2) return away;
    if (ft_ai_act == 3) return away | KEY_DOWN;
    if (ft_ai_act == 4) { ft_ai_act = 0; return KEY_Y; }
    if (ft_ai_act == 5) { ft_ai_act = 0; return KEY_B; }
    if (ft_ai_act == 6) { ft_ai_act = 0; return KEY_X; }
    if (ft_ai_act == 7) { ft_ai_act = 0; return KEY_A; }
    return 0;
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
                else if (ft_state[i] == 2 || ft_state[i] == 8 || ft_state[i] == 9 || ft_state[i] == 10) pose = 2;
                else if (ft_state[i] == 3) pose = 3;
                else if (ft_state[i] >= 4 && ft_state[i] <= 7) pose = ft_state[i];
                ft_draw_fighter(i * 6, ft_x[i], ft_y[i], pose, pal, ft_face[i] ? 0x40 : 0);
            }
            for (i = 0; i < 2; i++) {
                if (ft_pr_live[i]) {
                    u16 ppal = ft_pr_super[i] ? 6 : (i == 0 ? 4 : 5);
                    FT_OAM(12 + i, ft_pr_x[i] - 16, ft_pr_y[i] - 16,
                           ft_pr_super[i] ? 396 : 384, ppal, 1, ft_pr_vx[i] < 0 ? 0x40 : 0);
                } else {
                    oamMemory[((12 + i) << 2) + 1] = 224;
                }
            }
            if (ft_fx_tick) {
                s16 spread = (s16)(14 - ft_fx_tick);
                u16 fpal = ft_fx_kind == 2 ? 7 : (ft_fx_kind == 1 ? 5 : 6);
                u16 ftile = ft_fx_kind ? 392 : 388;
                FT_OAM(14, ft_fx_x - 16, ft_fx_y - 16, ftile, fpal, 1, (ft_fx_tick & 2) ? 0x40 : 0);
                /* Secondary directional spark burst (OAM 15..16) differentiating Hit / Block / Parry! */
                if (ft_fx_kind == 0) {
                    FT_OAM(15, ft_fx_x - 8 - spread, ft_fx_y - 8 - (spread >> 1), 388, 6, 0, 0);
                    FT_OAM(16, ft_fx_x - 8 + spread, ft_fx_y - 8 + (spread >> 1), 388, 7, 0, 0x40);
                } else if (ft_fx_kind == 2) {
                    FT_OAM(15, ft_fx_x - 8 - spread, ft_fx_y - 8 - spread, 392, 6, 0, 0);
                    FT_OAM(16, ft_fx_x - 8 + spread, ft_fx_y - 8 - spread, 392, 7, 0, 0x40);
                } else {
                    FT_OAM(15, ft_fx_x - 8, ft_fx_y - 16 - (spread >> 1), 392, 5, 0, 0);
                    oamMemory[(16 << 2) + 1] = 224;
                }
            } else {
                oamMemory[(14 << 2) + 1] = 224;
                oamMemory[(15 << 2) + 1] = 224;
                oamMemory[(16 << 2) + 1] = 224;
            }
            for (i = 17; i < 32; i++) oamMemory[(i << 2) + 1] = 224;
        } else {
            for (i = 0; i < 32; i++) oamMemory[(i << 2) + 1] = 224;
        }
    }
    oam_update_flag = 1;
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
    ct_sfx_flush();
    telemetry[66] = scene_events;
    telemetry[67] = ft_hp[1];
    telemetry[68] = scene_taken;
    telemetry[69] = ft_wins[0];
    telemetry[70] = active;
    telemetry[71] = ft_gameover;
    telemetry[102] = ft_stage;
    telemetry[103] = scene_upgrades;
#ifdef HAS_SCENE_SAVES
    telemetry[104] = ct_saved;
#else
    telemetry[104] = 0;
#endif
    telemetry[105] = scene_shots_fired;
}

static void ft_step(void) {
    u16 i, pad, fresh;
    ct_frame_begin();
    ticks++;
    if (ft_gameover) {
        if (pad_keys[0] & KEY_START) ft_reset();
        return;
    }
    if (ct_hitstop_ticks) {
        /* Buffer P1/P2 attack presses during hitstop so chain cancels never drop! */
        for (i = 0; i < 2; i++) {
            if (i == 0 || active > 1) {
                pad = pad_keys[i];
                fresh = pad & ~ft_prev_pad[i];
                ft_prev_pad[i] = pad;
                if (fresh & (KEY_A | KEY_X | KEY_B | KEY_Y | KEY_L | KEY_R)) {
                    ft_buf[i] = fresh & (KEY_A | KEY_X | KEY_B | KEY_Y | KEY_L | KEY_R);
                    ft_buf_t[i] = 6;
                }
            }
        }
        ct_hitstop_ticks--;
        return;
    }
    if (ft_fx_tick) ft_fx_tick--;

    /* Round start banner countdown */
    if (ft_round_cd) {
        ft_round_cd--;
        goto draw_all;
    }

    /* K.O. celebration with dramatic 24f half-speed slow-motion finish! */
    if (ft_ko_cd) {
        ft_ko_cd--;
        if (ft_ko_cd <= 32 || (ticks & 1)) {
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
            ct_sfx(4, SFX_CLANG, 0x1700, 74, ft_x[i]);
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
                /* Per-move ROM frame-data active window (real startup & whiff recovery!) */
                u16 mv = ft_state[i] - 4;
                if (!ft_hit_done[i] && ft_st_tick[i] >= ft_mv_alo[mv] && ft_st_tick[i] <= ft_mv_ahi[mv]) {
                    s16 reach = ft_mv_reach[mv];
                    s16 dx = ft_face[i] ? (ft_x[i] - ft_x[opp]) : (ft_x[opp] - ft_x[i]);
                    s16 dy = ft_y[i] - ft_y[opp];
                    if (dy < 0) dy = -dy;
                    if (dx >= -6 && dx <= reach && dy <= 40) {
                        ft_hit_done[i] = 1;
                        ft_apply_hit(opp, i, ft_mv_dmg[mv], ft_mv_push[mv], ft_state[i] != 4, ft_mv_bstun[mv]);
                    }
                }
            } else if (ft_state[i] == 6 && !ft_hit_done[i] && ft_st_tick[i] == ft_mv_ahi[2]) {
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
                    ct_sfx(3, SFX_ZAP, ft_pr_super[i] ? 0x1600 : 0x1300, 114, ft_pr_x[i]);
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
                    ft_st_tick[i] = ft_mv_dur[3];
                    ft_hit_done[i] = 0;
                    ft_vy[i] = is_sup ? -9 : -7;
                    ft_vx[i] = ft_face[i] ? -2 : 2;
                    scene_shots_fired++;
                    ct_sfx(3, SFX_ROAR, is_sup ? 0x1400 : 0x1100, 118, ft_x[i]);
                } else if (trig & KEY_X) {
                    ft_buf[i] = ft_buf_t[i] = 0;
                    ft_state[i] = 6;
                    ft_st_tick[i] = ft_mv_dur[2];
                    ft_hit_done[i] = 0;
                    ft_vx[i] = 0;
                } else if (trig & KEY_B) {
                    ft_buf[i] = ft_buf_t[i] = 0;
                    ft_state[i] = 5;
                    ft_st_tick[i] = ft_mv_dur[1];
                    ft_hit_done[i] = 0;
                    ft_vx[i] = 0;
                    ct_sfx(3, SFX_ZAP, 0x0E00, 86, ft_x[i]);
                } else if (trig & KEY_Y) {
                    ft_buf[i] = ft_buf_t[i] = 0;
                    ft_state[i] = 4;
                    ft_st_tick[i] = ft_mv_dur[0];
                    ft_hit_done[i] = 0;
                    ft_vx[i] = 0;
                    ct_sfx(3, SFX_ZAP, 0x1200, 80, ft_x[i]);
                } else if (fresh & KEY_UP) {
                    ft_state[i] = 3;
                    ft_vy[i] = -FT_JUMP;
                    ft_vx[i] = (pad & KEY_RIGHT) ? 2 : ((pad & KEY_LEFT) ? -2 : 0);
                    ct_sfx(3, SFX_ZAP, 0x1500, 70, ft_x[i]);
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
                        ft_apply_hit(opp, i, 5, 4, 1, 8);
                    }
                }
            }
        }

        /* Physics integration + arena bounds (decay velocity during HITSTUN & BLOCKSTUN!) */
        ft_x[i] += ft_vx[i];
        if ((ft_state[i] == 8 || ft_state[i] == 10 || ft_state[i] >= 4) && (ticks & 1)) {
            if (ft_state[i] != 7) {
                if (ft_vx[i] > 0) ft_vx[i]--;
                else if (ft_vx[i] < 0) ft_vx[i]++;
            }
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
        /* Resolve residual corner overlap onto the non-cornered fighter! */
        if (ft_x[0] == 28 && ft_x[1] < 56) ft_x[1] = 56;
        else if (ft_x[1] == 28 && ft_x[0] < 56) ft_x[0] = 56;
        else if (ft_x[0] == 228 && ft_x[1] > 200) ft_x[1] = 200;
        else if (ft_x[1] == 228 && ft_x[0] > 200) ft_x[0] = 200;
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
            ct_sfx(4, SFX_BOOM, 0x1100, 108, ft_fx_x);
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
                ft_apply_hit(opp, i, sup ? 12 : 6, sup ? 6 : 4, 1, sup ? 14 : 10);
            }
        }
    }

draw_all:
    ft_finish_frame();
}

static void ft_vblank(void) {
    u16 k;
    if (title || clear || blanked) {
        ct_frame_begin();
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
            setScreenOn();
        }
        return;
    }
    if (ft_hud_dirty) {
        ft_hud_dirty = 0;
#ifdef LVLHUD_SIZE
        dmaCopyVram(ct_lvlhud + ft_stage * 16, HUDMAP_ADDR + 32 + 22, 16);
#endif
#ifdef LVLPAL_SIZE
        dmaCopyCGram(ct_lvlpal + ft_stage * 256, 0, 256);
#endif
    }
    if (ft_dlg_dirty) {
        ft_dlg_dirty = 0;
#ifdef LVLDLG_SIZE
        dmaCopyVram(ct_lvldlg + ft_dlg_idx * 56, HUDMAP_ADDR + 24 * 32 + 2, 56);
#endif
    }
    if (ft_bar_dirty) {
        u16 t10 = 0, t1 = ft_timer, s4 = ft_super[0] >> 2;
        ft_bar_dirty = 0;
        while (t1 >= 10) { t1 -= 10; t10++; }
        REG_VMAIN = 0x80;
        /* P1 9-tile floating SF2 life bar (row 2, cols 2..10 — drains inward toward center!) */
        REG_VMADDL = (HUDMAP_ADDR + 64 + 2) & 255;
        REG_VMADDH = (HUDMAP_ADDR + 64 + 2) >> 8;
        for (k = 0; k < 9; k++) {
            u16 lit = (k >= 9 - ft_seg0);
            REG_VMDATAL = lit ? 28 : 27;
            REG_VMDATAH = lit ? 0x24 : 0x2C;
        }
        /* Live 2-digit floating outlined 99s golden countdown clock (row 2, cols 15..16) */
        REG_VMADDL = (HUDMAP_ADDR + 64 + 15) & 255;
        REG_VMADDH = (HUDMAP_ADDR + 64 + 15) >> 8;
        REG_VMDATAL = (u8)(48 + t10); REG_VMDATAH = 0x24;
        REG_VMDATAL = (u8)(48 + t1);  REG_VMDATAH = 0x24;
        /* FOE 9-tile floating SF2 life bar (row 2, cols 21..29 — drains inward toward center!) */
        REG_VMADDL = (HUDMAP_ADDR + 64 + 21) & 255;
        REG_VMADDH = (HUDMAP_ADDR + 64 + 21) >> 8;
        for (k = 0; k < 9; k++) {
            u16 lit = (k < ft_seg1);
            REG_VMDATAL = lit ? 28 : 27;
            REG_VMDATAH = lit ? 0x24 : 0x2C;
        }
        /* Round-win gems directly below outer bar edges (row 3: P1 cols 2..3, FOE cols 28..29) */
        REG_VMADDL = (HUDMAP_ADDR + 96 + 2) & 255;
        REG_VMADDH = (HUDMAP_ADDR + 96 + 2) >> 8;
        for (k = 0; k < 2; k++) {
            REG_VMDATAL = (k < ft_wins[0]) ? 30 : 0;
            REG_VMDATAH = (k < ft_wins[0]) ? 0x24 : 0x00;
        }
        REG_VMADDL = (HUDMAP_ADDR + 96 + 28) & 255;
        REG_VMADDH = (HUDMAP_ADDR + 96 + 28) >> 8;
        for (k = 0; k < 2; k++) {
            REG_VMDATAL = (k < ft_wins[1]) ? 30 : 0;
            REG_VMDATAH = (k < ft_wins[1]) ? 0x28 : 0x00;
        }
        /* Bottom-left Super SF2 Turbo Overclock Meter (row 26, cols 5..8, 4 segments!) */
        REG_VMADDL = (HUDMAP_ADDR + 26 * 32 + 5) & 255;
        REG_VMADDH = (HUDMAP_ADDR + 26 * 32 + 5) >> 8;
        for (k = 0; k < 4; k++) {
            REG_VMDATAL = (k < s4) ? 28 : 27;
            REG_VMDATAH = (k < s4) ? 0x28 : 0x2C;
        }
    }
}

/* ------------------------------------------------------------------------
 * Session flow: title, pause, versus join, game over and clear.
 * ---------------------------------------------------------------------- */

#define FLOOR 191

static void spawn(Pilot *p, s16 x) {
    p->x = x;
    p->y20 = FLOOR * 20;
    p->held = 0;
    p->grounded = 1;
}

static void reset_stage(void) {
    spawn(&players[0], 40);
    spawn(&players[1], 72);
    active = 1;
    win_clock = 0;
    camera = ticks = clear = paused = 0;
    grade = result_dirty = 0;
    hud = HUDMAP_ADDR;
    hearts = 3;
    ft_reset();
}

static void show_title(void) {
    reset_stage();
    title = 1;
    hud = INTRO_ADDR;
}

static void step(void) {
    ct_input_frame();
    if (title) {
        if (!(ct_pad_down[0] & KEY_START) && !(pad_keys[1] & KEY_START))
            return;
        title = 0;
        hud = HUDMAP_ADDR;
#ifdef HAS_SCENE_SAVES
        if (ct_saved && ((pad_keys[0] & KEY_X) || (pad_keys[1] & KEY_X)))
            ft_load_stage(ft_saved_stage);
#endif
    } else if (ct_pad_down[0] & KEY_START) {
        if (!hearts) {
            reset_stage();
            return;
        }
        if (clear)
            reset_stage();
        else
            paused = !paused;
        return;
    }
    if (clear) {
        if (++win_clock >= 2 * WIN_TICKS)
            win_clock = 0;
        return;
    }
    if (paused || !hearts)
        return;
    if (active == 1 && (pad_keys[1] & KEY_START)) {
        active = 2;
        spawn(&players[1], (players[0].x & 255) > 223 ? players[0].x - 20 : players[0].x + 20);
    }
    scene_use = (pad_keys[0] & ~players[0].held & KEY_Y) ? 1 : 0;
    if (active == 2 && (pad_keys[1] & ~players[1].held & KEY_Y))
        scene_use |= 2;
    ft_step();
}

static void music(void) {
#ifdef HAS_SCORE /* the game ships a score (tools/score.py) */
    ct_music_frame(title ? 0 : (clear ? CT_CUE_JINGLE : CUE_STREET), paused,
                   blanked || reload || title);
#endif
    telemetry[CT_T_SFX_PITCH] = ct_music_effect;
    telemetry[CT_T_SCORE_CUE] = ct_music_cue;
    telemetry[CT_T_SCORE_STEP] = ct_music_beat;
    telemetry[CT_T_SCORE_PHASE] = ct_music_phase;
    telemetry[CT_T_SCORE_MASK] = ct_music_sustained;
    telemetry[CT_T_SCORE_EVENTS] = ct_music_attacks;
    telemetry[CT_T_AUDIO_FAULTS] = ct_audio_faults;
}

static void render(void) {
    telemetry[CT_T_SPRITE_DMA] = 0;
    telemetry[CT_T_X1] = players[0].x;
    telemetry[CT_T_Y1] = players[0].y20 / 20;
    telemetry[CT_T_X2] = players[1].x;
    telemetry[CT_T_Y2] = players[1].y20 / 20;
    telemetry[CT_T_CAMERA] = camera;
    telemetry[CT_T_CLEAR] = clear;
    telemetry[CT_T_TICKS] = ticks;
    telemetry[CT_T_PLAYERS] = active;
    telemetry[CT_T_PAUSED] = paused;
    telemetry[CT_T_AUDIO] = ct_sound;
    telemetry[CT_T_GROUNDED] = players[0].grounded;
    telemetry[CT_T_TITLE] = title;
    telemetry[CT_T_HEARTS] = hearts;
    telemetry[CT_T_GRADE] = grade;
    telemetry[CT_T_STREET_X1] = players[0].x;
    telemetry[CT_T_STREET_X2] = players[1].x;
    telemetry[CT_T_STREET_CAMERA] = camera;
    horizon = camera >> 1;
    telemetry[CT_T_HORIZON] = horizon & 255;
}

/* VBlank work that follows the session: title banner, BG1 reload after it,
 * results panel and the HUD status label. */
static void commit_screen(void) {
    u16 next_label;
    if (title) {
        reload = blanked = 0;
        ct_banner_commit();
        return;
    }
    if (ct_banner_leave(ct_colors, 0x17))
        reload = 1;
    if (blanked == 1) {
        dmaCopyVram(ct_street + STREET_SIZE / 2, STREET_ADDR + STREET_SIZE / 4, STREET_SIZE / 2);
        dmaCopyVram(ct_streetmap, STREETMAP_ADDR, STREETMAP_SIZE);
        blanked = 2;
    } else if (blanked == 2) {
        setScreenOn();
        blanked = 0;
    }
    if (reload) {
        setScreenOff();
        dmaCopyVram(ct_street, STREET_ADDR, STREET_SIZE / 2);
        reload = 0;
        blanked = 1;
    }
    if (result_dirty) {
        dmaCopyVram(ct_resultrows + (grade == 3 ? RESULTROWS_SIZE / 2 : 0), CLEARMAP_ADDR + 224,
                    RESULTROWS_SIZE / 2);
        result_dirty = 0;
    }
    next_label = !hearts ? PAGE_COUNT + 1 : (paused ? PAGE_COUNT + 2 :
        (scene_taken >= SCENE_GOAL && (scene_events & SCENE_REQUIRE) == SCENE_REQUIRE ? PAGE_COUNT : 0));
    if (label != next_label) {
        label = next_label;
        dmaCopyVram(ct_labels + label * 24, HUDMAP_ADDR + 130, 24);
    }
}

int main(void) {
    consoleInit();
#ifdef HAS_SCENE_SAVES
    ct_save_setup('C', 'F', 1, FT_STAGES, FT_STAGES, 0);
    ft_read_saves();
#endif
    ct_audio_boot(ct_tone, TONE_SIZE);
#ifdef HAS_SCORE
    if (!ct_sound || !ct_music_boot(ct_reed, REED_SIZE, ct_bass, BASS_SIZE, ct_brush, BRUSH_SIZE)) {
        ct_audio_faults = 1;
        ct_sound = 0;
    }
#endif
    /* ct_sample counts the first refusal; later samples are skipped. */
    if (ct_sound && ct_sample(SFX_BOOM, ct_sfxboom, SFXBOOM_SIZE))
        if (ct_sample(SFX_ZAP, ct_sfxzap, SFXZAP_SIZE))
            if (ct_sample(SFX_CLANG, ct_sfxclang, SFXCLANG_SIZE))
                ct_sample(SFX_ROAR, ct_sfxroar, SFXROAR_SIZE);
#ifdef HAS_SCORE
    ct_music_song(ct_phrases, cue_base, cue_steps, cue_period, cue_levels);
#endif
    oamInit(OBJ_SIZE16_L32, 3);
    setMode(BG_MODE1, 8);
    upload();
    bgSetGfxPtr(0, STREET_ADDR);
    bgSetGfxPtr(1, SKY_ADDR);
    bgSetGfxPtr(2, HUD_ADDR);
    bgSetMapPtr(0, STREETMAP_ADDR, SC_64x32);
    bgSetMapPtr(1, SKYMAP_ADDR, SC_64x32);
    ct_oam_park(108, 24);
#ifdef BANNER_SIZE /* the game has an illustrated title (art.title_banner) */
    ct_banner_setup(ct_banner, BANNER_SIZE, ct_bannermap, ct_bannerpal, STREET_ADDR, STREETMAP_ADDR);
#endif
    show_title();
    label = 0xffff;
    shown = hud;
    bgSetMapPtr(2, hud, SC_32x32);
    setMainScreen(0x17);
    setScreenOn();
    /* Start the first update on a full visible frame. */
    while (!(REG_HVBJOY & 0x80)) {
    }
    while (REG_HVBJOY & 0x80) {
    }
    while (1) {
        step();
        music();
        render();
        ct_game_wait();
        commit_screen();
        ft_vblank();
        if (hud != shown) {
            shown = hud;
            bgSetMapPtr(2, shown, SC_32x32);
        }
        ct_scroll_commit(camera, horizon, !title && !paused);
    }
    return 0;
}
