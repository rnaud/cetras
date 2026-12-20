/* Platformer kit for CETRAS: scrolling action-platformer, built on core/.
 *
 * 512px stages from a metatile grid (32x10, 16px tiles) with 45-degree
 * slopes, one-way ledges, moving platforms, wall-slide and wall-jump, a
 * double jump, an i-frame dash, a buster, gems, checkpoints, drones, turrets
 * and a stage boss, 2P co-op and journaled saves.
 *
 * The generated project.h supplies the asset symbols, the stage tables
 * (tools/scene_platformer.py) and the scene/score constants. Everything else
 * comes from core. */
#include "cetras/core.h"
#include "project.h"

/* Kit settings (scene.platformer in game.json); defaults are the values used before they became data. */
#ifndef PL_HEARTS
#define PL_HEARTS 4
#endif
#ifndef PL_JUMP
#define PL_JUMP 7
#endif
#ifndef PL_RUN_SPEED
#define PL_RUN_SPEED 2
#endif

#ifdef HAS_SCENE_FX
#error "platformer kit: scene.graphics effects (fade, particles, water) are not supported yet"
#endif

/* Sample ids loaded at boot (0 is the tone, 1..3 the score instruments). */
#define SFX_BOOM 4
#define SFX_ZAP 5
#define SFX_CLANG 6
#define SFX_ROAR 7

/* Platformer sprites are culled above the screen edge too (y < 0). */
#define PL_OAM(id, x, y, tile, pal, large, flip)                                   \
    do {                                                                           \
        s16 pl_oy_ = (y);                                                          \
        if (pl_oy_ < 0)                                                            \
            ct_oam_hide(id);                                                       \
        else                                                                       \
            ct_oam(id, x, pl_oy_, tile, CT_OBJ_ATTR(pal, 3, flip), large);         \
    } while (0)

/* Game state read by the test harness (cetras/telemetry.h). */
u16 telemetry[CT_TELEMETRY_WORDS];
u16 scene_level, scene_upgrades, scene_shots_fired;
u16 scene_events, scene_live, scene_taken, scene_use;

typedef struct {
    s16 x, y20;
    u16 grounded;
} Pilot;
static Pilot players[2];
static u16 title, clear, paused, hearts, immunity, active, ticks, grade, win_clock;
static u16 hud, shown, label, result_dirty, reload, blanked;
static s16 camera;
static u16 horizon;

#ifdef HAS_SCENE_SAVES
static u16 pl_saved_stage;
static void pl_read_saves(void) {
    pl_saved_stage = ct_save_load() ? ct_save_byte(0) : 0;
}
static void pl_write_save(u16 st, u16 cleared) {
    u8 payload[2];
    payload[0] = (u8)st;
    payload[1] = (u8)cleared;
    if (ct_save_store(payload, 2))
        pl_saved_stage = st;
}
#endif

#define PL_MAX_EN  6
#define PL_MAX_PS  4
#define PL_MAX_ES  4
#define PL_MAX_MV  2

static u8 pl_grid[320];
static u16 pl_stage, pl_vram_stage, pl_map_dirty, pl_hud_dirty, pl_gem_dirty, pl_gameover;
static u16 pl_patch_cnt, pl_patch_idx[8];
static u8 pl_patch_mt[8];
static u16 pl_gems, pl_ck_x, pl_ck_y, pl_boss_alive, pl_boss_hp_max;
static u16 pl_boss_die;
static s16 pl_boss_dx, pl_boss_dy, pl_cam_x16;

/* Players [0..1] (Q8.8 sub-pixel horizontal physics + buffers) */
static s16 pl_x[2], pl_y[2], pl_vx[2], pl_vy[2], pl_vx16[2], pl_rem_x[2];
static u16 pl_face[2], pl_gnd[2], pl_wall[2], pl_wall_near[2], pl_dash[2], pl_dash_cd[2], pl_fire_cd[2], pl_prev_pad[2], pl_walk[2];
static u16 pl_coyote[2], pl_jbuf[2], pl_dbuf[2], pl_airjump[2], pl_blnk_shown;

/* 3-slot world-space Phase-Blink ghost trail (OAM 32..34) */
static s16 pl_gh_x[3], pl_gh_y[3];
static u16 pl_gh_f[3], pl_gh_t[3], pl_gh_wr;

/* Moving hover platforms */
static u16 pl_mv_n;
static s16 pl_mv_x[PL_MAX_MV], pl_mv_y[PL_MAX_MV], pl_mv_dir[PL_MAX_MV], pl_mv_min[PL_MAX_MV], pl_mv_max[PL_MAX_MV];

/* Enemies, pickups and their projectiles are core entities (cetras/entity.h)
 * whose kinds and states come from scene.platformer.kinds. The kit decides
 * what touching them does. Hitbox half-sizes of the player and the player's
 * shot; a kind's own half-size is added to these. */
#define PL_HALF_W 4
#define PL_HALF_H 4
#define PL_SHOT_HALF_W 5
#define PL_SHOT_HALF_H 6
#define PL_DEATH_BOSS 1 /* CT_K_DEATH: the boss's two-stage explosion */

/* Player shots + FX */
static u16 pl_ps_live[PL_MAX_PS], pl_fx_tick;
static s16 pl_ps_x[PL_MAX_PS], pl_ps_y[PL_MAX_PS], pl_ps_vx[PL_MAX_PS];
static s16 pl_fx_x, pl_fx_y;

