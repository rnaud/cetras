/* Top-down action-adventure kit for CETRAS, built on core/.
 *
 * 4-way/8-way movement with corner-sliding 16x16 metatile collision,
 * connected rooms from ROM tables, sword slash with bush cutting and
 * knockback, a returning boomerang, shield, keys and locked doors, crystal
 * switches and barred gates, chests, three enemy kinds and a 32x32
 * two-phase boss, a co-op companion and journaled saves.
 *
 * The generated project.h supplies the asset symbols, the room/enemy/map
 * tables and TD_* constants (tools/scene_topdown.py). Everything else this
 * file needs comes from core. */
#include "cetras/core.h"
#include "project.h"

/* Kit settings (scene.topdown in game.json); defaults are the values used before they became data. */
#ifndef TD_HEARTS
#define TD_HEARTS 4
#endif
#ifndef TD_WALK_SPEED
#define TD_WALK_SPEED 2
#endif
/* Walk speed in 1/16 px per update; diagonals are scaled by 1/sqrt(2), rounded. */
#define TD_WALK_STEP (TD_WALK_SPEED * 16)
#define TD_WALK_DIAG ((TD_WALK_SPEED * 16 * 181 + 128) >> 8)

/* Sample ids loaded at boot (0 is the tone, 1..3 the score instruments). */
#define SFX_BOOM 4
#define SFX_ZAP 5
#define SFX_CLANG 6
#define SFX_ROAR 7

/* Game state read by the test harness (cetras/telemetry.h). */
u16 telemetry[CT_TELEMETRY_WORDS];
u16 scene_level, scene_upgrades, scene_shots_fired;
u16 scene_events, scene_taken, scene_use;

typedef struct {
    s16 x, y20;
    u16 held, grounded;
} Pilot;
static Pilot players[2];
/* ticks is published but, as in the engine/main.c runtime this kit
 * replaces, never advances during play: the blink effects keyed on it stay
 * on their first phase. */
static u16 title, clear, paused, hearts, immunity, active, ticks, grade, win_clock;
static u16 hud, shown, label, result_dirty, reload, blanked, area;
static s16 camera;
static u16 horizon;
static u16 td_room, td_boss_alive;

#ifdef HAS_SCENE_SAVES /* the game keeps a journaled save (scene.saves) */
static u16 td_saved, td_saved_room, td_saved_gear;

static void td_read_saves(void) {
    td_saved = ct_save_load();
    td_saved_room = td_saved ? ct_save_byte(0) : 0;
    td_saved_gear = td_saved ? ct_save_byte(1) : 0;
}

static void td_write_save(u16 rm, u16 gear, u16 cleared) {
    u8 payload[3];
    payload[0] = (u8)rm;
    payload[1] = (u8)gear;
    payload[2] = (u8)cleared;
    if (ct_save_store(payload, 3)) {
        td_saved = 1;
        td_saved_room = rm;
        td_saved_gear = gear;
    }
}
#endif

/* OBJ tile map (OBJ_SIZE8_L16):
 * 16x16: 0/2 HeroDown, 4/6 HeroUp, 8/10 HeroRight, 12 SwordH, 14 SwordV,
 *        32/34 Slime, 36/38 Knight, 40/42 Archer, 44/46 Boomerang,
 *        64/66/96/98 Boss(32x32), 68 Key, 70 Relic, 72 Blade, 74 Boom/Burst
 * 8x8:   100 Heart, 101 Rupee, 102 Arrow, 103 Fireball, 104 Spark,
 *        105 MiniKey, 106 MiniBoom, 107 MiniSword */
#define TD_MAX_EN  6
#define TD_MAX_ES  8
#define TD_MAX_PK  6

static u16 td_room_flags[TD_ROOMS];
static u8 td_grid[160];
static u16 td_map_dirty, td_hud_dirty, td_rupee_dirty, td_dlg_dirty, td_gameover;
static u16 td_patch_cnt, td_patch_idx[8];
static u8 td_patch_mt[8];
static u16 td_keys, td_has_boom, td_has_bombs, td_sword_lv, td_max_hearts, td_rupees;
static u16 td_bomb_live, td_bomb_tick, td_shop_used;
static s16 td_bomb_x, td_bomb_y;
static u16 td_boss_hp_max, td_boss_phase2;

/* Player state (P1 + optional P2 co-op companion, Q8.4 normalized 8-way movement + attack/boom buffer) */
static s16 td_px[2], td_py[2], td_px16[2], td_py16[2], td_kbx[2], td_kby[2];
static u16 td_dir[2], td_walk[2], td_slash[2], td_slash_cd[2], td_atk_buf[2], td_boom_buf[2], td_shield[2], td_kb[2];
static s16 td_sw_x[2], td_sw_y[2];

/* Boomerang (one per player) */
static u16 td_bm_live[2], td_bm_ret[2], td_bm_age[2];
static s16 td_bm_x[2], td_bm_y[2], td_bm_vx[2], td_bm_vy[2];

/* Room enemies (spawn shimmer grace, pre-fire windup telegraph, recovery counter-crit, decaying knockback) */
static u16 td_en_live[TD_MAX_EN], td_en_kind[TD_MAX_EN], td_en_hp[TD_MAX_EN];
static u16 td_en_tick[TD_MAX_EN], td_en_flash[TD_MAX_EN], td_en_stun[TD_MAX_EN], td_en_cd[TD_MAX_EN];
static u16 td_en_spawn[TD_MAX_EN], td_en_wind[TD_MAX_EN], td_en_rec[TD_MAX_EN];
static s16 td_en_x[TD_MAX_EN], td_en_y[TD_MAX_EN], td_en_vx[TD_MAX_EN], td_en_vy[TD_MAX_EN];
static s16 td_en_kbx[TD_MAX_EN], td_en_kby[TD_MAX_EN];

/* Enemy projectiles (arrows & boss fireballs) */
static u16 td_es_live[TD_MAX_ES], td_es_fire[TD_MAX_ES];
static s16 td_es_x[TD_MAX_ES], td_es_y[TD_MAX_ES], td_es_vx[TD_MAX_ES], td_es_vy[TD_MAX_ES];

/* Floor pickups (0=heart, 1=rupee, 2=key, 3=relic) with parabolic hop + 4-slot burst FX pool */
static u16 td_pk_live[TD_MAX_PK], td_pk_kind[TD_MAX_PK];
static s16 td_pk_x[TD_MAX_PK], td_pk_y[TD_MAX_PK], td_pk_z[TD_MAX_PK], td_pk_vz[TD_MAX_PK], td_pk_vx[TD_MAX_PK], td_pk_vy[TD_MAX_PK];
static u16 td_fx_t[4], td_fx_wr;
static s16 td_fx_x[4], td_fx_y[4];

/* 16x16 sprites hide once they cross the left or top edge, unlike
 * ct_oam's 32-pixel margin, so cull here first. */
static void td_oam(u16 id, s16 x, s16 y, u16 tile, u16 pal, u16 large, u16 flip) {
    if (x < -15 || y < 0) {
        oamMemory[(id << 2) + 1] = 224;
        return;
    }
    ct_oam(id, x, y, tile, 0x30 | ((pal & 7) << 1) | flip, large);
}

static void td_spawn_fx(s16 x, s16 y, u16 dur) {
    u16 s = td_fx_wr;
    td_fx_x[s] = x;
    td_fx_y[s] = y;
    td_fx_t[s] = dur;
    td_fx_wr = (s + 1) & 3;
}

static void td_spawn_pickup(s16 x, s16 y, u16 kind) {
    u16 i;
    for (i = 0; i < TD_MAX_PK; i++) {
        if (!td_pk_live[i]) {
            td_pk_live[i] = 1;
            td_pk_kind[i] = kind;
            td_pk_x[i] = x;
            td_pk_y[i] = y;
            if (kind < 2) {
                td_pk_z[i] = 2;
                td_pk_vz[i] = 4;
                td_pk_vx[i] = (ticks & 1) ? 1 : -1;
                td_pk_vy[i] = (ticks & 2) ? 1 : -1;
            } else {
                td_pk_z[i] = td_pk_vz[i] = td_pk_vx[i] = td_pk_vy[i] = 0;
            }
            return;
        }
    }
}

