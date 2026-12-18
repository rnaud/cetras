/* Shared SNES arcade horizontal R-Type shmup runtime (v2):
 * 8-way normalized fixed-point flight, forgiving 8x8 cockpit core hitbox,
 * 12 player shots, physical R-Type Force Pod (dock/launch via L/R/X, bullet shield, boss ram),
 * Lv0/Lv1/Lv2 weapons, 32x32 charged Wave Cannon, 10 simultaneous enemies/turrets/destructible
 * terrain blocks, 12 enemy plasma orbs, 6 simultaneous 3-frame explosions, multi-phase 64x64 bosses,
 * hardware screen shake, hitstop, stereo polyphonic SPC700 SFX, and dual-slot journaled SRAM saves. */

#ifdef HAS_SCENE_SAVES
#ifndef PV
#include <snes/sram.h>
#endif
static u8 sh_journal[2][16];
static u16 sh_jslot, sh_saved, sh_saved_stage, sh_saved_power;

static u16 sh_valid_save(u8 *p) {
    if (p[0] != 67 || p[1] != 83 || p[2] != 2 || p[3] != SHMUP_STAGES)
        return 0;
    if (p[5] >= SHMUP_STAGES || p[6] > 3)
        return 0;
    return p[14] == sramChecksum(p, 14) && (p[14] ^ p[15]) == 255;
}

static void sh_read_saves(void) {
    u16 i, delta;
    sh_saved = sh_jslot = sh_saved_stage = sh_saved_power = 0;
#ifndef PV
    for (i = 0; i < 2; i++) {
        if (sramLoadOffset(sh_journal[i], 16, i << 4) != SRAM_OK || !sh_valid_save(sh_journal[i]))
            continue;
        delta = (sh_journal[i][4] - sh_journal[sh_jslot][4]) & 255;
        if (!sh_saved || (delta && delta < 128)) {
            sh_saved = 1;
            sh_jslot = i;
            sh_saved_stage = sh_journal[i][5];
            sh_saved_power = sh_journal[i][6];
        }
    }
#endif
}

static void sh_write_save(u16 stage, u16 power, u16 cleared) {
#ifndef PV
    u16 next = sh_saved ? (sh_jslot ^ 1) : 0;
    u8 *p = sh_journal[next];
    u16 i;
    for (i = 0; i < 16; i++)
        p[i] = 0;
    p[0] = 67;
    p[1] = 83;
    p[2] = 2;
    p[3] = SHMUP_STAGES;
    p[4] = sh_saved ? ((sh_journal[sh_jslot][4] + 1) & 255) : 1;
    p[5] = stage;
    p[6] = power;
    p[7] = cleared;
    p[14] = sramChecksum(p, 14);
    p[15] = p[14] ^ 255;
    if (sramSaveOffset(p, 16, next << 4) == SRAM_OK) {
        sh_saved = 1;
        sh_jslot = next;
        sh_saved_stage = stage;
        sh_saved_power = power;
    }
#else
    (void)stage; (void)power; (void)cleared;
#endif
}
#endif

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

#define SH_MAX_ENEMIES 10
#define SH_MAX_PSHOTS  12
#define SH_MAX_ESHOTS  12
#define SH_MAX_EXPS    6
#ifndef SHMUP_PLAYER_SPEED
#define SHMUP_PLAYER_SPEED 2
#endif
#ifndef SHMUP_CHARGE_TICKS
#define SHMUP_CHARGE_TICKS 20
#endif
#ifndef SHMUP_WAVE_DMG
#define SHMUP_WAVE_DMG 4
#endif

static u16 sh_stage_tick, sh_wave_idx, sh_power, sh_charge[2], sh_fire_cd[2];
static s16 sh_sub_x[2], sh_sub_y[2], sh_sub_x4[2], sh_sub_y4[2];
static u16 sh_muzzle[2];

/* Physical R-Type Force Pod: 0=none, 1=docked on front, 2=launched forward, 3=recalling */
static u16 sh_pod_state, sh_pod_ram_cd, sh_pod_flash;
static s16 sh_pod_x, sh_pod_y;

/* Player shots (up to 12): kind 0=torpedo, 1=twin laser, 2=spread/pod orb */
static u16 sh_ps_live[SH_MAX_PSHOTS], sh_ps_kind[SH_MAX_PSHOTS];
static s16 sh_ps_x[SH_MAX_PSHOTS], sh_ps_y[SH_MAX_PSHOTS], sh_ps_vx[SH_MAX_PSHOTS], sh_ps_vy[SH_MAX_PSHOTS];

/* Charged 32x32 R-Type Wave Cannon Beam (pierces enemies & terrain blocks, heavy boss blast) */
static u16 sh_wave_live, sh_wave_dmg;
static s16 sh_wave_x, sh_wave_y;

/* Active enemies, turrets & destructible terrain blocks (up to 10)
 * kind: 0=weaver, 1=striker, 2=powerup, 3=turret/mine, 4=diver/dart, 5=destructible block/reef */
static u16 sh_en_live[SH_MAX_ENEMIES], sh_en_kind[SH_MAX_ENEMIES], sh_en_hp[SH_MAX_ENEMIES];
static u16 sh_en_tick[SH_MAX_ENEMIES], sh_en_fire[SH_MAX_ENEMIES], sh_en_cd[SH_MAX_ENEMIES], sh_en_flash[SH_MAX_ENEMIES];
static s16 sh_en_x[SH_MAX_ENEMIES], sh_en_y[SH_MAX_ENEMIES], sh_en_y0[SH_MAX_ENEMIES], sh_en_spd[SH_MAX_ENEMIES];

/* Enemy plasma orbs (up to 12) */
static u16 sh_es_live[SH_MAX_ESHOTS], sh_es_big[SH_MAX_ESHOTS];
static s16 sh_es_x[SH_MAX_ESHOTS], sh_es_y[SH_MAX_ESHOTS], sh_es_vx[SH_MAX_ESHOTS], sh_es_vy[SH_MAX_ESHOTS];

/* 3-frame 32x32 animated explosions (up to 6) */
static u16 sh_ex_live[SH_MAX_EXPS], sh_ex_tick[SH_MAX_EXPS];
static s16 sh_ex_x[SH_MAX_EXPS], sh_ex_y[SH_MAX_EXPS];

