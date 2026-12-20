/* Shoot 'em up kit for CETRAS: horizontal scrolling, built on core/.
 *
 * Two ships, 8-way movement, three weapons and a charge beam, an
 * attachable option pod, enemy waves from ROM tables, area currents,
 * narrowing terrain, multi-phase bosses, a BCD score and journaled saves.
 *
 * The generated project.h supplies the asset symbols, the stage/wave/boss
 * tables and SHMUP_* constants (tools/scene_shmup.py). Everything else this
 * file needs comes from core. */
#include "cetras/core.h"
#include "project.h"

/* Kit settings (scene.shmup in game.json); defaults are the values used before they became data. */
#ifndef SHMUP_HEARTS
#define SHMUP_HEARTS 4
#endif

#define SH_BIG(id, x, y, slot, pal) ct_oam(id, x, y, CT_SLOT_TILE(slot), CT_OBJ_ATTR(pal, 3, 0), 1)

/* Sample ids loaded at boot (0 is the tone, 1..3 the score instruments). */
#define SFX_BOOM 4
#define SFX_ZAP 5
#define SFX_CLANG 6
#define SFX_ROAR 7
#define ICON 452

/* Game state read by the test harness (cetras/telemetry.h). */
u16 telemetry[CT_TELEMETRY_WORDS];
u16 scene_level, scene_upgrades, scene_shots_fired;
u16 scene_events, scene_taken, scene_use;
u16 sh_boss_state, sh_ink_ticks;

typedef struct {
    s16 x, y20;
    u16 held, grounded;
} Pilot;
static Pilot players[2];
static u16 title, clear, paused, hearts, immunity, active, ticks, grade, struck;
static u16 hud, shown, label, result_dirty, reload, blanked;
static s16 camera;
static u16 horizon;

static u16 sh_saved_stage, sh_saved_power;
static void sh_read_saves(void) {
    if (ct_save_load()) {
        sh_saved_stage = ct_save_byte(0);
        sh_saved_power = ct_save_byte(1);
    } else {
        sh_saved_stage = sh_saved_power = 0;
    }
}
static void sh_write_save(u16 stage, u16 power, u16 cleared) {
    u8 payload[3];
    payload[0] = (u8)stage;
    payload[1] = (u8)power;
    payload[2] = (u8)cleared;
    if (ct_save_store(payload, 3)) {
        sh_saved_stage = stage;
        sh_saved_power = power;
    }
}

/* Slot map in 16KB OBJ VRAM (actors, 32x32 slots 0..25):
 * 0..1: Hero frames | 2: 32x32 Wave Beam | 3..5: 32x32 Explosion frames 0..2
 * 6: Weaver/Jelly | 7: Striker/Nautilus | 8: Force Pod | 9: Relic/Crown
 * 10..13: Boss 1 (64x64) | 14..17: Boss 2 (64x64) | 18..21: Boss 3 (64x64)
 * 22: 8x8 bullet tiles (328/329 shot16, 330/331 twin16, 344/345/360/361 orb16, 346 orb8, 347 spread8)
 * 23: Turret/Mine | 24: Diver/Dart | 25: Destructible Terrain Block/Reef */
#define SH_TORP_L 328
#define SH_TORP_R 329
#define SH_TWIN_L 330
#define SH_TWIN_R 331
#define SH_ORB_TL 344
#define SH_ORB_TR 345
#define SH_ORB_BL 360
#define SH_ORB_BR 361
#define SH_ORB8   346
#define SH_PODSH  347
#define SH_BUBBLE 362
#define SH_DEPTH  363
#define SH_HOMING 376
#define SH_WARN   377
#define SH_WAKE   378
#define SH_FLASH  379

#define SH_MAX_ENEMIES 10
#define SH_MAX_PSHOTS  14
#define SH_MAX_ESHOTS  12
#define SH_MAX_EXPS    6
/* Optional scene effects (tools/scene_fx.py defines them when the game's
 * scene.graphics asks for them). Absent effects cost nothing at runtime. */
#ifndef SCENE_PARTICLE_COUNT
#define SCENE_PARTICLE_COUNT 0
#define SCENE_PARTICLE_VX 0
#define SCENE_PARTICLE_VY 0
#endif
#ifndef SCENE_FADE_TICKS
#define SCENE_FADE_TICKS 0
#endif
#ifndef SCENE_FX_WATER
#define SCENE_FX_WATER 0
#define SCENE_WATER_LINE 44
#define SCENE_WATER_CGADSUB 3
#define SCENE_WATER_CYAN 0xc0
#endif
#ifndef SHMUP_PLAYER_SPEED
#define SHMUP_PLAYER_SPEED 2
#endif
#ifndef SHMUP_CHARGE_TICKS
#define SHMUP_CHARGE_TICKS 20
#endif
#ifndef SHMUP_WAVE_DMG
#define SHMUP_WAVE_DMG 4
#endif

static u16 sh_stage_tick, sh_wave_idx, sh_power, sh_charge[2], sh_fire_cd[2], sh_bomb_cd[2];
static s16 sh_sub_x[2], sh_sub_y[2], sh_sub_x4[2], sh_sub_y4[2];
static u16 sh_muzzle[2], sh_gameover, sh_torp_unlocked, sh_torp_mode;
static u16 sh_chain, sh_chain_t, sh_overclock;
static s16 sh_ceil_y, sh_floor_y;

/* Physical R-Type Force Pod:
 * 0=none, 1=docked front, 2=launched/parked, 3=recalling, 4=docked rear */
static u16 sh_pod_state, sh_pod_owner, sh_pod_ram_cd, sh_pod_flash, sh_pod_launch_cd;
static s16 sh_pod_x, sh_pod_y, sh_pod_park_x, sh_pod_park_y;

/* Player shots (up to 16): 0..7 priority primary/pod, 8..15 spread/depth-charge
 * kind 0=torpedo, 1=twin laser, 2=spread/pod orb, 3=arcing depth-charge */
static u16 sh_ps_live[SH_MAX_PSHOTS], sh_ps_kind[SH_MAX_PSHOTS], sh_ps_age[SH_MAX_PSHOTS];
static s16 sh_ps_x[SH_MAX_PSHOTS], sh_ps_y[SH_MAX_PSHOTS], sh_ps_vx[SH_MAX_PSHOTS], sh_ps_vy[SH_MAX_PSHOTS];

/* 2 Charged 32x32 R-Type Wave Cannon Beams (one per player, 2 charge tiers) */
static u16 sh_wave_live[2], sh_wave_dmg[2], sh_wave_spd[2];
static s16 sh_wave_x[2], sh_wave_y[2];

/* Active enemies, turrets & destructible terrain blocks (up to 10)
 * kind: 0=weaver, 1=striker, 2=powerup, 3=turret/mine, 4=diver/dart, 5=destructible block/reef */
static u16 sh_en_live[SH_MAX_ENEMIES], sh_en_kind[SH_MAX_ENEMIES], sh_en_hp[SH_MAX_ENEMIES];
static u16 sh_en_tick[SH_MAX_ENEMIES], sh_en_fire[SH_MAX_ENEMIES], sh_en_cd[SH_MAX_ENEMIES], sh_en_flash[SH_MAX_ENEMIES];
static s16 sh_en_x[SH_MAX_ENEMIES], sh_en_y[SH_MAX_ENEMIES], sh_en_y0[SH_MAX_ENEMIES], sh_en_spd[SH_MAX_ENEMIES];

/* Enemy plasma orbs (up to 12, Q1 half-pixel fixed-point: 1-bit shift on 65816 for smooth rings & spirals!) */
static u16 sh_es_live[SH_MAX_ESHOTS], sh_es_big[SH_MAX_ESHOTS];
static s16 sh_es_x[SH_MAX_ESHOTS], sh_es_y[SH_MAX_ESHOTS];
static s16 sh_es_x2[SH_MAX_ESHOTS], sh_es_y2[SH_MAX_ESHOTS];
static s8 sh_es_vx2[SH_MAX_ESHOTS], sh_es_vy2[SH_MAX_ESHOTS];

/* 4 damped thermal explosion spark particles (OAM 100..103, zero Q4 shifts!) */
#define SH_MAX_SPARKS 4
static u16 sh_sp_t[SH_MAX_SPARKS], sh_sp_wr, sh_sp_on;
static s16 sh_sp_x[SH_MAX_SPARKS], sh_sp_y[SH_MAX_SPARKS];
static s8 sh_sp_vx[SH_MAX_SPARKS], sh_sp_vy[SH_MAX_SPARKS];

/* 3-frame 32x32 animated explosions (up to 6) */
static u16 sh_ex_live[SH_MAX_EXPS], sh_ex_tick[SH_MAX_EXPS];
static s16 sh_ex_x[SH_MAX_EXPS], sh_ex_y[SH_MAX_EXPS];

/* 64x64 Boss state (sh_boss_state & sh_ink_ticks declared in main.c before score.h):
 * 0=none, 1=entering, 2=active, 3=dying chain-explosions, 4=relic drop */
static u16 sh_boss_hp, sh_boss_max, sh_boss_tick, sh_boss_cd, sh_boss_flash, sh_boss_dir;
static u16 sh_boss_phase2, sh_boss_pat, sh_boss_suction;
static s16 sh_boss_x, sh_boss_y;

/* Victory Relic drop after final boss */
static u16 sh_crown_live;
static s16 sh_crown_x, sh_crown_y;

/* Active underwater current visualization */
static u16 sh_cur_vis;
static s16 sh_cur_vis_x, sh_cur_vis_dy;

/* Live 5-digit BCD score (zero divisions on 65816!) + HUD trackers + 1-per-frame SFX priority queue */
static u8 sh_score_d[5];
static u16 sh_score_dirty, sh_hud_dirty, sh_warn_dirty, sh_wave_bar_shown, sh_boss_bar_shown;
static u16 sh_en_active;
static const s8 sh_sin[16] = {0, 6, 11, 14, 16, 14, 11, 6, 0, -6, -11, -14, -16, -14, -11, -6};
static const s8 sh_ring32[32] = {
    0, 1, 2, 3, 4, 4, 5, 5, 5, 5, 5, 4, 4, 3, 2, 1,
    0, -1, -2, -3, -4, -4, -5, -5, -5, -5, -5, -4, -4, -3, -2, -1
};
static const s8 sh_sp_dx[4] = { 3, -3, 2, -2 };
static const s8 sh_sp_dy[4] = { -2, -3, 3, 2 };

static void sh_spawn_sparks(s16 x, s16 y, u16 n) {
    u16 k;
    for (k = 0; k < n; k++) {
        u16 s = sh_sp_wr;
        u16 d = (k + (ticks & 3)) & 3;
        sh_sp_x[s] = x;
        sh_sp_y[s] = y;
        sh_sp_vx[s] = sh_sp_dx[d];
        sh_sp_vy[s] = sh_sp_dy[d];
        sh_sp_t[s] = 12;
        sh_sp_wr = (s + 1) & 3;
    }
    sh_sp_on = 12;
}

static void sh_add_score(u16 tens) {
    ct_bcd_add(sh_score_d, 5, 3, tens);
    sh_score_dirty = 1;
}