static void td_spawn_eshot(s16 x, s16 y, s16 vx, s16 vy, u16 is_fire) {
    u16 i;
    for (i = 0; i < TD_MAX_ES; i++) {
        if (!td_es_live[i]) {
            td_es_live[i] = 1;
            td_es_fire[i] = is_fire;
            td_es_x[i] = x;
            td_es_y[i] = y;
            td_es_vx[i] = vx;
            td_es_vy[i] = vy;
            return;
        }
    }
}

static void td_queue_patch(u16 idx, u8 mt) {
    td_grid[idx] = mt;
    if (td_patch_cnt < 8) {
        td_patch_idx[td_patch_cnt] = idx;
        td_patch_mt[td_patch_cnt] = mt;
        td_patch_cnt++;
    }
}

static void td_open_gates(void) {
    u16 i, opened = 0;
    for (i = 0; i < 160; i++) {
        if (td_grid[i] == 7) {
            td_queue_patch(i, 0);
            opened = 1;
        } else if (td_grid[i] == 4) {
            td_queue_patch(i, 5);
        }
    }
    td_room_flags[td_room] |= 1;
    if (opened) {
        ct_sfx(7, SFX_CLANG, 0x1800, 114, 128);
    }
}

static void td_open_chest(u16 idx, u16 who) {
    u16 item = td_rm_chest[td_room];
    td_queue_patch(idx, 9);
    td_room_flags[td_room] |= 2;
    {
        s16 cx = (s16)((idx & 15) << 4) + 8;
        s16 cy = (s16)(32 + ((idx >> 4) << 4) + 8);
        td_spawn_fx(cx, cy, 12);
        ct_sfx(7, SFX_CLANG, 0x1D00, 118, cx);
    }
    if (item == 1) {
        td_keys++;
        scene_upgrades |= 4;
        td_rupee_dirty = 1;
    } else if (item == 2) {
        td_has_boom = 1;
        scene_upgrades |= 1;
    } else if (item == 3) {
        td_sword_lv = 1;
        scene_upgrades |= 2;
        if (td_keys < 9) td_keys++;
        scene_upgrades |= 4;
        td_rupee_dirty = 1;
    } else if (item == 4) {
        if (td_max_hearts < 4) td_max_hearts++;
        hearts = td_max_hearts;
    } else if (item == 6) {
        td_has_bombs = 1;
        scene_upgrades |= 16;
    } else if (item == 5) {
        scene_upgrades |= 8;
        scene_events |= (1u << td_room);
        grade = hearts >= 3 ? 3 : 2;
#ifdef HAS_SCENE_SAVES
        td_write_save(td_room, scene_upgrades, 1);
#endif
        result_dirty = clear = 1;
        hud = CLEARMAP_ADDR;
    }
    (void)who;
#ifdef HAS_SCENE_SAVES
    if (!clear)
        td_write_save(td_room, scene_upgrades, 0);
#endif
}

static void td_load_room(u16 rm, s16 sx, s16 sy) {
    u16 i, base, cnt, flags;
    td_room = rm;
    scene_level = rm;
    flags = td_room_flags[rm];
    td_patch_cnt = 0;
    for (i = 0; i < 160; i++) {
        u8 t = td_grids[rm * 160 + i];
        u8 nt = t;
        if (t == 4 && (flags & 1)) nt = 5;
        if (t == 7 && (flags & 1)) nt = 0;
        if (t == 8 && (flags & 2)) nt = 9;
        if (t == 6 && (flags & 4)) nt = 0;
        if (t == 12 && (flags & 16)) nt = 0;
        td_grid[i] = nt;
        if (nt != t && td_patch_cnt < 8) {
            td_patch_idx[td_patch_cnt] = i;
            td_patch_mt[td_patch_cnt] = nt;
            td_patch_cnt++;
        }
    }
    td_px[0] = sx;
    td_py[0] = sy;
    td_px[1] = sx > 128 ? sx - 16 : sx + 16;
    td_py[1] = sy;
    for (i = 0; i < 2; i++) {
        td_px16[i] = (s16)(td_px[i] << 4);
        td_py16[i] = (s16)(td_py[i] << 4);
        td_slash[i] = td_slash_cd[i] = td_atk_buf[i] = td_boom_buf[i] = td_kb[i] = 0;
        td_bm_live[i] = 0;
        players[i].x = td_px[i];
        players[i].y20 = td_py[i] * 20;
    }
    for (i = 0; i < TD_MAX_ES; i++) td_es_live[i] = 0;
    for (i = 0; i < TD_MAX_PK; i++) td_pk_live[i] = 0;
    for (i = 0; i < TD_MAX_EN; i++) td_en_live[i] = 0;
    for (i = 0; i < 4; i++) td_fx_t[i] = 0;
    td_fx_wr = 0;
    td_boss_alive = 0;
    td_boss_phase2 = 0;
    td_bomb_live = 0;
    camera = 0;
    horizon = 0;

    if (!(flags & 8)) {
        base = td_rm_en_base[rm];
        cnt = td_rm_en_cnt[rm];
        if (cnt > TD_MAX_EN) cnt = TD_MAX_EN;
        for (i = 0; i < cnt; i++) {
            u16 k = td_sp_kind[base + i];
            td_en_live[i] = 1;
            td_en_kind[i] = k;
            td_en_x[i] = td_sp_x[base + i];
            td_en_y[i] = td_sp_y[base + i];
            td_en_hp[i] = td_sp_hp[base + i];
            td_en_tick[i] = i * 17;
            td_en_flash[i] = 0;
            td_en_stun[i] = 0;
            td_en_spawn[i] = 18;
            td_en_wind[i] = 0;
            td_en_rec[i] = 0;
            td_en_kbx[i] = 0;
            td_en_kby[i] = 0;
            td_en_cd[i] = 48 + (i << 4);
            td_en_vx[i] = (i & 1) ? 1 : -1;
            td_en_vy[i] = 0;
            if (k == 3) {
                td_boss_alive = 1;
                td_boss_hp_max = td_en_hp[i];
                td_dlg_dirty = 1;
            }
        }
    }
    td_map_dirty = 1;
    td_hud_dirty = 1;
    td_rupee_dirty = 1;
}

static void td_reset(void) {
    u16 i;
    if (td_gameover && !title) {
        hearts = td_max_hearts;
        immunity = 48;
        td_gameover = 0;
        td_load_room(td_room, TD_START_X, TD_START_Y);
        return;
    }
    scene_events = 0;
    scene_taken = 0;
    scene_shots_fired = 0;
    scene_upgrades = TD_START_BOOM ? 1 : 0;
    td_keys = 0;
    td_has_boom = TD_START_BOOM;
    td_has_bombs = 0;
    td_bomb_live = 0;
    td_shop_used = 0;
    td_sword_lv = 0;
    td_max_hearts = TD_HEARTS;
    td_rupees = 0;
    hearts = TD_HEARTS;
    immunity = 0;
    td_gameover = 0;
    td_dir[0] = td_dir[1] = 0;
    td_walk[0] = td_walk[1] = 0;
    for (i = 0; i < TD_ROOMS; i++) td_room_flags[i] = 0;
#ifdef HAS_SCENE_SAVES
    td_read_saves();
    if (!title && (pad_keys[0] & KEY_X) && td_saved && td_saved_room < TD_ROOMS) {
        scene_upgrades = td_saved_gear;
        if (td_saved_gear & 1) td_has_boom = 1;
        if (td_saved_gear & 2) td_sword_lv = 1;
        if (td_saved_gear & 4) td_keys = 1;
        if (td_saved_gear & 16) td_has_bombs = 1;
        td_load_room(td_saved_room, TD_START_X, TD_START_Y);
        return;
    }
#endif
    td_load_room(TD_START_ROOM, TD_START_X, TD_START_Y);
}

