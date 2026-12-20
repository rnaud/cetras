/* Run-and-gun kit for CETRAS, built on core/.
 *
 * Two commandos with 8-way aim and aim lock, variable jumps with coyote
 * time and drop-through platforms, crouch shooting, four weapons (rifle,
 * spread, heavy MG, arcing grenades) and a melee slash; enemies, crates and
 * pickups spawned from ROM tables by world X; multi-phase 64x64 bosses;
 * per-stage backgrounds; journaled saves.
 *
 * The generated project.h supplies the assets, the stage, platform, spawn
 * and boss tables and the RG_* constants (tools/scene_rungun.py).
 * Everything else comes from core. */
#include "cetras/core.h"
#include "project.h"

/* Kit settings (scene.rungun in game.json); defaults are the values used before they became data. */
#ifndef RG_HEARTS
#define RG_HEARTS 4
#endif
#ifndef RG_JUMP
#define RG_JUMP 76
#endif
#ifndef RG_RUN_SPEED
#define RG_RUN_SPEED 2
#endif
#ifndef RG_GRENADES
#define RG_GRENADES 6
#endif

#define RG_BIG(id, x, y, slot, pal, flip) \
    ct_oam(id, x, y, CT_SLOT_TILE(slot), CT_OBJ_ATTR(pal, 3, (flip) & 0xC0), 1)

/* Sample ids loaded at boot (0 is the tone, 1..3 the score instruments). */
#define SFX_BOOM 4
#define SFX_ZAP 5
#define SFX_CLANG 6
#define SFX_ROAR 7
#define ICON 452
#define FLOOR 191

/* Optional scene effects (tools/scene_fx.py defines them when the game's
 * scene.graphics asks for them). */
#ifndef SCENE_PARTICLE_COUNT
#define SCENE_PARTICLE_COUNT 0
#define SCENE_PARTICLE_VX 0
#define SCENE_PARTICLE_VY 0
#define SCENE_PARTICLE_PAL 0
#endif

/* Game state read by the test harness (cetras/telemetry.h). */
u16 telemetry[CT_TELEMETRY_WORDS];
u16 scene_level, scene_upgrades, scene_shots_fired;
u16 scene_events, scene_taken, scene_use;

typedef struct {
    s16 x, y20, velocity, face, stride;
    u16 held, grace, buffer, grounded;
} Commando;
static Commando players[2];
typedef Commando Actor;
static u16 title, clear, paused, hearts, immunity, active, ticks, grade, struck, win_clock;
static u16 hud, shown, label, result_dirty, reload, blanked;
static s16 camera;
static u16 horizon;

static void show_title(void);

static u16 rg_saved, rg_saved_stage, rg_saved_weapon;
static void rg_read_saves(void) {
    rg_saved = rg_saved_stage = rg_saved_weapon = 0;
    if (RG_SAVES && ct_save_load()) {
        rg_saved = 1;
        rg_saved_stage = ct_save_byte(0);
        rg_saved_weapon = ct_save_byte(1);
    }
}
static void rg_write_save(u16 stage, u16 weap, u16 cleared) {
    u8 payload[3];
    payload[0] = (u8)stage;
    payload[1] = (u8)weap;
    payload[2] = (u8)cleared;
    if (ct_save_store(payload, 3)) {
        rg_saved = 1;
        rg_saved_stage = stage;
        rg_saved_weapon = weap;
    }
}

/* Genre rules (formerly engine/scene_rungun.h): SNES Contra III / Metal Slug arcade Run-and-Gun runtime:
 * 8-way aiming + L/R aim-lock, variable-height jump + coyote/buffer + drop-through platforms,
 * crouch low-hitbox shooting, 12 player shots (Rifle, 5-way Spread, Rapid Heavy MG, arcing bouncing
 * Grenades on X), close-quarters bayonet Melee Slash, 10 simultaneous enemies/crates/pickups
 * (Trooper, Grenadier, Sniper/Turret, Heavy Tankette, Supply Crate), 16-frame knockback death
 * animations, 12 simultaneous enemy bullets & grenades, 64x64 multi-phase bosses, hardware screen
 * shake, hitstop, stereo polyphonic BRR SFX, and dual-slot journaled SRAM saves. */


/* OBJ VRAM 32x32 slots 0..25:
 * 0..2: Hero run0/run1/crouch | 3..5: Explosion 0..2 | 6: Trooper | 7: Grenadier | 8: Sniper | 9: Tankette
 * 10..13: Boss 1 | 14..17: Boss 2 | 18..21: Boss 3 | 22: 8x8 bullets | 23: Crate | 24: Pickup | 25: Slash */
#define RG_SHOT_L 328
#define RG_TWIN_L 330
#define RG_ORB_TL 344
#define RG_ORB_TR 345
#define RG_ORB_BL 360
#define RG_ORB_BR 361
#define RG_ORB8   346
#define RG_SPRD8  347

#define RG_FLOOR       186
#define RG_MAX_ENEMIES 10
#define RG_MAX_PSHOTS  12
#define RG_MAX_ESHOTS  12
#define RG_MAX_EXPS    6

static u16 rg_stage_tick, rg_spawn_idx, rg_weapon, rg_grenades;
static u16 rg_fire_cd[2], rg_gren_cd[2], rg_crouch[2], rg_muzzle[2], rg_fbuf[2], rg_gbuf[2], rg_slash_tick, rg_slash_face;
static s16 rg_slash_x, rg_slash_y, rg_mz_x[2], rg_mz_y[2];
static u16 rg_en_active;

/* 4-slot bullet impact spark pool (OAM 106..109) */
static u16 rg_sp_t[4], rg_sp_wr;
static s16 rg_sp_x[4], rg_sp_y[4];

/* Player shots & grenades (12): kind 0=rifle, 1=heavy, 2=spread, 3=arcing grenade */
static u16 rg_ps_live[RG_MAX_PSHOTS], rg_ps_kind[RG_MAX_PSHOTS], rg_ps_age[RG_MAX_PSHOTS];
static s16 rg_ps_x[RG_MAX_PSHOTS], rg_ps_y[RG_MAX_PSHOTS], rg_ps_vx[RG_MAX_PSHOTS], rg_ps_vy[RG_MAX_PSHOTS];

/* Enemies, crates & pickups (10): live=1 active, live=2 dying knockback tumble! */
static u16 rg_en_live[RG_MAX_ENEMIES], rg_en_kind[RG_MAX_ENEMIES], rg_en_hp[RG_MAX_ENEMIES];
static u16 rg_en_fire[RG_MAX_ENEMIES], rg_en_cd[RG_MAX_ENEMIES], rg_en_drop[RG_MAX_ENEMIES];
static u16 rg_en_flash[RG_MAX_ENEMIES], rg_en_tick[RG_MAX_ENEMIES];
static s16 rg_en_x[RG_MAX_ENEMIES], rg_en_y[RG_MAX_ENEMIES], rg_en_vx[RG_MAX_ENEMIES], rg_en_vy[RG_MAX_ENEMIES];

/* Enemy shots & grenades (12): mode 0=8x8 bullet, 1=16x16 cannon shell, 2=gravity grenade */
static u16 rg_es_live[RG_MAX_ESHOTS], rg_es_mode[RG_MAX_ESHOTS];
static s16 rg_es_x[RG_MAX_ESHOTS], rg_es_y[RG_MAX_ESHOTS], rg_es_vx[RG_MAX_ESHOTS], rg_es_vy[RG_MAX_ESHOTS];