static void sh_kill_score(u16 base_tens) {
    u16 pts;
    if (sh_chain < 4) sh_chain++;
    sh_chain_t = 90;
    pts = (sh_chain == 1) ? base_tens : ((sh_chain == 2) ? (base_tens << 1) : ((sh_chain == 3) ? ((base_tens << 1) + base_tens) : (base_tens << 2)));
    sh_add_score(pts);
}





static u16 sh_nearest_player(s16 ex) {
    s16 d0, d1;
    if (active < 2)
        return 0;
    d0 = sh_sub_x[0] - ex;
    if (d0 < 0) d0 = -d0;
    d1 = sh_sub_x[1] - ex;
    if (d1 < 0) d1 = -d1;
    return d1 < d0 ? 1 : 0;
}




static void sh_spawn_exp(s16 x, s16 y) {
    u16 i, pick = 0, oldest = 0;
    for (i = 0; i < SH_MAX_EXPS; i++) {
        if (!sh_ex_live[i]) {
            pick = i;
            break;
        }
        if (sh_ex_tick[i] >= oldest) {
            oldest = sh_ex_tick[i];
            pick = i;
        }
    }
    sh_ex_live[pick] = 1;
    sh_ex_tick[pick] = 0;
    sh_ex_x[pick] = x;
    sh_ex_y[pick] = y;
    sh_spawn_sparks(x, y, 3);
}

static void sh_spawn_pshot(s16 x, s16 y, s16 vx, s16 vy, u16 kind) {
    u16 i, start, end;
    /* Reserve slots 0..7 for primary lasers/torpedoes; 8..15 for spread/depth-charges
     * so Lv2 spread fire NEVER starves primary twin lasers or P2 in co-op. */
    if (kind <= 1) {
        start = 0;
        end = 12;
    } else {
        start = 8;
        end = SH_MAX_PSHOTS;
    }
    for (i = start; i < end; i++) {
        if (!sh_ps_live[i]) {
            sh_ps_live[i] = 1;
            sh_ps_kind[i] = kind;
            sh_ps_age[i] = 0;
            sh_ps_x[i] = x;
            sh_ps_y[i] = y;
            sh_ps_vx[i] = vx;
            sh_ps_vy[i] = vy;
            return;
        }
    }
}

static void sh_spawn_eshot2(s16 x, s16 y, s8 vx2, s8 vy2, u16 big_orb) {
    u16 i;
    for (i = 0; i < SH_MAX_ESHOTS; i++) {
        if (!sh_es_live[i]) {
            sh_es_live[i] = 1;
            sh_es_big[i] = big_orb;
            sh_es_x[i] = x;
            sh_es_y[i] = y;
            sh_es_x2[i] = (s16)(x << 1);
            sh_es_y2[i] = (s16)(y << 1);
            sh_es_vx2[i] = vx2;
            sh_es_vy2[i] = vy2;
            return;
        }
    }
}

static void sh_spawn_eshot(s16 x, s16 y, s16 vx, s16 vy, u16 big_orb) {
    sh_spawn_eshot2(x, y, (s8)(vx << 1), (s8)(vy << 1), big_orb);
}

static void sh_spawn_ring(s16 x, s16 y, u16 count, u16 phase, u16 spd_mul) {
    u16 k, step = (count >= 6) ? 5 : 8, a = phase & 31;
    (void)spd_mul;
    for (k = 0; k < count; k++) {
        sh_spawn_eshot2(x, y, sh_ring32[(a + 8) & 31], sh_ring32[a], 0);
        a = (a + step) & 31;
    }
}

static void sh_spawn_enemy_runtime(u16 kind, s16 x, s16 y, u16 hp, s16 spd, u16 fire) {
    u16 i;
    for (i = 0; i < SH_MAX_ENEMIES; i++) {
        if (!sh_en_live[i]) {
            sh_en_live[i] = 1;
            sh_en_kind[i] = kind;
            sh_en_x[i] = x;
            sh_en_y[i] = y;
            sh_en_y0[i] = y;
            sh_en_hp[i] = hp;
            sh_en_spd[i] = spd;
            sh_en_fire[i] = fire;
            sh_en_cd[i] = fire ? (fire > 24 ? 18 : fire) : 20;
            sh_en_tick[i] = 0;
            sh_en_flash[i] = 0;
            return;
        }
    }
}

static void sh_load_stage(u16 st) {
    u16 i;
    scene_level = st;
    sh_stage_tick = 0;
    sh_wave_idx = 0;
    sh_wave_live[0] = sh_wave_live[1] = 0;
    sh_boss_state = 0;
    sh_boss_hp = 0;
    sh_boss_max = sh_b_hp[st];
    sh_boss_tick = 0;
    sh_boss_cd = 24;
    sh_boss_flash = 0;
    sh_boss_dir = 0;
    sh_boss_phase2 = 0;
    sh_boss_pat = 0;
    sh_boss_suction = 0;
    sh_ink_ticks = 0;
    sh_crown_live = 0;
    sh_cur_vis = 0;
    sh_gameover = 0;
    camera = 0;
    for (i = 0; i < SH_MAX_ENEMIES; i++) sh_en_live[i] = 0;
    for (i = 0; i < SH_MAX_PSHOTS; i++) sh_ps_live[i] = 0;
    for (i = 0; i < SH_MAX_ESHOTS; i++) sh_es_live[i] = 0;
    for (i = 0; i < SH_MAX_EXPS; i++) sh_ex_live[i] = 0;
    for (i = 0; i < SH_MAX_SPARKS; i++) sh_sp_t[i] = 0;
    sh_sp_wr = 0;
    sh_sp_on = 0;
    sh_chain = 0;
    sh_chain_t = 0;
    sh_overclock = 0;
    /* Clear OAM high-table size/sign bits once for small 8x8 slots 24..127 (bytes 518..543) */
    for (i = 518; i < 544; i++) oamMemory[i] = 0;
    sh_sub_x[0] = 44;  sh_sub_y[0] = 112;
    sh_sub_x[1] = 44;  sh_sub_y[1] = 144;
    sh_sub_x4[0] = 44 << 4;  sh_sub_y4[0] = 112 << 4;
    sh_sub_x4[1] = 44 << 4;  sh_sub_y4[1] = 144 << 4;
    sh_charge[0] = sh_charge[1] = 0;
    sh_fire_cd[0] = sh_fire_cd[1] = 0;
    sh_bomb_cd[0] = sh_bomb_cd[1] = 0;
    sh_muzzle[0] = sh_muzzle[1] = 0;
    sh_ceil_y = 46;
    sh_floor_y = 178;
    if (sh_power && !sh_pod_state) {
        sh_pod_state = 1;
        sh_pod_owner = 0;
        sh_pod_x = sh_sub_x[0] + 22;
        sh_pod_y = sh_sub_y[0];
    } else if (sh_pod_state == 2 || sh_pod_state == 3) {
        sh_pod_state = 1;
        sh_pod_x = sh_sub_x[sh_pod_owner] + 22;
        sh_pod_y = sh_sub_y[sh_pod_owner];
    }
    players[0].x = 44;
    players[0].y20 = 112 * 20;
    players[1].x = 44;
    players[1].y20 = 144 * 20;
    sh_hud_dirty = 1;
    sh_score_dirty = 1;
    sh_warn_dirty = 0;
    sh_wave_bar_shown = 99;
    sh_boss_bar_shown = 99;
}

static void sh_reset(void) {
    u16 i;
    if (sh_gameover && !title) {
        /* Retry current depth cleanly with 4 fresh hearts */
        hearts = SHMUP_HEARTS;
        immunity = 48;
        sh_gameover = 0;
        for (i = 0; i < 5; i++) sh_score_d[i] = 0;
        sh_load_stage(scene_level);
        return;
    }
    scene_events = 0;
    scene_taken = 0;
    scene_shots_fired = 0;
    sh_power = 0;
    sh_torp_unlocked = 0;
    sh_torp_mode = 0;
    sh_pod_state = 0;
    sh_pod_owner = 0;
    sh_pod_ram_cd = 0;
    sh_pod_flash = 0;
    sh_pod_launch_cd = 0;
    scene_upgrades = 0;
    hearts = SHMUP_HEARTS;
    immunity = 0;
    sh_gameover = 0;
    for (i = 0; i < 5; i++) sh_score_d[i] = 0;
    sh_read_saves();
    if (!title && (pad_keys[0] & KEY_X) && ct_saved && sh_saved_stage < SHMUP_STAGES) {
        sh_power = sh_saved_power;
        scene_upgrades = sh_power ? 15 : 0;
        if (sh_power) sh_pod_state = 1;
        sh_load_stage(sh_saved_stage);
        return;
    }
    sh_load_stage(0);
}

static void sh_hurt(u16 who) {
    if (immunity || !hearts)
        return;
    immunity = 68;
    struck = who;
    sh_spawn_exp(sh_sub_x[who], sh_sub_y[who]);
    ct_shake(10, 3);
    ct_hitstop(2);
    ct_sfx(5, SFX_BOOM, 0x0B00, 122, sh_sub_x[who]);
    /* Real arcade stakes: getting hit downgrades Lv2->Lv1 (knocks docked pod loose) or destroys Lv1 Force Pod! */
    if (who == sh_pod_owner) {
        if (sh_power >= 2) {
            sh_power = 1;
            if (sh_pod_state == 1 || sh_pod_state == 4) {
                sh_pod_state = 2;
                sh_pod_park_x = sh_pod_x + 36;
                if (sh_pod_park_x > 210) sh_pod_park_x = 210;
                sh_pod_park_y = sh_pod_y;
                sh_pod_launch_cd = 18;
            }
        } else if (sh_power == 1) {
            sh_power = 0;
            sh_pod_state = 0;
            scene_upgrades = 0;
        }
    }
    if (!--hearts) {
        sh_gameover = 1;
        sh_warn_dirty = 2;
        sh_ink_ticks = 0;
    }
}

static void sh_damage_boss(u16 dmg) {
    if (sh_boss_state != 2)
        return;
    sh_boss_flash = 5;
    if (sh_boss_hp > dmg) {
        sh_boss_hp -= dmg;
        if (!sh_boss_phase2 && sh_boss_hp <= (sh_boss_max >> 1)) {
            sh_boss_phase2 = 1;
            ct_shake(14, 3);
            ct_sfx(6, SFX_ROAR, 0x0D00, 124, sh_boss_x);
        } else {
            ct_sfx(4, SFX_CLANG, 0x1200, 86, sh_boss_x);
        }
    } else {
        sh_boss_hp = 0;
        sh_boss_state = 3;
        sh_boss_tick = 0;
        sh_boss_suction = 0;
        sh_ink_ticks = 0;
        scene_events |= (1u << scene_level);
        scene_taken++;
        sh_add_score(100);
        sh_spawn_exp(sh_boss_x, sh_boss_y);
        ct_shake(28, 3);
        ct_hitstop(3);
        ct_sfx(5, SFX_BOOM, 0x0800, 127, sh_boss_x);
    }
}