static u16 td_tile_at(s16 x, s16 y) {
    if (x < 0 || x >= 256 || y < 32 || y >= 192)
        return 0;
    return td_grid[((y - 32) & 0xF0) + (x >> 4)];
}

static u16 td_is_solid(u16 t) {
    return t == 1 || t == 2 || t == 3 || t == 6 || t == 7 || t == 8 || t == 10 || t == 12 || t == 13;
}

static u16 td_blocked(s16 x, s16 y) {
    /* 10x10 feet hitbox around center (x, y) */
    if (td_is_solid(td_tile_at(x - 5, y - 4))) return 1;
    if (td_is_solid(td_tile_at(x + 5, y - 4))) return 1;
    if (td_is_solid(td_tile_at(x - 5, y + 5))) return 1;
    if (td_is_solid(td_tile_at(x + 5, y + 5))) return 1;
    return 0;
}

static void td_touch_tile(s16 x, s16 y, u16 who) {
    u16 idx, t;
    if (x < 0 || x >= 256 || y < 32 || y >= 192)
        return;
    idx = ((y - 32) & 0xF0) + (x >> 4);
    t = td_grid[idx];
    if (t == 4) {
        td_open_gates();
    } else if (t == 6 && td_keys) {
        td_keys--;
        td_queue_patch(idx, 0);
        td_room_flags[td_room] |= 4;
        td_rupee_dirty = 1;
        ct_sfx(7, SFX_CLANG, 0x1A00, 114, x);
    } else if (t == 8) {
        td_open_chest(idx, who);
    } else if (t == 13 && (!td_has_bombs || hearts < td_max_hearts)) {
        /* Village Elder / Bomb Shop: gifts Bomb Satchel + Full Heart Restore! */
        s16 ex = (s16)((idx & 15) << 4) + 8;
        s16 ey = (s16)(32 + ((idx >> 4) << 4) + 8);
        td_has_bombs = 1;
        td_shop_used = 1;
        scene_upgrades |= 16;
        hearts = td_max_hearts;
        td_spawn_fx(ex, ey, 14);
        ct_sfx(7, SFX_CLANG, 0x1E00, 118, ex);
    }
}

static void td_hurt(u16 who, s16 fx, s16 fy) {
    if (immunity || !hearts)
        return;
    immunity = 54;
    td_kb[who] = 8;
    td_kbx[who] = (td_px[who] >= fx) ? 2 : -2;
    td_kby[who] = (td_py[who] >= fy) ? 2 : -2;
    ct_shake(8, 2);
    ct_hitstop(2);
    ct_sfx(5, SFX_BOOM, 0x0900, 122, td_px[who]);
    if (!--hearts) {
        td_gameover = 1;
        td_dlg_dirty = 2;
    }
}

static void td_damage_enemy(u16 ei, u16 dmg, s16 from_x, s16 from_y, u16 stun_only) {
    u16 k = td_en_kind[ei];
    td_en_flash[ei] = 6;
    if (stun_only) {
        td_en_stun[ei] = 48;
        if (k == 3) {
            ct_sfx(4, SFX_CLANG, 0x1700, 88, td_en_x[ei]);
            return;
        }
    } else if (td_en_stun[ei] || td_en_rec[ei]) {
        /* Elemental Alchemy Shatter Crit / Counter-Crit during enemy RECOVER: 2x damage! */
        dmg = (u16)(dmg << 1);
        td_en_stun[ei] = 0;
        td_en_rec[ei] = 0;
        td_spawn_fx(td_en_x[ei], td_en_y[ei], 10);
        ct_hitstop(3);
        ct_sfx(4, SFX_CLANG, 0x1E00, 120, td_en_x[ei]);
    }
    if (td_en_hp[ei] > dmg) {
        td_en_hp[ei] -= dmg;
        if (k != 3) {
            /* Smooth decaying directional knockback impulse (no 1-frame teleport!) */
            td_en_kbx[ei] = (td_en_x[ei] >= from_x) ? 48 : -48;
            td_en_kby[ei] = (td_en_y[ei] >= from_y) ? 48 : -48;
        } else if (!td_boss_phase2 && td_en_hp[ei] <= (td_boss_hp_max >> 1)) {
            td_boss_phase2 = 1;
            ct_shake(12, 3);
            ct_sfx(6, SFX_ROAR, 0x0C00, 124, td_en_x[ei]);
        }
        ct_sfx(4, SFX_CLANG, 0x1380, 96, td_en_x[ei]);
    } else {
        u16 j, any = 0;
        td_en_live[ei] = 0;
        scene_taken++;
        td_spawn_fx(td_en_x[ei], td_en_y[ei], 12);
        ct_hitstop(2);
        if (k == 3) {
            td_boss_alive = 0;
            td_room_flags[td_room] |= 8;
            scene_events |= (1u << td_room);
            td_spawn_pickup(128, 112, 3); /* Drop the glowing Sunstone Relic! */
            ct_shake(20, 3);
            ct_sfx(5, SFX_BOOM, 0x0780, 127, td_en_x[ei]);
        } else {
            td_spawn_pickup(td_en_x[ei], td_en_y[ei], (scene_taken & 1) ? 0 : 1);
            ct_sfx(5, SFX_BOOM, 0x1080, 110, td_en_x[ei]);
            for (j = 0; j < TD_MAX_EN; j++)
                if (td_en_live[j]) any = 1;
            if (!any) {
                td_room_flags[td_room] |= 8;
                scene_events |= (1u << td_room);
                td_open_gates();
            }
        }
    }
}

static void td_slash_tile(s16 x, s16 y, u16 who) {
    u16 idx, t;
    if (x < 0 || x >= 256 || y < 32 || y >= 192)
        return;
    idx = ((y - 32) & 0xF0) + (x >> 4);
    t = td_grid[idx];
    if (t == 3) {
        /* Cut bush / smash pot -> floor + drop heart or rupee! */
        s16 bx = (s16)((idx & 15) << 4) + 8;
        s16 by = (s16)(32 + ((idx >> 4) << 4) + 8);
        td_queue_patch(idx, 0);
        td_spawn_fx(bx, by, 8);
        td_spawn_pickup(bx, by, (ticks & 3) == 0 ? 0 : 1);
        ct_sfx(4, SFX_ZAP, 0x1600, 82, bx);
    } else if (t == 4) {
        td_open_gates();
    } else if (t == 8) {
        td_open_chest(idx, who);
    } else if (t == 13 && (!td_has_bombs || hearts < td_max_hearts)) {
        /* Village Elder / Bomb Shop: gifts Bomb Satchel + Full Heart Restore! */
        s16 ex = (s16)((idx & 15) << 4) + 8;
        s16 ey = (s16)(32 + ((idx >> 4) << 4) + 8);
        td_has_bombs = 1;
        td_shop_used = 1;
        scene_upgrades |= 16;
        hearts = td_max_hearts;
        td_spawn_fx(ex, ey, 14);
        ct_sfx(7, SFX_CLANG, 0x1E00, 118, ex);
    }
}

static void td_sword_arc_pos(u16 i, s16 *ox, s16 *oy) {
    /* 3-phase swept Sun-Scimitar arc across frames 9..3 */
    u16 ph = (td_slash[i] >= 8) ? 0 : (td_slash[i] >= 6 ? 1 : 2);
    s16 a = (ph == 0) ? -8 : (ph == 1 ? 0 : 8);
    s16 r = (ph == 1) ? 15 : 11;
    if (td_dir[i] == 3) { *ox = r; *oy = a; }
    else if (td_dir[i] == 2) { *ox = -r; *oy = a; }
    else if (td_dir[i] == 0) { *ox = a; *oy = r; }
    else { *ox = -a; *oy = -r; }
}