/* 3-frame 32x32 explosions (6) */
static u16 rg_ex_live[RG_MAX_EXPS], rg_ex_tick[RG_MAX_EXPS];
static s16 rg_ex_x[RG_MAX_EXPS], rg_ex_y[RG_MAX_EXPS];

/* 64x64 Boss state: 0=none, 1=entering, 2=active, 3=dying chain-explosions */
static u16 rg_boss_state, rg_boss_hp, rg_boss_max, rg_boss_tick, rg_boss_cd, rg_boss_flash;
static u16 rg_boss_phase2, rg_boss_dir, rg_boss_pat;
static s16 rg_boss_x, rg_boss_y;

/* HUD state (SFX queue: ct_sfx) */
static u16 rg_hud_dirty, rg_warn_dirty, rg_bomb_bar_shown, rg_boss_bar_shown;
static u16 rg_vram_stage, rg_bg_phase, rg_bg_target;
static const s8 rg_sin[16] = {0, 6, 11, 14, 16, 14, 11, 6, 0, -6, -11, -14, -16, -14, -11, -6};

static void rg_spawn_spark(s16 wx, s16 wy) {
    u16 s = rg_sp_wr;
    rg_sp_x[s] = wx;
    rg_sp_y[s] = wy;
    rg_sp_t[s] = 6;
    rg_sp_wr = (s + 1) & 3;
}

static void rg_buffer_inputs(void) {
    u16 i;
    for (i = 0; i < active; i++) {
        Actor *p = &players[i];
        u16 pad = pad_keys[i];
        u16 fresh = pad & ~p->held;
        p->held = pad;
        if (fresh & KEY_B) p->buffer = 6;
        if (fresh & KEY_Y) rg_fbuf[i] = 5;
        if (fresh & KEY_X) rg_gbuf[i] = 5;
    }
}

static void rg_spawn_exp(s16 wx, s16 wy) {
    u16 i, pick = 0, oldest = 0;
    for (i = 0; i < RG_MAX_EXPS; i++) {
        if (!rg_ex_live[i]) {
            pick = i;
            break;
        }
        if (rg_ex_tick[i] >= oldest) {
            oldest = rg_ex_tick[i];
            pick = i;
        }
    }
    rg_ex_live[pick] = 1;
    rg_ex_tick[pick] = 0;
    rg_ex_x[pick] = wx;
    rg_ex_y[pick] = wy;
}

static void rg_spawn_pshot(s16 wx, s16 wy, s16 vx, s16 vy, u16 kind) {
    u16 i;
    for (i = 0; i < RG_MAX_PSHOTS; i++) {
        if (!rg_ps_live[i]) {
            rg_ps_live[i] = 1;
            rg_ps_kind[i] = kind;
            rg_ps_age[i] = 0;
            rg_ps_x[i] = wx;
            rg_ps_y[i] = wy;
            rg_ps_vx[i] = vx;
            rg_ps_vy[i] = vy;
            return;
        }
    }
}

static void rg_spawn_eshot(s16 wx, s16 wy, s16 vx, s16 vy, u16 mode) {
    u16 i;
    for (i = 0; i < RG_MAX_ESHOTS; i++) {
        if (!rg_es_live[i]) {
            rg_es_live[i] = 1;
            rg_es_mode[i] = mode;
            rg_es_x[i] = wx;
            rg_es_y[i] = wy;
            rg_es_vx[i] = vx;
            rg_es_vy[i] = vy;
            return;
        }
    }
}

static void rg_spawn_actor(u16 kind, s16 wx, s16 wy, u16 hp, u16 fire, u16 drop) {
    u16 i;
    for (i = 0; i < RG_MAX_ENEMIES; i++) {
        if (!rg_en_live[i]) {
            rg_en_live[i] = 1;
            rg_en_kind[i] = kind;
            rg_en_x[i] = wx;
            rg_en_y[i] = wy;
            rg_en_hp[i] = hp;
            rg_en_fire[i] = fire;
            rg_en_cd[i] = fire ? 22 : 0;
            rg_en_drop[i] = drop;
            rg_en_flash[i] = 0;
            rg_en_tick[i] = 0;
            rg_en_vx[i] = 0;
            rg_en_vy[i] = 0;
            return;
        }
    }
}

static void rg_load_stage(u16 st) {
    u16 i;
    scene_level = st;
    rg_stage_tick = 0;
    rg_spawn_idx = 0;
    rg_boss_state = 0;
    rg_boss_hp = 0;
    rg_boss_max = rg_b_hp[st];
    rg_boss_tick = 0;
    rg_boss_cd = 26;
    rg_boss_flash = 0;
    rg_boss_phase2 = 0;
    rg_boss_dir = 0;
    rg_boss_pat = 0;
    rg_slash_tick = 0;
    camera = 0;
    for (i = 0; i < RG_MAX_ENEMIES; i++) rg_en_live[i] = 0;
    for (i = 0; i < RG_MAX_PSHOTS; i++) rg_ps_live[i] = 0;
    for (i = 0; i < RG_MAX_ESHOTS; i++) rg_es_live[i] = 0;
    for (i = 0; i < RG_MAX_EXPS; i++) rg_ex_live[i] = 0;
    for (i = 0; i < 4; i++) rg_sp_t[i] = 0;
    rg_sp_wr = 0;
    for (i = 518; i < 544; i++) oamMemory[i] = 0;
    for (i = 0; i < 2; i++) {
        players[i].x = i ? 36 : 56;
        players[i].y20 = RG_FLOOR * 20;
        players[i].velocity = 0;
        players[i].grounded = 1;
        players[i].face = 0;
        players[i].buffer = 0;
        players[i].grace = 0;
        players[i].stride = 0;
        players[i].held = 0;
        rg_fire_cd[i] = 0;
        rg_gren_cd[i] = 0;
        rg_crouch[i] = 0;
        rg_muzzle[i] = 0;
        rg_fbuf[i] = 0;
        rg_gbuf[i] = 0;
    }
    rg_hud_dirty = 1;
    rg_warn_dirty = 0;
    rg_bomb_bar_shown = 99;
    rg_boss_bar_shown = 99;
    if (RG_STAGE_BG && st != rg_vram_stage) {
        rg_bg_target = st;
        rg_bg_phase = 3;
    }
}

static void rg_reset(void) {
    scene_events = 0;
    scene_taken = 0;
    scene_shots_fired = 0;
    rg_weapon = 0;
    rg_grenades = RG_GRENADES;
    scene_upgrades = 0;
    hearts = RG_HEARTS;
    immunity = 0;
    rg_read_saves();
    if (!title && (pad_keys[0] & KEY_X) && rg_saved && rg_saved_stage < RG_STAGES) {
        rg_weapon = rg_saved_weapon;
        scene_upgrades = rg_weapon;
        rg_load_stage(rg_saved_stage);
        return;
    }
    rg_load_stage(0);
}

static void rg_hurt(u16 who) {
    if (immunity)
        return;
    immunity = 68;
    struck = who;
    rg_spawn_exp(players[who].x, players[who].y20 / 20 - 14);
    ct_shake(10, 3);
    ct_hitstop(2);
    ct_sfx(5, SFX_BOOM, 0x0B00, 122, players[who].x - camera);
    if (!--hearts)
        show_title();
}