static void sh_fire_weapons(u16 i) {
    s16 sx = sh_sub_x[i];
    s16 sy = sh_sub_y[i];
    scene_shots_fired++;
    sh_muzzle[i] = 3;
    if (sh_power >= 2) {
        sh_spawn_pshot(sx + 16, sy, 7, 0, 1);
        if (sh_torp_mode) {
            sh_spawn_pshot(sx + 10, sy - 8, 5, -1, 4);
            sh_spawn_pshot(sx + 10, sy + 8, 5, 1, 4);
        } else {
            sh_spawn_pshot(sx + 12, sy - 6, 6, -1, 2);
            sh_spawn_pshot(sx + 12, sy + 6, 6, 1, 2);
            sh_spawn_pshot(sx + 10, sy - 10, 5, -2, 2);
            sh_spawn_pshot(sx + 10, sy + 10, 5, 2, 2);
        }
        ct_sfx(3, SFX_ZAP, 0x1500, 86, sx);
    } else if (sh_power == 1) {
        sh_spawn_pshot(sx + 16, sy, 7, 0, 1);
        if (sh_torp_mode) {
            sh_spawn_pshot(sx + 10, sy - 7, 5, -1, 4);
            sh_spawn_pshot(sx + 10, sy + 7, 5, 1, 4);
        } else {
            sh_spawn_pshot(sx + 12, sy - 6, 6, -1, 2);
            sh_spawn_pshot(sx + 12, sy + 6, 6, 1, 2);
        }
        ct_sfx(3, SFX_ZAP, 0x1380, 84, sx);
    } else {
        sh_spawn_pshot(sx + 16, sy, 6, 0, 0);
        if (sh_torp_mode)
            sh_spawn_pshot(sx + 10, sy + 6, 5, 0, 4);
        ct_sfx(3, SFX_ZAP, 0x1200, 80, sx);
    }
    /* Launched Force Pod fires a synced forward twin bolt; rear-docked pod fires a tail bolt! */
    if (i == sh_pod_owner && sh_pod_state == 2) {
        sh_spawn_pshot(sh_pod_x + 14, sh_pod_y, 7, 0, 1);
    } else if (i == sh_pod_owner && sh_pod_state == 4) {
        sh_spawn_pshot(sh_pod_x - 12, sh_pod_y, -6, 0, 2);
    }
}

static void sh_step_players(void) {
    u16 i, pad, prev, fresh, fire, prev_y, max_charge;
    s16 spd_c, spd_d, fspd_c, fspd_d, vx4, vy4;
    spd_c = (s16)(SHMUP_PLAYER_SPEED << 4);
    spd_d = (s16)((spd_c * 11) >> 4);
    fspd_c = spd_d;
    fspd_d = (s16)((spd_d * 11) >> 4);
    max_charge = SHMUP_CHARGE_TICKS << 1;
    for (i = 0; i < active; i++) {
        pad = pad_keys[i];
        prev = players[i].held;
        fresh = pad & ~prev;
        prev_y = prev & KEY_Y;
        players[i].held = pad;

        vx4 = 0;
        vy4 = 0;
        if (pad & KEY_LEFT)  vx4 = -1;
        if (pad & KEY_RIGHT) vx4 = 1;
        if (pad & KEY_UP)    vy4 = -1;
        if (pad & KEY_DOWN)  vy4 = 1;
        if (vx4 && vy4) {
            s16 d = (sh_charge[i] >= 10) ? fspd_d : spd_d;
            sh_sub_x4[i] += vx4 > 0 ? d : -d;
            sh_sub_y4[i] += vy4 > 0 ? d : -d;
        } else {
            s16 c = (sh_charge[i] >= 10) ? fspd_c : spd_c;
            if (vx4) sh_sub_x4[i] += vx4 > 0 ? c : -c;
            if (vy4) sh_sub_y4[i] += vy4 > 0 ? c : -c;
        }
        /* Boss 0 Phase-2 Abyssal Suction pulls subs gently right during jaw charge */
        if (sh_boss_suction)
            sh_sub_x4[i] += 7;

        {
            u16 ci, cbase = sh_cur_base[scene_level], ccnt = sh_cur_count[scene_level];
            s16 cur_x = sh_sub_x4[i] >> 4;
            for (ci = 0; ci < ccnt; ci++) {
                u16 idx = cbase + ci;
                if (sh_stage_tick >= sh_c_start[idx] && sh_stage_tick <= sh_c_end[idx]) {
                    if (i == 0) {
                        sh_cur_vis = 1;
                        sh_cur_vis_x = (s16)((sh_c_xmin[idx] + sh_c_xmax[idx]) >> 1);
                        sh_cur_vis_dy = sh_c_dy[idx];
                    }
                    if (cur_x >= (s16)sh_c_xmin[idx] && cur_x <= (s16)sh_c_xmax[idx]) {
                        s16 cdx = sh_c_dx[idx], cdy = sh_c_dy[idx];
                        if (cdx) sh_sub_x4[i] += cdx > 0 ? 6 : -6;
                        if (cdy) sh_sub_y4[i] += cdy > 0 ? 7 : -7;
                    }
                }
            }
        }

        if (sh_sub_x4[i] < (22 << 4))  sh_sub_x4[i] = 22 << 4;
        if (sh_sub_x4[i] > (220 << 4)) sh_sub_x4[i] = 220 << 4;
        if (sh_sub_y4[i] < (sh_ceil_y << 4))  sh_sub_y4[i] = sh_ceil_y << 4;
        if (sh_sub_y4[i] > (sh_floor_y << 4)) sh_sub_y4[i] = sh_floor_y << 4;
        sh_sub_x[i] = sh_sub_x4[i] >> 4;
        sh_sub_y[i] = sh_sub_y4[i] >> 4;
        players[i].x = camera + sh_sub_x[i];
        players[i].y20 = sh_sub_y[i] * 20;
        players[i].grounded = 0;

        if (sh_fire_cd[i]) sh_fire_cd[i]--;
        if (sh_bomb_cd[i]) sh_bomb_cd[i]--;
        if (sh_muzzle[i])  sh_muzzle[i]--;

        /* Select toggles between Spread Laser and Homing Torpedoes once unlocked! */
        if (sh_torp_unlocked && (fresh & KEY_SELECT)) {
            sh_torp_mode ^= 1;
            ct_sfx(7, SFX_CLANG, sh_torp_mode ? 0x1B00 : 0x1500, 88, sh_sub_x[i]);
        }

        /* L, R, or X toggles physical Force Pod: Docked (front/rear) <-> Parked <-> Recall! */
        if (sh_pod_state && (fresh & (KEY_L | KEY_R | KEY_X))) {
            sh_pod_owner = i;
            if (sh_pod_state == 1 || sh_pod_state == 4) {
                s16 dir = (sh_pod_state == 4) ? -54 : 74;
                sh_pod_state = 2;
                sh_pod_park_x = sh_sub_x[i] + dir;
                if (sh_pod_park_x < 34) sh_pod_park_x = 34;
                if (sh_pod_park_x > 214) sh_pod_park_x = 214;
                sh_pod_park_y = sh_sub_y[i];
                sh_pod_launch_cd = 16;
                ct_sfx(7, SFX_CLANG, 0x1600, 96, sh_pod_x);
            } else {
                sh_pod_state = 3;
                ct_sfx(7, SFX_CLANG, 0x1100, 96, sh_pod_x);
            }
        }

        /* A button: arcing underwater Depth-Charge (sinks onto seafloor mines & coral reefs!) */
        if ((pad & KEY_A) && !sh_bomb_cd[i]) {
            sh_bomb_cd[i] = 18;
            scene_shots_fired++;
            sh_spawn_pshot(sh_sub_x[i] + 8, sh_sub_y[i] + 8, 3, -1, 3);
            ct_sfx(3, SFX_ZAP, 0x0E00, 78, sh_sub_x[i]);
        }

        /* Press/hold Y: instant shot + 2-tier WAVE charge (Tier 1 at SHMUP_CHARGE_TICKS, Tier 2 MAX at 2x)! */
        fire = (pad & KEY_Y) != 0;
        if (fire && !prev_y && !sh_fire_cd[i]) {
            sh_fire_cd[i] = 7;
            sh_fire_weapons(i);
        }
        if (fire) {
            if (sh_charge[i] < max_charge) {
                sh_charge[i]++;
                if (sh_charge[i] == max_charge)
                    ct_sfx(7, SFX_CLANG, 0x1D00, 88, sh_sub_x[i]);
            }
            if (!sh_fire_cd[i] && sh_charge[i] < SHMUP_CHARGE_TICKS) {
                sh_fire_cd[i] = 10;
                scene_shots_fired++;
                sh_muzzle[i] = 2;
                sh_spawn_pshot(sh_sub_x[i] + 16, sh_sub_y[i], sh_power ? 7 : 6, 0, sh_power ? 1 : 0);
                ct_sfx(3, SFX_ZAP, 0x1280, 72, sh_sub_x[i]);
            }
        } else {
            if (sh_charge[i] >= SHMUP_CHARGE_TICKS && !sh_wave_live[i]) {
                u16 tier2 = sh_charge[i] >= max_charge;
                sh_wave_live[i] = 1;
                sh_wave_dmg[i] = SHMUP_WAVE_DMG + (sh_power >= 2 ? 2 : 0) + (tier2 ? 3 : 0);
                sh_wave_spd[i] = tier2 ? 8 : 7;
                sh_wave_x[i] = sh_sub_x[i] + 22;
                sh_wave_y[i] = sh_sub_y[i];
                scene_shots_fired++;
                ct_shake(tier2 ? 10 : 6, tier2 ? 3 : 2);
                ct_sfx(6, SFX_ROAR, tier2 ? 0x1680 : 0x1400, tier2 ? 124 : 118, sh_sub_x[i]);
            }
            sh_charge[i] = 0;
        }
        /* B button: blistering rapid-fire button */
        if ((pad & KEY_B) && !sh_fire_cd[i]) {
            sh_fire_cd[i] = 7;
            sh_fire_weapons(i);
        }
    }
}