static void td_buffer_inputs(void) {
    u16 i;
    for (i = 0; i < active; i++) {
        u16 pad = pad_keys[i];
        u16 fresh = pad & ~players[i].held;
        if (fresh & (KEY_Y | KEY_B)) {
            td_atk_buf[i] = 6;
            players[i].held |= (fresh & (KEY_Y | KEY_B));
        }
        if (fresh & (KEY_X | KEY_A)) {
            td_boom_buf[i] = 6;
            players[i].held |= (fresh & (KEY_X | KEY_A));
        }
    }
}

static void td_step_players(void) {
    u16 i, j, pad, prev, fresh;
    s16 dx, dy, nx, ny;
    for (i = 0; i < active; i++) {
        pad = pad_keys[i];
        prev = players[i].held;
        fresh = pad & ~prev;
        players[i].held = pad;

        if (td_slash_cd[i]) td_slash_cd[i]--;
        if (td_slash[i]) td_slash[i]--;
        if (fresh & (KEY_Y | KEY_B)) td_atk_buf[i] = 6;
        else if (td_atk_buf[i]) td_atk_buf[i]--;
        if (fresh & (td_has_bombs ? KEY_X : (KEY_X | KEY_A))) td_boom_buf[i] = 6;
        else if (td_boom_buf[i]) td_boom_buf[i]--;
        td_shield[i] = (pad & (KEY_L | KEY_R)) != 0;

        if (td_kb[i]) {
            td_kb[i]--;
            nx = td_px[i] + td_kbx[i];
            ny = td_py[i] + td_kby[i];
            if (nx >= 12 && nx <= 244 && !td_blocked(nx, td_py[i])) {
                td_px[i] = nx;
                td_px16[i] = (s16)(nx << 4);
            }
            if (ny >= 40 && ny <= 184 && !td_blocked(td_px[i], ny)) {
                td_py[i] = ny;
                td_py16[i] = (s16)(ny << 4);
            }
        } else if (!td_slash[i]) {
            s16 vx16 = 0, vy16 = 0, spd;
            dx = dy = 0;
            if (pad & KEY_LEFT)  { dx = -1; td_dir[i] = 2; }
            if (pad & KEY_RIGHT) { dx =  1; td_dir[i] = 3; }
            if (pad & KEY_UP)    { dy = -1; td_dir[i] = 1; }
            if (pad & KEY_DOWN)  { dy =  1; td_dir[i] = 0; }
            spd = (dx && dy) ? TD_WALK_DIAG : TD_WALK_STEP;
            if (td_shield[i]) spd >>= 1;
            vx16 = dx ? (dx > 0 ? spd : -spd) : 0;
            vy16 = dy ? (dy > 0 ? spd : -spd) : 0;
            if (dx || dy) td_walk[i]++;
            if (vx16) {
                s16 nx16 = td_px16[i] + vx16;
                nx = nx16 >> 4;
                td_touch_tile(nx + (dx > 0 ? 6 : -6), td_py[i], i);
                if (!td_blocked(nx, td_py[i])) {
                    td_px16[i] = nx16;
                    td_px[i] = nx;
                } else {
                    u16 bt = td_tile_at(nx + (dx > 0 ? 6 : -6), td_py[i]);
                    if (bt != 8 && bt != 13) {
                        if (!td_blocked(nx, td_py[i] - 6)) { td_py[i]--; td_py16[i] = (s16)(td_py[i] << 4); }
                        else if (!td_blocked(nx, td_py[i] + 6)) { td_py[i]++; td_py16[i] = (s16)(td_py[i] << 4); }
                    }
                }
            }
            if (vy16) {
                s16 ny16 = td_py16[i] + vy16;
                ny = ny16 >> 4;
                td_touch_tile(td_px[i], ny + (dy > 0 ? 6 : -6), i);
                if (!td_blocked(td_px[i], ny)) {
                    td_py16[i] = ny16;
                    td_py[i] = ny;
                } else {
                    u16 bt = td_tile_at(td_px[i], ny + (dy > 0 ? 6 : -6));
                    if (bt != 8 && bt != 13) {
                        if (!td_blocked(td_px[i] - 6, ny)) { td_px[i]--; td_px16[i] = (s16)(td_px[i] << 4); }
                        else if (!td_blocked(td_px[i] + 6, ny)) { td_px[i]++; td_px16[i] = (s16)(td_px[i] << 4); }
                    }
                }
            }
            td_touch_tile(td_px[i], td_py[i], i);
        }

        /* Room exit transitions (driven by P1, or P2 if solo) */
        if (i == 0) {
            if (td_py[0] < 38) {
                if (td_ex_n[td_room] >= 0) { td_load_room((u16)td_ex_n[td_room], td_px[0], 178); return; }
                td_py[0] = 38; td_py16[0] = 38 << 4;
            } else if (td_py[0] > 184) {
                if (td_ex_s[td_room] >= 0) { td_load_room((u16)td_ex_s[td_room], td_px[0], 46); return; }
                td_py[0] = 184; td_py16[0] = 184 << 4;
            } else if (td_px[0] < 10) {
                if (td_ex_w[td_room] >= 0) { td_load_room((u16)td_ex_w[td_room], 240, td_py[0]); return; }
                td_px[0] = 10; td_px16[0] = 10 << 4;
            } else if (td_px[0] > 246) {
                if (td_ex_e[td_room] >= 0) { td_load_room((u16)td_ex_e[td_room], 16, td_py[0]); return; }
                td_px[0] = 246; td_px16[0] = 246 << 4;
            }
        } else {
            if (td_px[i] < 12) { td_px[i] = 12; td_px16[i] = 12 << 4; }
            if (td_px[i] > 244) { td_px[i] = 244; td_px16[i] = 244 << 4; }
            if (td_py[i] < 40) { td_py[i] = 40; td_py16[i] = 40 << 4; }
            if (td_py[i] > 182) { td_py[i] = 182; td_py16[i] = 182 << 4; }
        }

        players[i].x = td_px[i];
        players[i].y20 = td_py[i] * 20;
        players[i].grounded = 1;

        /* Buffered Sword Slash on Y or B! */
        if (!td_slash_cd[i] && td_atk_buf[i]) {
            s16 ox, oy;
            td_slash[i] = 10;
            td_slash_cd[i] = 14;
            td_atk_buf[i] = 0;
            scene_shots_fired++;
            td_sword_arc_pos(i, &ox, &oy);
            td_sw_x[i] = td_px[i] + ox;
            td_sw_y[i] = td_py[i] + oy;
            ct_sfx(3, SFX_ZAP, td_sword_lv ? 0x1600 : 0x1380, 88, td_px[i]);
            td_slash_tile(td_sw_x[i], td_sw_y[i], i);
        }

        /* Active 3-phase swept sword hit detection (frames 3..9 of swing) */
        if (td_slash[i] >= 3 && td_slash[i] <= 9) {
            s16 ox, oy;
            td_sword_arc_pos(i, &ox, &oy);
            td_sw_x[i] = td_px[i] + ox;
            td_sw_y[i] = td_py[i] + oy;
            if (td_slash[i] == 7 || td_slash[i] == 5)
                td_slash_tile(td_sw_x[i], td_sw_y[i], i);
            for (j = 0; j < TD_MAX_EN; j++) {
                s16 edx, edy, rad;
                if (!td_en_live[j] || td_en_flash[j]) continue;
                rad = td_en_kind[j] == 3 ? 22 : 14;
                edx = td_sw_x[i] - td_en_x[j];
                edy = td_sw_y[i] - td_en_y[j];
                if (edx >= -rad && edx <= rad && edy >= -rad && edy <= rad)
                    td_damage_enemy(j, 1 + td_sword_lv, td_px[i], td_py[i], 0);
            }
            for (j = 0; j < TD_MAX_ES; j++) {
                s16 adx, ady;
                if (!td_es_live[j] || td_es_fire[j]) continue;
                adx = td_sw_x[i] - td_es_x[j];
                ady = td_sw_y[i] - td_es_y[j];
                if (adx >= -12 && adx <= 12 && ady >= -12 && ady <= 12) {
                    td_es_live[j] = 0;
                    td_spawn_fx(td_sw_x[i], td_sw_y[i], 6);
                    ct_sfx(4, SFX_CLANG, 0x1B00, 82, td_sw_x[i]);
                }
            }
        }

        /* Drop Bomb on A (blasts Cracked Walls 'X' & deals 3-dmg AoE blast)! */
        if (td_has_bombs && !td_bomb_live && (fresh & KEY_A)) {
            td_bomb_live = 1;
            td_bomb_tick = 36;
            td_bomb_x = td_px[i];
            td_bomb_y = td_py[i];
            scene_shots_fired++;
            ct_sfx(3, SFX_ZAP, 0x1000, 90, td_px[i]);
        }

        /* Returning Boomerang on X (or A when bombs not yet unlocked) — buffered across hitstop! */
        if (td_has_boom && !td_bm_live[i] && td_boom_buf[i]) {
            td_boom_buf[i] = 0;
            td_bm_live[i] = 1;
            td_bm_ret[i] = 0;
            td_bm_age[i] = 0;
            td_bm_x[i] = td_px[i];
            td_bm_y[i] = td_py[i];
            td_bm_vx[i] = td_dir[i] == 3 ? 4 : (td_dir[i] == 2 ? -4 : 0);
            td_bm_vy[i] = td_dir[i] == 0 ? 4 : (td_dir[i] == 1 ? -4 : 0);
            scene_shots_fired++;
            ct_sfx(3, SFX_ZAP, 0x1700, 84, td_px[i]);
        }
        if (td_bm_live[i]) {
            u16 bt;
            td_bm_age[i]++;
            if (!td_bm_ret[i]) {
                td_bm_x[i] += td_bm_vx[i];
                td_bm_y[i] += td_bm_vy[i];
                bt = td_tile_at(td_bm_x[i], td_bm_y[i]);
                if (bt == 4) {
                    td_open_gates();
                    td_bm_ret[i] = 1;
                } else if (bt == 1 || bt == 6 || bt == 7 || td_bm_age[i] >= 22 ||
                           td_bm_x[i] < 10 || td_bm_x[i] > 246 || td_bm_y[i] < 38 || td_bm_y[i] > 186) {
                    td_bm_ret[i] = 1;
                }
            } else {
                s16 rx = td_px[i] - td_bm_x[i];
                s16 ry = td_py[i] - td_bm_y[i];
                if (rx > 4) td_bm_x[i] += 4;
                else if (rx < -4) td_bm_x[i] -= 4;
                else td_bm_x[i] = td_px[i];
                if (ry > 4) td_bm_y[i] += 4;
                else if (ry < -4) td_bm_y[i] -= 4;
                else td_bm_y[i] = td_py[i];
                if (td_bm_x[i] == td_px[i] && td_bm_y[i] == td_py[i])
                    td_bm_live[i] = 0;
            }
            for (j = 0; j < TD_MAX_EN; j++) {
                s16 bdx, bdy;
                if (!td_en_live[j] || td_en_flash[j]) continue;
                bdx = td_bm_x[i] - td_en_x[j];
                bdy = td_bm_y[i] - td_en_y[j];
                if (bdx >= -14 && bdx <= 14 && bdy >= -14 && bdy <= 14) {
                    td_damage_enemy(j, 1, td_bm_x[i], td_bm_y[i], 1);
                    td_bm_ret[i] = 1;
                }
            }
            /* Boomerang grabs remote pickups too! */
            for (j = 0; j < TD_MAX_PK; j++) {
                s16 pdx, pdy;
                if (!td_pk_live[j]) continue;
                pdx = td_bm_x[i] - td_pk_x[j];
                pdy = td_bm_y[i] - td_pk_y[j];
                if (pdx >= -12 && pdx <= 12 && pdy >= -12 && pdy <= 12) {
                    td_pk_x[j] = td_bm_x[i];
                    td_pk_y[j] = td_bm_y[i];
                }
            }
        }
    }
}