static void pl_queue_patch(u16 idx, u8 mt) {
    pl_grid[idx] = mt;
    if (pl_patch_cnt < 8) {
        pl_patch_idx[pl_patch_cnt] = idx;
        pl_patch_mt[pl_patch_cnt] = mt;
        pl_patch_cnt++;
    }
}

static u16 pl_tile_at(s16 wx, s16 wy) {
    if (wx < 0 || wx >= 512) return 2;
    if (wy < 32) return 0;
    if (wy >= 192) return 0;
    return pl_grid[(((u16)(wy - 32) >> 4) << 5) + ((u16)wx >> 4)];
}

static u16 pl_solid(u16 t) {
    return t == 1 || t == 2;
}

static void pl_load_stage(u16 st) {
    u16 i, base, cnt;
    pl_stage = st;
    scene_level = st;
    pl_patch_cnt = 0;
    for (i = 0; i < 320; i++) pl_grid[i] = pl_grids[st * 320 + i];
    pl_ck_x = 32;
    pl_ck_y = 160;
    for (i = 0; i < 2; i++) {
        pl_x[i] = i ? 18 : 36;
        pl_y[i] = 160;
        pl_vx[i] = pl_vy[i] = pl_vx16[i] = pl_rem_x[i] = 0;
        pl_face[i] = pl_gnd[i] = pl_wall[i] = pl_wall_near[i] = pl_dash[i] = pl_dash_cd[i] = pl_fire_cd[i] = 0;
        pl_coyote[i] = pl_jbuf[i] = pl_dbuf[i] = 0;
        pl_airjump[i] = 1;
        players[i].x = pl_x[i];
        players[i].y20 = pl_y[i] * 20;
    }
    for (i = 0; i < 3; i++) pl_gh_t[i] = 0;
    pl_gh_wr = 0;
    pl_boss_die = 0;
    pl_cam_x16 = 0;
    pl_mv_n = pl_mv_cnt[st];
    if (pl_mv_n > PL_MAX_MV) pl_mv_n = PL_MAX_MV;
    base = pl_mv_base[st];
    for (i = 0; i < pl_mv_n; i++) {
        pl_mv_min[i] = (s16)pl_mv_x0[base + i];
        pl_mv_max[i] = (s16)pl_mv_x1[base + i];
        pl_mv_x[i] = pl_mv_min[i];
        pl_mv_y[i] = (s16)pl_mv_ry[base + i];
        pl_mv_dir[i] = 1;
    }
    ct_entity_init(PL_MAX_EN, PL_MAX_ES);
    pl_boss_alive = 0;
    base = pl_en_base[st];
    cnt = pl_en_cnt[st];
    if (cnt > PL_MAX_EN) cnt = PL_MAX_EN;
    for (i = 0; i < cnt; i++) {
        u16 k = pl_sp_kind[base + i];
        u16 e = ct_entity_spawn(k, (s16)pl_sp_x[base + i], (s16)pl_sp_y[base + i]);
        ct_ent_hp[e] = pl_sp_hp[base + i];
        if (CT_KIND(k, CT_K_FLAGS) & CT_KF_BOSS) {
            pl_boss_alive = 1;
            pl_boss_hp_max = ct_ent_hp[e];
        }
    }
    for (i = 0; i < PL_MAX_PS; i++) pl_ps_live[i] = 0;
    pl_fx_tick = 0;
    camera = 0;
    horizon = 0;
    pl_map_dirty = 1;
    pl_hud_dirty = 1;
    pl_gem_dirty = 1;
}

static void pl_reset(void) {
    scene_events = 0;
    scene_taken = 0;
    scene_upgrades = 0;
    scene_live = 1;
    scene_shots_fired = 0;
    pl_gems = 0;
    pl_gameover = 0;
    hearts = PL_HEARTS;
    pl_load_stage(0);
}

static void pl_hurt_by(u16 who, u16 damage) {
    /* Crystal Phase-Blink grants clean i-frames through enemy orbs & spikes (except bottomless pits)! */
    if ((pl_dash[who] && pl_y[who] <= 194) || immunity || !hearts) return;
    immunity = 56;
    pl_vy[who] = -5;
    ct_shake(8, 2);
    ct_hitstop(2);
    ct_sfx(5, SFX_BOOM, 0x0900, 122, pl_x[who] - (s16)camera);
    if (hearts <= damage) {
        hearts = 0;
        pl_gameover = 1;
        return;
    }
    hearts -= damage;
    if (pl_y[who] > 194) {
        pl_x[who] = (s16)pl_ck_x;
        pl_y[who] = (s16)pl_ck_y;
        pl_vx[who] = pl_vy[who] = pl_vx16[who] = pl_rem_x[who] = 0;
    }
}

#define pl_hurt(who) pl_hurt_by(who, 1)

static void pl_drop_ghost(s16 x, s16 y, u16 face) {
    u16 g = pl_gh_wr;
    pl_gh_x[g] = x;
    pl_gh_y[g] = y;
    pl_gh_f[g] = face;
    pl_gh_t[g] = 10;
    pl_gh_wr = (g == 2) ? 0 : (g + 1);
}

static void pl_buffer_inputs(void) {
    u16 i;
    for (i = 0; i < active; i++) {
        u16 pad = pad_keys[i];
        u16 fresh = pad & ~pl_prev_pad[i];
        pl_prev_pad[i] = pad;
        if (fresh & KEY_B) pl_jbuf[i] = 6;
        if (fresh & (KEY_L | KEY_R | KEY_A)) pl_dbuf[i] = 5;
    }
}