static void rg_kill_enemy(u16 j, s16 kb_dir) {
    u16 k = rg_en_kind[j];
    s16 ex = rg_en_x[j], ey = rg_en_y[j];
    u16 drop = rg_en_drop[j];
    scene_taken++;
    rg_spawn_exp(ex, ey - 14);
    if (k == 4) {
        /* Destructible supply crate shatters & spawns weapon/grenade/medkit pickup! */
        rg_en_live[j] = 0;
        ct_shake(5, 2);
        ct_sfx(5, SFX_BOOM, 0x0D00, 110, ex - camera);
        if (drop)
            rg_spawn_actor(5, ex, ey, 1, 0, drop);
    } else if (k == 3) {
        rg_en_live[j] = 0;
        ct_shake(8, 3);
        ct_sfx(5, SFX_BOOM, 0x0900, 120, ex - camera);
    } else {
        /* 16-frame knockback tumble death animation (Metal Slug / Contra feel!) */
        rg_en_live[j] = 2;
        rg_en_tick[j] = 0;
        rg_en_vx[j] = kb_dir ? 2 : -2;
        rg_en_vy[j] = -4;
        ct_sfx(5, SFX_BOOM, 0x1100, 102, ex - camera);
    }
}

static void rg_damage_enemy(u16 j, u16 dmg, s16 kb_dir) {
    if (rg_en_live[j] != 1 || rg_en_kind[j] == 5)
        return;
    rg_en_flash[j] = 4;
    if (rg_en_hp[j] > dmg) {
        rg_en_hp[j] -= dmg;
        ct_sfx(4, SFX_CLANG, 0x1500, 78, rg_en_x[j] - camera);
    } else {
        rg_kill_enemy(j, kb_dir);
    }
}

static void rg_damage_boss(u16 dmg) {
    if (rg_boss_state != 2)
        return;
    rg_boss_flash = 5;
    if (rg_boss_hp > dmg) {
        rg_boss_hp -= dmg;
        if (!rg_boss_phase2 && rg_boss_hp <= (rg_boss_max >> 1)) {
            rg_boss_phase2 = 1;
            ct_shake(14, 3);
            ct_sfx(6, SFX_ROAR, 0x0C80, 124, rg_boss_x - camera);
        } else {
            ct_sfx(4, SFX_CLANG, 0x1200, 86, rg_boss_x - camera);
        }
    } else {
        rg_boss_hp = 0;
        rg_boss_state = 3;
        rg_boss_tick = 0;
        scene_events |= (1u << scene_level);
        scene_taken++;
        rg_spawn_exp(rg_boss_x, rg_boss_y - 24);
        ct_shake(26, 3);
        ct_hitstop(3);
        ct_sfx(5, SFX_BOOM, 0x0780, 127, rg_boss_x - camera);
    }
}

static void rg_detonate_grenade(s16 gx, s16 gy) {
    u16 j;
    s16 dx, dy;
    rg_spawn_exp(gx, gy - 8);
    ct_shake(8, 3);
    ct_sfx(5, SFX_BOOM, 0x0980, 122, gx - camera);
    for (j = 0; j < RG_MAX_ENEMIES; j++) {
        if (rg_en_live[j] != 1 || rg_en_kind[j] == 5) continue;
        dx = gx - rg_en_x[j];
        dy = gy - (rg_en_y[j] - 14);
        if (dx >= -36 && dx <= 36 && dy >= -32 && dy <= 32)
            rg_damage_enemy(j, 5, gx <= rg_en_x[j]);
    }
    if (rg_boss_state == 2) {
        dx = gx - rg_boss_x;
        dy = gy - (rg_boss_y - 28);
        if (dx >= -44 && dx <= 44 && dy >= -44 && dy <= 44)
            rg_damage_boss(5);
    }
}

static void rg_fire_8way(u16 i, s16 ax, s16 ay) {
    Actor *p = &players[i];
    s16 px = p->x + (ax * 10);
    s16 py = (p->y20 / 20) - (rg_crouch[i] ? 10 : 17) + (ay * 6);
    s16 vx = ax * 6;
    s16 vy = ay * 6;
    if (ax && ay) {
        vx = ax * 5;
        vy = ay * 5;
    }
    scene_shots_fired++;
    rg_muzzle[i] = 3;
    rg_mz_x[i] = px;
    rg_mz_y[i] = py;
    if (rg_weapon == 1) {
        /* Iconic Contra 5-way Spread Gun fan in aimed direction! */
        rg_spawn_pshot(px, py, vx, vy, 2);
        rg_spawn_pshot(px, py, vx + (ay ? 1 : 0), vy - (ax ? 1 : 0), 2);
        rg_spawn_pshot(px, py, vx - (ay ? 1 : 0), vy + (ax ? 1 : 0), 2);
        rg_spawn_pshot(px, py, vx + (ay ? 2 : 0), vy - (ax ? 2 : 0), 2);
        rg_spawn_pshot(px, py, vx - (ay ? 2 : 0), vy + (ax ? 2 : 0), 2);
        ct_sfx(3, SFX_ZAP, 0x1500, 88, px - camera);
    } else if (rg_weapon == 2) {
        /* Metal Slug Heavy Machine Gun: blistering rapid stream with subtle spray! */
        s16 jit = (ticks & 2) ? 1 : -1;
        rg_spawn_pshot(px, py, vx, vy + (ax ? jit : 0), 1);
        ct_sfx(3, SFX_BOOM, 0x1A00, 84, px - camera);
    } else {
        rg_spawn_pshot(px, py, vx, vy, 0);
        ct_sfx(3, SFX_ZAP, 0x1300, 80, px - camera);
    }
}