static void td_step_world(void) {
    u16 i, j;
    s16 dx, dy, nx, ny;

    for (i = 0; i < 4; i++) if (td_fx_t[i]) td_fx_t[i]--;

    /* Active Bomb fuse & blast inside td_step_world (fixes hitstop desync!) */
    if (td_bomb_live) {
        if (td_bomb_tick > 1) {
            td_bomb_tick--;
        } else {
            u16 bi;
            td_bomb_live = 0;
            td_spawn_fx(td_bomb_x, td_bomb_y, 16);
            ct_shake(10, 2);
            ct_sfx(5, SFX_BOOM, 0x0A00, 124, td_bomb_x);
            for (bi = 0; bi < 160; bi++) {
                if (td_grid[bi] == 12) {
                    s16 tx = (s16)((bi & 15) << 4) + 8;
                    s16 ty = (s16)(32 + ((bi >> 4) << 4) + 8);
                    s16 ddx = tx - td_bomb_x, ddy = ty - td_bomb_y;
                    if (ddx >= -36 && ddx <= 36 && ddy >= -36 && ddy <= 36) {
                        td_queue_patch(bi, 0);
                        td_room_flags[td_room] |= 16;
                    }
                }
            }
            for (bi = 0; bi < TD_MAX_EN; bi++) {
                if (td_en_live[bi]) {
                    s16 ddx = td_en_x[bi] - td_bomb_x, ddy = td_en_y[bi] - td_bomb_y;
                    if (ddx >= -36 && ddx <= 36 && ddy >= -36 && ddy <= 36)
                        td_damage_enemy(bi, 3, td_bomb_x, td_bomb_y, 0);
                }
            }
        }
    }

    /* Step enemies & 32x32 Sunstone Guardian Boss */
    for (i = 0; i < TD_MAX_EN; i++) {
        u16 k;
        if (!td_en_live[i]) continue;
        k = td_en_kind[i];
        td_en_tick[i]++;
        if (td_en_flash[i]) td_en_flash[i]--;
        if (td_en_rec[i]) td_en_rec[i]--;
        if (td_en_kbx[i] || td_en_kby[i]) {
            s16 kx = td_en_x[i] + (td_en_kbx[i] >> 4);
            s16 ky = td_en_y[i] + (td_en_kby[i] >> 4);
            if (kx >= 20 && kx <= 236 && !td_blocked(kx, td_en_y[i])) td_en_x[i] = kx;
            if (ky >= 44 && ky <= 178 && !td_blocked(td_en_x[i], ky)) td_en_y[i] = ky;
            td_en_kbx[i] -= (td_en_kbx[i] >> 2);
            td_en_kby[i] -= (td_en_kby[i] >> 2);
            if (td_en_kbx[i] > -4 && td_en_kbx[i] < 4) td_en_kbx[i] = 0;
            if (td_en_kby[i] > -4 && td_en_kby[i] < 4) td_en_kby[i] = 0;
        }
        if (td_en_spawn[i]) {
            td_en_spawn[i]--;
            continue;
        }
        if (td_en_stun[i]) {
            td_en_stun[i]--;
            continue;
        }
        dx = td_px[0] - td_en_x[i];
        dy = td_py[0] - td_en_y[i];
        if (k == 0) {
            if ((td_en_tick[i] & 3) != 3) {
                s16 sx = dx > 4 ? 1 : (dx < -4 ? -1 : 0);
                s16 sy = dy > 4 ? 1 : (dy < -4 ? -1 : 0);
                if (sx && !td_blocked(td_en_x[i] + sx, td_en_y[i])) td_en_x[i] += sx;
                if (sy && !td_blocked(td_en_x[i], td_en_y[i] + sy)) td_en_y[i] += sy;
            }
        } else if (k == 1) {
            if (!(td_en_tick[i] & 1)) {
                s16 sx = dx > 2 ? 1 : (dx < -2 ? -1 : 0);
                s16 sy = dy > 2 ? 1 : (dy < -2 ? -1 : 0);
                if (sx && !td_blocked(td_en_x[i] + sx, td_en_y[i])) td_en_x[i] += sx;
                if (sy && !td_blocked(td_en_x[i], td_en_y[i] + sy)) td_en_y[i] += sy;
            }
        } else if (k == 2) {
            if (td_en_wind[i]) {
                td_en_wind[i]--;
                if (!td_en_wind[i]) {
                    s16 ax = dx < 0 ? -dx : dx;
                    s16 ay = dy < 0 ? -dy : dy;
                    td_en_cd[i] = 58;
                    td_en_rec[i] = 16;
                    if (ax >= ay)
                        td_spawn_eshot(td_en_x[i], td_en_y[i], dx >= 0 ? 3 : -3, 0, 0);
                    else
                        td_spawn_eshot(td_en_x[i], td_en_y[i], 0, dy >= 0 ? 3 : -3, 0);
                    ct_sfx(4, SFX_ZAP, 0x0C00, 74, td_en_x[i]);
                }
            } else {
                if (!(td_en_tick[i] & 1)) {
                    nx = td_en_x[i] + td_en_vx[i];
                    if (nx < 24 || nx > 232 || td_blocked(nx, td_en_y[i]))
                        td_en_vx[i] = -td_en_vx[i];
                    else
                        td_en_x[i] = nx;
                }
                if (!--td_en_cd[i]) td_en_wind[i] = 16;
            }
        } else {
            u16 spd = td_boss_phase2 ? 2 : 1;
            if (td_en_wind[i]) {
                td_en_wind[i]--;
                if (!td_en_wind[i]) {
                    td_en_cd[i] = td_boss_phase2 ? 32 : 46;
                    td_en_rec[i] = 18;
                    td_spawn_eshot(td_en_x[i], td_en_y[i], 2, 0, 1);
                    td_spawn_eshot(td_en_x[i], td_en_y[i], -2, 0, 1);
                    td_spawn_eshot(td_en_x[i], td_en_y[i], 0, 2, 1);
                    td_spawn_eshot(td_en_x[i], td_en_y[i], 0, -2, 1);
                    if (td_boss_phase2)
                        td_spawn_eshot(td_en_x[i], td_en_y[i], dx >= 0 ? 2 : -2, dy >= 0 ? 2 : -2, 1);
                    ct_sfx(6, SFX_ROAR, 0x0A00, 102, td_en_x[i]);
                }
            } else {
                if (!(td_en_tick[i] & (td_boss_phase2 ? 0 : 1))) {
                    nx = td_en_x[i] + td_en_vx[i] * (s16)spd;
                    if (nx < 48 || nx > 208) td_en_vx[i] = -td_en_vx[i];
                    else td_en_x[i] = nx;
                    ny = td_en_y[i] + (dy > 12 ? 1 : (dy < -12 ? -1 : 0));
                    if (ny >= 60 && ny <= 156) td_en_y[i] = ny;
                }
                if (!--td_en_cd[i]) td_en_wind[i] = 16;
            }
        }
        /* Contact damage against players (suppressed during 18f room-entry spawn shimmer grace!) */
        if (!td_en_spawn[i]) {
            for (j = 0; j < active; j++) {
                s16 cx = td_px[j] - td_en_x[i];
                s16 cy = td_py[j] - td_en_y[i];
                s16 cr = (k == 3) ? 16 : 10;
                if (cx >= -cr && cx <= cr && cy >= -cr && cy <= cr)
                    td_hurt(j, td_en_x[i], td_en_y[i]);
            }
        }
    }

    /* Step enemy arrows & fireballs (Shield L/R blocks frontal arrows!) */
    for (i = 0; i < TD_MAX_ES; i++) {
        u16 tile;
        if (!td_es_live[i]) continue;
        td_es_x[i] += td_es_vx[i];
        td_es_y[i] += td_es_vy[i];
        tile = td_tile_at(td_es_x[i], td_es_y[i]);
        if (td_es_x[i] < 8 || td_es_x[i] > 248 || td_es_y[i] < 36 || td_es_y[i] > 188 || tile == 1 || tile == 6 || tile == 7) {
            td_es_live[i] = 0;
            continue;
        }
        for (j = 0; j < active; j++) {
            s16 px = td_px[j] - td_es_x[i];
            s16 py = td_py[j] - td_es_y[i];
            if (px >= -8 && px <= 8 && py >= -8 && py <= 8) {
                td_es_live[i] = 0;
                if (!td_es_fire[i] && td_shield[j]) {
                    td_spawn_fx(td_px[j], td_py[j], 6);
                    ct_sfx(4, SFX_CLANG, 0x1C00, 92, td_px[j]);
                } else {
                    td_hurt(j, td_es_x[i], td_es_y[i]);
                }
                break;
            }
        }
    }

    /* Update parabolic loot hop & collect floor pickups */
    for (i = 0; i < TD_MAX_PK; i++) {
        if (!td_pk_live[i]) continue;
        if (td_pk_z[i] || td_pk_vz[i]) {
            s16 pxn = td_pk_x[i] + td_pk_vx[i];
            s16 pyn = td_pk_y[i] + td_pk_vy[i];
            if (pxn >= 20 && pxn <= 236 && !td_blocked(pxn, td_pk_y[i])) td_pk_x[i] = pxn;
            if (pyn >= 44 && pyn <= 178 && !td_blocked(td_pk_x[i], pyn)) td_pk_y[i] = pyn;
            td_pk_z[i] += td_pk_vz[i];
            td_pk_vz[i]--;
            if (td_pk_z[i] <= 0) {
                td_pk_z[i] = td_pk_vz[i] = td_pk_vx[i] = td_pk_vy[i] = 0;
            }
        }
        for (j = 0; j < active; j++) {
            s16 pdx = td_px[j] - td_pk_x[i];
            s16 pdy = td_py[j] - td_pk_y[i];
            if (pdx >= -12 && pdx <= 12 && pdy >= -12 && pdy <= 12) {
                u16 pk = td_pk_kind[i];
                td_pk_live[i] = 0;
                if (pk == 0) {
                    if (hearts < td_max_hearts) hearts++;
                    ct_sfx(7, SFX_CLANG, 0x1800, 92, td_px[j]);
                } else if (pk == 1) {
                    td_rupees += 5;
                    if (td_rupees > 999) td_rupees = 999;
                    td_rupee_dirty = 1;
                    scene_taken++;
                    ct_sfx(7, SFX_CLANG, 0x1B00, 88, td_px[j]);
                } else if (pk == 2) {
                    td_keys++;
                    scene_upgrades |= 4;
                    td_rupee_dirty = 1;
                    ct_sfx(7, SFX_CLANG, 0x1C00, 112, td_px[j]);
                } else {
                    /* Sunstone Relic claimed -> Victory! */
                    scene_upgrades |= 8;
                    grade = hearts >= 3 ? 3 : 2;
#ifdef HAS_SCENE_SAVES
                    td_write_save(td_room, scene_upgrades, 1);
#endif
                    result_dirty = clear = 1;
                    hud = CLEARMAP_ADDR;
                    ct_sfx(7, SFX_CLANG, 0x1E00, 120, 128);
                }
                break;
            }
        }
    }
}