static void pl_step_players(void) {
    u16 i, j;
    /* Update moving hover platforms */
    for (i = 0; i < pl_mv_n; i++) {
        pl_mv_x[i] += pl_mv_dir[i];
        if (pl_mv_x[i] >= pl_mv_max[i]) pl_mv_dir[i] = -1;
        else if (pl_mv_x[i] <= pl_mv_min[i]) pl_mv_dir[i] = 1;
    }

    /* Update players (Q8.8 momentum, apex hang-time, decoupled wall-jump, Phase-Blink ghost trail) */
    for (i = 0; i < active; i++) {
        u16 pad = pad_keys[i];
        u16 fresh = pad & ~pl_prev_pad[i];
        s16 nx, ny, prev_y = pl_y[i];
        u16 t, wj;
        pl_prev_pad[i] = pad;
        if (pl_dash_cd[i]) pl_dash_cd[i]--;
        if (pl_fire_cd[i]) pl_fire_cd[i]--;
        if (pl_gnd[i]) {
            pl_coyote[i] = 6;
            pl_airjump[i] = 1;
        } else if (pl_coyote[i]) {
            pl_coyote[i]--;
        }
        if (fresh & KEY_B) pl_jbuf[i] = 6;
        else if (pl_jbuf[i]) pl_jbuf[i]--;
        if (fresh & (KEY_L | KEY_R | KEY_A)) pl_dbuf[i] = 5;
        else if (pl_dbuf[i]) pl_dbuf[i]--;

        /* Crystal Phase-Blink (i-frame dash) on L, R, or A with 2f hitstop + shake! */
        if (!pl_dash[i] && !pl_dash_cd[i] && pl_dbuf[i]) {
            pl_dash[i] = 12;
            pl_dash_cd[i] = 24;
            pl_dbuf[i] = 0;
            pl_vy[i] = 0;
            pl_vx16[i] = pl_face[i] ? -1024 : 1024;
            pl_drop_ghost(pl_x[i], pl_y[i], pl_face[i]);
            scene_events++;
            ct_hitstop(2);
            ct_shake(4, 1);
            ct_sfx(3, SFX_ZAP, 0x1700, 100, pl_x[i] - (s16)camera);
        }

        if (pl_dash[i]) {
            pl_dash[i]--;
            if ((pl_dash[i] & 3) == 1) pl_drop_ghost(pl_x[i], pl_y[i], pl_face[i]);
            pl_vx16[i] = pl_face[i] ? -1024 : 1024;
            pl_vy[i] = 0;
        } else {
            s16 accel = pl_gnd[i] ? 128 : 80;
            s16 deccel = pl_gnd[i] ? 96 : 36;
            s16 maxr = PL_RUN_SPEED << 8;
            if (pad & KEY_RIGHT) {
                pl_face[i] = 0;
                pl_walk[i]++;
                if (pl_vx16[i] > maxr) {
                    pl_vx16[i] -= 24;
                    if (pl_vx16[i] < maxr) pl_vx16[i] = maxr;
                } else {
                    pl_vx16[i] += accel;
                    if (pl_vx16[i] > maxr) pl_vx16[i] = maxr;
                }
            } else if (pad & KEY_LEFT) {
                pl_face[i] = 1;
                pl_walk[i]++;
                if (pl_vx16[i] < -maxr) {
                    pl_vx16[i] += 24;
                    if (pl_vx16[i] > -maxr) pl_vx16[i] = -maxr;
                } else {
                    pl_vx16[i] -= accel;
                    if (pl_vx16[i] < -maxr) pl_vx16[i] = -maxr;
                }
            } else {
                if (pl_vx16[i] > deccel) pl_vx16[i] -= deccel;
                else if (pl_vx16[i] < -deccel) pl_vx16[i] += deccel;
                else { pl_vx16[i] = 0; pl_rem_x[i] = 0; }
            }
        }
        {
            s16 tot = pl_rem_x[i] + pl_vx16[i];
            s16 dx = tot >> 8;
            pl_rem_x[i] = tot - (dx << 8);
            pl_vx[i] = dx;
        }

        /* Horizontal movement + smooth 45-degree slope step-up + Wall-Slide detection */
        pl_wall[i] = 0;
        nx = pl_x[i] + pl_vx[i];
        {
            u16 on_slope = pl_tile_at(pl_x[i], pl_y[i] - 1);
            u16 dst_slope = pl_tile_at(nx, pl_y[i] - 1);
            u16 slope_ok = (on_slope == 3 || on_slope == 9 || dst_slope == 3 || dst_slope == 9);
            if (pl_vx[i] > 0) {
                u16 hi_s = pl_solid(pl_tile_at(nx + 7, pl_y[i] - 20));
                u16 lo_s = pl_solid(pl_tile_at(nx + 7, pl_y[i] - 8));
                if (hi_s || (lo_s && !slope_ok)) {
                    nx = ((nx + 7) & ~15) - 8;
                    pl_vx16[i] = 0;
                    pl_rem_x[i] = 0;
                    if (!pl_gnd[i] && (pad & KEY_RIGHT)) pl_wall[i] = 1;
                } else if (lo_s && slope_ok) {
                    /* Step seamlessly off top of ascending ramp onto flat top deck */
                    pl_y[i] = 32 + (((pl_y[i] - 8 - 32) & ~15));
                }
            } else if (pl_vx[i] < 0) {
                u16 hi_s = pl_solid(pl_tile_at(nx - 7, pl_y[i] - 20));
                u16 lo_s = pl_solid(pl_tile_at(nx - 7, pl_y[i] - 8));
                if (hi_s || (lo_s && !slope_ok)) {
                    nx = ((nx - 7) & ~15) + 23;
                    pl_vx16[i] = 0;
                    pl_rem_x[i] = 0;
                    if (!pl_gnd[i] && (pad & KEY_LEFT)) pl_wall[i] = 2;
                } else if (lo_s && slope_ok) {
                    pl_y[i] = 32 + (((pl_y[i] - 8 - 32) & ~15));
                }
            }
        }
        if (nx < 12) nx = 12;
        if (nx > 500) nx = 500;
        pl_x[i] = nx;

        /* Decoupled +/-4px wall-jump proximity probe (no need to push into wall on jump frame!) */
        pl_wall_near[i] = 0;
        if (!pl_gnd[i]) {
            if (pl_solid(pl_tile_at(nx + 10, pl_y[i] - 18)) || pl_solid(pl_tile_at(nx + 10, pl_y[i] - 8)))
                pl_wall_near[i] = 1;
            else if (pl_solid(pl_tile_at(nx - 10, pl_y[i] - 18)) || pl_solid(pl_tile_at(nx - 10, pl_y[i] - 8)))
                pl_wall_near[i] = 2;
        }
        wj = pl_wall[i] ? pl_wall[i] : pl_wall_near[i];

        /* Jump (6f Coyote + 6f Jump Buffer), Decoupled Wall-Jump, & Mid-Air Moth-Flutter Double-Jump! */
        if (pl_jbuf[i]) {
            if (pl_gnd[i] || pl_coyote[i]) {
                pl_vy[i] = -PL_JUMP;
                pl_gnd[i] = 0;
                pl_coyote[i] = 0;
                pl_jbuf[i] = 0;
                pl_dash[i] = 0;
                ct_sfx(3, SFX_ZAP, 0x1500, 88, pl_x[i] - (s16)camera);
            } else if (wj) {
                pl_vy[i] = -PL_JUMP;
                pl_vx16[i] = (wj == 1) ? -640 : 640;
                pl_rem_x[i] = 0;
                pl_x[i] += (wj == 1) ? -2 : 2;
                pl_face[i] = (wj == 1) ? 1 : 0;
                pl_jbuf[i] = 0;
                pl_airjump[i] = 1;
                scene_events++;
                ct_sfx(3, SFX_ZAP, 0x1800, 96, pl_x[i] - (s16)camera);
            } else if ((fresh & KEY_B) && pl_airjump[i]) {
                /* Moth-cloak flutter double-jump! */
                pl_vy[i] = -(PL_JUMP - 1);
                pl_airjump[i] = 0;
                pl_jbuf[i] = 0;
                pl_dash[i] = 0;
                ct_sfx(3, SFX_ZAP, 0x1980, 82, pl_x[i] - (s16)camera);
            }
        }
        /* Smooth variable jump release */
        if (!(pad & KEY_B) && pl_vy[i] < -2) pl_vy[i] = (pl_vy[i] + 1) >> 1;

        /* Gravity with Celeste-style apex hang-time & slow Wall-Slide! */
        if (!pl_dash[i]) {
            if (pl_vy[i] >= -1 && pl_vy[i] <= 1) {
                if ((ticks & 3) == 0) pl_vy[i]++;
            } else if (ticks & 1) {
                pl_vy[i]++;
            }
            if (pl_wall[i] && pl_vy[i] > 1) pl_vy[i] = 1;
            else if (pl_vy[i] > 6) pl_vy[i] = 6;
        }

        ny = pl_y[i] + pl_vy[i];
        pl_gnd[i] = 0;

        /* Ceiling collision */
        if (pl_vy[i] < 0 && (pl_solid(pl_tile_at(pl_x[i] - 5, ny - 26)) || pl_solid(pl_tile_at(pl_x[i] + 5, ny - 26)))) {
            ny = ((ny - 26) & ~15) + 42;
            pl_vy[i] = 0;
        }

        /* 45-degree Slope landing (ascending '/'=3, descending '\'=9) */
        if (pl_vy[i] >= 0) {
            u16 st = pl_tile_at(pl_x[i], ny - 1);
            if (st == 3 || st == 9) {
                s16 lx = pl_x[i] & 15;
                s16 tile_bot = 32 + ((((ny - 1) - 32) & ~15) + 16);
                s16 surf_y = (st == 3) ? (tile_bot - lx) : (tile_bot - (15 - lx));
                if (ny >= surf_y - 2) {
                    ny = surf_y;
                    pl_vy[i] = 0;
                    pl_gnd[i] = 1;
                }
            }
        }

        /* Solid floor & One-way cyan platform ('='=4) landing */
        if (!pl_gnd[i] && pl_vy[i] >= 0) {
            u16 tl = pl_tile_at(pl_x[i] - 5, ny);
            u16 tr = pl_tile_at(pl_x[i] + 5, ny);
            if (pl_solid(tl) || pl_solid(tr)) {
                ny = 32 + (((ny - 32) & ~15));
                pl_vy[i] = 0;
                pl_gnd[i] = 1;
            } else if ((tl == 4 || tr == 4) && ((prev_y - 32) >> 4) < ((ny - 32) >> 4)) {
                ny = 32 + (((ny - 32) & ~15));
                pl_vy[i] = 0;
                pl_gnd[i] = 1;
            }
        }

        /* Moving Hover Platform landing & carry */
        if (!pl_gnd[i] && pl_vy[i] >= 0) {
            for (j = 0; j < pl_mv_n; j++) {
                if (pl_x[i] >= pl_mv_x[j] - 12 && pl_x[i] <= pl_mv_x[j] + 12 &&
                    prev_y <= pl_mv_y[j] + 2 && ny >= pl_mv_y[j] - 2) {
                    ny = pl_mv_y[j];
                    pl_vy[i] = 0;
                    pl_gnd[i] = 1;
                    pl_x[i] += pl_mv_dir[j];
                }
            }
        }

        pl_y[i] = ny;
        if (pl_y[i] > 196) {
            immunity = 0;
            pl_hurt(i);
            if (!pl_gameover) {
                pl_x[i] = (s16)pl_ck_x;
                pl_y[i] = (s16)pl_ck_y;
                pl_vx[i] = pl_vy[i] = pl_vx16[i] = pl_rem_x[i] = 0;
            }
        }

        /* Collect Gems ('G'=8), Checkpoint ('F'=6->7), & Velocity-Gated Floor Spikes ('^'=5) */
        {
            s16 cy = pl_y[i] - 12;
            if (cy >= 32 && cy < 192) {
                u16 idx = (((u16)(cy - 32) >> 4) << 5) + ((u16)pl_x[i] >> 4);
                t = pl_grid[idx];
                if (t == 8) {
                    pl_queue_patch(idx, 0);
                    pl_gems++;
                    scene_taken++;
                    pl_gem_dirty = 1;
                    ct_sfx(4, SFX_CLANG, 0x1D00, 108, pl_x[i] - (s16)camera);
                } else if (t == 6) {
                    pl_queue_patch(idx, 7);
                    pl_ck_x = (u16)pl_x[i];
                    pl_ck_y = (u16)pl_y[i];
                    scene_upgrades |= (1u << pl_stage);
                    ct_sfx(7, SFX_CLANG, 0x1A00, 116, pl_x[i] - (s16)camera);
                }
            }
            if (pl_vy[i] >= 0 && pl_y[i] >= 36 && pl_y[i] < 194) {
                s16 fy = pl_y[i] - 4;
                if (pl_tile_at(pl_x[i], fy) == 5 && (((fy - 32) & 15) >= 6 || pl_gnd[i])) {
                    pl_hurt(i);
                }
            }
        }

        /* Plasma Buster Shot on Y or X (hold for rapid-fire!) */
        if (!pl_fire_cd[i] && (pad & (KEY_Y | KEY_X))) {
            for (j = 0; j < PL_MAX_PS; j++) {
                if (!pl_ps_live[j]) {
                    pl_ps_live[j] = 1;
                    pl_ps_x[j] = pl_x[i] + (pl_face[i] ? -12 : 12);
                    pl_ps_y[j] = pl_y[i] - 16;
                    pl_ps_vx[j] = pl_face[i] ? -5 : 5;
                    pl_fire_cd[i] = 10;
                    scene_shots_fired++;
                    ct_sfx(3, SFX_ZAP, 0x1400, 92, pl_x[i] - (s16)camera);
                    break;
                }
            }
        }

        players[i].x = pl_x[i];
        players[i].y20 = pl_y[i] * 20;
        players[i].grounded = pl_gnd[i];
    }

    /* Smoothed camera with facing lookahead & smooth boss-arena lock (0..256) */
    {
        s16 want;
        if (pl_boss_alive && pl_x[0] >= 312) want = 256;
        else want = pl_x[0] - (pl_face[0] ? 132 : 96);
        if (want < 0) want = 0;
        if (want > 256) want = 256;
        pl_cam_x16 += ((want << 4) - pl_cam_x16) >> 3;
        camera = (u16)(pl_cam_x16 >> 4);
        horizon = camera >> 2;
    }
}