static void rg_step_players(void) {
    u16 i, j, pad, fresh, released_b, aim_lock, pbase, pcnt;
    s16 dx, old_y20, floor20, ax, ay, sx;
    s16 st_max = (s16)rg_st_len[scene_level];
    pbase = rg_plat_base[scene_level];
    pcnt = rg_plat_cnt[scene_level];

    for (i = 0; i < active; i++) {
        Actor *p = &players[i];
        pad = pad_keys[i];
        fresh = pad & ~p->held;
        released_b = (~pad) & p->held & KEY_B;
        p->held = pad;

        aim_lock = (pad & (KEY_L | KEY_R)) != 0;
        rg_crouch[i] = p->grounded && !aim_lock && ((pad & KEY_DOWN) != 0);

        /* Horizontal movement (locked in place when holding L/R for 8-way aim-lock!) */
        dx = 0;
        if (!aim_lock && !rg_crouch[i]) {
            if (pad & KEY_LEFT)  dx = -RG_RUN_SPEED;
            if (pad & KEY_RIGHT) dx = RG_RUN_SPEED;
        } else {
            if (pad & KEY_LEFT)  p->face = 1;
            if (pad & KEY_RIGHT) p->face = 0;
        }
        if (dx) p->face = dx < 0;
        p->x += dx;
        if (p->x < camera + 14) p->x = camera + 14;
        if (p->x > camera + 240) p->x = camera + 240;
        if (p->x > st_max - 16) p->x = st_max - 16;
        /* Ground armored bosses block walking straight through their hull */
        if (rg_boss_state == 2 && rg_b_kind[scene_level] != 1 && p->x > rg_boss_x - 32)
            p->x = rg_boss_x - 32;

        /* Crisp Variable-Height Jump + Coyote Time + Jump Buffer + Down+B Drop-Through! */
        old_y20 = p->y20;
        if ((fresh & KEY_B) && (pad & KEY_DOWN) && p->grounded && old_y20 < RG_FLOOR * 20) {
            p->y20 += 24;
            old_y20 = p->y20;
            p->grounded = p->grace = p->buffer = 0;
        } else if (fresh & KEY_B) {
            p->buffer = 6;
        }
        if (p->buffer && (p->grounded || p->grace)) {
            p->velocity = -RG_JUMP;
            p->grounded = p->grace = p->buffer = 0;
            ct_sfx(7, SFX_ZAP, 0x1680, 66, p->x - camera);
        }
        if (p->buffer) p->buffer--;
        /* Releasing B early cuts upward velocity for short precision hops! */
        if (released_b && p->velocity < -24)
            p->velocity >>= 1;

        /* Apex gravity hang-time for crisp Contra/Celeste jump arcs! */
        p->velocity += (p->velocity >= -14 && p->velocity <= 14) ? 2 : 4;
        if (p->velocity > 80) p->velocity = 80;
        p->y20 += p->velocity;

        floor20 = RG_FLOOR * 20;
        for (j = 0; j < pcnt; j++) {
            u16 pi = pbase + j;
            s16 py20 = (s16)(rg_p_y[pi] * 20);
            if (p->x >= (s16)rg_p_x0[pi] && p->x <= (s16)rg_p_x1[pi] &&
                old_y20 <= py20 && p->y20 >= py20) {
                if (py20 < floor20) floor20 = py20;
            }
        }
        if (p->y20 >= floor20) {
            p->y20 = floor20;
            p->velocity = 0;
            p->grounded = 1;
            p->grace = 6;
        } else {
            p->grounded = 0;
            if (p->grace) p->grace--;
        }
        if (dx && p->grounded)
            p->stride++;

        /* 8-Way Aim Vector (supports straight-up, diagonals, and downward air-shot!) */
        ax = 0; ay = 0;
        if (pad & KEY_LEFT)  ax = -1;
        if (pad & KEY_RIGHT) ax = 1;
        if (pad & KEY_UP)    ay = -1;
        if ((pad & KEY_DOWN) && (!p->grounded || aim_lock)) ay = 1;
        if (!ax && !ay) ax = p->face ? -1 : 1;

        if (rg_fire_cd[i]) rg_fire_cd[i]--;
        if (rg_gren_cd[i]) rg_gren_cd[i]--;
        if (rg_muzzle[i]) rg_muzzle[i]--;
        if (fresh & KEY_Y) rg_fbuf[i] = 5;
        else if (rg_fbuf[i]) rg_fbuf[i]--;
        if (fresh & KEY_X) rg_gbuf[i] = 5;
        else if (rg_gbuf[i]) rg_gbuf[i]--;

        /* Y button: Close-quarters Bayonet Melee Slash if foe within 26px, else 8-way gun fire! */
        if (((pad & KEY_Y) || rg_fbuf[i]) && !rg_fire_cd[i]) {
            u16 slashed = 0;
            if ((fresh & KEY_Y) || rg_fbuf[i]) {
                rg_fbuf[i] = 0;
                for (j = 0; j < RG_MAX_ENEMIES; j++) {
                    s16 ex, ey;
                    if (rg_en_live[j] != 1 || rg_en_kind[j] == 5) continue;
                    ex = rg_en_x[j] - p->x;
                    ey = rg_en_y[j] - (p->y20 / 20);
                    if (ex >= -26 && ex <= 26 && ey >= -22 && ey <= 22) {
                        slashed = 1;
                        rg_slash_tick = 6;
                        rg_slash_face = p->face;
                        rg_slash_x = p->x + (p->face ? -16 : 16);
                        rg_slash_y = (p->y20 / 20) - 16;
                        ct_hitstop(2);
                        ct_sfx(7, SFX_CLANG, 0x1800, 114, p->x - camera);
                        rg_damage_enemy(j, 3, !p->face);
                        break;
                    }
                }
            }
            if (slashed) {
                rg_fire_cd[i] = 10;
            } else {
                rg_fire_cd[i] = (rg_weapon == 2) ? 4 : (rg_weapon == 1 ? 10 : 7);
                rg_fire_8way(i, ax, ay);
            }
        }

        /* X button: Throw arcing bouncing Grenade (Metal Slug style!) */
        if (rg_gbuf[i] && rg_grenades && !rg_gren_cd[i]) {
            rg_grenades--;
            rg_gbuf[i] = 0;
            rg_gren_cd[i] = 16;
            scene_shots_fired++;
            sx = p->face ? -4 : 4;
            rg_spawn_pshot(p->x + (p->face ? -8 : 8), (p->y20 / 20) - 18, sx, -6, 3);
            ct_sfx(7, SFX_ZAP, 0x0E00, 88, p->x - camera);
        }
    }

    /* Smooth forward run-and-gun camera tracking leader up to boss arena */
    {
        s16 lead = players[0].x;
        s16 target_cam;
        if (active == 2 && players[1].x > lead) lead = players[1].x;
        target_cam = lead - 92;
        if (target_cam > camera && target_cam <= st_max - 256)
            camera = (u16)target_cam;
        if (camera > (u16)(st_max - 256))
            camera = (u16)(st_max - 256);
    }
    if (rg_slash_tick) rg_slash_tick--;
}

static void rg_step_pshots(void) {
    u16 i, j;
    s16 dx, dy;
    for (i = 0; i < RG_MAX_PSHOTS; i++) {
        if (!rg_ps_live[i]) continue;
        rg_ps_age[i]++;
        if (rg_ps_kind[i] == 3) {
            /* Parabolic gravity-arcing Grenade with ground bounce + splash blast! */
            rg_ps_x[i] += rg_ps_vx[i];
            rg_ps_y[i] += rg_ps_vy[i];
            if (rg_ps_age[i] & 1) rg_ps_vy[i]++;
            if (rg_ps_y[i] >= RG_FLOOR - 4) {
                if (rg_ps_age[i] < 18) {
                    rg_ps_y[i] = RG_FLOOR - 4;
                    rg_ps_vy[i] = -3;
                    ct_sfx(4, SFX_CLANG, 0x1100, 68, rg_ps_x[i] - camera);
                } else {
                    rg_ps_live[i] = 0;
                    rg_detonate_grenade(rg_ps_x[i], RG_FLOOR - 4);
                    continue;
                }
            }
            if (rg_ps_age[i] >= 36) {
                rg_ps_live[i] = 0;
                rg_detonate_grenade(rg_ps_x[i], rg_ps_y[i]);
                continue;
            }
        } else {
            rg_ps_x[i] += rg_ps_vx[i];
            rg_ps_y[i] += rg_ps_vy[i];
            if (rg_ps_x[i] < (s16)camera - 8 || rg_ps_x[i] > (s16)camera + 264 ||
                rg_ps_y[i] < 36 || rg_ps_y[i] > 200) {
                rg_ps_live[i] = 0;
                continue;
            }
        }
        /* Hit enemies & destructible supply crates */
        if (rg_en_active) {
            for (j = 0; j < RG_MAX_ENEMIES; j++) {
                if (rg_en_live[j] != 1 || rg_en_kind[j] == 5) continue;
                dx = rg_ps_x[i] - rg_en_x[j];
                dy = rg_ps_y[i] - (rg_en_y[j] - 14);
                if (dx >= -14 && dx <= 14 && dy >= -16 && dy <= 16) {
                    u16 k = rg_ps_kind[i];
                    rg_ps_live[i] = 0;
                    rg_spawn_spark(rg_ps_x[i], rg_ps_y[i]);
                    if (k == 3)
                        rg_detonate_grenade(rg_ps_x[i], rg_ps_y[i]);
                    else
                        rg_damage_enemy(j, k == 1 ? 2 : 1, rg_ps_vx[i] >= 0);
                    break;
                }
            }
            if (!rg_ps_live[i]) continue;
        }
        /* Hit 64x64 Boss */
        if (rg_boss_state == 2) {
            dx = rg_ps_x[i] - rg_boss_x;
            dy = rg_ps_y[i] - (rg_boss_y - 28);
            if (dx >= -30 && dx <= 30 && dy >= -30 && dy <= 30) {
                u16 k = rg_ps_kind[i];
                rg_ps_live[i] = 0;
                rg_spawn_spark(rg_ps_x[i], rg_ps_y[i]);
                if (k == 3)
                    rg_detonate_grenade(rg_ps_x[i], rg_ps_y[i]);
                else
                    rg_damage_boss(k == 1 ? 2 : 1);
            }
        }
    }
}