static void td_step(void) {
    if (ct_hitstop_ticks) {
        ct_hitstop_ticks--;
        td_buffer_inputs();
        return;
    }
    if (immunity) immunity--;
    td_step_players();
    if (!clear && !td_gameover)
        td_step_world();
    ct_sfx_flush();
}

static void td_draw(void) {
    u16 i, hide = title || clear;
    /* OAM 0..1: Hero P1 & P2 (16x16) */
    for (i = 0; i < 2; i++) {
        if (!hide && i < active && hearts && !(immunity && (ticks & 2))) {
            u16 step = (td_walk[i] >> 3) & 1;
            u16 tile = (td_dir[i] == 0) ? (step << 1) : ((td_dir[i] == 1) ? (4 + (step << 1)) : (8 + (step << 1)));
            u16 flip = (td_dir[i] == 2) ? 0x40 : 0;
            td_oam(i, td_px[i] - 8, td_py[i] - 8, tile, i, 1, flip);
        } else {
            oamMemory[(i << 2) + 1] = 224;
        }
    }
    /* OAM 2..3: Active Directional Sword Slash Arc (16x16) */
    for (i = 0; i < 2; i++) {
        if (!hide && i < active && td_slash[i]) {
            u16 tile = (td_dir[i] >= 2) ? 12 : 14;
            u16 flip = (td_dir[i] == 2) ? 0x40 : ((td_dir[i] == 0) ? 0x80 : 0);
            td_oam(2 + i, td_sw_x[i] - 8, td_sw_y[i] - 8, tile, td_sword_lv ? 2 : 0, 1, flip);
        } else {
            oamMemory[((2 + i) << 2) + 1] = 224;
        }
    }
    /* OAM 4..5: Spinning Golden Boomerang (16x16) */
    for (i = 0; i < 2; i++) {
        if (!hide && i < active && td_bm_live[i])
            td_oam(4 + i, td_bm_x[i] - 8, td_bm_y[i] - 8, (ticks & 2) ? 44 : 46, 2, 1, (ticks & 4) ? 0x40 : 0);
        else
            oamMemory[((4 + i) << 2) + 1] = 224;
    }
    /* OAM 6..11: Regular Enemies | OAM 12..15: 32x32 Boss (spawn shimmer & windup telegraph!) */
    for (i = 12; i <= 15; i++) oamMemory[(i << 2) + 1] = 224;
    for (i = 0; i < TD_MAX_EN; i++) {
        if (!hide && td_en_live[i] && !(td_en_spawn[i] && (ticks & 2))) {
            u16 k = td_en_kind[i];
            if (k == 3) {
                u16 bpal = td_en_flash[i] ? 7 : ((td_en_wind[i] && (ticks & 2)) ? 7 : (td_boss_phase2 && (ticks & 4) ? 3 : 6));
                td_oam(12, td_en_x[i] - 16, td_en_y[i] - 16, 64, bpal, 1, 0);
                td_oam(13, td_en_x[i],      td_en_y[i] - 16, 66, bpal, 1, 0);
                td_oam(14, td_en_x[i] - 16, td_en_y[i],      96, bpal, 1, 0);
                td_oam(15, td_en_x[i],      td_en_y[i],      98, bpal, 1, 0);
                oamMemory[((6 + i) << 2) + 1] = 224;
            } else {
                u16 anim = ((td_en_tick[i] >> 3) & 1) << 1;
                u16 tile = (k == 0 ? 32 : (k == 1 ? 36 : 40)) + anim;
                u16 epal = td_en_flash[i] ? 7 : ((td_en_wind[i] && (ticks & 2)) ? 7 : (td_en_stun[i] && (ticks & 2) ? 2 : (k == 0 ? 4 : (k == 1 ? 3 : 5))));
                td_oam(6 + i, td_en_x[i] - 8, td_en_y[i] - 8, tile, epal, 1, 0);
            }
        } else {
            oamMemory[((6 + i) << 2) + 1] = 224;
        }
    }
    /* OAM 16..21: Floor Pickups with parabolic z-hop offset */
    for (i = 0; i < TD_MAX_PK; i++) {
        if (!hide && td_pk_live[i]) {
            u16 pk = td_pk_kind[i];
            s16 py = td_pk_y[i] - td_pk_z[i];
            if (pk == 3) td_oam(16 + i, td_pk_x[i] - 8, py - 8, 70, (ticks & 4) ? 2 : 7, 1, 0);
            else if (pk == 2) td_oam(16 + i, td_pk_x[i] - 8, py - 8, 68, 2, 1, 0);
            else if (pk == 0) td_oam(16 + i, td_pk_x[i] - 4, py - 4, 100, 3, 0, 0);
            else td_oam(16 + i, td_pk_x[i] - 4, py - 4, 101, 4, 0, 0);
        } else {
            oamMemory[((16 + i) << 2) + 1] = 224;
        }
    }

    /* OAM 22 + OAM 39..41: 4-slot Burst / Slash / Shield Spark FX pool */
    if (!hide && td_fx_t[0])
        td_oam(22, td_fx_x[0] - 8, td_fx_y[0] - 8, 74, 2, 1, (td_fx_t[0] & 2) ? 0x40 : 0);
    else
        oamMemory[(22 << 2) + 1] = 224;
    for (i = 1; i < 4; i++) {
        if (!hide && td_fx_t[i])
            td_oam(38 + i, td_fx_x[i] - 8, td_fx_y[i] - 8, 74, 2, 1, (td_fx_t[i] & 2) ? 0x40 : 0);
        else
            oamMemory[((38 + i) << 2) + 1] = 224;
    }
    /* OAM 23: Ticking Bomb */
    if (!hide && td_bomb_live)
        td_oam(23, td_bomb_x - 4, td_bomb_y - 4, 103, (td_bomb_tick & 4) ? 7 : 3, 0, 0);
    else
        oamMemory[(23 << 2) + 1] = 224;

    /* OAM 24..31: Enemy Arrows & Boss Fireballs (8x8) */
    for (i = 0; i < TD_MAX_ES; i++) {
        if (!hide && td_es_live[i])
            td_oam(24 + i, td_es_x[i] - 4, td_es_y[i] - 4, td_es_fire[i] ? 103 : 102, 3, 0, 0);
        else
            oamMemory[((24 + i) << 2) + 1] = 224;
    }

    /* OAM 32..35: Iconic Zelda ALttP Top-Right Heart Containers (Row 2, cols 25..28 -> x=200..224, y=16) */
    for (i = 0; i < 4; i++) {
        if (!hide && i < hearts)
            td_oam(32 + i, 200 + (i << 3), 16, 100, 3, 0, 0);
        else
            oamMemory[((32 + i) << 2) + 1] = 224;
    }
    /* BG3 ALttP Equipment Slots now show Sword/Boomerang/Bomb cleanly; hide legacy OAM 36..38! */
    oamMemory[(36 << 2) + 1] = 224;
    oamMemory[(37 << 2) + 1] = 224;
    oamMemory[(38 << 2) + 1] = 224;

    /* Hide remaining OAM slots cleanly */
    for (i = 42; i < 48; i++) oamMemory[(i << 2) + 1] = 224;

    oam_update_flag = 1;
    telemetry[49] = td_boss_alive;
    telemetry[50] = td_keys;
    telemetry[66] = scene_events;
    telemetry[67] = td_boss_alive;
    telemetry[68] = scene_taken;
    telemetry[69] = td_rupees;
    telemetry[70] = active;
    telemetry[71] = !hearts;
    telemetry[102] = td_room;
    telemetry[103] = scene_upgrades;
#ifdef HAS_SCENE_SAVES
    telemetry[104] = td_saved;
#else
    telemetry[104] = 0;
#endif
    telemetry[105] = scene_shots_fired;
}