static u16 pl_finish_boss_die(void) {
    u16 j;
    pl_boss_die--;
    if ((pl_boss_die & 7) == 0 && pl_boss_die > 0) {
        s16 ox = ((pl_boss_die & 8) ? 8 : -8);
        s16 oy = ((pl_boss_die & 16) ? -18 : -8);
        pl_fx_x = pl_boss_dx + ox;
        pl_fx_y = pl_boss_dy + oy;
        pl_fx_tick = 10;
        ct_shake(6, 2);
        ct_sfx(5, SFX_BOOM, 0x0900 + ((42 - pl_boss_die) << 5), 124, pl_fx_x - (s16)camera);
    }
    if (pl_boss_die) return 0;
    for (j = 0; j < PL_MAX_ES; j++) ct_shot_live[j] = 0;
    if (pl_stage + 1 < PL_STAGES) {
#ifdef HAS_SCENE_SAVES
        pl_write_save(pl_stage + 1, 0);
#endif
        if (hearts < 4) hearts++;
        pl_load_stage(pl_stage + 1);
        return 1;
    } else {
        grade = hearts >= 3 ? 3 : 2;
#ifdef HAS_SCENE_SAVES
        pl_write_save(pl_stage, 1);
#endif
        result_dirty = clear = 1;
        hud = CLEARMAP_ADDR;
        return 1;
    }
}