static void rg_step_enemies(void) {
    u16 i, j, k;
    s16 dx, dy;
    for (i = 0; i < RG_MAX_ENEMIES; i++) {
        if (!rg_en_live[i]) continue;
        rg_en_tick[i]++;
        if (rg_en_live[i] == 2) {
            /* 16-frame knockback tumble death arc */
            rg_en_x[i] += rg_en_vx[i];
            rg_en_y[i] += rg_en_vy[i];
            if (rg_en_tick[i] & 1) rg_en_vy[i]++;
            if (rg_en_tick[i] >= 16) rg_en_live[i] = 0;
            continue;
        }
        if (rg_en_flash[i]) rg_en_flash[i]--;
        k = rg_en_kind[i];

        if (k == 0) {
            /* Trooper: runs toward player + 1D anti-clumping separation from sibling troopers */
            dx = players[0].x - rg_en_x[i];
            if (dx < -96) rg_en_x[i] -= 1;
            else if (dx > 96) rg_en_x[i] += 1;
            for (j = i + 1; j < RG_MAX_ENEMIES; j++) {
                if (rg_en_live[j] == 1 && rg_en_kind[j] == 0) {
                    s16 sd = rg_en_x[i] - rg_en_x[j];
                    if (sd >= -16 && sd <= 16) {
                        if (sd >= 0) { rg_en_x[i]++; rg_en_x[j]--; }
                        else { rg_en_x[i]--; rg_en_x[j]++; }
                    }
                }
            }
        } else if (k == 1) {
            /* Grenadier: advances to throwing range */
            if (rg_en_x[i] > players[0].x + 112 && (rg_en_tick[i] & 1))
                rg_en_x[i]--;
        } else if (k == 3) {
            /* Heavy Tankette: rumbles slowly forward */
            if (rg_en_x[i] > players[0].x + 124 && (rg_en_tick[i] & 3) == 0)
                rg_en_x[i]--;
        }

        if (rg_en_x[i] < (s16)camera - 40) {
            rg_en_live[i] = 0;
            continue;
        }

        /* Simultaneous enemy crossfire & arcing grenades! */
        if (rg_en_fire[i] && k <= 3 && rg_en_x[i] < (s16)camera + 244 && rg_en_x[i] > (s16)camera + 12) {
            if (!--rg_en_cd[i]) {
                s16 dir = (players[0].x < rg_en_x[i]) ? -1 : 1;
                s16 py = (players[0].y20 / 20) - 14;
                s16 vy = (py > rg_en_y[i] - 8) ? 2 : (py < rg_en_y[i] - 24 ? -2 : 0);
                rg_en_cd[i] = rg_en_fire[i];
                if (k == 0) {
                    rg_spawn_eshot(rg_en_x[i] + dir * 10, rg_en_y[i] - 16, dir * 3, 0, 0);
                } else if (k == 1) {
                    /* Arcing enemy grenade! */
                    rg_spawn_eshot(rg_en_x[i] + dir * 8, rg_en_y[i] - 22, dir * 2, -5, 2);
                } else if (k == 2) {
                    /* Rooftop sniper diagonal aimed shot */
                    rg_spawn_eshot(rg_en_x[i] + dir * 10, rg_en_y[i] - 14, dir * 3, vy, 0);
                } else {
                    /* Heavy tankette blazing 16x16 cannon shell! */
                    rg_spawn_eshot(rg_en_x[i] - 14, rg_en_y[i] - 18, -3, 0, 1);
                }
                ct_sfx(4, SFX_ZAP, 0x0A80, 62, rg_en_x[i] - camera);
            }
        }

        /* Player pickup / contact */
        for (j = 0; j < active; j++) {
            s16 py = (players[j].y20 / 20);
            dx = players[j].x - rg_en_x[i];
            dy = py - rg_en_y[i];
            if (k == 5) {
                if (dx >= -18 && dx <= 18 && dy >= -22 && dy <= 22) {
                    u16 d = rg_en_drop[i];
                    rg_en_live[i] = 0;
                    if (d == 1) { rg_weapon = 1; scene_upgrades |= 1; }
                    else if (d == 2) { rg_weapon = 2; scene_upgrades |= 2; }
                    else if (d == 3) { rg_grenades = rg_grenades + 4 > 9 ? 9 : rg_grenades + 4; scene_upgrades |= 4; }
                    else if (d == 4) { if (hearts < 4) hearts++; }
                    ct_sfx(7, SFX_CLANG, 0x1980, 114, players[j].x - camera);
                    break;
                }
            } else if (k <= 3 && dx >= -11 && dx <= 11 && dy >= -16 && dy <= 16) {
                rg_hurt(j);
                break;
            }
        }
    }
}