static void sh_step_pod(void) {
    u16 j, own = sh_pod_owner < active ? sh_pod_owner : 0;
    s16 dx, dy;
    if (!sh_pod_state)
        return;
    if (sh_pod_ram_cd) sh_pod_ram_cd--;
    if (sh_pod_flash)  sh_pod_flash--;
    if (sh_pod_launch_cd) sh_pod_launch_cd--;
    if (sh_pod_state == 1) {
        sh_pod_x = sh_sub_x[own] + 22;
        sh_pod_y = sh_sub_y[own];
    } else if (sh_pod_state == 4) {
        sh_pod_x = sh_sub_x[own] - 22;
        sh_pod_y = sh_sub_y[own];
    } else if (sh_pod_state == 2) {
        /* Slide cleanly to parked lane and HOLD position so you can dodge freely! */
        if (sh_pod_x < sh_pod_park_x - 3) sh_pod_x += 4;
        else if (sh_pod_x > sh_pod_park_x + 3) sh_pod_x -= 4;
        else sh_pod_x = sh_pod_park_x;
        sh_pod_y = sh_pod_park_y + (sh_sin[(sh_stage_tick >> 3) & 15] >> 3);
        /* Touch-docking: flying into a parked pod attaches it to your front OR rear! */
        if (!sh_pod_launch_cd) {
            for (j = 0; j < active; j++) {
                dx = sh_pod_x - sh_sub_x[j];
                dy = sh_pod_y - sh_sub_y[j];
                if (dx >= -18 && dx <= 18 && dy >= -14 && dy <= 14) {
                    sh_pod_owner = j;
                    sh_pod_state = (dx < 0) ? 4 : 1;
                    sh_pod_flash = 4;
                    ct_sfx(7, SFX_CLANG, 0x1800, 90, sh_pod_x);
                    break;
                }
            }
        }
    } else {
        /* Recall toward owner: docks FRONT if approaching from right, REAR if from left! */
        s16 want_rear = sh_pod_x < sh_sub_x[own];
        s16 tx = sh_sub_x[own] + (want_rear ? -22 : 22);
        if (sh_pod_x > tx + 4) sh_pod_x -= 5;
        else if (sh_pod_x < tx - 4) sh_pod_x += 5;
        else sh_pod_x = tx;
        if (sh_pod_y > sh_sub_y[own] + 3) sh_pod_y -= 4;
        else if (sh_pod_y < sh_sub_y[own] - 3) sh_pod_y += 4;
        else sh_pod_y = sh_sub_y[own];
        if (sh_pod_x == tx && sh_pod_y == sh_sub_y[own]) {
            sh_pod_state = want_rear ? 4 : 1;
            ct_sfx(7, SFX_CLANG, 0x1800, 88, sh_pod_x);
        }
    }
    /* Force Pod safely scrapes cavern ceilings & seabed ridges without taking damage! */
    if (sh_pod_y < sh_ceil_y + 4) {
        sh_pod_y = sh_ceil_y + 4;
        if (!(ticks & 7)) sh_pod_flash = 2;
    }
    if (sh_pod_y > sh_floor_y - 4) {
        sh_pod_y = sh_floor_y - 4;
        if (!(ticks & 7)) sh_pod_flash = 2;
    }
    if (!sh_pod_ram_cd) {
        for (j = 0; j < SH_MAX_ENEMIES; j++) {
            if (!sh_en_live[j] || sh_en_kind[j] == 2 || sh_en_kind[j] == 6) continue;
            dx = sh_pod_x - sh_en_x[j];
            dy = sh_pod_y - sh_en_y[j];
            if (dx >= -13 && dx <= 13 && dy >= -12 && dy <= 12) {
                sh_pod_ram_cd = (sh_pod_state == 2) ? 10 : 14;
                sh_pod_flash = 4;
                sh_en_flash[j] = 4;
                if (sh_en_hp[j] > 1) {
                    sh_en_hp[j] -= 1;
                    ct_sfx(4, SFX_CLANG, 0x1400, 84, sh_pod_x);
                } else {
                    sh_en_live[j] = 0;
                    scene_taken++;
                    sh_kill_score(sh_en_kind[j] == 5 ? 15 : 10);
                    sh_spawn_exp(sh_en_x[j], sh_en_y[j]);
                    ct_sfx(5, SFX_BOOM, 0x1200, 102, sh_en_x[j]);
                }
                break;
            }
        }
        if (!sh_pod_ram_cd && sh_pod_state == 2 && sh_boss_state == 2) {
            dx = sh_pod_x - sh_boss_x;
            dy = sh_pod_y - sh_boss_y;
            if (dx >= -32 && dx <= 28 && dy >= -28 && dy <= 28) {
                sh_pod_ram_cd = 12;
                sh_pod_flash = 4;
                sh_damage_boss(1);
            }
        }
    }
}

static void sh_step_pshots(void) {
    u16 i, j, w;
    s16 px, py, dx, dy;
    for (i = 0; i < SH_MAX_PSHOTS; i++) {
        if (!sh_ps_live[i]) continue;
        sh_ps_age[i]++;
        if (sh_ps_kind[i] == 3) {
            if (!(sh_ps_age[i] & 3) && sh_ps_vy[i] < 4)
                sh_ps_vy[i]++;
        } else if (sh_ps_kind[i] == 4 && !(sh_ps_age[i] & 1)) {
            /* Homing Torpedo: tracks nearest live enemy ahead or boss smoothly */
            s16 ty = -1, best = 300;
            if (sh_boss_state == 2) {
                ty = sh_boss_y;
            } else if (sh_en_active) {
                for (j = 0; j < SH_MAX_ENEMIES; j++) {
                    if (!sh_en_live[j] || sh_en_kind[j] == 2 || sh_en_kind[j] == 6) continue;
                    if (sh_en_x[j] >= sh_ps_x[i] - 8) {
                        dx = sh_en_x[j] - sh_ps_x[i];
                        if (dx < best) {
                            best = dx;
                            ty = sh_en_y[j];
                        }
                    }
                }
            }
            if (ty >= 0) {
                if (sh_ps_y[i] < ty - 4 && sh_ps_vy[i] < 3) sh_ps_vy[i]++;
                else if (sh_ps_y[i] > ty + 4 && sh_ps_vy[i] > -3) sh_ps_vy[i]--;
            }
        }
        px = sh_ps_x[i] + sh_ps_vx[i];
        py = sh_ps_y[i] + sh_ps_vy[i];
        /* Arcing Depth-Charges bounce forward along cavern seabed ridges! */
        if (sh_ps_kind[i] == 3 && py >= sh_floor_y && sh_ps_vy[i] > 0 && sh_ps_age[i] < 42) {
            py = sh_floor_y - 1;
            sh_ps_vy[i] = -2;
            sh_ps_vx[i] = 3;
            ct_sfx(4, SFX_CLANG, 0x1600, 66, px);
        }
        if (px < -8 || px > 260 || py < 40 || py > 192) {
            sh_ps_live[i] = 0;
            continue;
        }
        sh_ps_x[i] = px;
        sh_ps_y[i] = py;
        if (sh_en_active) {
            for (j = 0; j < SH_MAX_ENEMIES; j++) {
                if (!sh_en_live[j] || sh_en_kind[j] == 2 || sh_en_kind[j] == 6) continue;
                dx = px - sh_en_x[j];
                if (dx < -16 || dx > 16) continue;
                dy = py - sh_en_y[j];
                if (dy < -15 || dy > 15) continue;
                {
                    u16 dmg = (sh_ps_kind[i] == 1 || sh_ps_kind[i] == 3) ? 2 : 1;
                    sh_ps_live[i] = 0;
                    sh_en_flash[j] = 4;
                    if (sh_en_hp[j] > dmg) {
                        sh_en_hp[j] -= dmg;
                        ct_sfx(4, SFX_CLANG, 0x1500, 76, sh_en_x[j]);
                    } else {
                        sh_en_live[j] = 0;
                        scene_taken++;
                        sh_kill_score(sh_en_kind[j] == 3 || sh_en_kind[j] == 5 ? 15 : 10);
                        sh_spawn_exp(sh_en_x[j], sh_en_y[j]);
                        if (sh_en_kind[j] == 5 || sh_en_kind[j] == 3)
                            ct_shake(5, 2);
                        ct_sfx(5, SFX_BOOM, sh_en_kind[j] == 5 ? 0x0D00 : 0x1100, 106, sh_en_x[j]);
                    }
                    break;
                }
            }
            if (!sh_ps_live[i]) continue;
        }
        if (sh_boss_state == 2) {
            dx = px - sh_boss_x;
            if (dx >= -30 && dx <= 28) {
                dy = py - sh_boss_y;
                if (dy >= -28 && dy <= 28) {
                    u16 dmg = (sh_ps_kind[i] == 1 || sh_ps_kind[i] == 3) ? 2 : 1;
                    sh_ps_live[i] = 0;
                    sh_damage_boss(dmg);
                }
            }
        }
    }
    for (w = 0; w < 2; w++) {
        if (!sh_wave_live[w]) continue;
        sh_wave_x[w] += sh_wave_spd[w];
        if (sh_wave_x[w] > 268) {
            sh_wave_live[w] = 0;
            continue;
        }
        for (j = 0; j < SH_MAX_ENEMIES; j++) {
            if (!sh_en_live[j] || sh_en_kind[j] == 2 || sh_en_kind[j] == 6 || sh_en_flash[j]) continue;
            dx = sh_wave_x[w] - sh_en_x[j];
            dy = sh_wave_y[w] - sh_en_y[j];
            if (dx >= -22 && dx <= 22 && dy >= -22 && dy <= 22) {
                sh_en_flash[j] = 4;
                if (sh_en_hp[j] > sh_wave_dmg[w]) {
                    sh_en_hp[j] -= sh_wave_dmg[w];
                    ct_sfx(4, SFX_CLANG, 0x1300, 96, sh_en_x[j]);
                } else {
                    sh_en_live[j] = 0;
                    scene_taken++;
                    sh_kill_score(20);
                    sh_spawn_exp(sh_en_x[j], sh_en_y[j]);
                    ct_shake(4, 2);
                    ct_sfx(5, SFX_BOOM, 0x0F00, 114, sh_en_x[j]);
                }
            }
        }
        /* Tier-2 Wave Cannon cancels small enemy bullets for +5 tens BCD + spark burst! */
        if (sh_wave_spd[w] >= 8) {
            for (j = 0; j < SH_MAX_ESHOTS; j++) {
                if (!sh_es_live[j] || sh_es_big[j]) continue;
                dx = sh_wave_x[w] - sh_es_x[j];
                dy = sh_wave_y[w] - sh_es_y[j];
                if (dx >= -20 && dx <= 20 && dy >= -20 && dy <= 20) {
                    sh_es_live[j] = 0;
                    sh_add_score(5);
                    sh_spawn_sparks(sh_es_x[j], sh_es_y[j], 2);
                }
            }
        }
        if (sh_boss_state == 2) {
            dx = sh_wave_x[w] - sh_boss_x;
            dy = sh_wave_y[w] - sh_boss_y;
            if (dx >= -34 && dx <= 30 && dy >= -32 && dy <= 32) {
                sh_wave_live[w] = 0;
                sh_spawn_exp(sh_boss_x - 16, sh_wave_y[w]);
                ct_shake(8, 3);
                ct_hitstop(2);
                ct_sfx(5, SFX_BOOM, 0x0A00, 122, sh_boss_x);
                sh_damage_boss(sh_wave_dmg[w]);
            }
        }
    }
}