static u16 pl_step_shots(void) {
    u16 i, j;
    /* Update Player Plasma Shots */
    for (i = 0; i < PL_MAX_PS; i++) {
        if (!pl_ps_live[i]) continue;
        pl_ps_x[i] += pl_ps_vx[i];
        if (pl_ps_x[i] < (s16)camera - 8 || pl_ps_x[i] > (s16)camera + 264 ||
            pl_solid(pl_tile_at(pl_ps_x[i], pl_ps_y[i]))) {
            pl_ps_live[i] = 0;
            continue;
        }
        for (j = 0; j < PL_MAX_EN; j++) {
            u16 k;
            if (!ct_ent_live[j]) continue;
            k = ct_ent_kind[j];
            if (!(ct_ent_flags[j] & CT_KF_SHOOT)) continue;
            if (CT_ENT_TOUCH(j, pl_ps_x[i], pl_ps_y[i], PL_SHOT_HALF_W, PL_SHOT_HALF_H)) {
                pl_ps_live[i] = 0;
                if (ct_entity_damage(j, 1)) {
                    ct_sfx(4, SFX_CLANG, 0x1400, 96, ct_ent_x[j] - (s16)camera);
                } else {
                    u16 was_boss = CT_KIND(k, CT_K_DEATH) == PL_DEATH_BOSS;
                    pl_fx_x = ct_ent_x[j];
                    pl_fx_y = ct_ent_y[j] - 14;
                    pl_fx_tick = 14;
                    scene_events++;
                    ct_sfx(5, SFX_BOOM, was_boss ? 0x0800 : 0x0C00, 124, pl_fx_x - (s16)camera);
                    if (ct_ent_flags[j] & CT_KF_BOSS)
                        pl_boss_alive = 0;
                    if (was_boss) {
                        u16 es;
                        pl_boss_die = 42;
                        pl_boss_dx = ct_ent_x[j];
                        pl_boss_dy = ct_ent_y[j];
                        immunity = 64;
                        for (es = 0; es < PL_MAX_ES; es++) ct_shot_live[es] = 0;
                        ct_hitstop(4);
                        ct_shake(14, 3);
                        return 0;
                    }
                }
                break;
            }
        }
    }
    return 0;
}