static void td_vblank(void) {
    u16 pi;
    if (title || clear || blanked) {
        ct_frame_begin();
        return;
    }
    if (td_map_dirty) {
        td_map_dirty = 0;
        dmaCopyVram((u8 *)(td_room_maps + td_room * 640), STREETMAP_ADDR + 128, 1280);
    }
    if (td_patch_cnt) {
        u16 th = td_rm_theme[td_room];
        REG_VMAIN = 0x80;
        for (pi = 0; pi < td_patch_cnt; pi++) {
            u16 idx = td_patch_idx[pi];
            u16 mt = td_patch_mt[pi];
            u16 base, addr;
            if (mt == 0 && th == 2) mt = 11;
            base = (mt << 2) | 0x0800;
            addr = STREETMAP_ADDR + 128 + ((idx >> 4) << 6) + ((idx & 15) << 1);
            REG_VMADDL = addr & 255;
            REG_VMADDH = addr >> 8;
            REG_VMDATAL = base & 255; REG_VMDATAH = base >> 8;
            REG_VMDATAL = (base + 1) & 255; REG_VMDATAH = (base + 1) >> 8;
            addr += 32;
            REG_VMADDL = addr & 255;
            REG_VMADDH = addr >> 8;
            REG_VMDATAL = (base + 2) & 255; REG_VMDATAH = (base + 2) >> 8;
            REG_VMDATAL = (base + 3) & 255; REG_VMDATAH = (base + 3) >> 8;
        }
        td_patch_cnt = 0;
    }
    if (td_rupee_dirty || td_hud_dirty) {
        u16 val = td_rupees;
        u16 d0 = 0, d1 = 0;
        td_rupee_dirty = 0;
        while (val >= 100) { val -= 100; d0++; }
        while (val >= 10)  { val -= 10;  d1++; }
        REG_VMAIN = 0x80;
        /* Light up ALttP Equipped Weapon Slots on left (Row 2: col 2 Sword, col 6 Boomerang, col 10 Bomb) */
        REG_VMADDL = (HUDMAP_ADDR + 64 + 2) & 255;
        REG_VMADDH = (HUDMAP_ADDR + 64 + 2) >> 8;
        REG_VMDATAL = 24; REG_VMDATAH = td_sword_lv ? 0x24 : 0x20;
        REG_VMADDL = (HUDMAP_ADDR + 64 + 6) & 255;
        REG_VMADDH = (HUDMAP_ADDR + 64 + 6) >> 8;
        REG_VMDATAL = 25; REG_VMDATAH = td_has_boom ? 0x28 : 0x2C;
        REG_VMADDL = (HUDMAP_ADDR + 64 + 10) & 255;
        REG_VMADDH = (HUDMAP_ADDR + 64 + 10) >> 8;
        REG_VMDATAL = 26; REG_VMDATAH = td_has_bombs ? 0x24 : 0x2C;
        /* Center Key + Relic Counter (Row 2, cols 14..20: "K0  000") */
        REG_VMADDL = (HUDMAP_ADDR + 64 + 14) & 255;
        REG_VMADDH = (HUDMAP_ADDR + 64 + 14) >> 8;
        REG_VMDATAL = 101; REG_VMDATAH = 0x24; /* 'K' */
        REG_VMDATAL = (u8)(117 + (td_keys > 9 ? 9 : td_keys)); REG_VMDATAH = 0x24;
        REG_VMDATAL = 127; REG_VMDATAH = 0x20;
        REG_VMDATAL = (u8)(117 + d0); REG_VMDATAH = 0x20;
        REG_VMDATAL = (u8)(117 + d1); REG_VMDATAH = 0x20;
        REG_VMDATAL = (u8)(117 + val); REG_VMDATAH = 0x20;
    }
    if (td_dlg_dirty) {
        u16 dlg_idx = (td_dlg_dirty == 2) ? (TD_ROOMS + 1) : TD_ROOMS;
        td_dlg_dirty = 0;
#ifdef LVLDLG_SIZE
        dmaCopyVram(ct_lvldlg + dlg_idx * 56, HUDMAP_ADDR + 26 * 32 + 2, 56);
#endif
    }
    if (!td_hud_dirty)
        return;
    td_hud_dirty = 0;
#ifdef LVLHUD_SIZE
    dmaCopyVram(ct_lvlhud + td_room * 18, HUDMAP_ADDR + 32 + 13, 18);
#endif
#ifdef LVLDLG_SIZE
    dmaCopyVram(ct_lvldlg + td_room * 56, HUDMAP_ADDR + 26 * 32 + 2, 56);
#endif
#ifdef LVLPAL_SIZE
    dmaCopyCGram(ct_lvlpal + td_rm_theme[td_room] * 256, 0, 256);
#endif
}