static void sh_step_enemies(void) {
    u16 i, j, k, tgt;
    s16 dx, dy;
    for (i = 0; i < SH_MAX_ENEMIES; i++) {
        if (!sh_en_live[i]) continue;
        k = sh_en_kind[i];
        sh_en_tick[i]++;
        if (sh_en_flash[i]) sh_en_flash[i]--;

        if (k == 0) {
            sh_en_x[i] -= sh_en_spd[i];
            sh_en_y[i] = sh_en_y0[i] + sh_sin[(sh_en_tick[i] >> 2) & 15];
        } else if (k == 1) {
            if (sh_en_tick[i] > 28 && sh_en_tick[i] < 54)
                sh_en_x[i] -= (sh_en_tick[i] & 1);
            else
                sh_en_x[i] -= sh_en_spd[i];
            sh_en_y[i] = sh_en_y0[i] + (sh_sin[(sh_en_tick[i] >> 3) & 15] >> 1);
        } else if (k == 2 || k == 6) {
            sh_en_x[i] -= (sh_en_spd[i] > 1 && (sh_en_tick[i] & 1)) ? sh_en_spd[i] - 1 : sh_en_spd[i];
            sh_en_y[i] = sh_en_y0[i] + (sh_sin[(sh_en_tick[i] >> 3) & 15] >> 2);
        } else if (k == 3) {
            sh_en_x[i] -= sh_en_spd[i];
            /* Boss-dropped mines float gently upward when spawned near floor during boss fight */
            if (sh_boss_state == 2 && (sh_en_tick[i] & 1) && sh_en_y[i] > 56)
                sh_en_y[i]--;
        } else if (k == 5) {
            sh_en_x[i] -= sh_en_spd[i];
        } else {
            tgt = sh_nearest_player(sh_en_x[i]);
            sh_en_x[i] -= sh_en_spd[i];
            if (sh_en_x[i] > sh_sub_x[tgt] + 36) {
                if (sh_en_y[i] < sh_sub_y[tgt] - 2) sh_en_y[i]++;
                else if (sh_en_y[i] > sh_sub_y[tgt] + 2) sh_en_y[i]--;
            }
        }

        if (sh_en_x[i] < -24) {
            sh_en_live[i] = 0;
            continue;
        }

        if (sh_en_fire[i] && k != 2 && k != 5 && k != 6 && sh_en_x[i] < 242 && sh_en_x[i] > 56) {
            if (!--sh_en_cd[i]) {
                s16 ty;
                s16 vy;
                tgt = sh_nearest_player(sh_en_x[i]);
                ty = sh_sub_y[tgt];
                vy = (ty > sh_en_y[i] + 12) ? 1 : (ty < sh_en_y[i] - 12 ? -1 : 0);
                sh_en_cd[i] = sh_en_fire[i];
                if (k == 3) {
                    sh_spawn_eshot(sh_en_x[i] - 10, sh_en_y[i] - 4, -3, vy - 1, 0);
                    sh_spawn_eshot(sh_en_x[i] - 10, sh_en_y[i] + 4, -3, vy + 1, 0);
                } else {
                    sh_spawn_eshot(sh_en_x[i] - 12, sh_en_y[i], k == 4 ? -4 : -3, vy, k == 1);
                }
                ct_sfx(4, SFX_ZAP, 0x0B80, 62, sh_en_x[i]);
            }
        }
        /* Diegetic low-HP damage sparks on armored enemies (hp == 1 after taking hits) */
        if ((k == 1 || k == 3 || k == 5) && sh_en_hp[i] == 1 && (ticks & 31) == (i & 31)) {
            sh_spawn_sparks(sh_en_x[i], sh_en_y[i], 1);
        }

        for (j = 0; j < active; j++) {
            dx = sh_sub_x[j] - sh_en_x[i];
            dy = sh_sub_y[j] - sh_en_y[i];
            if (k == 2 || k == 6) {
                if (dx >= -20 && dx <= 20 && dy >= -18 && dy <= 18) {
                    sh_en_live[i] = 0;
                    if (sh_power < 2) {
                        sh_power++;
                        sh_add_score(25);
                    } else {
                        /* Over-Cap Power Bonus: +100 BCD + instant Tier-2 Wave Cannon charge! */
                        sh_charge[j] = SHMUP_CHARGE_TICKS << 1;
                        sh_add_score(100);
                    }
                    if (k == 6) {
                        sh_torp_unlocked = 1;
                        sh_torp_mode = 1;
                    }
                    if (!sh_pod_state) {
                        sh_pod_state = 1;
                        sh_pod_owner = j;
                        sh_pod_x = sh_sub_x[j] + 22;
                        sh_pod_y = sh_sub_y[j];
                    }
                    scene_upgrades |= 15;
                    if (hearts < 4) hearts++;
                    ct_sfx(7, SFX_CLANG, k == 6 ? 0x1C00 : 0x1900, 110, sh_sub_x[j]);
                    break;
                }
            } else if (dx >= -13 && dx <= 13 && dy >= -10 && dy <= 10) {
                if (k != 5) {
                    sh_en_live[i] = 0;
                    sh_spawn_exp(sh_en_x[i], sh_en_y[i]);
                }
                sh_hurt(j);
                break;
            }
        }
    }
}

static void sh_step_boss(void) {
    u16 i, j, tgt;
    s16 dx, dy;
    if (sh_ink_ticks)
        sh_ink_ticks--;
    sh_boss_suction = 0;
    if (sh_boss_state == 1) {
        sh_boss_x -= 2;
        if (sh_boss_x <= 202) {
            sh_boss_x = 202;
            sh_boss_state = 2;
            sh_boss_tick = 0;
            sh_boss_cd = 18;
        }
    } else if (sh_boss_state == 2) {
        u16 bkind = sh_b_kind[scene_level];
        u16 bspd = sh_b_speed[scene_level];
        u16 brate = sh_b_rate[scene_level];
        if (sh_boss_phase2 && brate > 22)
            brate -= 10;
        sh_boss_tick++;
        if (sh_boss_flash) sh_boss_flash--;

        if (sh_boss_dir == 0) {
            sh_boss_y += bspd;
            if (sh_boss_y >= 152) sh_boss_dir = 1;
        } else {
            sh_boss_y -= bspd;
            if (sh_boss_y <= 76) sh_boss_dir = 0;
        }
        if (bkind == 0) {
            /* Coral Leviathan: Phase 2 suction lunge pulls sub toward glowing jaws */
            u16 cyc = sh_boss_tick & 127;
            if (sh_boss_phase2 && cyc >= 76 && cyc < 112) {
                sh_boss_suction = 1;
                if (cyc >= 88 && sh_boss_x > 154) sh_boss_x -= 3;
            } else if (sh_boss_x < 202) {
                sh_boss_x += 2;
            }
        } else if (bkind == 1) {
            /* Abyssal Manta: wider figure-8 swoops across trench */
            sh_boss_x = (sh_boss_phase2 ? 178 : 190) + sh_sin[(sh_boss_tick >> 3) & 15] + (sh_boss_phase2 ? (sh_sin[(sh_boss_tick >> 3) & 15] >> 1) : 0);
        } else {
            sh_boss_x = 198 + (sh_sin[(sh_boss_tick >> 4) & 15] >> 1);
        }

        if (!--sh_boss_cd) {
            sh_boss_cd = brate;
            sh_boss_pat++;
            tgt = sh_nearest_player(sh_boss_x);
            if (bkind == 0) {
                if (sh_boss_phase2 && (sh_boss_pat & 1)) {
                    /* Rotating 6-way spiral ring burst on Phase 2! */
                    sh_spawn_ring(sh_boss_x - 20, sh_boss_y, 6, (u16)((sh_boss_pat * 3) & 31), 2);
                } else {
                    sh_spawn_eshot(sh_boss_x - 26, sh_boss_y, -3, 0, 1);
                    sh_spawn_eshot(sh_boss_x - 24, sh_boss_y - 10, -3, -1, 0);
                    sh_spawn_eshot(sh_boss_x - 24, sh_boss_y + 10, -3, 1, 0);
                }
            } else if (bkind == 1) {
                if (sh_boss_phase2 && (sh_boss_pat & 3) == 2) {
                    /* Drop a rising deep-sea mine that floats up from the floor! */
                    sh_spawn_enemy_runtime(3, sh_boss_x - 18, 168, 2, 1, 0);
                }
                if (sh_boss_phase2 && (sh_boss_pat & 1)) {
                    sh_spawn_eshot(sh_boss_x - 28, sh_boss_y - 18, -4, -1, 0);
                    sh_spawn_eshot(sh_boss_x - 28, sh_boss_y - 6,  -4, 0, 1);
                    sh_spawn_eshot(sh_boss_x - 28, sh_boss_y + 6,  -4, 0, 1);
                    sh_spawn_eshot(sh_boss_x - 28, sh_boss_y + 18, -4, 1, 0);
                } else {
                    sh_spawn_eshot(sh_boss_x - 28, sh_boss_y - 14, -4, 0, 0);
                    sh_spawn_eshot(sh_boss_x - 28, sh_boss_y + 14, -4, 0, 0);
                    sh_spawn_eshot(sh_boss_x - 26, sh_boss_y, -3, (sh_sub_y[tgt] > sh_boss_y ? 1 : -1), 1);
                }
            } else {
                /* Kraken King: Phase 2 Ink Cloud + Jellyfish + aimed barrage */
                if (sh_boss_phase2 && (sh_boss_pat & 3) == 2) {
                    sh_ink_ticks = 90;
                    ct_sfx(6, SFX_ROAR, 0x0B00, 118, sh_boss_x);
                }
                if (sh_boss_phase2 && (sh_boss_pat & 3) == 3) {
                    sh_spawn_enemy_runtime(0, sh_boss_x - 24, sh_boss_y - 20, 1, 2, 0);
                    sh_spawn_enemy_runtime(0, sh_boss_x - 24, sh_boss_y + 20, 1, 2, 0);
                }
                if (sh_boss_phase2) {
                    sh_spawn_ring(sh_boss_x - 24, sh_boss_y, 6, (u16)((sh_boss_pat * 5) & 31), 2);
                } else {
                    sh_spawn_eshot(sh_boss_x - 26, sh_boss_y - 8, -3, -1, 1);
                    sh_spawn_eshot(sh_boss_x - 26, sh_boss_y + 8, -3, 1, 1);
                    sh_spawn_eshot(sh_boss_x - 24, sh_boss_y - 18, -3, -2, 0);
                    sh_spawn_eshot(sh_boss_x - 24, sh_boss_y + 18, -3, 2, 0);
                }
            }
            ct_sfx(4, SFX_ZAP, 0x0900, 92, sh_boss_x);
        }
        /* Diegetic low-HP damage sparks on Boss below 50% / 25% HP */
        if (sh_boss_phase2 && (sh_boss_tick & ((sh_boss_hp <= (sh_boss_max >> 2)) ? 7 : 15)) == 0) {
            sh_spawn_sparks(sh_boss_x - 8, sh_boss_y - 8, 2);
        }

        for (j = 0; j < active; j++) {
            dx = sh_sub_x[j] - sh_boss_x;
            dy = sh_sub_y[j] - sh_boss_y;
            if (dx >= -30 && dx <= 26 && dy >= -26 && dy <= 26)
                sh_hurt(j);
        }
    } else if (sh_boss_state == 3) {
        sh_boss_tick++;
        if (sh_boss_tick == 4)  { sh_spawn_exp(sh_boss_x - 18, sh_boss_y - 16); ct_sfx(5, SFX_BOOM, 0x0A00, 120, sh_boss_x - 18); }
        if (sh_boss_tick == 12) { sh_spawn_exp(sh_boss_x + 16, sh_boss_y + 14); ct_sfx(6, SFX_BOOM, 0x0C00, 118, sh_boss_x + 16); }
        if (sh_boss_tick == 20) { sh_spawn_exp(sh_boss_x - 14, sh_boss_y + 16); ct_sfx(5, SFX_BOOM, 0x0900, 122, sh_boss_x - 14); }
        if (sh_boss_tick == 28) { sh_spawn_exp(sh_boss_x + 14, sh_boss_y - 16); ct_sfx(6, SFX_BOOM, 0x0B00, 120, sh_boss_x + 14); }
        if (sh_boss_tick == 35) { sh_spawn_exp(sh_boss_x, sh_boss_y);           ct_sfx(5, SFX_BOOM, 0x0780, 127, sh_boss_x); ct_shake(14, 3); }
        for (i = 0; i < SH_MAX_ESHOTS; i++) sh_es_live[i] = 0;
        for (i = 0; i < SH_MAX_ENEMIES; i++) sh_en_live[i] = 0;
        if (sh_boss_tick == 40 && scene_level + 1 < SHMUP_STAGES) {
            sh_write_save(scene_level + 1, sh_power, (1u << (scene_level + 1)) - 1);
        }
        if (sh_boss_tick >= 44) {
            if (scene_level + 1 < SHMUP_STAGES) {
                u16 next_st = scene_level + 1;
                if (hearts < 4) hearts++;
                ct_sfx(7, SFX_CLANG, 0x1A00, 108, 128);
                sh_load_stage(next_st);
            } else {
                sh_boss_state = 4;
                sh_crown_live = 1;
                sh_crown_x = sh_boss_x;
                sh_crown_y = sh_boss_y;
                sh_boss_tick = 0;
                ct_sfx(7, SFX_CLANG, 0x1C00, 114, sh_boss_x);
            }
        }
    } else if (sh_boss_state == 4 && sh_crown_live) {
        sh_boss_tick++;
        if (sh_crown_x > sh_sub_x[0] + 4) sh_crown_x -= 2;
        if (sh_crown_y > sh_sub_y[0]) sh_crown_y--;
        else if (sh_crown_y < sh_sub_y[0]) sh_crown_y++;
        dx = sh_sub_x[0] - sh_crown_x;
        dy = sh_sub_y[0] - sh_crown_y;
        if ((dx >= -20 && dx <= 20 && dy >= -20 && dy <= 20) || sh_boss_tick >= 50) {
            sh_crown_live = 0;
            grade = hearts >= 3 ? 3 : 2;
            sh_write_save(scene_level, sh_power, (1u << SHMUP_STAGES) - 1);
            result_dirty = clear = 1;
            hud = CLEARMAP_ADDR;
            ct_sfx(7, SFX_CLANG, 0x1E00, 118, 128);
        }
    }
}