static void pl_step_enemies(void) {
    u16 i, j;
    ct_ent_ticks = ticks;
    ct_ent_view_lo = (s16)camera;
    ct_ent_view_hi = (s16)camera + 252;
    for (i = 0; i < PL_MAX_EN; i++) {
        u16 k, f;
        if (!ct_ent_live[i]) continue;
        ct_ent_aim_x = pl_x[0];
        ct_entity_think(i);
        k = ct_ent_kind[i];
        f = ct_ent_flags[i];
        for (j = 0; j < active; j++) {
            if (!CT_ENT_TOUCH(i, pl_x[j], pl_y[j] - 14, PL_HALF_W, PL_HALF_H)) continue;
            if (f & CT_KF_PICKUP) {
                ct_ent_live[i] = 0;
                hearts += CT_KIND(k, CT_K_DAMAGE);
                if (hearts > 4) hearts = 4;
                scene_taken++;
                pl_hud_dirty = 1;
                ct_sfx(4, SFX_ZAP, 0x1800, 100, ct_ent_x[i] - (s16)camera);
                break;
            }
            if ((f & CT_KF_STOMP) && pl_vy[j] > 0 && pl_y[j] < ct_ent_y[i] - 8) {
                pl_vy[j] = -6;
                ct_ent_live[i] = 0;
                pl_fx_x = ct_ent_x[i];
                pl_fx_y = ct_ent_y[i] - 12;
                pl_fx_tick = 12;
                scene_events++;
                ct_sfx(5, SFX_BOOM, 0x0E00, 114, pl_fx_x - (s16)camera);
            } else if (f & CT_KF_HARM) {
                pl_hurt_by(j, CT_KIND(k, CT_K_DAMAGE));
            }
        }
    }
    /* Enemy projectiles */
    ct_shot_lo = (s16)camera - 8;
    ct_shot_hi = (s16)camera + 264;
    ct_shot_top = -64;
    ct_shot_bottom = 288;
    ct_shot_update();
    for (i = 0; i < PL_MAX_ES; i++) {
        if (!ct_shot_live[i]) continue;
        for (j = 0; j < active; j++) {
            if (CT_SHOT_TOUCH(i, pl_x[j], pl_y[j] - 14, PL_HALF_W, PL_HALF_H)) {
                ct_shot_live[i] = 0;
                pl_hurt_by(j, CT_KIND(ct_shot_kind[i], CT_K_DAMAGE));
                break;
            }
        }
    }
}