static void rg_step_boss(void) {
    u16 i, j;
    s16 st_max = (s16)rg_st_len[scene_level];
    if (rg_boss_state == 0 && camera >= (u16)(st_max - 260)) {
        rg_boss_state = 1;
        rg_boss_x = st_max + 20;
        rg_boss_y = (rg_b_kind[scene_level] == 1) ? 116 : RG_FLOOR;
        rg_boss_hp = rg_boss_max;
        rg_boss_tick = 0;
        rg_boss_phase2 = 0;
        rg_boss_pat = 0;
        rg_warn_dirty = 1;
        ct_shake(10, 2);
        ct_sfx(6, SFX_ROAR, 0x0A00, 116, 220);
        return;
    }
    if (rg_boss_state == 1) {
        rg_boss_x -= 2;
        if (rg_boss_x <= st_max - 54) {
            rg_boss_x = st_max - 54;
            rg_boss_state = 2;
            rg_boss_tick = 0;
            rg_boss_cd = 20;
        }
    } else if (rg_boss_state == 2) {
        u16 bk = rg_b_kind[scene_level];
        u16 brate = rg_b_rate[scene_level];
        if (rg_boss_phase2 && brate > 22) brate -= 10;
        rg_boss_tick++;
        if (rg_boss_flash) rg_boss_flash--;

        if (bk == 1) {
            /* Sky Gunship: swoops across upper sky */
            rg_boss_x = (st_max - 76) + (rg_sin[(rg_boss_tick >> 3) & 15] << 1);
            rg_boss_y = 110 + (rg_sin[(rg_boss_tick >> 4) & 15] >> 1);
        } else {
            /* Iron Tank / Dread Mech: advances & retreats along arena floor */
            rg_boss_x = (st_max - 64) + rg_sin[(rg_boss_tick >> 4) & 15];
        }

        if (!--rg_boss_cd) {
            rg_boss_cd = brate;
            rg_boss_pat++;
            if (bk == 0) {
                /* Iron Tank: heavy cannon shell + arcing mortar bomb */
                rg_spawn_eshot(rg_boss_x - 28, rg_boss_y - 36, -3, 0, 1);
                rg_spawn_eshot(rg_boss_x - 20, rg_boss_y - 46, -2, -5, 2);
                if (rg_boss_phase2)
                    rg_spawn_eshot(rg_boss_x - 28, rg_boss_y - 22, -4, 0, 0);
            } else if (bk == 1) {
                /* Sky Gunship: downward 3-way plasma strafe + Phase 2 trooper drop */
                rg_spawn_eshot(rg_boss_x - 16, rg_boss_y - 10, -2, 2, 1);
                rg_spawn_eshot(rg_boss_x,      rg_boss_y - 10,  0, 3, 0);
                rg_spawn_eshot(rg_boss_x + 12, rg_boss_y - 10,  2, 2, 0);
                if (rg_boss_phase2 && (rg_boss_pat & 3) == 3)
                    rg_spawn_actor(0, rg_boss_x - 10, RG_FLOOR, 2, 48, 0);
            } else {
                /* Dread Mech Citadel: 4-way volley + mortar barrage */
                rg_spawn_eshot(rg_boss_x - 26, rg_boss_y - 40, -3, 0, 1);
                rg_spawn_eshot(rg_boss_x - 24, rg_boss_y - 26, -3, 1, 1);
                rg_spawn_eshot(rg_boss_x - 20, rg_boss_y - 52, -2, -5, 2);
                if (rg_boss_phase2)
                    rg_spawn_eshot(rg_boss_x - 26, rg_boss_y - 16, -4, 0, 0);
            }
            ct_sfx(4, SFX_ZAP, 0x0900, 96, rg_boss_x - camera);
        }

        for (j = 0; j < active; j++) {
            s16 dx = players[j].x - rg_boss_x;
            s16 dy = (players[j].y20 / 20) - rg_boss_y;
            if (dx >= -28 && dx <= 28 && dy >= -48 && dy <= 16)
                rg_hurt(j);
        }
    } else if (rg_boss_state == 3) {
        rg_boss_tick++;
        if (rg_boss_tick == 4)  { rg_spawn_exp(rg_boss_x - 16, rg_boss_y - 44); ct_sfx(5, SFX_BOOM, 0x0A00, 120, rg_boss_x - camera); }
        if (rg_boss_tick == 12) { rg_spawn_exp(rg_boss_x + 16, rg_boss_y - 16); ct_sfx(6, SFX_BOOM, 0x0C00, 118, rg_boss_x - camera); }
        if (rg_boss_tick == 20) { rg_spawn_exp(rg_boss_x - 14, rg_boss_y - 14); ct_sfx(5, SFX_BOOM, 0x0900, 122, rg_boss_x - camera); }
        if (rg_boss_tick == 28) { rg_spawn_exp(rg_boss_x + 14, rg_boss_y - 42); ct_sfx(6, SFX_BOOM, 0x0B00, 120, rg_boss_x - camera); }
        if (rg_boss_tick == 35) { rg_spawn_exp(rg_boss_x,      rg_boss_y - 28); ct_sfx(5, SFX_BOOM, 0x0780, 127, rg_boss_x - camera); ct_shake(14, 3); }
        if (rg_boss_tick == 1) {
            for (i = 0; i < RG_MAX_ESHOTS; i++) {
                if (rg_es_live[i]) {
                    rg_spawn_spark(rg_es_x[i], rg_es_y[i]);
                    rg_es_live[i] = 0;
                }
            }
        }
        for (i = 0; i < RG_MAX_ESHOTS; i++) rg_es_live[i] = 0;
        for (i = 0; i < RG_MAX_ENEMIES; i++) rg_en_live[i] = 0;
        if (rg_boss_tick == 40 && scene_level + 1 < RG_STAGES) {
            if (RG_SAVES)
                rg_write_save(scene_level + 1, rg_weapon, (1u << (scene_level + 1)) - 1);
        }
        if (rg_boss_tick >= 44) {
            if (scene_level + 1 < RG_STAGES) {
                u16 next_st = scene_level + 1;
                if (hearts < 4) hearts++;
                if (rg_grenades < 6) rg_grenades = 6;
                ct_sfx(7, SFX_CLANG, 0x1A00, 110, 128);
                rg_load_stage(next_st);
            } else {
                grade = hearts >= 3 ? 3 : 2;
                if (RG_SAVES)
                    rg_write_save(scene_level, rg_weapon, (1u << RG_STAGES) - 1);
                result_dirty = clear = 1;
                hud = CLEARMAP_ADDR;
                ct_sfx(7, SFX_CLANG, 0x1E00, 118, 128);
            }
        }
    }
}

static void rg_step_eshots(void) {
    u16 i, j;
    s16 dx, dy;
    for (i = 0; i < RG_MAX_ESHOTS; i++) {
        if (!rg_es_live[i]) continue;
        rg_es_x[i] += rg_es_vx[i];
        rg_es_y[i] += rg_es_vy[i];
        if (rg_es_mode[i] == 2) {
            if (ticks & 1) rg_es_vy[i]++;
            if (rg_es_y[i] >= RG_FLOOR - 2) {
                rg_es_live[i] = 0;
                rg_spawn_exp(rg_es_x[i], RG_FLOOR - 8);
                ct_sfx(5, SFX_BOOM, 0x0E00, 92, rg_es_x[i] - camera);
                continue;
            }
        }
        if (rg_es_x[i] < (s16)camera - 12 || rg_es_x[i] > (s16)camera + 268 ||
            rg_es_y[i] < 36 || rg_es_y[i] > 204) {
            rg_es_live[i] = 0;
            continue;
        }
        /* Differentiated fair player hitbox: +/-4px for 8x8 bullets vs +/-7px for 16x16 shells! */
        {
            s16 r = (rg_es_mode[i] == 1) ? 7 : 4;
            for (j = 0; j < active; j++) {
                s16 py = (players[j].y20 / 20);
                s16 top = rg_crouch[j] ? 14 : 24;
                dx = players[j].x - rg_es_x[i];
                dy = py - rg_es_y[i];
                if (dx >= -r && dx <= r && dy >= 2 && dy <= top) {
                    rg_es_live[i] = 0;
                    rg_hurt(j);
                    break;
                }
            }
        }
    }
    for (i = 0; i < RG_MAX_EXPS; i++) {
        if (!rg_ex_live[i]) continue;
        rg_ex_tick[i]++;
        if (rg_ex_tick[i] >= 15) rg_ex_live[i] = 0;
    }
    for (i = 0; i < 4; i++) {
        if (rg_sp_t[i]) rg_sp_t[i]--;
    }
}

static void rg_step(void) {
    u16 i, base, cnt;
    if (ct_hitstop_ticks) {
        ct_hitstop_ticks--;
        rg_buffer_inputs();
        return;
    }
    ticks++;
    if (immunity) immunity--;
    rg_stage_tick++;

    rg_step_players();

    /* Trigger spawns as camera approaches their world X position */
    base = rg_sp_base[scene_level];
    cnt = rg_sp_cnt[scene_level];
    while (rg_spawn_idx < cnt && (s16)camera + 264 >= (s16)rg_s_x[base + rg_spawn_idx]) {
        u16 si = base + rg_spawn_idx++;
        rg_spawn_actor(rg_s_kind[si], rg_s_x[si], rg_s_y[si], rg_s_hp[si], rg_s_fire[si], rg_s_drop[si]);
    }

    rg_en_active = 0;
    for (i = 0; i < RG_MAX_ENEMIES; i++)
        if (rg_en_live[i]) rg_en_active++;

    rg_step_pshots();
    if (rg_en_active)
        rg_step_enemies();
    rg_step_boss();
    rg_step_eshots();
    ct_sfx_flush();
}