/* ------------------------------------------------------------------------
 * Session flow: title, pause, co-op join, game over and clear.
 * ---------------------------------------------------------------------- */

/* Hide sprites 0..107 and make 0..23 large: the same OAM state and NMI
 * bookkeeping as ct_oam_park(108, 24), without 108 library calls, so the
 * boot still turns the screen on inside the VBlank before the first update. */
static void park_sprites(void) {
    u16 i;
    for (i = 0; i < 108; i++)
        oamMemory[(i << 2) + 1] = 224;
    for (i = 0; i < 6; i++)
        oamMemory[512 + i] = (oamMemory[512 + i] & 0x55) | 0xaa;
    for (; i < 27; i++)
        oamMemory[512 + i] &= 0x55;
    oamSetSize(107, 0); /* marks OAM dirty and sends sprites up to 107 */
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
    win_clock = 0;
    camera = ticks = clear = paused = area = grade = result_dirty = 0;
    hud = HUDMAP_ADDR;
    hearts = 3;
    td_reset();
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
        if (td_saved && ((pad_keys[0] & KEY_X) || (pad_keys[1] & KEY_X))) {
            scene_upgrades = td_saved_gear;
            if (td_saved_gear & 1) td_has_boom = 1;
            if (td_saved_gear & 2) td_sword_lv = 1;
            if (td_saved_gear & 4) td_keys = 1;
            td_load_room(td_saved_room, 128, 152);
        }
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
    td_step();
}

#ifdef HAS_SCORE
static u16 music_cue(void) {
    if (title)
        return 0;
    if (clear)
        return CT_CUE_JINGLE;
    if (!hearts)
        return 0;
    if (td_boss_alive)
        return 4;
    return td_rm_theme[td_room] >= 1 ? 2 : 1;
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
    td_draw();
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
    telemetry[CT_T_SECTION] = area;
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
        (scene_taken >= SCENE_GOAL && (scene_events & SCENE_REQUIRE) == SCENE_REQUIRE ? PAGE_COUNT : area));
    if (label != next_label) {
        label = next_label;
        dmaCopyVram(ct_labels + label * 24, HUDMAP_ADDR + 130, 24);
    }
}

int main(void) {
    consoleInit();
#ifdef HAS_SCENE_SAVES
    ct_save_setup('C', 'T', 1, TD_ROOMS, TD_ROOMS, 0); /* td_reset() reads it */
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
    oamInit(OBJ_SIZE8_L16, 3);
    setMode(BG_MODE1, 8);
    upload();
    bgSetGfxPtr(0, STREET_ADDR);
    bgSetGfxPtr(1, SKY_ADDR);
    bgSetGfxPtr(2, HUD_ADDR);
    bgSetMapPtr(0, STREETMAP_ADDR, SC_64x32);
    bgSetMapPtr(1, SKYMAP_ADDR, SC_64x32);
    park_sprites();
#ifdef BANNER_SIZE /* the game has an illustrated title (art.title_banner) */
    ct_banner_setup(ct_banner, BANNER_SIZE, ct_bannermap, ct_bannerpal, STREET_ADDR, STREETMAP_ADDR);
#endif
    show_title();
    label = 0xffff;
    shown = hud;
    bgSetMapPtr(2, hud, SC_32x32);
    setMainScreen(0x17);
    /* Turn the screen on inside VBlank, then start the first update on a
     * full visible frame. */
    while (!(REG_HVBJOY & 0x80)) {
    }
    setScreenOn();
    while (REG_HVBJOY & 0x80) {
    }
    while (1) {
        step();
        music();
        render();
        ct_game_wait();
        commit_screen();
        td_vblank();
        if (hud != shown) {
            shown = hud;
            bgSetMapPtr(2, shown, SC_32x32);
        }
        ct_scroll_commit(camera, horizon, !title && !paused);
    }
    return 0;
}