static void pl_draw_oam(void) {
    u16 i;
    /* Draw OAM */
    {
        u16 hide = (title || clear || blanked) ? 1 : 0;
        u16 oam = 0;
        if (!hide) {
            for (i = 0; i < active; i++) {
                u16 tile = 0;
                if (pl_dash[i]) tile = 12;
                else if (!pl_gnd[i]) tile = 8;
                else if (pl_vx[i]) tile = (pl_walk[i] & 4) ? 4 : 0;
                if (!(immunity && (ticks & 2))) {
                    PL_OAM(oam++, pl_x[i] - (s16)camera - 16, pl_y[i] - 32, tile, i, 1, pl_face[i] ? 0x40 : 0);
                }
            }
            /* Rattling Boss during 2-stage death choreography */
            if (pl_boss_die > 6) {
                s16 jx = (pl_boss_die & 2) ? 2 : -2;
                s16 jy = (pl_boss_die & 4) ? -1 : 1;
                PL_OAM(oam++, pl_boss_dx - (s16)camera - 16 + jx, pl_boss_dy - 32 + jy, 72, (pl_boss_die & 2) ? 7 : 3, 1, 0);
            }
            for (i = 0; i < pl_mv_n; i++) {
                PL_OAM(oam++, pl_mv_x[i] - (s16)camera - 8, pl_mv_y[i], 130, 5, 0, 0);
            }
            for (i = 0; i < PL_MAX_EN; i++) {
                if (!ct_ent_live[i]) continue;
                {
                    u16 sp = ct_ent_sprite[i];
                    u16 pal = ct_ent_flash[i] ? 7 : CT_SPRITE_PAL(sp);
                    if (CT_SPRITE_LARGE(sp))
                        PL_OAM(oam++, ct_ent_x[i] - (s16)camera - 16, ct_ent_y[i] - 32, CT_SPRITE_TILE(sp), pal, 1, 0);
                    else
                        PL_OAM(oam++, ct_ent_x[i] - (s16)camera - 8, ct_ent_y[i] - 16, CT_SPRITE_TILE(sp), pal, 0, 0);
                }
            }
            for (i = 0; i < PL_MAX_PS; i++) {
                if (pl_ps_live[i])
                    PL_OAM(oam++, pl_ps_x[i] - (s16)camera - 8, pl_ps_y[i] - 8, 132, 5, 0, 0);
            }
            for (i = 0; i < PL_MAX_ES; i++) {
                if (ct_shot_live[i]) {
                    u16 sp = CT_KIND(ct_shot_kind[i], CT_K_SPRITE);
                    PL_OAM(oam++, ct_shot_x[i] - (s16)camera - 8, ct_shot_y[i] - 8, CT_SPRITE_TILE(sp), CT_SPRITE_PAL(sp), 0, 0);
                }
            }
            if (pl_fx_tick) {
                PL_OAM(oam++, pl_fx_x - (s16)camera - 16, pl_fx_y - 16, 76, 5, 1, (pl_fx_tick & 2) ? 0x40 : 0);
            }
            /* 3-slot world-space Phase-Blink ghost trail (OAM 32..34) */
            for (i = 0; i < 3; i++) {
                if (pl_gh_t[i] && !(pl_gh_t[i] < 4 && (ticks & 1)))
                    PL_OAM(32 + i, pl_gh_x[i] - (s16)camera - 16, pl_gh_y[i] - 32, 12, 5, 1, pl_gh_f[i] ? 0x40 : 0);
                else
                    oamMemory[((32 + i) << 2) + 1] = 224;
            }
#ifdef CT_DEBUG
            /* Hitbox corners in spare OAM 40..71 (debug builds only). */
            ct_entity_debug_draw(40, 72, (s16)camera, 134, CT_OBJ_ATTR(7, 3, 0), 16);
#endif
            /* Vertical Mega Man X LIFE tower replaces horizontal OAM hearts! */
            for (i = 0; i < 4; i++) oamMemory[((28 + i) << 2) + 1] = 224;
            while (oam < 28) {
                oamMemory[(oam << 2) + 1] = 224;
                oam++;
            }
        } else {
            for (i = 0; i < 35; i++) oamMemory[(i << 2) + 1] = 224;
#ifdef CT_DEBUG
            for (i = 40; i < 72; i++) oamMemory[(i << 2) + 1] = 224;
#endif
        }
    }
    oam_update_flag = 1;
}

static void pl_step(void) {
    ct_frame_begin();
    ticks++;
    if (pl_gameover) {
        if (pad_keys[0] & KEY_START) pl_reset();
        return;
    }
    if (ct_hitstop_ticks) {
        ct_hitstop_ticks--;
        pl_buffer_inputs();
        return;
    }
    if (immunity) immunity--;
    if (pl_fx_tick) pl_fx_tick--;
    {
        u16 g;
        for (g = 0; g < 3; g++) if (pl_gh_t[g]) pl_gh_t[g]--;
    }
    if (pl_boss_die) {
        if (pl_finish_boss_die()) return;
        pl_draw_oam();
        ct_sfx_flush();
        return;
    }
    pl_step_players();
    if (pl_step_shots()) return;
    pl_step_enemies();
    pl_draw_oam();
    ct_sfx_flush();
    telemetry[CT_T_EVENTS] = scene_events;
    telemetry[CT_T_LIVE] = pl_boss_alive;
    telemetry[CT_T_TAKEN] = scene_taken;
    telemetry[CT_T_LAST_ACTOR] = pl_gems;
    telemetry[CT_T_LAST_PLAYER] = active;
    telemetry[CT_T_LOST] = pl_gameover;
    telemetry[CT_T_LEVEL] = pl_stage;
    telemetry[CT_T_UPGRADES] = scene_upgrades;
#ifdef HAS_SCENE_SAVES
    telemetry[CT_T_SAVED] = ct_saved;
#else
    telemetry[CT_T_SAVED] = 0;
#endif
    telemetry[CT_T_SHOTS_FIRED] = scene_shots_fired;
}