static void rg_draw(void) {
    u16 i, hide, bslot, bpal;
    hide = title || clear;

    /* OAM 0..1: P1 & P2 Commandos (32x32, H-flip when facing left, run/crouch/jump poses) */
    for (i = 0; i < 2; i++) {
        if (!hide && i < active && !(immunity && (ticks & 2))) {
            u16 slot = (!players[i].grounded || rg_crouch[i]) ? 2 : ((players[i].stride >> 3) & 1);
            RG_BIG(i, players[i].x - camera - 16, (players[i].y20 / 20) - 31, slot, i, players[i].face ? 0x40 : 0);
        } else {
            oamMemory[(i << 2) + 1] = 224;
        }
    }

    /* OAM 2: Bayonet Melee Slash Arc (32x32) */
    if (!hide && rg_slash_tick)
        RG_BIG(2, rg_slash_x - camera - 16, rg_slash_y - 16, 25, 2, rg_slash_face ? 0x40 : 0);
    else
        oamMemory[(2 << 2) + 1] = 224;

    /* OAM 3..6: 64x64 Armored Boss (with pre-fire telegraph flash + low-HP rattle!) */
    if (!hide && (rg_boss_state == 1 || rg_boss_state == 2 || (rg_boss_state == 3 && rg_boss_tick < 32 && !(rg_boss_tick & 2)))) {
        u16 bk = rg_b_kind[scene_level];
        u16 tele = (rg_boss_state == 2 && rg_boss_cd <= 12 && (ticks & 2));
        s16 rattle = (rg_boss_state == 2 && rg_boss_phase2 && (ticks & 2)) ? 1 : 0;
        s16 bx = rg_boss_x - camera + rattle;
        s16 by = rg_boss_y - 62;
        bslot = 10 + (bk << 2);
        bpal = rg_boss_flash ? 2 : (tele ? 7 : (rg_boss_phase2 && (ticks & 4) ? 7 : 6));
        RG_BIG(3, bx - 32, by,      bslot + 0, bpal, 0);
        RG_BIG(4, bx,      by,      bslot + 1, bpal, 0);
        RG_BIG(5, bx - 32, by + 32, bslot + 2, bpal, 0);
        RG_BIG(6, bx,      by + 32, bslot + 3, bpal, 0);
    } else {
        for (i = 3; i <= 6; i++)
            oamMemory[(i << 2) + 1] = 224;
    }

    /* OAM 7..16: 10 Active Enemies (with 12f pre-fire telegraph flash!) */
    for (i = 0; i < RG_MAX_ENEMIES; i++) {
        if (!hide && rg_en_live[i]) {
            u16 k = rg_en_kind[i];
            u16 tele = (rg_en_live[i] == 1 && rg_en_fire[i] && k <= 3 && rg_en_cd[i] <= 12 && (ticks & 2));
            u16 eslot = (k == 0) ? 6 : (k == 1 ? 7 : (k == 2 ? 8 : (k == 3 ? 9 : (k == 4 ? 23 : 24))));
            u16 epal = rg_en_flash[i] ? 2 : (tele ? 7 : (k == 5 ? ((ticks & 4) ? 7 : 2) : (k >= 2 ? 6 : 3)));
            u16 flip = (rg_en_live[i] == 2) ? 0xC0 : (players[0].x > rg_en_x[i] && k <= 2 ? 0x40 : 0);
            RG_BIG(7 + i, rg_en_x[i] - camera - 16, rg_en_y[i] - 31, eslot, epal, flip);
        } else {
            oamMemory[((7 + i) << 2) + 1] = 224;
        }
    }

    /* OAM 17..22: 6 Simultaneous 3-frame 32x32 Explosions */
    for (i = 0; i < RG_MAX_EXPS; i++) {
        if (!hide && rg_ex_live[i]) {
            u16 frame = rg_ex_tick[i] >= 10 ? 2 : (rg_ex_tick[i] >= 5 ? 1 : 0);
            RG_BIG(17 + i, rg_ex_x[i] - camera - 16, rg_ex_y[i] - 16, 3 + frame, 7, 0);
        } else {
            oamMemory[((17 + i) << 2) + 1] = 224;
        }
    }
    /* OAM 23: P1 Dedicated Muzzle Flash (8x8) */
    if (!hide && rg_muzzle[0])
        ct_oam8(23, rg_mz_x[0] - camera - 4, rg_mz_y[0] - 4, (u8)(RG_SPRD8 & 255), 0x35);
    else
        oamMemory[(23 << 2) + 1] = 224;

    /* OAM 24..27: Floating Top-Left Contra/Metal Slug Hearts (x=32..56, y=8 -> right beside 1P!) */
    for (i = 0; i < 4; i++) {
        if (!hide && i < hearts)
            ct_oam8(24 + i, 32 + (i << 3), 8, (u8)((ICON + 16) & 255), (u8)(0x38 | (((ICON + 16) >> 8) & 1)));
        else
            oamMemory[((24 + i) << 2) + 1] = 224;
    }

    /* OAM 28..51: 12 Player Shots & Arcing Grenades (fast 4-byte writes) */
    for (i = 0; i < RG_MAX_PSHOTS; i++) {
        u16 o = 28 + (i << 1);
        if (!hide && rg_ps_live[i]) {
            s16 sx = rg_ps_x[i] - camera;
            s16 sy = rg_ps_y[i];
            if (rg_ps_kind[i] >= 2) {
                u8 attr = (rg_ps_kind[i] == 3) ? 0x3F : 0x35;
                ct_oam8(o, sx - 4, sy - 4, (u8)(RG_SPRD8 & 255), attr);
                oamMemory[((o + 1) << 2) + 1] = 224;
            } else {
                u8 tl = (rg_ps_kind[i] == 1) ? (u8)(RG_TWIN_L & 255) : (u8)(RG_SHOT_L & 255);
                ct_oam8(o,     sx - 8, sy - 4, tl,     0x35);
                ct_oam8(o + 1, sx,     sy - 4, tl + 1, 0x35);
            }
        } else {
            oamMemory[(o << 2) + 1] = 224;
            oamMemory[((o + 1) << 2) + 1] = 224;
        }
    }

    /* OAM 52..99: 12 Enemy Bullets, 16x16 Tank Shells & Arcing Enemy Grenades */
    for (i = 0; i < RG_MAX_ESHOTS; i++) {
        u16 o = 52 + (i << 2);
        if (!hide && rg_es_live[i]) {
            s16 sx = rg_es_x[i] - camera;
            s16 sy = rg_es_y[i];
            if (rg_es_mode[i] == 1) {
                ct_oam8(o,     sx - 8, sy - 8, (u8)(RG_ORB_TL & 255), 0x3F);
                ct_oam8(o + 1, sx,     sy - 8, (u8)(RG_ORB_TR & 255), 0x3F);
                ct_oam8(o + 2, sx - 8, sy,     (u8)(RG_ORB_BL & 255), 0x3F);
                ct_oam8(o + 3, sx,     sy,     (u8)(RG_ORB_BR & 255), 0x3F);
            } else {
                ct_oam8(o, sx - 4, sy - 4, (u8)(RG_ORB8 & 255), 0x3F);
                oamMemory[((o + 1) << 2) + 1] = 224;
                oamMemory[((o + 2) << 2) + 1] = 224;
                oamMemory[((o + 3) << 2) + 1] = 224;
            }
        } else {
            oamMemory[(o << 2) + 1] = 224;
            oamMemory[((o + 1) << 2) + 1] = 224;
            oamMemory[((o + 2) << 2) + 1] = 224;
            oamMemory[((o + 3) << 2) + 1] = 224;
        }
    }

    /* OAM 106..109: 4-Slot Bullet Impact Spark Pool (8x8) */
    for (i = 0; i < 4; i++) {
        if (!hide && rg_sp_t[i])
            ct_oam8(106 + i, rg_sp_x[i] - camera - 4, rg_sp_y[i] - 4, (u8)(RG_SPRD8 & 255), (rg_sp_t[i] > 3) ? 0x35 : 0x3F);
        else
            oamMemory[((106 + i) << 2) + 1] = 224;
    }

    oam_update_flag = 1;
    telemetry[49] = rg_boss_state;
    telemetry[50] = rg_boss_hp;
    telemetry[51] = rg_boss_x;
    telemetry[66] = scene_events;
    telemetry[67] = rg_boss_state ? 1 : 0;
    telemetry[68] = scene_taken;
    telemetry[69] = rg_weapon;
    telemetry[70] = active;
    telemetry[71] = !hearts;
    telemetry[102] = scene_level;
    telemetry[103] = scene_upgrades;
    telemetry[104] = rg_saved;
    telemetry[105] = scene_shots_fired;
}