static void sh_step_eshots(void) {
    u16 i, j;
    s16 dx, dy, ex, ey;
    for (i = 0; i < SH_MAX_ESHOTS; i++) {
        if (!sh_es_live[i]) continue;
        sh_es_x2[i] += sh_es_vx2[i];
        sh_es_y2[i] += sh_es_vy2[i];
        ex = sh_es_x2[i] >> 1;
        ey = sh_es_y2[i] >> 1;
        sh_es_x[i] = ex;
        sh_es_y[i] = ey;
        if (ex < -12 || ex > 268 || ey < 36 || ey > 196) {
            sh_es_live[i] = 0;
            continue;
        }
        /* Physical Force Pod blocks small 8x8 bullets; big 16x16 plasma orbs PIERCE through! */
        if (sh_pod_state && !sh_es_big[i]) {
            dx = sh_pod_x - ex;
            dy = sh_pod_y - ey;
            if (dx >= -10 && dx <= 10 && dy >= -10 && dy <= 10) {
                sh_es_live[i] = 0;
                sh_pod_flash = 4;
                sh_spawn_sparks(ex, ey, 1);
                ct_sfx(4, SFX_CLANG, 0x1A00, 74, sh_pod_x);
                continue;
            }
        }
        /* Split hurtbox: forgiving +/-4px for small 8x8 orbs vs +/-7px for 16x16 plasma orbs! */
        {
            s16 r = sh_es_big[i] ? 7 : 4;
            for (j = 0; j < active; j++) {
                dx = sh_sub_x[j] - ex;
                dy = sh_sub_y[j] - ey;
                if (dx >= -r && dx <= r && dy >= -r && dy <= r) {
                    sh_es_live[i] = 0;
                    sh_hurt(j);
                    break;
                }
            }
        }
    }
    for (i = 0; i < SH_MAX_EXPS; i++) {
        if (!sh_ex_live[i]) continue;
        sh_ex_tick[i]++;
        if (sh_ex_tick[i] >= 15)
            sh_ex_live[i] = 0;
    }
    /* Step 4 damped thermal explosion sparks (fast integer damping -> 0 skips in 2P co-op!) */
    if (sh_sp_on) {
        sh_sp_on--;
        for (i = 0; i < SH_MAX_SPARKS; i++) {
            if (!sh_sp_t[i]) continue;
            sh_sp_t[i]--;
            sh_sp_x[i] += sh_sp_vx[i];
            sh_sp_y[i] += sh_sp_vy[i];
            if ((sh_sp_t[i] & 3) == 0) {
                if (sh_sp_vx[i] > 1) sh_sp_vx[i]--;
                else if (sh_sp_vx[i] < -1) sh_sp_vx[i]++;
                if (sh_sp_vy[i] > 1) sh_sp_vy[i]--;
                else if (sh_sp_vy[i] < -1) sh_sp_vy[i]++;
            }
        }
    }
}

static void sh_step(void) {
    u16 i, base, cnt;
    if (ct_hitstop_ticks) {
        ct_hitstop_ticks--;
        return;
    }
    ticks++;
    if (immunity)
        immunity--;
    if (sh_chain_t) {
        sh_chain_t--;
        if (!sh_chain_t) sh_chain = 0;
    }
    if (sh_overclock) sh_overclock--;

    sh_stage_tick++;
    sh_cur_vis = 0;
    sh_ceil_y = 46;
    sh_floor_y = 178;
    {
        u16 ti, tbase = sh_ter_base[scene_level], tcnt = sh_ter_count[scene_level];
        for (ti = 0; ti < tcnt; ti++) {
            u16 idx = tbase + ti;
            if (sh_stage_tick >= sh_t_start[idx] && sh_stage_tick <= sh_t_end[idx]) {
                if ((s16)sh_t_top[idx] > sh_ceil_y) sh_ceil_y = (s16)sh_t_top[idx];
                if ((s16)sh_t_bot[idx] < sh_floor_y) sh_floor_y = (s16)sh_t_bot[idx];
            }
        }
    }
    if (sh_boss_state == 0)
        camera++;
    else if (sh_boss_state == 1 && (sh_stage_tick & 1))
        camera++;

    sh_step_players();
    sh_step_pod();

    /* Spawn stage enemy waves, formations & destructible terrain blocks */
    base = sh_wave_base[scene_level];
    cnt = sh_wave_count[scene_level];
    while (sh_wave_idx < cnt && sh_stage_tick >= sh_w_time[base + sh_wave_idx]) {
        u16 wi = base + sh_wave_idx++;
        sh_spawn_enemy_runtime(sh_w_kind[wi], 266, sh_w_y[wi], sh_w_hp[wi], sh_w_speed[wi], sh_w_fire[wi]);
    }
    sh_en_active = 0;
    for (i = 0; i < SH_MAX_ENEMIES; i++)
        if (sh_en_live[i]) sh_en_active++;
    if (sh_boss_state == 0 && sh_wave_idx >= cnt && !sh_en_active) {
        sh_boss_state = 1;
        sh_boss_x = 276;
        sh_boss_y = 112;
        sh_boss_hp = sh_boss_max;
        sh_boss_tick = 0;
        sh_boss_phase2 = 0;
        sh_boss_pat = 0;
        sh_boss_suction = 0;
        sh_warn_dirty = 1;
        sh_boss_bar_shown = 99;
        ct_shake(8, 2);
        ct_sfx(6, SFX_ROAR, 0x0A00, 112, 220);
    }

    sh_step_pshots();
    if (sh_en_active)
        sh_step_enemies();
    sh_step_boss();
    sh_step_eshots();
    ct_sfx_flush();
}