/* 64x64 Boss state: 0=none, 1=entering, 2=active, 3=dying chain-explosions, 4=relic drop */
static u16 sh_boss_state, sh_boss_hp, sh_boss_max, sh_boss_tick, sh_boss_cd, sh_boss_flash, sh_boss_dir;
static u16 sh_boss_phase2, sh_boss_pat;
static s16 sh_boss_x, sh_boss_y;

/* Victory Relic drop after final boss */
static u16 sh_crown_live;
static s16 sh_crown_x, sh_crown_y;

/* HUD dirty & live bar trackers + 1-per-frame SFX priority queue (keeps SPC700 handshake <10 scanlines!) */
static u16 sh_hud_dirty, sh_warn_dirty, sh_wave_bar_shown, sh_boss_bar_shown;
static u16 sh_sfx_pri, sh_sfx_v, sh_sfx_smp, sh_sfx_pitch, sh_sfx_vol;
static s16 sh_sfx_x;
static u16 sh_en_active;
static const s8 sh_sin[16] = {0, 6, 11, 14, 16, 14, 11, 6, 0, -6, -11, -14, -16, -14, -11, -6};

static void sh_sfx(u16 voice, u16 sample, u16 pitch, u16 vol, s16 sx) {
#ifdef HAS_ARCADE_SFX
    /* Priority: roar/boom (vol>=110) > explosions/pickups > hits/shots; commit 1 APU call/frame */
    if (vol >= sh_sfx_pri) {
        sh_sfx_pri = vol;
        sh_sfx_v = voice;
        sh_sfx_smp = sample;
        sh_sfx_pitch = pitch;
        sh_sfx_vol = vol;
        sh_sfx_x = sx;
    }
#else
    (void)voice; (void)sample; (void)sx;
    note(pitch, vol);
#endif
}

static void sh_sfx_flush(void) {
#ifdef HAS_ARCADE_SFX
    if (sh_sfx_pri) {
        sfx_play(sh_sfx_v, sh_sfx_smp, sh_sfx_pitch, sh_sfx_vol, sh_sfx_x);
        sh_sfx_pri = 0;
    }
#endif
}

static void sh_shake(u16 dur, u16 mag) {
#ifdef HAS_ARCADE_SFX
    add_shake(dur, mag);
#else
    (void)dur; (void)mag;
#endif
}

static void sh_hitstop(u16 dur) {
#ifdef HAS_ARCADE_SFX
    add_hitstop(dur);
#else
    (void)dur;
#endif
}

static void sh_oam(u16 id, s16 x, s16 y, u16 tile, u16 pal, u16 large) {
    u8 *m = oamMemory + (id << 2);
    u8 *hi = oamMemory + 512 + (id >> 2);
    u8 sh = (u8)((id & 3) << 1);
    u8 mask = (u8)(3 << sh);
    if (x < -31 || x > 255 || y >= 224) {
        m[1] = 224;
        return;
    }
    m[0] = (u8)(x & 255);
    m[1] = (u8)y;
    m[2] = (u8)(tile & 255);
    m[3] = (u8)(0x30 | ((pal & 7) << 1) | ((tile >> 8) & 1));
    *hi = (u8)((*hi & ~mask) | ((((x < 0) ? 1 : 0) | (large ? 2 : 0)) << sh));
}

static void sh_oam8(u16 id, s16 x, s16 y, u8 tile, u8 attr) {
    u8 *m = oamMemory + (id << 2);
    if (x < 0 || x > 248 || y >= 224) {
        m[1] = 224;
        return;
    }
    m[0] = (u8)x;
    m[1] = (u8)y;
    m[2] = tile;
    m[3] = attr;
}

static void sh_big(u16 id, s16 x, s16 y, u16 slot, u16 pal) {
    sh_oam(id, x, y, ((slot & 28) << 4) + ((slot & 3) << 2), pal, 1);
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
}

static void sh_spawn_pshot(s16 x, s16 y, s16 vx, s16 vy, u16 kind) {
    u16 i;
    for (i = 0; i < SH_MAX_PSHOTS; i++) {
        if (!sh_ps_live[i]) {
            sh_ps_live[i] = 1;
            sh_ps_kind[i] = kind;
            sh_ps_x[i] = x;
            sh_ps_y[i] = y;
            sh_ps_vx[i] = vx;
            sh_ps_vy[i] = vy;
            return;
        }
    }
}