static void rg_vblank(void) {
    u16 gseg, bseg, k;
    if (title || clear || blanked) {
        while (REG_HVBJOY & 0x80) {
        }
        return;
    }
    if (rg_bg_phase) {
        u16 st = rg_bg_target;
        if (rg_bg_phase == 3) {
            setScreenOff();
            dmaCopyVram(rg_skys[st], SKY_ADDR, rg_sky_sz[st]);
            dmaCopyVram(rg_skymaps[st], SKYMAP_ADDR, 4096);
            rg_bg_phase = 2;
        } else if (rg_bg_phase == 2) {
            dmaCopyVram(rg_strs[st], STREET_ADDR, STREET_SIZE / 2);
            rg_bg_phase = 1;
        } else {
            dmaCopyVram(rg_strs[st] + STREET_SIZE / 2, STREET_ADDR + STREET_SIZE / 4, STREET_SIZE / 2);
            dmaCopyCGram(ct_lvlpal + st * 256, 0, 256);
            rg_vram_stage = st;
            rg_bg_phase = 0;
            setScreenOn();
        }
        return;
    }
    /* Floating Top-Left Contra/Metal Slug Ordnance Gauge (Row 2, cols 5..8, 4 floating pips!) */
    gseg = rg_grenades >= 6 ? 4 : (rg_grenades >= 4 ? 3 : (rg_grenades >= 2 ? 2 : (rg_grenades ? 1 : 0)));
    if (rg_hud_dirty || gseg != rg_bomb_bar_shown) {
        rg_bomb_bar_shown = gseg;
        REG_VMAIN = 0x80;
        REG_VMADDL = (HUDMAP_ADDR + 64 + 5) & 255;
        REG_VMADDH = (HUDMAP_ADDR + 64 + 5) >> 8;
        for (k = 0; k < 4; k++) {
            REG_VMDATAL = (k < gseg) ? 28 : 27;
            REG_VMDATAH = (k < gseg) ? 0x28 : 0x2C;
        }
    }
    /* Floating Top-Right BOSS HP Bar (Row 2, cols 25..30, ONLY visible during Boss!) */
    if (rg_boss_state == 1 || rg_boss_state == 2) {
        u16 scaled = (rg_boss_hp << 2) + (rg_boss_hp << 1); /* * 6 */
        bseg = 0;
        if (rg_boss_hp) {
            bseg = 1;
            while (bseg < 6 && scaled > rg_boss_max) {
                scaled -= rg_boss_max;
                bseg++;
            }
        }
    } else {
        bseg = 0;
    }
    if (rg_hud_dirty || bseg != rg_boss_bar_shown) {
        rg_boss_bar_shown = bseg;
        REG_VMAIN = 0x80;
        REG_VMADDL = (HUDMAP_ADDR + 64 + 20) & 255;
        REG_VMADDH = (HUDMAP_ADDR + 64 + 20) >> 8;
        if (bseg) {
            REG_VMDATAL = 'B'; REG_VMDATAH = 0x24;
            REG_VMDATAL = 'O'; REG_VMDATAH = 0x24;
            REG_VMDATAL = 'S'; REG_VMDATAH = 0x24;
            REG_VMDATAL = 'S'; REG_VMDATAH = 0x24;
            REG_VMDATAL = 0;   REG_VMDATAH = 0x00;
            for (k = 0; k < 6; k++) {
                REG_VMDATAL = (k < bseg) ? 28 : 27;
                REG_VMDATAH = (k < bseg) ? 0x24 : 0x2C;
            }
        } else {
#ifdef LVLHUD_SIZE
            dmaCopyVram(ct_lvlhud + scene_level * 44 + 22, HUDMAP_ADDR + 64 + 20, 22);
#endif
        }
    }
    if (rg_warn_dirty) {
        rg_warn_dirty = 0;
        dmaCopyVram(ct_lvldlg + (RG_STAGES + scene_level) * 56, HUDMAP_ADDR + 25 * 32 + 2, 56);
    }
    if (!rg_hud_dirty)
        return;
    rg_hud_dirty = 0;
    dmaCopyVram(ct_lvlhud + scene_level * 44, HUDMAP_ADDR + 32 + 20, 22);
    if (!rg_boss_bar_shown)
        dmaCopyVram(ct_lvlhud + scene_level * 44 + 22, HUDMAP_ADDR + 64 + 20, 22);
    /* Clear floating Boss Warning stripe on Row 25 so open arcade floor stays clean! */
    REG_VMAIN = 0x80;
    REG_VMADDL = (HUDMAP_ADDR + 25 * 32 + 2) & 255;
    REG_VMADDH = (HUDMAP_ADDR + 25 * 32 + 2) >> 8;
    for (k = 0; k < 28; k++) {
        REG_VMDATAL = 0;
        REG_VMDATAH = 0;
    }
    dmaCopyCGram(ct_lvlpal + scene_level * 256, 0, 256);
}

/* ------------------------------------------------------------------------
 * Session flow: title, pause, co-op join, game over and clear.
 * ---------------------------------------------------------------------- */

/* Ambient particles: 8x8 sprites drifting across the screen (OAM 100+). */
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
        ct_oam8(100 + i, fx_px[i], hide ? 224 : fx_py[i], (u8)((ICON + 1) & 255),
                (u8)(CT_OBJ_ATTR(SCENE_PARTICLE_PAL, 3, 0) | ((ICON + 1) >> 8)));
}

static void spawn(Commando *p, s16 x) {
    p->x = x;
    p->y20 = FLOOR * 20;
    p->velocity = p->face = p->stride = 0;
    p->held = p->grace = p->buffer = 0;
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
    rg_reset();
    particles_reset();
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
        if (rg_saved && ((pad_keys[0] & KEY_X) || (pad_keys[1] & KEY_X))) {
            rg_weapon = rg_saved_weapon;
            scene_upgrades = rg_weapon;
            rg_load_stage(rg_saved_stage);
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
    rg_step();
    particles_step();
}

static void music(void) {
#ifdef HAS_SCORE /* the game ships a score (tools/score.py) */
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
    rg_draw();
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
    ct_save_setup('C', 'R', 1, RG_STAGES, RG_STAGES, 4);
    rg_read_saves();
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
    show_title();
#ifdef BANNER_SIZE /* the game has an illustrated title (art.title_banner) */
    ct_banner_setup(ct_banner, BANNER_SIZE, ct_bannermap, ct_bannerpal, STREET_ADDR, STREETMAP_ADDR);
#endif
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
        rg_vblank();
        if (hud != shown) {
            shown = hud;
            bgSetMapPtr(2, shown, SC_32x32);
        }
        ct_scroll_commit(camera, horizon, !title && !paused);
    }
    return 0;
}