static void sh_draw(void) {
    u16 i, hide, sub_slot, bslot, bpal;
    hide = title || clear;

    /* OAM 0..1: P1 & P2 Ships (32x32, animated thruster toggle) */
    sub_slot = (ticks >> 2) & 1;
    for (i = 0; i < 2; i++) {
        if (!hide && i < active && hearts && !(immunity && (ticks & 2)))
            SH_BIG(i, sh_sub_x[i] - 16, sh_sub_y[i] - 16, sub_slot, i);
        else
            oamMemory[(i << 2) + 1] = 224;
    }

    /* OAM 2: Physical R-Type Force Pod (OR Victory Relic during finale!) */
    if (!hide && sh_crown_live) {
        SH_BIG(2, sh_crown_x - 16, sh_crown_y - 16, 9, 2);
    } else if (!hide && sh_pod_state && hearts) {
        SH_BIG(2, sh_pod_x - 16, sh_pod_y - 16, 8, sh_pod_flash ? 7 : 2);
    } else {
        oamMemory[(2 << 2) + 1] = 224;
    }

    /* OAM 3..6: 64x64 Boss (4 stitched 32x32 quadrants; flashes on telegraph & hit!) */
    if (!hide && (sh_boss_state == 1 || sh_boss_state == 2 || (sh_boss_state == 3 && (sh_boss_tick < 32) && !(sh_boss_tick & 2)))) {
        u16 bk = sh_b_kind[scene_level];
        u16 tele = (sh_boss_state == 2 && (sh_boss_cd <= 10 || sh_boss_suction) && (ticks & 2));
        bslot = 10 + (bk << 2);
        bpal = sh_boss_flash ? 2 : (tele ? 7 : (sh_boss_phase2 && (ticks & 4) ? 7 : (bk == 1 ? 6 : 3)));
        SH_BIG(3, sh_boss_x - 32, sh_boss_y - 32, bslot + 0, bpal);
        SH_BIG(4, sh_boss_x,      sh_boss_y - 32, bslot + 1, bpal);
        SH_BIG(5, sh_boss_x - 32, sh_boss_y,      bslot + 2, bpal);
        SH_BIG(6, sh_boss_x,      sh_boss_y,      bslot + 3, bpal);
    } else {
        for (i = 3; i <= 6; i++)
            oamMemory[(i << 2) + 1] = 224;
    }

    /* OAM 7..16: 10 Active Enemies, Turrets, Divers, Terrain Blocks & Power-Up Pods (32x32) */
    for (i = 0; i < SH_MAX_ENEMIES; i++) {
        if (!hide && sh_en_live[i]) {
            u16 k = sh_en_kind[i];
            u16 eslot = (k == 0) ? 6 : (k == 1 ? 7 : ((k == 2 || k == 6) ? 8 : (k == 3 ? 23 : (k == 4 ? 24 : 25))));
            u16 epal = sh_en_flash[i] ? 2 : (k == 0 ? 3 : (k == 1 ? 6 : (k == 2 ? ((ticks & 4) ? 7 : 2) : (k == 6 ? ((ticks & 4) ? 2 : 3) : (k == 3 ? 6 : (k == 4 ? 3 : 6))))));
            s16 jx = (k == 4 && sh_en_tick[i] < 16 && (ticks & 2)) ? 1 : 0;
            SH_BIG(7 + i, sh_en_x[i] - 16 + jx, sh_en_y[i] - 16, eslot, epal);
        } else {
            oamMemory[((7 + i) << 2) + 1] = 224;
        }
    }

    /* OAM 17 (P1) & OAM 112 (P2): 32x32 R-Type Charged Crescent Wave Cannon Beams */
    if (!hide && sh_wave_live[0])
        SH_BIG(17, sh_wave_x[0] - 16, sh_wave_y[0] - 16, 2, 2);
    else
        oamMemory[(17 << 2) + 1] = 224;
    if (!hide && sh_wave_live[1])
        SH_BIG(112, sh_wave_x[1] - 16, sh_wave_y[1] - 16, 2, 2);
    else
        oamMemory[(112 << 2) + 1] = 224;

    /* OAM 18..23: 6 simultaneous 3-frame 32x32 Explosions */
    for (i = 0; i < SH_MAX_EXPS; i++) {
        if (!hide && sh_ex_live[i]) {
            u16 frame = sh_ex_tick[i] >= 10 ? 2 : (sh_ex_tick[i] >= 5 ? 1 : 0);
            SH_BIG(18 + i, sh_ex_x[i] - 16, sh_ex_y[i] - 16, 3 + frame, 7);
        } else {
            oamMemory[((18 + i) << 2) + 1] = 224;
        }
    }

    /* OAM 24..27: 4 Floating Arcade Top-Right HUD Hearts (x=216..240, y=8 -> right beside HULL!) */
    for (i = 0; i < 4; i++) {
        if (!hide && i < hearts)
            ct_oam8(24 + i, 216 + (i << 3), 8, (u8)((ICON + 16) & 255), (u8)(0x38 | (((ICON + 16) >> 8) & 1)));
        else
            oamMemory[((24 + i) << 2) + 1] = 224;
    }

    /* OAM 28..51 (shots 0..11) & 108..111 (shots 12..15): 16 Player Shots */
    for (i = 0; i < 12; i++) {
        u16 o = 28 + (i << 1);
        if (!hide && sh_ps_live[i]) {
            if (sh_ps_kind[i] >= 2) {
                u8 tl = (sh_ps_kind[i] == 3) ? (u8)(SH_DEPTH & 255) : ((sh_ps_kind[i] == 4) ? (u8)(SH_HOMING & 255) : (u8)(SH_PODSH & 255));
                u8 at = (sh_ps_kind[i] == 3) ? 0x3F : 0x35;
                ct_oam8(o, sh_ps_x[i] - 4, sh_ps_y[i] - 4, tl, at);
                oamMemory[((o + 1) << 2) + 1] = 224;
            } else {
                u8 tl = (sh_ps_kind[i] == 1) ? (u8)(SH_TWIN_L & 255) : (u8)(SH_TORP_L & 255);
                ct_oam8(o,     sh_ps_x[i] - 8, sh_ps_y[i] - 4, tl,     0x35);
                ct_oam8(o + 1, sh_ps_x[i],     sh_ps_y[i] - 4, tl + 1, 0x35);
            }
        } else {
            oamMemory[(o << 2) + 1] = 224;
            oamMemory[((o + 1) << 2) + 1] = 224;
        }
    }
    for (i = 12; i < SH_MAX_PSHOTS; i++) {
        u16 o = 108 + (i - 12);
        if (!hide && sh_ps_live[i]) {
            u8 tl = (sh_ps_kind[i] == 3) ? (u8)(SH_DEPTH & 255) : ((sh_ps_kind[i] == 4) ? (u8)(SH_HOMING & 255) : (u8)(SH_PODSH & 255));
            ct_oam8(o, sh_ps_x[i] - 4, sh_ps_y[i] - 4, tl, (sh_ps_kind[i] == 3) ? 0x3F : 0x35);
        } else {
            oamMemory[(o << 2) + 1] = 224;
        }
    }

    /* OAM 52..99: 12 Enemy Crimson Plasma Orbs (fast pointer writes, early-skip idle slots!) */
    {
        u8 *om = oamMemory + (52 << 2);
        for (i = 0; i < SH_MAX_ESHOTS; i++, om += 16) {
            if (!hide && sh_es_live[i]) {
                s16 ex = sh_es_x[i], ey = sh_es_y[i];
                u16 o = 52 + (i << 2);
                if (sh_es_big[i]) {
                    ct_oam8(o,     ex - 8, ey - 8, (u8)(SH_ORB_TL & 255), 0x3F);
                    ct_oam8(o + 1, ex,     ey - 8, (u8)(SH_ORB_TR & 255), 0x3F);
                    ct_oam8(o + 2, ex - 8, ey,     (u8)(SH_ORB_BL & 255), 0x3F);
                    ct_oam8(o + 3, ex,     ey,     (u8)(SH_ORB_BR & 255), 0x3F);
                } else {
                    ct_oam8(o, ex - 4, ey - 4, (u8)(SH_ORB8 & 255), 0x3F);
                    om[5] = 224; om[9] = 224; om[13] = 224;
                }
            } else if (om[1] != 224) {
                om[1] = 224; om[5] = 224; om[9] = 224; om[13] = 224;
            }
        }
    }

    /* OAM 106..107: Dedicated Starburst Muzzle Flash (SH_FLASH)
     * OAM 110..111: Animated Submarine Propeller Bubble Wake (SH_WAKE) */
    for (i = 0; i < 2; i++) {
        if (!hide && i < active && sh_muzzle[i] && hearts)
            ct_oam8(106 + i, sh_sub_x[i] + 14, sh_sub_y[i] - 4, (u8)(SH_FLASH & 255), 0x35);
        else
            oamMemory[((106 + i) << 2) + 1] = 224;
        if (!hide && i < active && hearts && !(immunity && (ticks & 2)))
            ct_oam8(110 + i, sh_sub_x[i] - 19 - ((ticks >> 1) & 3), sh_sub_y[i] - 2 + ((ticks >> 2) & 1), (u8)(SH_WAKE & 255), 0x35);
        else
            oamMemory[((110 + i) << 2) + 1] = 224;
    }

    /* OAM 113..115: Underwater Thermal Vent / Suction Dedicated Bubble Plumes (SH_BUBBLE) */
    if (!hide && (sh_cur_vis || sh_boss_suction)) {
        u16 t2 = ticks << 1;
        u16 t3 = t2 + ticks;
        for (i = 0; i < 3; i++) {
            s16 bx = sh_boss_suction ? (sh_boss_x - 36 - ((t3 + (i << 5)) & 63)) : (sh_cur_vis_x - 12 + (s16)(i << 3) + (s16)(i << 2));
            s16 by = sh_boss_suction ? (sh_boss_y - 16 + (s16)(i << 4)) : (sh_cur_vis_dy < 0 ? (184 - ((t2 + (i << 5)) & 127)) : (52 + ((t2 + (i << 5)) & 127)));
            ct_oam8(113 + i, bx, by, (u8)(SH_BUBBLE & 255), 0x35);
        }
    } else {
        oamMemory[(113 << 2) + 1] = 224;
        oamMemory[(114 << 2) + 1] = 224;
        oamMemory[(115 << 2) + 1] = 224;
    }

    /* OAM 116: Dedicated Boss Telegraph Warning Badge (SH_WARN) */
    if (!hide && sh_boss_state == 2 && (sh_boss_cd <= 12 || sh_boss_suction) && (ticks & 2))
        ct_oam8(116, sh_boss_x - 36, sh_boss_y - 24, (u8)(SH_WARN & 255), 0x3F);
    else
        oamMemory[(116 << 2) + 1] = 224;

    /* OAM 117..118: Scrolling Cavern Ceiling / Seabed Ridge Visual Blocks (Slot 25) */
    if (!hide && sh_ceil_y > 46)
        SH_BIG(117, 256 - ((camera << 1) & 255) - 16, sh_ceil_y - 30, 25, 6);
    else
        oamMemory[(117 << 2) + 1] = 224;
    if (!hide && sh_floor_y < 178)
        SH_BIG(118, 256 - (((camera << 1) + 96) & 255) - 16, sh_floor_y + 2, 25, 6);
    else
        oamMemory[(118 << 2) + 1] = 224;

    /* OAM 100..103: 4 Damped Thermal Explosion Sparks (palette cycling hot->gold->amber!) */
    for (i = 0; i < SH_MAX_SPARKS; i++) {
        if (!hide && sh_sp_t[i]) {
            u8 sat = (sh_sp_t[i] > 8) ? 0x35 : ((sh_sp_t[i] > 4) ? 0x3F : 0x39);
            ct_oam8(100 + i, sh_sp_x[i] - 4, sh_sp_y[i] - 4, (u8)(SH_FLASH & 255), sat);
        } else {
            oamMemory[((100 + i) << 2) + 1] = 224;
        }
    }

    /* OAM 119: HUD Active Weapon Loadout Icon (Homing Torpedo vs Depth-Charge Ready) */
    if (!hide && hearts) {
        if (sh_torp_mode)
            ct_oam8(119, 160, 16, (u8)(SH_HOMING & 255), 0x35);
        else if (!sh_bomb_cd[0])
            ct_oam8(119, 160, 16, (u8)(SH_DEPTH & 255), 0x3F);
        else
            oamMemory[(119 << 2) + 1] = 224;
    } else {
        oamMemory[(119 << 2) + 1] = 224;
    }

    /* Telemetry for CETRAS replay & verification */
    oam_update_flag = 1;
    telemetry[CT_T_BOSS] = sh_boss_state;
    telemetry[CT_T_BOSS_HP] = sh_boss_hp;
    telemetry[CT_T_BOSS_X] = sh_boss_x;
    telemetry[CT_T_EVENTS] = scene_events;
    telemetry[CT_T_LIVE] = sh_boss_state ? 1 : 0;
    telemetry[CT_T_TAKEN] = scene_taken;
    telemetry[CT_T_LAST_ACTOR] = sh_power;
    telemetry[CT_T_LAST_PLAYER] = active;
    telemetry[CT_T_LOST] = !hearts;
    telemetry[CT_T_LEVEL] = scene_level;
    telemetry[CT_T_UPGRADES] = scene_upgrades;
    telemetry[CT_T_SAVED] = ct_saved;
    telemetry[CT_T_SHOTS_FIRED] = scene_shots_fired;
}