static void sh_spawn_eshot(s16 x, s16 y, s16 vx, s16 vy, u16 big_orb) {
    u16 i;
    for (i = 0; i < SH_MAX_ESHOTS; i++) {
        if (!sh_es_live[i]) {
            sh_es_live[i] = 1;
            sh_es_big[i] = big_orb;
            sh_es_x[i] = x;
            sh_es_y[i] = y;
            sh_es_vx[i] = vx;
            sh_es_vy[i] = vy;
            return;
        }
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
    sh_wave_live = 0;
    sh_boss_state = 0;
    sh_boss_hp = 0;
    sh_boss_max = sh_b_hp[st];
    sh_boss_tick = 0;
    sh_boss_cd = 24;
    sh_boss_flash = 0;
    sh_boss_dir = 0;
    sh_boss_phase2 = 0;
    sh_boss_pat = 0;
    sh_crown_live = 0;
    camera = 0;
    for (i = 0; i < SH_MAX_ENEMIES; i++) sh_en_live[i] = 0;
    for (i = 0; i < SH_MAX_PSHOTS; i++) sh_ps_live[i] = 0;
    for (i = 0; i < SH_MAX_ESHOTS; i++) sh_es_live[i] = 0;
    for (i = 0; i < SH_MAX_EXPS; i++) sh_ex_live[i] = 0;
    /* Clear OAM high-table size/sign bits once for small 8x8 slots 24..99 (bytes 518..536) */
    for (i = 518; i < 538; i++) oamMemory[i] = 0;
    sh_sub_x[0] = 44;  sh_sub_y[0] = 112;
    sh_sub_x[1] = 44;  sh_sub_y[1] = 144;
    sh_sub_x4[0] = 44 << 4;  sh_sub_y4[0] = 112 << 4;
    sh_sub_x4[1] = 44 << 4;  sh_sub_y4[1] = 144 << 4;
    sh_charge[0] = sh_charge[1] = 0;
    sh_fire_cd[0] = sh_fire_cd[1] = 0;
    sh_muzzle[0] = sh_muzzle[1] = 0;
    if (sh_power && !sh_pod_state) {
        sh_pod_state = 1;
        sh_pod_x = sh_sub_x[0] + 22;
        sh_pod_y = sh_sub_y[0];
    }
    players[0].x = 44;
    players[0].y20 = 112 * 20;
    players[1].x = 44;
    players[1].y20 = 144 * 20;
    sh_hud_dirty = 1;
    sh_warn_dirty = 0;
    sh_wave_bar_shown = 99;
    sh_boss_bar_shown = 99;
}

static void sh_reset(void) {
    scene_events = 0;
    scene_taken = 0;
    scene_shots_fired = 0;
    sh_power = 0;
    sh_pod_state = 0;
    sh_pod_ram_cd = 0;
    sh_pod_flash = 0;
    scene_upgrades = 0;
    hearts = 4;
    immunity = 0;
#ifdef HAS_SCENE_SAVES
    sh_read_saves();
    if (!title && (pad_keys[0] & KEY_X) && sh_saved && sh_saved_stage < SHMUP_STAGES) {
        sh_power = sh_saved_power;
        scene_upgrades = sh_power ? 15 : 0;
        if (sh_power) sh_pod_state = 1;
        sh_load_stage(sh_saved_stage);
        return;
    }
#endif
    sh_load_stage(0);
}

static void sh_hurt(u16 who) {
    if (immunity)
        return;
    immunity = 68;
    struck = who;
    sh_spawn_exp(sh_sub_x[who], sh_sub_y[who]);
    sh_shake(10, 3);
    sh_hitstop(2);
    sh_sfx(5, SFX_BOOM, 0x0B00, 122, sh_sub_x[who]);
    /* Real arcade stakes: getting hit downgrades Lv2->Lv1 (knocks docked pod loose) or destroys Lv1 Force Pod! */
    if (who == 0) {
        if (sh_power >= 2) {
            sh_power = 1;
            if (sh_pod_state == 1) sh_pod_state = 2;
        } else if (sh_power == 1) {
            sh_power = 0;
            sh_pod_state = 0;
            scene_upgrades = 0;
        }
    }
    if (!--hearts)
        show_title();
}

static void sh_damage_boss(u16 dmg) {
    if (sh_boss_state != 2)
        return;
    sh_boss_flash = 5;
    if (sh_boss_hp > dmg) {
        sh_boss_hp -= dmg;
        if (!sh_boss_phase2 && sh_boss_hp <= (sh_boss_max >> 1)) {
            sh_boss_phase2 = 1;
            sh_shake(14, 3);
            sh_sfx(6, SFX_ROAR, 0x0D00, 124, sh_boss_x);
        } else {
            sh_sfx(4, SFX_CLANG, 0x1200, 86, sh_boss_x);
        }
    } else {
        sh_boss_hp = 0;
        sh_boss_state = 3;
        sh_boss_tick = 0;
        scene_events |= (1u << scene_level);
        scene_taken++;
        sh_spawn_exp(sh_boss_x, sh_boss_y);
        sh_shake(28, 3);
        sh_hitstop(3);
        sh_sfx(5, SFX_BOOM, 0x0800, 127, sh_boss_x);
    }
}

static void sh_fire_weapons(u16 i) {
    s16 sx = sh_sub_x[i];
    s16 sy = sh_sub_y[i];
    scene_shots_fired++;
    sh_muzzle[i] = 3;
    if (sh_power >= 2) {
        sh_spawn_pshot(sx + 16, sy, 7, 0, 1);
        sh_spawn_pshot(sx + 12, sy - 6, 6, -1, 2);
        sh_spawn_pshot(sx + 12, sy + 6, 6, 1, 2);
        sh_spawn_pshot(sx + 10, sy - 10, 5, -2, 2);
        sh_spawn_pshot(sx + 10, sy + 10, 5, 2, 2);
        sh_sfx(3, SFX_ZAP, 0x1500, 86, sx);
    } else if (sh_power == 1) {
        sh_spawn_pshot(sx + 16, sy, 7, 0, 1);
        sh_spawn_pshot(sx + 12, sy - 6, 6, -1, 2);
        sh_spawn_pshot(sx + 12, sy + 6, 6, 1, 2);
        sh_sfx(3, SFX_ZAP, 0x1380, 84, sx);
    } else {
        sh_spawn_pshot(sx + 16, sy, 6, 0, 0);
        sh_sfx(3, SFX_ZAP, 0x1200, 80, sx);
    }
    /* Launched Force Pod fires its own synced forward plasma bolt! */
    if (i == 0 && sh_pod_state == 2) {
        sh_spawn_pshot(sh_pod_x + 14, sh_pod_y, 7, 0, 1);
    }
}

static void sh_step_players(void) {
    u16 i, pad, prev, fire, prev_y;
    s16 spd_c, spd_d, vx4, vy4;
    spd_c = (s16)(SHMUP_PLAYER_SPEED << 4);
    spd_d = (s16)((spd_c * 11) >> 4);
    for (i = 0; i < active; i++) {
        pad = pad_keys[i];
        prev = players[i].held;
        prev_y = prev & KEY_Y;
        players[i].held = pad;

        vx4 = 0;
        vy4 = 0;
        if (pad & KEY_LEFT)  vx4 = -1;
        if (pad & KEY_RIGHT) vx4 = 1;
        if (pad & KEY_UP)    vy4 = -1;
        if (pad & KEY_DOWN)  vy4 = 1;
        if (vx4 && vy4) {
            sh_sub_x4[i] += vx4 > 0 ? spd_d : -spd_d;
            sh_sub_y4[i] += vy4 > 0 ? spd_d : -spd_d;
        } else {
            if (vx4) sh_sub_x4[i] += vx4 > 0 ? spd_c : -spd_c;
            if (vy4) sh_sub_y4[i] += vy4 > 0 ? spd_c : -spd_c;
        }
        if (sh_sub_x4[i] < (22 << 4))  sh_sub_x4[i] = 22 << 4;
        if (sh_sub_x4[i] > (220 << 4)) sh_sub_x4[i] = 220 << 4;
        if (sh_sub_y4[i] < (46 << 4))  sh_sub_y4[i] = 46 << 4;
        if (sh_sub_y4[i] > (178 << 4)) sh_sub_y4[i] = 178 << 4;
        sh_sub_x[i] = sh_sub_x4[i] >> 4;
        sh_sub_y[i] = sh_sub_y4[i] >> 4;
        players[i].x = camera + sh_sub_x[i];
        players[i].y20 = sh_sub_y[i] * 20;
        players[i].grounded = 0;

        if (sh_fire_cd[i]) sh_fire_cd[i]--;
        if (sh_muzzle[i])  sh_muzzle[i]--;

        /* L, R, or X toggles physical Force Pod between Docked (front shield) and Launched (forward turret)! */
        if (i == 0 && sh_pod_state && ((pad & ~prev) & (KEY_L | KEY_R | KEY_X))) {
            sh_pod_state = (sh_pod_state == 1) ? 2 : 3;
            sh_sfx(7, SFX_CLANG, sh_pod_state == 2 ? 0x1600 : 0x1100, 96, sh_pod_x);
        }

        /* Press/hold Y: instant shot + charge WAVE gauge; release >= SHMUP_CHARGE_TICKS fires 32x32 Wave Cannon! */
        fire = (pad & KEY_Y) != 0;
        if (fire && !prev_y && !sh_fire_cd[i]) {
            sh_fire_cd[i] = 7;
            sh_fire_weapons(i);
        }
        if (fire) {
            if (sh_charge[i] < 40)
                sh_charge[i]++;
            if (!sh_fire_cd[i] && sh_charge[i] < SHMUP_CHARGE_TICKS) {
                sh_fire_cd[i] = 10;
                scene_shots_fired++;
                sh_spawn_pshot(sh_sub_x[i] + 16, sh_sub_y[i], sh_power ? 7 : 6, 0, sh_power ? 1 : 0);
                sh_sfx(3, SFX_ZAP, 0x1280, 72, sh_sub_x[i]);
            }
        } else {
            if (sh_charge[i] >= SHMUP_CHARGE_TICKS && !sh_wave_live) {
                sh_wave_live = 1;
                sh_wave_dmg = SHMUP_WAVE_DMG + (sh_power >= 2 ? 2 : 0);
                sh_wave_x = sh_sub_x[i] + 22;
                sh_wave_y = sh_sub_y[i];
                scene_shots_fired++;
                sh_shake(6, 2);
                sh_sfx(6, SFX_ROAR, 0x1400, 118, sh_sub_x[i]);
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
    u16 j;
    s16 dx, dy;
    if (!sh_pod_state)
        return;
    if (sh_pod_ram_cd) sh_pod_ram_cd--;
    if (sh_pod_flash)  sh_pod_flash--;
    if (sh_pod_state == 1) {
        sh_pod_x = sh_sub_x[0] + 22;
        sh_pod_y = sh_sub_y[0];
    } else if (sh_pod_state == 2) {
        s16 target_x = sh_sub_x[0] + 92;
        if (target_x > 218) target_x = 218;
        if (sh_pod_x < target_x - 3) sh_pod_x += 4;
        else if (sh_pod_x > target_x + 3) sh_pod_x -= 2;
        if (sh_pod_y < sh_sub_y[0] - 2) sh_pod_y += 2;
        else if (sh_pod_y > sh_sub_y[0] + 2) sh_pod_y -= 2;
    } else {
        s16 tx = sh_sub_x[0] + 22;
        if (sh_pod_x > tx + 4) sh_pod_x -= 5;
        else if (sh_pod_x < tx - 4) sh_pod_x += 5;
        else sh_pod_x = tx;
        if (sh_pod_y > sh_sub_y[0] + 3) sh_pod_y -= 4;
        else if (sh_pod_y < sh_sub_y[0] - 3) sh_pod_y += 4;
        else sh_pod_y = sh_sub_y[0];
        if (sh_pod_x == tx && sh_pod_y == sh_sub_y[0]) {
            sh_pod_state = 1;
            sh_sfx(7, SFX_CLANG, 0x1800, 88, sh_pod_x);
        }
    }
    if (!sh_pod_ram_cd) {
        for (j = 0; j < SH_MAX_ENEMIES; j++) {
            if (!sh_en_live[j] || sh_en_kind[j] == 2 || sh_en_kind[j] == 5) continue;
            dx = sh_pod_x - sh_en_x[j];
            dy = sh_pod_y - sh_en_y[j];
            if (dx >= -13 && dx <= 13 && dy >= -12 && dy <= 12) {
                sh_pod_ram_cd = (sh_pod_state == 2) ? 10 : 14;
                sh_pod_flash = 4;
                sh_en_flash[j] = 4;
                if (sh_en_hp[j] > 1) {
                    sh_en_hp[j] -= 1;
                    sh_sfx(4, SFX_CLANG, 0x1400, 84, sh_pod_x);
                } else {
                    sh_en_live[j] = 0;
                    scene_taken++;
                    sh_spawn_exp(sh_en_x[j], sh_en_y[j]);
                    sh_sfx(5, SFX_BOOM, 0x1200, 102, sh_en_x[j]);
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
    u16 i, j;
    s16 dx, dy;
    for (i = 0; i < SH_MAX_PSHOTS; i++) {
        if (!sh_ps_live[i]) continue;
        sh_ps_x[i] += sh_ps_vx[i];
        sh_ps_y[i] += sh_ps_vy[i];
        if (sh_ps_x[i] > 260 || sh_ps_y[i] < 40 || sh_ps_y[i] > 192) {
            sh_ps_live[i] = 0;
            continue;
        }
        if (sh_en_active) {
            for (j = 0; j < SH_MAX_ENEMIES; j++) {
                if (!sh_en_live[j] || sh_en_kind[j] == 2) continue;
                dx = sh_ps_x[i] - sh_en_x[j];
                dy = sh_ps_y[i] - sh_en_y[j];
                if (dx >= -16 && dx <= 16 && dy >= -15 && dy <= 15) {
                    u16 dmg = (sh_ps_kind[i] == 1) ? 2 : 1;
                    sh_ps_live[i] = 0;
                    sh_en_flash[j] = 4;
                    if (sh_en_hp[j] > dmg) {
                        sh_en_hp[j] -= dmg;
                        sh_sfx(4, SFX_CLANG, 0x1500, 76, sh_en_x[j]);
                    } else {
                        sh_en_live[j] = 0;
                        scene_taken++;
                        sh_spawn_exp(sh_en_x[j], sh_en_y[j]);
                        if (sh_en_kind[j] == 5 || sh_en_kind[j] == 3)
                            sh_shake(5, 2);
                        sh_sfx(5, SFX_BOOM, sh_en_kind[j] == 5 ? 0x0D00 : 0x1100, 106, sh_en_x[j]);
                    }
                    break;
                }
            }
            if (!sh_ps_live[i]) continue;
        }
        if (sh_boss_state == 2) {
            dx = sh_ps_x[i] - sh_boss_x;
            dy = sh_ps_y[i] - sh_boss_y;
            if (dx >= -30 && dx <= 28 && dy >= -28 && dy <= 28) {
                sh_ps_live[i] = 0;
                sh_damage_boss((sh_ps_kind[i] == 1) ? 2 : 1);
            }
        }
    }
    if (sh_wave_live) {
        sh_wave_x += 7;
        if (sh_wave_x > 268) {
            sh_wave_live = 0;
        } else {
            for (j = 0; j < SH_MAX_ENEMIES; j++) {
                if (!sh_en_live[j] || sh_en_kind[j] == 2) continue;
                dx = sh_wave_x - sh_en_x[j];
                dy = sh_wave_y - sh_en_y[j];
                if (dx >= -22 && dx <= 22 && dy >= -22 && dy <= 22) {
                    sh_en_live[j] = 0;
                    scene_taken++;
                    sh_spawn_exp(sh_en_x[j], sh_en_y[j]);
                    sh_shake(4, 2);
                    sh_sfx(5, SFX_BOOM, 0x0F00, 114, sh_en_x[j]);
                }
            }
            if (sh_boss_state == 2) {
                dx = sh_wave_x - sh_boss_x;
                dy = sh_wave_y - sh_boss_y;
                if (dx >= -34 && dx <= 30 && dy >= -32 && dy <= 32) {
                    sh_wave_live = 0;
                    sh_spawn_exp(sh_boss_x - 16, sh_wave_y);
                    sh_shake(8, 3);
                    sh_hitstop(2);
                    sh_sfx(5, SFX_BOOM, 0x0A00, 122, sh_boss_x);
                    sh_damage_boss(sh_wave_dmg);
                }
            }
        }
    }
}

static void sh_step_enemies(void) {
    u16 i, j, k;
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
        } else if (k == 2) {
            sh_en_x[i] -= (sh_en_spd[i] > 1 && (sh_en_tick[i] & 1)) ? sh_en_spd[i] - 1 : sh_en_spd[i];
            sh_en_y[i] = sh_en_y0[i] + (sh_sin[(sh_en_tick[i] >> 3) & 15] >> 2);
        } else if (k == 3 || k == 5) {
            sh_en_x[i] -= sh_en_spd[i];
        } else {
            sh_en_x[i] -= sh_en_spd[i];
            if (sh_en_x[i] > sh_sub_x[0] + 36) {
                if (sh_en_y[i] < sh_sub_y[0] - 2) sh_en_y[i]++;
                else if (sh_en_y[i] > sh_sub_y[0] + 2) sh_en_y[i]--;
            }
        }

        if (sh_en_x[i] < -24) {
            sh_en_live[i] = 0;
            continue;
        }

        if (sh_en_fire[i] && k != 2 && k != 5 && sh_en_x[i] < 242 && sh_en_x[i] > 56) {
            if (!--sh_en_cd[i]) {
                s16 vy = (sh_sub_y[0] > sh_en_y[i] + 12) ? 1 : (sh_sub_y[0] < sh_en_y[i] - 12 ? -1 : 0);
                sh_en_cd[i] = sh_en_fire[i];
                if (k == 3) {
                    sh_spawn_eshot(sh_en_x[i] - 10, sh_en_y[i] - 4, -3, vy - 1, 0);
                    sh_spawn_eshot(sh_en_x[i] - 10, sh_en_y[i] + 4, -3, vy + 1, 0);
                } else {
                    sh_spawn_eshot(sh_en_x[i] - 12, sh_en_y[i], k == 4 ? -4 : -3, vy, k == 1);
                }
                sh_sfx(4, SFX_ZAP, 0x0B80, 62, sh_en_x[i]);
            }
        }

        for (j = 0; j < active; j++) {
            dx = sh_sub_x[j] - sh_en_x[i];
            dy = sh_sub_y[j] - sh_en_y[i];
            if (k == 2) {
                if (dx >= -20 && dx <= 20 && dy >= -18 && dy <= 18) {
                    sh_en_live[i] = 0;
                    if (sh_power < 2) sh_power++;
                    if (!sh_pod_state) {
                        sh_pod_state = 1;
                        sh_pod_x = sh_sub_x[0] + 22;
                        sh_pod_y = sh_sub_y[0];
                    }
                    scene_upgrades |= 15;
                    if (hearts < 4) hearts++;
                    sh_sfx(7, SFX_CLANG, 0x1900, 110, sh_sub_x[j]);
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
    u16 i, j;
    s16 dx, dy;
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
            if (sh_boss_phase2 && (sh_boss_tick & 127) >= 88 && (sh_boss_tick & 127) < 112) {
                if (sh_boss_x > 154) sh_boss_x -= 3;
            } else if (sh_boss_x < 202) {
                sh_boss_x += 2;
            }
        } else if (bkind == 1) {
            sh_boss_x = 192 + sh_sin[(sh_boss_tick >> 3) & 15];
        } else {
            sh_boss_x = 198 + (sh_sin[(sh_boss_tick >> 4) & 15] >> 1);
        }

        if (!--sh_boss_cd) {
            sh_boss_cd = brate;
            sh_boss_pat++;
            if (bkind == 0) {
                if (sh_boss_phase2 && (sh_boss_pat & 1)) {
                    sh_spawn_eshot(sh_boss_x - 26, sh_boss_y, -4, 0, 1);
                    sh_spawn_eshot(sh_boss_x - 24, sh_boss_y - 10, -3, -1, 0);
                    sh_spawn_eshot(sh_boss_x - 24, sh_boss_y + 10, -3, 1, 0);
                    sh_spawn_eshot(sh_boss_x - 22, sh_boss_y - 18, -3, -2, 0);
                    sh_spawn_eshot(sh_boss_x - 22, sh_boss_y + 18, -3, 2, 0);
                } else {
                    sh_spawn_eshot(sh_boss_x - 26, sh_boss_y, -3, 0, 1);
                    sh_spawn_eshot(sh_boss_x - 24, sh_boss_y - 10, -3, -1, 0);
                    sh_spawn_eshot(sh_boss_x - 24, sh_boss_y + 10, -3, 1, 0);
                }
            } else if (bkind == 1) {
                if (sh_boss_phase2 && (sh_boss_pat & 1)) {
                    sh_spawn_eshot(sh_boss_x - 28, sh_boss_y - 18, -4, -1, 0);
                    sh_spawn_eshot(sh_boss_x - 28, sh_boss_y - 6,  -4, 0, 1);
                    sh_spawn_eshot(sh_boss_x - 28, sh_boss_y + 6,  -4, 0, 1);
                    sh_spawn_eshot(sh_boss_x - 28, sh_boss_y + 18, -4, 1, 0);
                } else {
                    sh_spawn_eshot(sh_boss_x - 28, sh_boss_y - 14, -4, 0, 0);
                    sh_spawn_eshot(sh_boss_x - 28, sh_boss_y + 14, -4, 0, 0);
                    sh_spawn_eshot(sh_boss_x - 26, sh_boss_y, -3, (sh_sub_y[0] > sh_boss_y ? 1 : -1), 1);
                }
            } else {
                if (sh_boss_phase2 && (sh_boss_pat & 3) == 3) {
                    sh_spawn_enemy_runtime(0, sh_boss_x - 24, sh_boss_y - 20, 1, 2, 0);
                    sh_spawn_enemy_runtime(0, sh_boss_x - 24, sh_boss_y + 20, 1, 2, 0);
                }
                sh_spawn_eshot(sh_boss_x - 26, sh_boss_y - 8, -3, -1, 1);
                sh_spawn_eshot(sh_boss_x - 26, sh_boss_y + 8, -3, 1, 1);
                sh_spawn_eshot(sh_boss_x - 24, sh_boss_y - 18, -3, -2, 0);
                sh_spawn_eshot(sh_boss_x - 24, sh_boss_y + 18, -3, 2, 0);
                if (sh_boss_phase2)
                    sh_spawn_eshot(sh_boss_x - 28, sh_boss_y, -4, (sh_sub_y[0] > sh_boss_y + 8 ? 1 : (sh_sub_y[0] < sh_boss_y - 8 ? -1 : 0)), 1);
            }
            sh_sfx(4, SFX_ZAP, 0x0900, 92, sh_boss_x);
        }

        for (j = 0; j < active; j++) {
            dx = sh_sub_x[j] - sh_boss_x;
            dy = sh_sub_y[j] - sh_boss_y;
            if (dx >= -30 && dx <= 26 && dy >= -26 && dy <= 26)
                sh_hurt(j);
        }
    } else if (sh_boss_state == 3) {
        sh_boss_tick++;
        if (sh_boss_tick == 4)  { sh_spawn_exp(sh_boss_x - 18, sh_boss_y - 16); sh_sfx(5, SFX_BOOM, 0x0A00, 120, sh_boss_x - 18); }
        if (sh_boss_tick == 12) { sh_spawn_exp(sh_boss_x + 16, sh_boss_y + 14); sh_sfx(6, SFX_BOOM, 0x0C00, 118, sh_boss_x + 16); }
        if (sh_boss_tick == 20) { sh_spawn_exp(sh_boss_x - 14, sh_boss_y + 16); sh_sfx(5, SFX_BOOM, 0x0900, 122, sh_boss_x - 14); }
        if (sh_boss_tick == 28) { sh_spawn_exp(sh_boss_x + 14, sh_boss_y - 16); sh_sfx(6, SFX_BOOM, 0x0B00, 120, sh_boss_x + 14); }
        if (sh_boss_tick == 35) { sh_spawn_exp(sh_boss_x, sh_boss_y);           sh_sfx(5, SFX_BOOM, 0x0780, 127, sh_boss_x); sh_shake(14, 3); }
        for (i = 0; i < SH_MAX_ESHOTS; i++) sh_es_live[i] = 0;
        for (i = 0; i < SH_MAX_ENEMIES; i++) sh_en_live[i] = 0;
        if (sh_boss_tick == 40 && scene_level + 1 < SHMUP_STAGES) {
#ifdef HAS_SCENE_SAVES
            sh_write_save(scene_level + 1, sh_power, (1u << (scene_level + 1)) - 1);
#endif
        }
        if (sh_boss_tick >= 44) {
            if (scene_level + 1 < SHMUP_STAGES) {
                u16 next_st = scene_level + 1;
                if (hearts < 4) hearts++;
                sh_sfx(7, SFX_CLANG, 0x1A00, 108, 128);
                sh_load_stage(next_st);
            } else {
                sh_boss_state = 4;
                sh_crown_live = 1;
                sh_crown_x = sh_boss_x;
                sh_crown_y = sh_boss_y;
                sh_boss_tick = 0;
                sh_sfx(7, SFX_CLANG, 0x1C00, 114, sh_boss_x);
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
#ifdef HAS_SCENE_SAVES
            sh_write_save(scene_level, sh_power, (1u << SHMUP_STAGES) - 1);
#endif
            result_dirty = clear = 1;
            hud = CLEARMAP_ADDR;
            sh_sfx(7, SFX_CLANG, 0x1E00, 118, 128);
        }
    }
}

static void sh_step_eshots(void) {
    u16 i, j;
    s16 dx, dy;
    for (i = 0; i < SH_MAX_ESHOTS; i++) {
        if (!sh_es_live[i]) continue;
        sh_es_x[i] += sh_es_vx[i];
        sh_es_y[i] += sh_es_vy[i];
        if (sh_es_x[i] < -12 || sh_es_x[i] > 268 || sh_es_y[i] < 36 || sh_es_y[i] > 196) {
            sh_es_live[i] = 0;
            continue;
        }
        /* Physical Force Pod blocks small 8x8 bullets only; big 16x16 plasma orbs PIERCE straight through! */
        if (sh_pod_state && !sh_es_big[i]) {
            dx = sh_pod_x - sh_es_x[i];
            dy = sh_pod_y - sh_es_y[i];
            if (dx >= -10 && dx <= 10 && dy >= -10 && dy <= 10) {
                sh_es_live[i] = 0;
                sh_pod_flash = 4;
                sh_sfx(4, SFX_CLANG, 0x1A00, 74, sh_pod_x);
                continue;
            }
        }
        for (j = 0; j < active; j++) {
            dx = sh_sub_x[j] - sh_es_x[i];
            dy = sh_sub_y[j] - sh_es_y[i];
            if (dx >= -6 && dx <= 6 && dy >= -5 && dy <= 5) {
                sh_es_live[i] = 0;
                sh_hurt(j);
                break;
            }
        }
    }
    for (i = 0; i < SH_MAX_EXPS; i++) {
        if (!sh_ex_live[i]) continue;
        sh_ex_tick[i]++;
        if (sh_ex_tick[i] >= 15)
            sh_ex_live[i] = 0;
    }
}

static void sh_step(void) {
    u16 i, base, cnt;
#ifdef HAS_ARCADE_SFX
    if (hitstop_ticks) {
        hitstop_ticks--;
        return;
    }
#endif
    if (immunity)
        immunity--;

    sh_stage_tick++;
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
        sh_warn_dirty = 1;
        sh_shake(8, 2);
        sh_sfx(6, SFX_ROAR, 0x0A00, 112, 220);
    }

    sh_step_pshots();
    if (sh_en_active)
        sh_step_enemies();
    sh_step_boss();
    sh_step_eshots();
    sh_sfx_flush();
}

static void sh_draw(void) {
    u16 i, hide, sub_slot, bslot, bpal;
    hide = title || clear;

    /* OAM 0..1: P1 & P2 Ships (32x32, animated thruster toggle) */
    sub_slot = (ticks >> 2) & 1;
    for (i = 0; i < 2; i++) {
        if (!hide && i < active && !(immunity && (ticks & 2)))
            sh_big(i, sh_sub_x[i] - 16, sh_sub_y[i] - 16, sub_slot, i);
        else
            oamMemory[(i << 2) + 1] = 224;
    }

    /* OAM 2: Physical R-Type Force Pod (OR Victory Relic during finale!) */
    if (!hide && sh_crown_live) {
        sh_big(2, sh_crown_x - 16, sh_crown_y - 16, 9, 2);
    } else if (!hide && sh_pod_state) {
        sh_big(2, sh_pod_x - 16, sh_pod_y - 16, 8, sh_pod_flash ? 7 : 2);
    } else {
        oamMemory[(2 << 2) + 1] = 224;
    }

    /* OAM 3..6: 64x64 Boss (4 stitched 32x32 quadrants) */
    if (!hide && (sh_boss_state == 1 || sh_boss_state == 2 || (sh_boss_state == 3 && (sh_boss_tick < 32) && !(sh_boss_tick & 2)))) {
        u16 bk = sh_b_kind[scene_level];
        bslot = 10 + (bk << 2);
        bpal = sh_boss_flash ? 2 : (sh_boss_phase2 && (ticks & 4) ? 7 : (bk == 1 ? 6 : 3));
        sh_big(3, sh_boss_x - 32, sh_boss_y - 32, bslot + 0, bpal);
        sh_big(4, sh_boss_x,      sh_boss_y - 32, bslot + 1, bpal);
        sh_big(5, sh_boss_x - 32, sh_boss_y,      bslot + 2, bpal);
        sh_big(6, sh_boss_x,      sh_boss_y,      bslot + 3, bpal);
    } else {
        for (i = 3; i <= 6; i++)
            oamMemory[(i << 2) + 1] = 224;
    }

    /* OAM 7..16: 10 Active Enemies, Turrets, Divers, Terrain Blocks & Power-Up Pods (32x32) */
    for (i = 0; i < SH_MAX_ENEMIES; i++) {
        if (!hide && sh_en_live[i]) {
            u16 k = sh_en_kind[i];
            u16 eslot = (k == 0) ? 6 : (k == 1 ? 7 : (k == 2 ? 8 : (k == 3 ? 23 : (k == 4 ? 24 : 25))));
            u16 epal = sh_en_flash[i] ? 2 : (k == 0 ? 3 : (k == 1 ? 6 : (k == 2 ? ((ticks & 4) ? 7 : 2) : (k == 3 ? 6 : (k == 4 ? 3 : 6)))));
            sh_big(7 + i, sh_en_x[i] - 16, sh_en_y[i] - 16, eslot, epal);
        } else {
            oamMemory[((7 + i) << 2) + 1] = 224;
        }
    }

    /* OAM 17: 32x32 R-Type Charged Crescent Wave Cannon Beam */
    if (!hide && sh_wave_live)
        sh_big(17, sh_wave_x - 16, sh_wave_y - 16, 2, 2);
    else
        oamMemory[(17 << 2) + 1] = 224;

    /* OAM 18..23: 6 simultaneous 3-frame 32x32 Explosions */
    for (i = 0; i < SH_MAX_EXPS; i++) {
        if (!hide && sh_ex_live[i]) {
            u16 frame = sh_ex_tick[i] >= 10 ? 2 : (sh_ex_tick[i] >= 5 ? 1 : 0);
            sh_big(18 + i, sh_ex_x[i] - 16, sh_ex_y[i] - 16, 3 + frame, 7);
        } else {
            oamMemory[((18 + i) << 2) + 1] = 224;
        }
    }

    /* OAM 24..27: 4 HUD Hearts (8x8) */
    for (i = 0; i < 4; i++) {
        if (!hide && i < hearts)
            sh_oam8(24 + i, 128 + (i << 3), 16, (u8)((ICON + 16) & 255), (u8)(0x38 | (((ICON + 16) >> 8) & 1)));
        else
            oamMemory[((24 + i) << 2) + 1] = 224;
    }

    /* OAM 28..51: 12 Player Plasma Shots (fast 4-byte writes, tile >= 256 -> attr 0x35 = pri3 pal2 bit8=1) */
    for (i = 0; i < SH_MAX_PSHOTS; i++) {
        u16 o = 28 + (i << 1);
        if (!hide && sh_ps_live[i]) {
            if (sh_ps_kind[i] == 2) {
                sh_oam8(o, sh_ps_x[i] - 4, sh_ps_y[i] - 4, (u8)(SH_PODSH & 255), 0x35);
                oamMemory[((o + 1) << 2) + 1] = 224;
            } else {
                u8 tl = (sh_ps_kind[i] == 1) ? (u8)(SH_TWIN_L & 255) : (u8)(SH_TORP_L & 255);
                sh_oam8(o,     sh_ps_x[i] - 8, sh_ps_y[i] - 4, tl,     0x35);
                sh_oam8(o + 1, sh_ps_x[i],     sh_ps_y[i] - 4, tl + 1, 0x35);
            }
        } else {
            oamMemory[(o << 2) + 1] = 224;
            oamMemory[((o + 1) << 2) + 1] = 224;
        }
    }

    /* OAM 52..99: 12 Enemy Crimson Plasma Orbs (fast 4-byte writes, attr 0x3F = pri3 pal7 bit8=1) */
    for (i = 0; i < SH_MAX_ESHOTS; i++) {
        u16 o = 52 + (i << 2);
        if (!hide && sh_es_live[i]) {
            if (sh_es_big[i]) {
                s16 ex = sh_es_x[i], ey = sh_es_y[i];
                sh_oam8(o,     ex - 8, ey - 8, (u8)(SH_ORB_TL & 255), 0x3F);
                sh_oam8(o + 1, ex,     ey - 8, (u8)(SH_ORB_TR & 255), 0x3F);
                sh_oam8(o + 2, ex - 8, ey,     (u8)(SH_ORB_BL & 255), 0x3F);
                sh_oam8(o + 3, ex,     ey,     (u8)(SH_ORB_BR & 255), 0x3F);
            } else {
                sh_oam8(o, sh_es_x[i] - 4, sh_es_y[i] - 4, (u8)(SH_ORB8 & 255), 0x3F);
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

    /* Telemetry for CETRAS replay & verification */
#ifndef PV
    oam_update_flag = 1;
#endif
    telemetry[49] = sh_boss_state;
    telemetry[50] = sh_boss_hp;
    telemetry[51] = sh_boss_x;
    telemetry[66] = scene_events;
    telemetry[67] = sh_boss_state ? 1 : 0;
    telemetry[68] = scene_taken;
    telemetry[69] = sh_power;
    telemetry[70] = active;
    telemetry[71] = !hearts;
    telemetry[102] = scene_level;
    telemetry[103] = scene_upgrades;
#ifdef HAS_SCENE_SAVES
    telemetry[104] = sh_saved;
#else
    telemetry[104] = 0;
#endif
    telemetry[105] = scene_shots_fired;
}

static void sh_vblank(void) {
    u16 wseg, bseg, k;
    if (title || clear || blanked) {
#ifndef PV
        while (REG_HVBJOY & 0x80) {
        }
#endif
        return;
    }
#ifdef HAS_HUD_FRAME
    /* Live 4-segment glowing cyan WAVE Charge Bar (Row 2, cols 21..24) */
    wseg = sh_charge[0] >> 3;
    if (wseg > 4) wseg = 4;
    if (sh_hud_dirty || wseg != sh_wave_bar_shown) {
        sh_wave_bar_shown = wseg;
        REG_VMAIN = 0x80;
        REG_VMADDL = (HUDMAP_ADDR + 64 + 21) & 255;
        REG_VMADDH = (HUDMAP_ADDR + 64 + 21) >> 8;
        for (k = 0; k < 4; k++) {
            REG_VMDATAL = (k < wseg) ? 19 : 18;
            REG_VMDATAH = (k < wseg) ? 0x28 : 0x2C;
        }
    }
    /* Live 5-segment crimson BOSS HP Bar (Row 2, cols 26..30, zero division!) */
    if (sh_boss_state == 1 || sh_boss_state == 2) {
        u16 scaled = (sh_boss_hp << 2) + sh_boss_hp;
        bseg = 0;
        if (sh_boss_hp) {
            bseg = 1;
            while (bseg < 5 && scaled > sh_boss_max) {
                scaled -= sh_boss_max;
                bseg++;
            }
        }
    } else {
        bseg = 0;
    }
    if (sh_hud_dirty || bseg != sh_boss_bar_shown) {
        sh_boss_bar_shown = bseg;
        REG_VMAIN = 0x80;
        REG_VMADDL = (HUDMAP_ADDR + 64 + 26) & 255;
        REG_VMADDH = (HUDMAP_ADDR + 64 + 26) >> 8;
        for (k = 0; k < 5; k++) {
            REG_VMDATAL = (k < bseg) ? 19 : 18;
            REG_VMDATAH = (k < bseg) ? 0x24 : 0x2C;
        }
    }
#endif
    if (sh_warn_dirty) {
        sh_warn_dirty = 0;
#ifdef LVLDLG_SIZE
        dmaCopyVram(ct_lvldlg + (SHMUP_STAGES + scene_level) * 56, HUDMAP_ADDR + 26 * 32 + 2, 56);
#endif
    }
    if (!sh_hud_dirty)
        return;
    sh_hud_dirty = 0;
#ifdef LVLHUD_SIZE
    dmaCopyVram(ct_lvlhud + scene_level * 44, HUDMAP_ADDR + 32 + 4, 22);
    dmaCopyVram(ct_lvlhud + scene_level * 44 + 22, HUDMAP_ADDR + 64 + 4, 22);
#endif
#ifdef LVLDLG_SIZE
    dmaCopyVram(ct_lvldlg + scene_level * 56, HUDMAP_ADDR + 26 * 32 + 2, 56);
#endif
#ifdef LVLPAL_SIZE
    dmaCopyCGram(ct_lvlpal + scene_level * 256, 0, 256);
#endif
}