static void pl_vblank(void) {
    u16 pi;
    if (title || clear || blanked) {
        ct_frame_begin();
        return;
    }
    if (pl_map_dirty) {
        if (pl_map_dirty == 1) {
            dmaCopyVram(pl_maps[pl_stage], STREETMAP_ADDR, 2048);
            pl_map_dirty = 2;
        } else {
            dmaCopyVram(pl_maps[pl_stage] + 2048, STREETMAP_ADDR + 1024, 2048);
            pl_vram_stage = pl_stage;
            pl_map_dirty = 0;
        }
    }
    if (pl_patch_cnt) {
        REG_VMAIN = 0x80;
        for (pi = 0; pi < pl_patch_cnt; pi++) {
            u16 idx = pl_patch_idx[pi];
            u16 mt = pl_patch_mt[pi];
            u16 r = idx >> 5;
            u16 c = idx & 31;
            u16 tx = c << 1;
            u16 sc = tx >= 32 ? 1024 : 0;
            u16 lx = tx & 31;
            u16 ty = 4 + (r << 1);
            u16 base = mt ? ((mt << 2) | 0x0800) : 0;
            u16 addr = STREETMAP_ADDR + sc + (ty << 5) + lx;
            REG_VMADDL = addr & 255; REG_VMADDH = addr >> 8;
            REG_VMDATAL = base & 255; REG_VMDATAH = base >> 8;
            REG_VMDATAL = mt ? ((base + 1) & 255) : 0; REG_VMDATAH = mt ? ((base + 1) >> 8) : 0;
            addr += 32;
            REG_VMADDL = addr & 255; REG_VMADDH = addr >> 8;
            REG_VMDATAL = mt ? ((base + 2) & 255) : 0; REG_VMDATAH = mt ? ((base + 2) >> 8) : 0;
            REG_VMDATAL = mt ? ((base + 3) & 255) : 0; REG_VMDATAH = mt ? ((base + 3) >> 8) : 0;
        }
        pl_patch_cnt = 0;
    }
    if (pl_gem_dirty) {
        u16 val = pl_gems, d0 = 0, d1 = 0;
        pl_gem_dirty = 0;
        while (val >= 100) { val -= 100; d0++; }
        while (val >= 10)  { val -= 10;  d1++; }
        REG_VMAIN = 0x80;
        REG_VMADDL = (HUDMAP_ADDR + 32 + 28) & 255;
        REG_VMADDH = (HUDMAP_ADDR + 32 + 28) >> 8;
        REG_VMDATAL = (u8)(48 + d0); REG_VMDATAH = 0x20;
        REG_VMDATAL = (u8)(48 + d1); REG_VMDATAH = 0x20;
        REG_VMDATAL = (u8)(48 + val); REG_VMDATAH = 0x20;
    }
    /* Iconic Mega Man X Vertical Left-Edge LIFE Tower (col 1, rows 4..11) + Vertical Phase-Blink Column (col 2, rows 8..11)! */
    {
        u16 bseg = pl_dash_cd[0] == 0 ? 4 : (pl_dash_cd[0] <= 6 ? 3 : (pl_dash_cd[0] <= 12 ? 2 : (pl_dash_cd[0] <= 18 ? 1 : 0)));
        u16 hseg = hearts > 4 ? 4 : hearts;
        u16 pack = (hseg << 4) | bseg;
        if (pl_hud_dirty || pack != pl_blnk_shown) {
            u16 r;
            pl_blnk_shown = pack;
            REG_VMAIN = 0x80;
            /* Vertical LIFE tower: 8 stacked cells (rows 4..11, fills from bottom row 11 upward!) */
            for (r = 0; r < 8; r++) {
                u16 lit = (7 - r) < (hseg << 1);
                u16 addr = HUDMAP_ADDR + ((4 + r) << 5) + 1;
                REG_VMADDL = addr & 255;
                REG_VMADDH = addr >> 8;
                REG_VMDATAL = lit ? 21 : 20;
                REG_VMDATAH = lit ? 0x24 : 0x2C;
            }
            /* Vertical Phase-Blink energy column: 4 stacked amber cells right beside LIFE (col 2, rows 8..11!) */
            for (r = 0; r < 4; r++) {
                u16 lit = (3 - r) < bseg;
                u16 addr = HUDMAP_ADDR + ((8 + r) << 5) + 2;
                REG_VMADDL = addr & 255;
                REG_VMADDH = addr >> 8;
                REG_VMDATAL = lit ? 21 : 20;
                REG_VMDATAH = lit ? 0x28 : 0x2C;
            }
        }
    }
    if (pl_hud_dirty) {
        pl_hud_dirty = 0;
#ifdef LVLHUD_SIZE
        dmaCopyVram(ct_lvlhud + pl_stage * 22, HUDMAP_ADDR + 32 + 1, 22);
#endif
#ifdef LVLPAL_SIZE
        dmaCopyCGram(ct_lvlpal + pl_stage * 256, 0, 256);
#endif
    }
}

/* ------------------------------------------------------------------------
 * Session flow: title, pause, co-op join, game over and clear.
 * ---------------------------------------------------------------------- */

static void spawn(Pilot *p, s16 x) {
    p->x = x;
    p->y20 = 191 * 20;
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
    pl_reset(); /* sets the platformer's own heart count */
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
#ifdef HAS_SCENE_SAVES
        if (ct_saved && ((pad_keys[0] & KEY_X) || (pad_keys[1] & KEY_X)))
            pl_load_stage(pl_saved_stage);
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
    scene_use = (pad_keys[0] & KEY_Y) ? 1 : 0;
    if (active == 2 && (pad_keys[1] & KEY_Y))
        scene_use |= 2;
    pl_step();
}

static void music(void) {
#ifdef HAS_SCORE
    ct_music_frame(title ? 0 : (clear ? CT_CUE_JINGLE : 1), paused, blanked || reload || title);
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
    /* BG2 (sky) scrolls at half the camera speed. */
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
        dmaCopyVram(ct_streetmap, STREETMAP_ADDR, 4096);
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
#ifdef HAS_SCENE_SAVES
    ct_save_setup('C', 'P', 1, PL_STAGES, PL_STAGES, 0);
    pl_read_saves();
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
        pl_vblank();
        if (hud != shown) {
            shown = hud;
            bgSetMapPtr(2, shown, SC_32x32);
        }
        ct_scroll_commit(camera, horizon, !title && !paused);
    }
    return 0;
}