static void sh_vblank(void) {
    u16 wseg, bseg, k, half_t;
    if (title || clear || blanked) {
        ct_frame_begin();
        return;
    }
    /* Iconic R-Type III / Gradius III Bottom WAVE-BEAM Charge Gauge (Row 26, cols 6..11, 6 segments!) */
    half_t = SHMUP_CHARGE_TICKS >> 1;
    if (!half_t) half_t = 1;
    wseg = 0;
    if (sh_charge[0] >= (SHMUP_CHARGE_TICKS << 1)) wseg = 6;
    else if (sh_charge[0] >= SHMUP_CHARGE_TICKS + half_t) wseg = 5;
    else if (sh_charge[0] >= SHMUP_CHARGE_TICKS) wseg = 3;
    else if (sh_charge[0] >= half_t) wseg = 2;
    else if (sh_charge[0] >= 4) wseg = 1;
    if (sh_hud_dirty || wseg != sh_wave_bar_shown) {
        sh_wave_bar_shown = wseg;
        REG_VMAIN = 0x80;
        REG_VMADDL = (HUDMAP_ADDR + 26 * 32 + 6) & 255;
        REG_VMADDH = (HUDMAP_ADDR + 26 * 32 + 6) >> 8;
        for (k = 0; k < 6; k++) {
            REG_VMDATAL = (k < wseg) ? 19 : 18;
            REG_VMDATAH = (k < wseg) ? (wseg == 6 ? 0x24 : 0x28) : 0x2C;
        }
    }
    /* Transparent Arcade Top-Left 1UP Score (Row 1, cols 5..9: floating outlined digits!) */
    if (sh_hud_dirty || sh_score_dirty) {
        sh_score_dirty = 0;
        REG_VMAIN = 0x80;
        REG_VMADDL = (HUDMAP_ADDR + 32 + 5) & 255;
        REG_VMADDH = (HUDMAP_ADDR + 32 + 5) >> 8;
        for (k = 0; k < 5; k++) {
            REG_VMDATAL = (u8)(48 + sh_score_d[k]);
            REG_VMDATAH = 0x20;
        }
    }
    /* Bottom-Right Deck (Row 26, cols 15..29): Wide 10-pip Boss Armor Bar during Boss, or Stage Name during flight! */
    if (sh_boss_state == 1 || sh_boss_state == 2) {
        u16 scaled = (sh_boss_hp << 3) + (sh_boss_hp << 1); /* * 10 */
        bseg = 0;
        if (sh_boss_hp) {
            bseg = 1;
            while (bseg < 10 && scaled > sh_boss_max) {
                scaled -= sh_boss_max;
                bseg++;
            }
        }
        if (sh_hud_dirty || bseg != sh_boss_bar_shown) {
            sh_boss_bar_shown = bseg;
            REG_VMAIN = 0x80;
            REG_VMADDL = (HUDMAP_ADDR + 26 * 32 + 15) & 255;
            REG_VMADDH = (HUDMAP_ADDR + 26 * 32 + 15) >> 8;
            REG_VMDATAL = 92;  REG_VMDATAH = 0x24; /* B */
            REG_VMDATAL = 105; REG_VMDATAH = 0x24; /* O */
            REG_VMDATAL = 109; REG_VMDATAH = 0x24; /* S */
            REG_VMDATAL = 109; REG_VMDATAH = 0x24; /* S */
            REG_VMDATAL = 127; REG_VMDATAH = 0x20;
            for (k = 0; k < 10; k++) {
                REG_VMDATAL = (k < bseg) ? 19 : 18;
                REG_VMDATAH = (k < bseg) ? 0x24 : 0x2C;
            }
        }
    } else if (sh_boss_bar_shown != 99) {
        sh_boss_bar_shown = 99;
#ifdef LVLDLG_SIZE
        dmaCopyVram(ct_lvldlg + scene_level * 30, HUDMAP_ADDR + 26 * 32 + 15, 30);
#endif
    }
    if (sh_warn_dirty) {
        u16 dlg_idx = (sh_warn_dirty == 2) ? (SHMUP_STAGES << 1) : (SHMUP_STAGES + scene_level);
        sh_warn_dirty = 0;
        if (sh_boss_state != 1 && sh_boss_state != 2)
            dmaCopyVram(ct_lvldlg + dlg_idx * 30, HUDMAP_ADDR + 26 * 32 + 15, 30);
    }
    if (!sh_hud_dirty)
        return;
    sh_hud_dirty = 0;
    dmaCopyVram(ct_lvlhud + scene_level * 18, HUDMAP_ADDR + 32 + 12, 18);
    if (sh_boss_state != 1 && sh_boss_state != 2)
        dmaCopyVram(ct_lvldlg + scene_level * 30, HUDMAP_ADDR + 26 * 32 + 15, 30);
    dmaCopyCGram(ct_lvlpal + scene_level * 256, 0, 256);
}

/* ------------------------------------------------------------------------
 * Session flow: title, pause, co-op join, game over and clear.
 * ---------------------------------------------------------------------- */

/* Ambient particles (bubbles): four 8x8 sprites drifting up. */
#define FX_PARTICLES SCENE_PARTICLE_COUNT
static s16 fx_px[FX_PARTICLES + 1], fx_py[FX_PARTICLES + 1];

static void particles_reset(void) {
    u16 i;
    for (i = 0; i < FX_PARTICLES; i++) {
        fx_px[i] = 28 + i * 38;
        fx_py[i] = 48 + ((i * 31) & 127);
    }
}

static void particles_step(void) {
    u16 i;
    for (i = 0; i < FX_PARTICLES; i++) {
        fx_px[i] += SCENE_PARTICLE_VX;
        fx_py[i] += SCENE_PARTICLE_VY;
        if (((ticks + (i << 3)) & 31) < 16)
            fx_px[i] += ((ticks & 3) == 0);
        else
            fx_px[i] -= ((ticks & 3) == 0);
        if (fx_px[i] < 8)
            fx_px[i] = 246;
        else if (fx_px[i] > 248)
            fx_px[i] = 10;
        if (fx_py[i] < 36)
            fx_py[i] = 200;
        else if (fx_py[i] > 204)
            fx_py[i] = 40;
    }
}

static void particles_draw(void) {
    u16 i, hide = title || clear;
    for (i = 0; i < FX_PARTICLES; i++)
        ct_oam8(100 + i, fx_px[i], hide ? 224 : fx_py[i], (u8)(SH_BUBBLE & 255), 0x35);
}

static void spawn(Pilot *p, s16 x) {
    p->x = x;
    p->y20 = 191 * 20;
    p->held = 0;
    p->grounded = 1;
}

static void reset_stage(void) {
    spawn(&players[0], 40);
    spawn(&players[1], 72);
    active = 1;
    camera = ticks = clear = paused = 0;
    hud = HUDMAP_ADDR;
    hearts = 3;
    sh_reset();
    particles_reset();
    ct_fade_reset();
    immunity = 0;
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
        if (ct_saved && ((pad_keys[0] & KEY_X) || (pad_keys[1] & KEY_X))) {
            sh_power = sh_saved_power;
            if (sh_power) sh_pod_state = 1;
            scene_upgrades = sh_power ? 15 : 0;
            sh_load_stage(sh_saved_stage);
        }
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
    if (clear || paused || !hearts)
        return;
    if (active == 1 && (pad_keys[1] & KEY_START)) {
        active = 2;
        spawn(&players[1], (players[0].x & 255) > 223 ? players[0].x - 20 : players[0].x + 20);
    }
    scene_use = (pad_keys[0] & ~players[0].held & KEY_Y) ? 1 : 0;
    if (active == 2 && (pad_keys[1] & ~players[1].held & KEY_Y))
        scene_use |= 2;
    sh_step();
    particles_step();
    if (SCENE_FADE_TICKS != 0 && !title)
        ct_fade_step(SCENE_FADE_TICKS);
}

#ifdef HAS_SCORE
static u16 music_cue(void) {
    if (title)
        return 0;
    if (clear)
        return CT_CUE_JINGLE;
    if (!hearts || sh_boss_state == 3)
        return 0;
    if (sh_boss_state == 1 || sh_boss_state == 2)
        return 4;
    return scene_level == 0 ? 1 : (scene_level == 1 ? 2 : 3);
}
#endif

static void music(void) {
#ifdef HAS_SCORE
    ct_music_frame(music_cue(), paused, blanked || reload || title);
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
    sh_draw();
    particles_draw();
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

/* Water: a surface line, two shimmering shallow bands and a deep band
 * (darker during the ink cloud). Off on the title and clear screens. */
static void water_vblank(void) {
    u8 top, col, upper, mid, deep_sub, deep_col, sub, shim;
    if (title || clear || !SCENE_FX_WATER) {
        ct_bands_off();
        return;
    }
    top = sh_water[scene_level] ? sh_water[scene_level] : SCENE_WATER_LINE;
    col = SCENE_WATER_CYAN;
    shim = (u8)(((ticks >> 3) & 3) == 1 || ((ticks >> 3) & 3) == 2 ? 2 : 0);
    if (top < 36) top = 36;
    if (top > 80) top = 80;
    upper = (u8)((col & 0xe0) | (((col & 31) + shim + 1) & 31));
    mid = (u8)((col & 0xe0) | (col & 31));
    sub = SCENE_WATER_CGADSUB;
    if (sh_ink_ticks) {
        upper = 0xe8;
        mid = 0xea;
        sub = deep_sub = 0x83;
        deep_col = 0xec;
    } else {
        deep_sub = scene_level ? 0x83 : SCENE_WATER_CGADSUB;
        deep_col = scene_level ? (u8)(0xe0 | (3 + scene_level))
                               : (u8)((col & 0xe0) | ((col & 31) > 1 ? (col & 31) - 1 : 0));
    }
    ct_bands_set(0, top, 0, 0xe0);
    ct_bands_set(1, 52, sub, upper);
    ct_bands_set(2, 52, sub, mid);
    ct_bands_set(3, (u8)(200 - top - 104), deep_sub, deep_col);
    ct_bands_set(4, 1, 0, 0xe0);
    ct_bands_end(5);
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
    /* Labels: one page per area, then exit, loss and pause (PAGE_COUNT
     * comes from the HUD pages in project.h), then optional event prompts. */
    next_label = !hearts ? PAGE_COUNT + 1 : (paused ? PAGE_COUNT + 2 :
                 (scene_taken >= sc_lvl_goal[scene_level] &&
                  (scene_events & sc_lvl_req[scene_level]) == sc_lvl_req[scene_level] ? PAGE_COUNT : 0));
#ifdef SCENE_PROMPTS
    if (next_label < PAGE_COUNT && sc_prompt[scene_events])
        next_label = PAGE_COUNT + 2 + sc_prompt[scene_events];
#endif
    if (label != next_label) {
        label = next_label;
        dmaCopyVram(ct_labels + label * 24, HUDMAP_ADDR + 130, 24);
    }
}

int main(void) {
    consoleInit();
    ct_save_setup('C', 'S', 2, SHMUP_STAGES, SHMUP_STAGES, 4);
    sh_read_saves();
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
    oamInit(OBJ_SIZE8_L32, 3);
    setMode(BG_MODE1, 8);
    upload();
    bgSetGfxPtr(0, STREET_ADDR);
    bgSetGfxPtr(1, SKY_ADDR);
    bgSetGfxPtr(2, HUD_ADDR);
    bgSetMapPtr(0, STREETMAP_ADDR, SC_64x32);
    bgSetMapPtr(1, SKYMAP_ADDR, SC_64x32);
    ct_oam_park(108, 24);
    ct_bands_init(5);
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
        water_vblank();
        if (SCENE_FADE_TICKS != 0 && !title && !blanked)
            ct_fade_commit(SCENE_FADE_TICKS);
        sh_vblank();
        if (hud != shown) {
            shown = hud;
            bgSetMapPtr(2, shown, SC_32x32);
        }
        ct_scroll_commit(camera, horizon, !title && !paused);
    }
    return 0;
}
