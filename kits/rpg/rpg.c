/* Turn-based JRPG kit for CETRAS, built on core/.
 *
 * Overworld rooms on BG1 (16x10 metatiles), a battle arena on BG2 and a
 * grimoire window on BG3; the kit flips layers between the two modes with
 * no reload. Two heroes, arts, items, guard, timed criticals, roaming
 * encounters, chests, an Eclipse boss and journaled saves.
 *
 * Controls: D-pad moves; B/Y talks, opens chests and confirms (press during
 * an attack lunge for a timed critical); X/A backs out; Start pauses.
 *
 * The generated project.h supplies assets, rooms, encounters and enemy
 * tables (tools/scene_rpg.py). Everything else comes from core. */
#include "cetras/core.h"
#include "project.h"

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
} Hero;
static Hero players[2];
static u16 title, clear, paused, hearts, active, ticks, grade, bonus;
static u16 hud, result_dirty, blanked;

static s16 rpg_px, rpg_py;

#ifdef HAS_SCENE_SAVES
/* Journal payload: room, level, xp, chest mask, defeat mask (2 bytes: bit
 * room * 2 + slot), cleared, and the player's position. */
static u16 rpg_saved, rpg_sv_room, rpg_sv_lv, rpg_sv_xp, rpg_sv_chest, rpg_sv_defeat;
static u16 rpg_sv_x, rpg_sv_y;

static void rpg_read_saves(void) {
    rpg_saved = rpg_sv_room = rpg_sv_lv = rpg_sv_xp = rpg_sv_chest = rpg_sv_defeat = 0;
    if (!ct_save_load())
        return;
    rpg_saved = 1;
    rpg_sv_room = ct_save_byte(0);
    rpg_sv_lv = ct_save_byte(1);
    rpg_sv_xp = ct_save_byte(2);
    rpg_sv_chest = ct_save_byte(3);
    rpg_sv_defeat = ct_save_byte(4) | ((u16)ct_save_byte(5) << 8);
    rpg_sv_x = ct_save_byte(7);
    rpg_sv_y = ct_save_byte(8);
}

static void rpg_write_save(u8 rm, u8 lv, u8 xp, u8 chests, u16 defeats, u8 cleared) {
    u8 payload[9];
    payload[0] = rm;
    payload[1] = lv;
    payload[2] = xp;
    payload[3] = chests;
    payload[4] = (u8)defeats;
    payload[5] = (u8)(defeats >> 8);
    payload[6] = cleared;
    payload[7] = (u8)rpg_px;
    payload[8] = (u8)rpg_py;
    if (ct_save_store(payload, 9)) {
        rpg_saved = 1;
        rpg_sv_room = rm;
        rpg_sv_lv = lv;
        rpg_sv_xp = xp;
        rpg_sv_chest = chests;
        rpg_sv_defeat = defeats;
        rpg_sv_x = payload[7];
        rpg_sv_y = payload[8];
    }
}
#endif

/* Battle phases */
#define RPGB_INTRO   0
#define RPGB_CMD     1
#define RPGB_ARTS    2
#define RPGB_H_ACT   3
#define RPGB_E_TURN  4
#define RPGB_WIN     5
#define RPGB_LOSE    6

/* State */
static u8 rpg_mode;          /* 0=Overworld, 1=Battle */
static u8 rpg_room, rpg_dir, rpg_walk_f, rpg_trans_cd;
static u16 rpg_tick;
static u8 rpg_chest_mask;    /* Bitmask of opened chests per room */
static u16 rpg_defeat_mask;  /* Bitmask of defeated roaming encounters (room*2 + slot) */
static u8 rpg_lv, rpg_xp, rpg_tonics, rpg_atk_bonus;
static u8 rpg_hp[2], rpg_mhp[2], rpg_mp[2], rpg_mmp[2]; /* 0=Lyra, 1=Cael */

/* Battle state */
static u8 rpg_b_phase, rpg_b_timer, rpg_b_enemy, rpg_b_slot;
static u8 rpg_b_ehp, rpg_b_ehp_vis, rpg_b_emhp, rpg_b_eatk, rpg_b_edef;
static u8 rpg_b_actor;       /* 0=Lyra, 1=Cael */
static u8 rpg_b_cursor, rpg_b_sub;
static u8 rpg_b_act_kind;    /* 0=Atk, 1=Art0, 2=Art1, 3=Item, 4=Guard */
static u8 rpg_b_guard[2];
static u8 rpg_b_eflash, rpg_b_hflash, rpg_b_fx_t, rpg_b_timed_ok;
static u8 rpg_b_boss_turn, rpg_b_boss_charge, rpg_b_broken;
static u8 rpg_b_last_dmg, rpg_b_last_crit, rpg_b_etgt;

/* Floating OAM Damage/Heal Popups + Typewriter Log + Hardware INIDISP Fade */
static u8 rpg_pop_t, rpg_pop_val, rpg_pop_kind; /* kind: 0=dmg, 1=crit/weak, 2=heal */
static s16 rpg_pop_x, rpg_pop_y;
static u8 rpg_log_vis, rpg_log_len, rpg_fade_t;

/* 16-entry triangle lunge X & parabolic hop Y LUTs + digit tile LUT (ROM) */
static const s8 rpg_lunge_x[16] = { 0, 5, 11, 17, 23, 27, 30, 32, 32, 28, 23, 18, 13, 8, 4, 0 };
static const s8 rpg_lunge_y[16] = { 0, -2, -5, -7, -9, -10, -10, -9, -8, -7, -6, -5, -3, -2, -1, 0 };
static const u16 rpg_dig_tile[10] = { 32, 34, 36, 38, 40, 42, 44, 46, 192, 194 };
static const s8 rpg_pop_arc[16] = { 0, -4, -8, -11, -13, -14, -14, -13, -12, -12, -13, -14, -15, -16, -17, -18 };

#if RPG_BACKDROPS > 1
/* Battle backdrops (scene.rpg encounters' battle_bg): the one in VRAM, the
 * one this fight wants, and the load step (0 idle, 1 palette only, 2-4 tiles
 * and map with the screen off). */
static u8 rpg_bg_loaded, rpg_bg_want, rpg_bg_step;
#endif

/* VBlank DMA staging buffers */
static u8 rpg_room_dirty, rpg_top_dirty, rpg_win_dirty, rpg_log_dirty, rpg_dlg_dirty;
static u16 rpg_top_r1[28], rpg_top_r2[28];
static u16 rpg_win_buf[256]; /* 8 rows x 32 cols = BG3 rows 20..27 */
static u16 rpg_dlg_buf[28];  /* 28 cols = BG3 row 26 overworld message */
static char rpg_log[29];
static u8 rpg_ow_msg_t;

/* 1-per-frame SFX queue */
static u16 rpg_sfx_pri, rpg_sfx_v, rpg_sfx_smp, rpg_sfx_pitch, rpg_sfx_vol;

static void rpg_sfx(u16 voice, u16 sample, u16 pitch, u16 vol) {
    if (ct_sound && voice >= rpg_sfx_pri) {
        rpg_sfx_pri = voice;
        rpg_sfx_v = voice;
        rpg_sfx_smp = sample;
        rpg_sfx_pitch = pitch;
        rpg_sfx_vol = vol;
    }
}

static void rpg_sfx_flush(void) {
    if (rpg_sfx_pri) {
        ct_sfx_now(rpg_sfx_v, rpg_sfx_smp, rpg_sfx_pitch, rpg_sfx_vol, 128);
        rpg_sfx_pri = 0;
    }
}

static u16 rpg_glyph(char c, u16 pal) {
    u16 attr = 0x2000 | (pal << 10);
    if (c >= 'A' && c <= 'Z') return attr | (u16)(91 + (c - 'A'));
    if (c >= '0' && c <= '9') return attr | (u16)(117 + (c - '0'));
    if (c == '-') return attr | 17;
    if (c == '.') return attr | 44;
    if (c == '>') return attr | 15; /* Starlight cursor emblem! */
    if (c == '#') return attr | 19; /* Solid HP bar fill */
    if (c == '_') return attr | 18; /* Empty HP bar socket */
    return attr | 127;
}

static void rpg_put(u16 *dst, u16 pos, const char *s, u16 pal) {
    u16 attr = 0x2000 | (pal << 10);
    while (*s) {
        char c = *s++;
        u16 t = 127;
        if (c >= 'A' && c <= 'Z') t = (u16)(91 + (c - 'A'));
        else if (c >= '0' && c <= '9') t = (u16)(117 + (c - '0'));
        else if (c == '-') t = 17;
        else if (c == '.') t = 44;
        else if (c == '>') t = 15;
        else if (c == '#') t = 19;
        else if (c == '_') t = 18;
        dst[pos++] = attr | t;
    }
}

static void rpg_put_num2(u16 *dst, u16 pos, u8 v, u16 pal) {
    u16 attr = 0x2000 | (pal << 10);
    u8 t = 0;
    while (v >= 10) { v -= 10; t++; }
    dst[pos] = attr | (u16)(t ? (117 + t) : 127);
    dst[pos + 1] = attr | (u16)(117 + v);
}

static void rpg_set_log(const char *s) {
    u8 i = 0;
    while (i < 28 && s[i]) { rpg_log[i] = s[i]; i++; }
    rpg_log_len = i;
    rpg_log_vis = 1; /* Typewriter reveal 1 char every 2 frames! */
    while (i < 28) rpg_log[i++] = ' ';
    rpg_log[28] = 0;
}

static void rpg_spawn_pop(s16 x, s16 y, u8 val, u8 kind) {
    rpg_pop_x = x;
    rpg_pop_y = y;
    rpg_pop_val = val > 99 ? 99 : val; /* two digits */
    rpg_pop_kind = kind;
    rpg_pop_t = 30;
}

static void rpg_set_ow_msg(const char *s) {
    u8 i = 0;
    while (i < 28 && s[i]) { rpg_dlg_buf[i] = rpg_glyph(s[i], 1); i++; }
    while (i < 28) rpg_dlg_buf[i++] = rpg_glyph(' ', 0);
    rpg_ow_msg_t = 120;
    rpg_dlg_dirty = 1;
}

static void rpg_refresh_top(void) {
    u16 i;
    for (i = 0; i < 28; i++) {
        rpg_top_r1[i] = 0x207F;
        rpg_top_r2[i] = 0x207F;
    }
    if (!rpg_mode) {
        /* Overworld JRPG Header right pane (cols 14..27 -> screen cols 16..29): "LV 1  TONIC 3" / "HP36 MP10 XP 0" */
        rpg_put(rpg_top_r1, 14, "LV ", 1);
        rpg_top_r1[17] = 0x2000 | (u16)(117 + rpg_lv);
        rpg_put(rpg_top_r1, 19, RPG_ITEM_LABEL, 2);
        rpg_top_r1[25] = 0x2400 | (u16)(117 + (rpg_tonics > 9 ? 9 : rpg_tonics));
        rpg_put(rpg_top_r2, 14, "HP", 3);
        rpg_put_num2(rpg_top_r2, 16, rpg_hp[0], 0);
        rpg_put(rpg_top_r2, 19, "MP", 2);
        rpg_put_num2(rpg_top_r2, 21, rpg_mp[0], 0);
        rpg_put(rpg_top_r2, 24, "XP", 1);
        rpg_put_num2(rpg_top_r2, 26, rpg_xp, 0);
    } else {
        /* Iconic FF6 / Chrono Trigger Centered Battle Enemy Nameplate + Wide 16-Tile Emerald HP Bar! */
        u16 bars = 0;
        const char *en = rpg_e_name[rpg_b_enemy];
        u16 len = 0, pad;
        while (en[len]) len++;
        pad = len < 28 ? ((28 - len) >> 1) : 0;
        if (rpg_b_ehp_vis && rpg_b_emhp) {
            bars = (u16)(((u16)rpg_b_ehp_vis * 16 + rpg_b_emhp - 1) / rpg_b_emhp);
            if (bars > 16) bars = 16;
        }
        rpg_put(rpg_top_r1, pad, en, rpg_e_boss[rpg_b_enemy] ? 1 : 2);
        rpg_put(rpg_top_r2, 4, "HP ", 1);
        for (i = 0; i < 16; i++) {
            rpg_top_r2[7 + i] = i < bars ? 0x2C13 : 0x2C12;
        }
    }
    rpg_top_dirty = 1;
}

static void rpg_build_battle_win(void) {
    u16 r, c;
    /* Fast constant clear of 8x32 battle grimoire window (rows 20..27) */
    for (r = 0; r < 256; r++) rpg_win_buf[r] = 0x207F;

    /* Gold filigree frame around rows 20..27 (local rows 0..7) */
    rpg_win_buf[0] = 0x2401;
    rpg_win_buf[31] = 0x6401;
    rpg_win_buf[7 * 32] = 0xA401;
    rpg_win_buf[7 * 32 + 31] = 0xE401;
    for (c = 1; c < 31; c++) {
        rpg_win_buf[c] = 0x2402;
        rpg_win_buf[2 * 32 + c] = 0x2405;
        rpg_win_buf[7 * 32 + c] = 0xA402;
    }
    for (r = 1; r < 7; r++) {
        rpg_win_buf[r * 32] = 0x2403;
        rpg_win_buf[r * 32 + 31] = 0x6403;
    }
    /* Vertical divider between command menu (cols 1..14) and party status (cols 16..30) */
    for (r = 3; r < 7; r++) rpg_win_buf[r * 32 + 15] = 0x2403;

    /* Row 1: Typewriter Live Battle Log Banner */
    {
        u8 li;
        for (li = 0; li < rpg_log_vis && li < 28; li++) {
            rpg_win_buf[32 + 2 + li] = rpg_glyph(rpg_log[li], 1);
        }
    }

    /* Left Pane (cols 2..14): Command Menu or Arts Sub-Menu */
    if (rpg_b_phase == RPGB_ARTS) {
        if (rpg_b_actor == 0) {
            rpg_put(rpg_win_buf, 3 * 32 + 3, RPG_ART11, rpg_mp[0] >= rpg_art_cost[0] ? 2 : 0);
            rpg_put(rpg_win_buf, 4 * 32 + 3, RPG_ART12, rpg_mp[0] >= rpg_art_cost[1] ? 3 : 0);
        } else {
            rpg_put(rpg_win_buf, 3 * 32 + 3, RPG_ART21, rpg_mp[1] >= rpg_art_cost[2] ? 1 : 0);
            rpg_put(rpg_win_buf, 4 * 32 + 3, RPG_ART22, rpg_mp[1] >= rpg_art_cost[3] ? 2 : 0);
        }
        rpg_put(rpg_win_buf, 5 * 32 + 3, "BACK", 0);
        rpg_win_buf[(3 + rpg_b_sub) * 32 + 2] = 0x240F;
    } else {
        rpg_put(rpg_win_buf, 3 * 32 + 3, "ATTACK", 0);
        rpg_put(rpg_win_buf, 4 * 32 + 3, "ARTS", 2);
        rpg_put(rpg_win_buf, 5 * 32 + 3, "ITEM", 3);
        rpg_put(rpg_win_buf, 6 * 32 + 3, "GUARD", 1);
        if (rpg_b_phase == RPGB_CMD) {
            rpg_win_buf[(3 + rpg_b_cursor) * 32 + 2] = 0x240F;
        }
    }

    /* Right Pane (cols 16..30): 2-Hero Party HP / MP Status */
    rpg_put(rpg_win_buf, 3 * 32 + 16, rpg_b_actor == 0 && rpg_b_phase <= RPGB_ARTS ? RPG_HERO1_SEL : RPG_HERO1_ROW,
            rpg_b_actor == 0 ? 1 : 0);
    rpg_put(rpg_win_buf, 3 * 32 + 22, "H", 3);
    rpg_put_num2(rpg_win_buf, 3 * 32 + 23, rpg_hp[0], rpg_hp[0] < 12 ? 1 : 0);
    rpg_put(rpg_win_buf, 3 * 32 + 26, "M", 2);
    rpg_put_num2(rpg_win_buf, 3 * 32 + 27, rpg_mp[0], 2);

    rpg_put(rpg_win_buf, 4 * 32 + 16, rpg_b_actor == 1 && rpg_b_phase <= RPGB_ARTS ? RPG_HERO2_SEL : RPG_HERO2_ROW,
            rpg_b_actor == 1 ? 1 : 0);
    rpg_put(rpg_win_buf, 4 * 32 + 22, "H", 3);
    rpg_put_num2(rpg_win_buf, 4 * 32 + 23, rpg_hp[1], rpg_hp[1] < 12 ? 1 : 0);
    rpg_put(rpg_win_buf, 4 * 32 + 26, "M", 2);
    rpg_put_num2(rpg_win_buf, 4 * 32 + 27, rpg_mp[1], 2);

    rpg_put(rpg_win_buf, 6 * 32 + 17, RPG_ITEM_LABEL, 3);
    rpg_win_buf[6 * 32 + 23] = 0x2400 | (u16)(117 + (rpg_tonics > 9 ? 9 : rpg_tonics));
    rpg_put(rpg_win_buf, 6 * 32 + 25, "LV ", 1);
    rpg_win_buf[6 * 32 + 28] = 0x2000 | (u16)(117 + rpg_lv);

    rpg_win_dirty = 1;
}

static void rpg_build_overworld_win(void) {
    u16 r, c;
    /* Rows 20..23 transparent so Overworld BG1 shows cleanly; rows 24..27 classic 4-row dialogue bar! */
    for (r = 0; r < 128; r++) rpg_win_buf[r] = 0;
    for (r = 128; r < 256; r++) rpg_win_buf[r] = 0x207F;
    rpg_win_buf[4 * 32] = 0x2401;
    rpg_win_buf[4 * 32 + 31] = 0x6401;
    rpg_win_buf[7 * 32] = 0xA401;
    rpg_win_buf[7 * 32 + 31] = 0xE401;
    for (c = 1; c < 31; c++) {
        rpg_win_buf[4 * 32 + c] = 0x2402;
        rpg_win_buf[7 * 32 + c] = 0xA402;
    }
    for (r = 5; r < 7; r++) {
        rpg_win_buf[r * 32] = 0x2403;
        rpg_win_buf[r * 32 + 31] = 0x6403;
    }
    rpg_win_buf[6 * 32 + 1] = 0x240F;
    rpg_win_buf[6 * 32 + 30] = 0x280F;
    rpg_win_dirty = 1;
}

static void rpg_oam(u8 slot, s16 x, s16 y, u16 tile, u16 pal, u8 large, u8 flip) {
    ct_oam(slot, x, y, tile, CT_OBJ_ATTR(pal, 2, flip ? CT_OBJ_HFLIP : 0), large);
}

static u8 rpg_tile_at(u8 rm, s16 x, s16 y) {
    s16 tx = x >> 4;
    s16 ty = (y - 32) >> 4;
    if (tx < 0 || tx >= 16 || ty < 0 || ty >= 10) return 1;
    return rpg_room_grids[(u16)rm * 160 + (u16)ty * 16 + (u16)tx];
}

static u8 rpg_solid_at(s16 x, s16 y) {
    u8 t = rpg_tile_at(rpg_room, x, y);
    if (t == 1 || t == 2 || t == 3 || t == 5) return 1;
    if (rpg_npcs[(u16)rpg_room * 4]) {
        s16 nx = (s16)rpg_npcs[(u16)rpg_room * 4 + 1];
        s16 ny = (s16)rpg_npcs[(u16)rpg_room * 4 + 2];
        if (x >= nx - 6 && x <= nx + 20 && y >= ny - 4 && y <= ny + 18) return 1;
    }
    return 0;
}

static void rpg_start_battle(u8 enemy_id, u8 slot) {
    rpg_mode = 1;
    rpg_b_enemy = enemy_id;
    rpg_b_slot = slot;
    rpg_b_emhp = rpg_e_hp[enemy_id];
    rpg_b_ehp = rpg_b_emhp;
    rpg_b_ehp_vis = rpg_b_emhp;
    rpg_b_eatk = rpg_e_atk[enemy_id];
    rpg_b_edef = rpg_e_def[enemy_id];
    rpg_b_phase = RPGB_INTRO;
    rpg_b_timer = 24;
    rpg_fade_t = 16; /* 16-frame hardware INIDISP fade-in! */
    rpg_pop_t = 0;
    rpg_b_etgt = 0;
    rpg_b_actor = 0;
    rpg_b_cursor = 0;
    rpg_b_sub = 0;
    rpg_b_guard[0] = 0;
    rpg_b_guard[1] = 0;
    rpg_b_eflash = 0;
    rpg_b_hflash = 0;
    rpg_b_fx_t = 0;
    rpg_b_timed_ok = 0;
    rpg_b_boss_turn = 0;
    rpg_b_boss_charge = 0;
    rpg_b_broken = 0;
#if RPG_BACKDROPS > 1
    /* A title screen restores the boot palettes, so the palette is always
     * sent; tiles and map only when the backdrop changes. */
    rpg_bg_want = rpg_enc_bg[(u16)rpg_room * 2 + slot];
    rpg_bg_step = rpg_bg_want == rpg_bg_loaded ? 1 : 4;
#endif
    if (rpg_e_boss[enemy_id]) {
        rpg_set_log(RPG_T_BOSS_ARRIVES);
        rpg_sfx(5, SFX_ROAR, 0x0C80, 124);
    } else {
        rpg_set_log(RPG_T_ENCOUNTER);
        rpg_sfx(4, SFX_ZAP, 0x1400, 110);
    }
    rpg_refresh_top();
    rpg_build_battle_win();
    scene_events++;
}

static void rpg_load_room(u8 rm, s16 nx, s16 ny) {
    rpg_room = rm;
    scene_level = rm;
    rpg_px = nx;
    rpg_py = ny;
    rpg_trans_cd = 10;
    rpg_room_dirty = 1;
    rpg_ow_msg_t = 0;
    rpg_refresh_top();
    rpg_build_overworld_win();
}

static void rpg_reset(void) {
    rpg_mode = 0;
    rpg_tick = 0;
    rpg_dir = 0;
    rpg_walk_f = 0;
    rpg_chest_mask = 0;
    rpg_defeat_mask = 0;
    rpg_lv = 1;
    rpg_xp = 0;
    rpg_tonics = 3;
    rpg_atk_bonus = 0;
    rpg_mhp[0] = rpg_hp[0] = RPG_HERO1_HP;
    rpg_mmp[0] = rpg_mp[0] = RPG_HERO1_MP;
    rpg_mhp[1] = rpg_hp[1] = RPG_HERO2_HP;
    rpg_mmp[1] = rpg_mp[1] = RPG_HERO2_MP;
    rpg_sfx_pri = 0;
    scene_events = 0;
    scene_taken = 0;
    scene_upgrades = 0;
    scene_live = 0;
    scene_shots_fired = 0;
    hearts = 4;
    rpg_load_room(RPG_START_ROOM, RPG_START_X, RPG_START_Y);
#ifdef RPG_OPENING /* scene.rpg.text.opening; empty shows the start room's dialogue */
    rpg_set_ow_msg(RPG_T_OPENING);
#endif
}

/* One level's gains (scene.rpg.party[].hp_per_level, mp_per_level). */
static void rpg_level_up(void) {
    u8 i;
    for (i = 0; i < 2; i++) {
        rpg_mhp[i] = (u8)(rpg_mhp[i] + rpg_party_hp_per_level[i]);
        rpg_mmp[i] = (u8)(rpg_mmp[i] + rpg_party_mp_per_level[i]);
    }
}

static void rpg_apply_hero_action(void) {
    u8 a = rpg_b_actor;
    u8 dmg = 0;
    u8 weak = 0;
    if (rpg_b_act_kind == 0) {
        /* Physical Attack (with 1.5x Timed-Hit Critical!) */
        u8 base = (u8)(rpg_party_atk[a] + rpg_lv * rpg_party_atk_per_level[a] + rpg_atk_bonus);
        u8 def = rpg_b_broken ? (rpg_b_edef >> 1) : rpg_b_edef;
        dmg = base > def ? (u8)(base - def) : 3;
        if (rpg_b_timed_ok) dmg = (u8)(dmg + (dmg >> 1));
        rpg_b_last_dmg = dmg;
        rpg_b_last_crit = rpg_b_timed_ok;
        if (rpg_b_ehp > dmg) rpg_b_ehp -= dmg; else rpg_b_ehp = 0;
        rpg_spawn_pop(rpg_e_boss[rpg_b_enemy] ? 70 : 62, rpg_e_boss[rpg_b_enemy] ? 82 : 92, dmg, rpg_b_timed_ok ? 1 : 0);
        rpg_b_eflash = 14;
        rpg_b_fx_t = 14;
        rpg_sfx(5, SFX_CLANG, rpg_b_timed_ok ? 0x1B00 : 0x1380, 120);
        if (rpg_b_timed_ok) {
            rpg_set_log(a == 0 ? RPG_T_CRIT_1 : RPG_T_CRIT_2);
            ct_shake(8, 2);
            ct_hitstop(2);
        } else {
            rpg_set_log(a == 0 ? RPG_T_ATTACK_1 : RPG_T_ATTACK_2);
        }
    } else if (rpg_b_act_kind <= 2) {
        /* Arts (scene.rpg.arts, tools/rpg_text.py): damage, heal or shred, with
         * the MP cost, power, level scaling and weakness bonus from data. */
        u8 k = (u8)(a * 2 + rpg_b_act_kind - 1);
        u8 fx = rpg_art_effect[k];
        if (rpg_mp[a] >= rpg_art_cost[k]) rpg_mp[a] -= rpg_art_cost[k];
        if (fx == 1) {
            u8 i;
            for (i = 0; i < 2; i++) {
                rpg_hp[i] = (u8)(rpg_hp[i] + rpg_art_power[k]);
                if (rpg_hp[i] > rpg_mhp[i]) rpg_hp[i] = rpg_mhp[i];
            }
            rpg_spawn_pop(176, 86, rpg_art_power[k], 2);
            rpg_set_log(rpg_art_log[k]);
            rpg_sfx(4, SFX_ZAP, 0x1A00, 112);
        } else {
            dmg = (u8)(rpg_art_power[k] + rpg_lv * rpg_art_per_level[k] + rpg_atk_bonus);
            if (rpg_art_weak[k] && rpg_e_weak[rpg_b_enemy]) { dmg = (u8)(dmg + (dmg >> 1)); weak = 1; }
            rpg_set_log(weak ? RPG_T_BOLT_WEAK : rpg_art_log[k]);
            if (rpg_b_ehp > dmg) rpg_b_ehp -= dmg; else rpg_b_ehp = 0;
            if (fx == 2) {
                /* Shred: halves the foe's defence and weakens its attacks for the battle. */
                rpg_b_broken = 1;
                rpg_spawn_pop(rpg_e_boss[rpg_b_enemy] ? 70 : 62, rpg_e_boss[rpg_b_enemy] ? 82 : 92, dmg, 1);
                rpg_b_eflash = 14;
                rpg_b_fx_t = 16;
                rpg_sfx(5, SFX_CLANG, 0x1100, 120);
            } else {
                rpg_spawn_pop(rpg_e_boss[rpg_b_enemy] ? 70 : 62, rpg_e_boss[rpg_b_enemy] ? 82 : 92, dmg, weak ? 1 : 0);
                rpg_b_eflash = 16;
                rpg_b_fx_t = 18;
                scene_shots_fired++;
                rpg_sfx(5, SFX_BOOM, 0x1580, 124);
                ct_shake(10, 2);
            }
        }
    } else if (rpg_b_act_kind == 3) {
        /* Item: Sun Tonic (+24 HP, +8 MP to both) */
        if (rpg_tonics) {
            u8 i;
            rpg_tonics--;
            for (i = 0; i < 2; i++) {
                rpg_hp[i] = (u8)(rpg_hp[i] + 24);
                if (rpg_hp[i] > rpg_mhp[i]) rpg_hp[i] = rpg_mhp[i];
                rpg_mp[i] = (u8)(rpg_mp[i] + 8);
                if (rpg_mp[i] > rpg_mmp[i]) rpg_mp[i] = rpg_mmp[i];
            }
            rpg_spawn_pop(176, 86, 24, 2);
            rpg_set_log(RPG_T_ITEM);
            rpg_sfx(4, SFX_ZAP, 0x1900, 112);
        }
    } else {
        /* Guard: Halves damage & recovers 4 MP */
        rpg_b_guard[a] = 1;
        rpg_mp[a] = (u8)(rpg_mp[a] + 4);
        if (rpg_mp[a] > rpg_mmp[a]) rpg_mp[a] = rpg_mmp[a];
        rpg_set_log(a == 0 ? RPG_T_GUARD_1 : RPG_T_GUARD_2);
        rpg_sfx(4, SFX_CLANG, 0x1680, 96);
    }
    rpg_refresh_top();
    rpg_build_battle_win();
}

static void rpg_step_enemy_turn(void) {
    u8 is_boss = rpg_e_boss[rpg_b_enemy];
    if (is_boss) {
        rpg_b_boss_turn++;
        if (rpg_b_boss_charge) {
            /* Massive AoE Eclipse Flare! */
            u8 i;
            rpg_b_boss_charge = 0;
            for (i = 0; i < 2; i++) {
                u8 d = (u8)(rpg_b_eatk + 6);
                if (rpg_b_broken && d > 4) d -= 4;
                if (rpg_b_guard[i]) d >>= 1;
                if (d < 2) d = 2;
                if (rpg_hp[i] > d) rpg_hp[i] -= d; else rpg_hp[i] = 1; /* keep fight tense */
                rpg_spawn_pop(180, 92, d, 1);
            }
            rpg_b_hflash = 16;
            rpg_set_log(RPG_T_BOSS_FLARE);
            rpg_sfx(5, SFX_BOOM, 0x0E00, 126);
            ct_shake(14, 3);
        } else if ((rpg_b_boss_turn % 3) == 2) {
            rpg_b_boss_charge = 1;
            rpg_set_log(RPG_T_BOSS_CHARGE);
            rpg_sfx(5, SFX_ROAR, 0x0D80, 120);
        } else {
            u8 tgt = rpg_b_etgt;
            u8 d = rpg_b_eatk;
            if (rpg_b_broken && d > 3) d -= 3;
            if (rpg_b_guard[tgt]) d >>= 1;
            if (d < 2) d = 2;
            if (rpg_hp[tgt] > d) rpg_hp[tgt] -= d; else rpg_hp[tgt] = 0;
            rpg_spawn_pop(tgt == 0 ? 176 : 196, tgt == 0 ? 86 : 110, d, 0);
            rpg_b_hflash = 14;
            rpg_set_log(tgt == 0 ? RPG_T_BOSS_HITS_1 : RPG_T_BOSS_HITS_2);
            rpg_sfx(5, SFX_BOOM, 0x1180, 118);
        }
    } else {
        u8 tgt = rpg_b_etgt;
        u8 d = rpg_b_eatk;
        if (rpg_b_guard[tgt]) d >>= 1;
        if (d < 2) d = 2;
        if (rpg_hp[tgt] > d) rpg_hp[tgt] -= d; else rpg_hp[tgt] = 0;
        rpg_spawn_pop(tgt == 0 ? 176 : 196, tgt == 0 ? 86 : 110, d, 0);
        rpg_b_hflash = 12;
        rpg_set_log(tgt == 0 ? RPG_T_FOE_HITS_1 : RPG_T_FOE_HITS_2);
        rpg_sfx(5, SFX_BOOM, 0x1200, 112);
    }
    rpg_b_etgt ^= 1;
    rpg_b_guard[0] = 0;
    rpg_b_guard[1] = 0;
    /* Update hearts telemetry from party average */
    hearts = (u16)((rpg_hp[0] + rpg_hp[1]) > 40 ? 4 : ((rpg_hp[0] + rpg_hp[1]) > 20 ? 3 : ((rpg_hp[0] + rpg_hp[1]) > 0 ? 1 : 0)));
    rpg_refresh_top();
    rpg_build_battle_win();
}

static void rpg_step_battle(u16 trig) {
    if (rpg_b_eflash) rpg_b_eflash--;
    if (rpg_b_hflash) rpg_b_hflash--;
    if (rpg_b_fx_t) rpg_b_fx_t--;
    if (rpg_pop_t) rpg_pop_t--;
    /* Rolling enemy HP gauge smoothly drains toward target HP! */
    if (rpg_b_ehp_vis > rpg_b_ehp) {
        u8 step = (u8)((rpg_b_ehp_vis - rpg_b_ehp) > 8 ? 2 : 1);
        rpg_b_ehp_vis = (u8)(rpg_b_ehp_vis - step);
        rpg_refresh_top();
    }
    /* Typewriter battle log reveal (1 char / 2f, updates ONLY 1-row log slice -> 0 skipped frames!) */
    if (rpg_log_vis < rpg_log_len) {
        if (trig & (KEY_B | KEY_Y | KEY_A)) {
            u8 li;
            for (li = rpg_log_vis; li < rpg_log_len && li < 28; li++)
                rpg_win_buf[32 + 2 + li] = rpg_glyph(rpg_log[li], 1);
            rpg_log_vis = rpg_log_len;
            rpg_log_dirty = 1;
        } else if ((rpg_tick & 1) == 0) {
            char ch = rpg_log[rpg_log_vis];
            rpg_win_buf[32 + 2 + rpg_log_vis] = rpg_glyph(ch, 1);
            rpg_log_vis++;
            if (ch != ' ' && (rpg_log_vis & 1)) rpg_sfx(3, SFX_ZAP, 0x1F00, 48);
            rpg_log_dirty = 1;
        }
    }

    if (rpg_b_phase == RPGB_INTRO) {
        if (rpg_b_timer) { rpg_b_timer--; return; }
        rpg_b_phase = RPGB_CMD;
        rpg_set_log(RPG_T_TURN_1);
        rpg_build_battle_win();
        return;
    }

    if (rpg_b_phase == RPGB_CMD) {
        if (trig & KEY_UP) {
            rpg_b_cursor = (u8)((rpg_b_cursor + 3) & 3);
            rpg_sfx(4, SFX_ZAP, 0x1C00, 80);
            rpg_build_battle_win();
        } else if (trig & KEY_DOWN) {
            rpg_b_cursor = (u8)((rpg_b_cursor + 1) & 3);
            rpg_sfx(4, SFX_ZAP, 0x1C00, 80);
            rpg_build_battle_win();
        } else if (trig & (KEY_B | KEY_Y | KEY_A)) {
            if (rpg_b_cursor == 1) {
                rpg_b_phase = RPGB_ARTS;
                rpg_b_sub = 0;
                rpg_sfx(4, SFX_ZAP, 0x1D00, 88);
                rpg_build_battle_win();
            } else if (rpg_b_cursor == 2 && !rpg_tonics) {
                rpg_set_log(RPG_T_NO_ITEM);
                rpg_sfx(4, SFX_CLANG, 0x0C00, 84);
                rpg_build_battle_win();
            } else {
                rpg_b_act_kind = rpg_b_cursor == 0 ? 0 : (rpg_b_cursor == 2 ? 3 : 4);
                rpg_b_phase = RPGB_H_ACT;
                rpg_b_timer = 22;
                rpg_b_timed_ok = 0;
                if (rpg_b_act_kind == 0) {
                    rpg_set_log(RPG_T_AIM);
                    rpg_build_battle_win();
                } else {
                    rpg_apply_hero_action();
                }
            }
        }
        return;
    }

    if (rpg_b_phase == RPGB_ARTS) {
        if (trig & KEY_UP) {
            rpg_b_sub = (u8)(rpg_b_sub ? rpg_b_sub - 1 : 2);
            rpg_sfx(4, SFX_ZAP, 0x1C00, 80);
            rpg_build_battle_win();
        } else if (trig & KEY_DOWN) {
            rpg_b_sub = (u8)(rpg_b_sub >= 2 ? 0 : rpg_b_sub + 1);
            rpg_sfx(4, SFX_ZAP, 0x1C00, 80);
            rpg_build_battle_win();
        } else if (trig & KEY_X) {
            rpg_b_phase = RPGB_CMD;
            rpg_build_battle_win();
        } else if (trig & (KEY_B | KEY_Y | KEY_A)) {
            if (rpg_b_sub == 2) {
                rpg_b_phase = RPGB_CMD;
                rpg_build_battle_win();
            } else {
                u8 cost = rpg_art_cost[rpg_b_actor * 2 + rpg_b_sub];
                if (rpg_mp[rpg_b_actor] < cost) {
                    rpg_set_log(RPG_T_LOW_MP);
                    rpg_sfx(4, SFX_CLANG, 0x0C00, 84);
                    rpg_build_battle_win();
                } else {
                    rpg_b_act_kind = (u8)(1 + rpg_b_sub);
                    rpg_b_phase = RPGB_H_ACT;
                    rpg_b_timer = 24;
                    rpg_apply_hero_action();
                }
            }
        }
        return;
    }

    if (rpg_b_phase == RPGB_H_ACT) {
        if (rpg_b_act_kind == 0 && rpg_b_timer > 10) {
            if ((trig & (KEY_Y | KEY_B)) && rpg_b_timer <= 19) rpg_b_timed_ok = 1;
            rpg_b_timer--;
            if (rpg_b_timer == 10) rpg_apply_hero_action();
            return;
        }
        if (rpg_b_timer) { rpg_b_timer--; return; }
        if (!rpg_b_ehp) {
            u8 xp_gain = rpg_e_xp[rpg_b_enemy];
            rpg_xp = (u8)(rpg_xp + xp_gain);
            if (rpg_xp > 99) rpg_xp = 99;
            if (rpg_lv <= 3 && rpg_xp >= rpg_lv_xp[rpg_lv - 1]) {
                rpg_lv++;
                rpg_level_up();
                rpg_hp[0] = rpg_mhp[0]; rpg_hp[1] = rpg_mhp[1];
                rpg_mp[0] = rpg_mmp[0]; rpg_mp[1] = rpg_mmp[1];
                rpg_set_log(RPG_T_LEVEL_UP);
                rpg_sfx(5, SFX_ZAP, 0x1E00, 124);
            } else {
                rpg_set_log(RPG_T_VICTORY);
                rpg_sfx(5, SFX_CLANG, 0x1A00, 120);
            }
            rpg_b_phase = RPGB_WIN;
            rpg_b_timer = 40;
            rpg_refresh_top();
            rpg_build_battle_win();
            return;
        }
        /* Next hero or Enemy Turn */
        if (rpg_b_actor == 0 && rpg_hp[1] > 0) {
            rpg_b_actor = 1;
            rpg_b_phase = RPGB_CMD;
            rpg_b_cursor = 0;
            rpg_set_log(RPG_T_TURN_2);
            rpg_build_battle_win();
        } else {
            rpg_b_phase = RPGB_E_TURN;
            rpg_b_timer = 28;
            /* Damage now lands at peak of enemy lunge (timer == 14)! */
        }
        return;
    }

    if (rpg_b_phase == RPGB_E_TURN) {
        if (rpg_b_timer) {
            rpg_b_timer--;
            if (rpg_b_timer == 14) rpg_step_enemy_turn();
            return;
        }
        if (!rpg_hp[0] && !rpg_hp[1]) {
            rpg_b_phase = RPGB_LOSE;
            rpg_b_timer = 45;
            rpg_set_log(RPG_T_FALLEN);
            rpg_build_battle_win();
            return;
        }
        rpg_b_actor = rpg_hp[0] ? 0 : 1;
        rpg_b_phase = RPGB_CMD;
        rpg_b_cursor = 0;
        rpg_set_log(rpg_b_actor == 0 ? RPG_T_TURN_1 : RPG_T_TURN_2);
        rpg_build_battle_win();
        return;
    }

    if (rpg_b_phase == RPGB_WIN) {
        if (rpg_b_timer) { rpg_b_timer--; return; }
        rpg_defeat_mask |= (u16)1 << (rpg_room * 2 + rpg_b_slot);
        scene_taken++;
        scene_events++;
#ifdef HAS_SCENE_SAVES
        rpg_write_save(rpg_room, rpg_lv, rpg_xp, rpg_chest_mask, rpg_defeat_mask,
                       rpg_e_boss[rpg_b_enemy] ? 1 : 0);
#endif
        if (rpg_e_boss[rpg_b_enemy]) {
            rpg_mode = 0;
            grade = rpg_lv >= 2 ? 3 : 2;
            bonus = (u16)rpg_xp * 10 + (u16)scene_taken * 100;
            result_dirty = clear = 1;
            hud = CLEARMAP_ADDR;
            return;
        }
        rpg_mode = 0;
        rpg_fade_t = 12;
        rpg_room_dirty = 1;
        rpg_refresh_top();
        rpg_build_overworld_win();
        rpg_set_ow_msg(RPG_T_PATH_CLEAR);
        return;
    }

    if (rpg_b_phase == RPGB_LOSE) {
        if (rpg_b_timer) { rpg_b_timer--; return; }
        /* Safe JRPG sanctuary return with full HP/MP */
        rpg_hp[0] = rpg_mhp[0]; rpg_hp[1] = rpg_mhp[1];
        rpg_mp[0] = rpg_mmp[0]; rpg_mp[1] = rpg_mmp[1];
        rpg_mode = 0;
        rpg_load_room(RPG_START_ROOM, RPG_START_X, RPG_START_Y);
        rpg_set_ow_msg(RPG_T_RESTORED);
    }
}

static void rpg_step_overworld(u16 pad, u16 trig) {
    s16 dx = 0, dy = 0, nx, ny;
    u8 i;
    if (rpg_trans_cd) rpg_trans_cd--;
    if (rpg_ow_msg_t) rpg_ow_msg_t--;

    if (pad & KEY_LEFT) { dx = -2; rpg_dir = 3; }
    else if (pad & KEY_RIGHT) { dx = 2; rpg_dir = 1; }
    if (pad & KEY_UP) { dy = -2; rpg_dir = 2; }
    else if (pad & KEY_DOWN) { dy = 2; rpg_dir = 0; }

    if (dx || dy) {
        rpg_walk_f++;
        nx = rpg_px + dx;
        ny = rpg_py + dy;
        /* Check room exits along borders */
        if (!rpg_trans_cd) {
            u8 ex_n = rpg_exits[(u16)rpg_room * 4 + 0];
            u8 ex_s = rpg_exits[(u16)rpg_room * 4 + 1];
            u8 ex_w = rpg_exits[(u16)rpg_room * 4 + 2];
            u8 ex_e = rpg_exits[(u16)rpg_room * 4 + 3];
            if (nx < 8 && ex_w != 255) { rpg_load_room(ex_w, 228, rpg_py); return; }
            if (nx > 232 && ex_e != 255) { rpg_load_room(ex_e, 14, rpg_py); return; }
            if (ny < 36 && ex_n != 255) { rpg_load_room(ex_n, rpg_px, 172); return; }
            if (ny > 176 && ex_s != 255) { rpg_load_room(ex_s, rpg_px, 44); return; }
        }
        /* Axis-separated tile collision (12x10 foot hitbox) */
        if (dx && !rpg_solid_at(nx + 2, rpg_py + 6) && !rpg_solid_at(nx + 13, rpg_py + 6) &&
            !rpg_solid_at(nx + 2, rpg_py + 14) && !rpg_solid_at(nx + 13, rpg_py + 14)) {
            rpg_px = nx;
        }
        if (dy && !rpg_solid_at(rpg_px + 2, ny + 6) && !rpg_solid_at(rpg_px + 13, ny + 6) &&
            !rpg_solid_at(rpg_px + 2, ny + 14) && !rpg_solid_at(rpg_px + 13, ny + 14)) {
            rpg_py = ny;
        }
    }

    /* Interact (B / Y / A): Talk to Elder, Heal at Star-Fountain, or Open Treasure Chest! */
    if (trig & (KEY_B | KEY_Y | KEY_A)) {
        s16 fx = rpg_px + 8 + (rpg_dir == 1 ? 14 : (rpg_dir == 3 ? -14 : 0));
        s16 fy = rpg_py + 8 + (rpg_dir == 0 ? 14 : (rpg_dir == 2 ? -14 : 0));
        u8 ft = rpg_tile_at(rpg_room, fx, fy);
        /* Check NPC proximity */
        if (rpg_npcs[(u16)rpg_room * 4]) {
            s16 ex = (s16)rpg_npcs[(u16)rpg_room * 4 + 1] + 8;
            s16 ey = (s16)rpg_npcs[(u16)rpg_room * 4 + 2] + 8;
            s16 adx = (rpg_px + 8) - ex; if (adx < 0) adx = -adx;
            s16 ady = (rpg_py + 8) - ey; if (ady < 0) ady = -ady;
            if (adx + ady < 32) {
                rpg_hp[0] = rpg_mhp[0]; rpg_hp[1] = rpg_mhp[1];
                rpg_mp[0] = rpg_mmp[0]; rpg_mp[1] = rpg_mmp[1];
                rpg_set_ow_msg(rpg_npc_lines[rpg_npcs[(u16)rpg_room * 4 + 3]]);
                rpg_sfx(4, SFX_ZAP, 0x1A80, 108);
                rpg_refresh_top();
                scene_events++;
                return;
            }
        }
        /* Check Healing Star-Fountain */
        if (ft == 3 || rpg_tile_at(rpg_room, rpg_px + 8, rpg_py - 4) == 3 ||
            rpg_tile_at(rpg_room, rpg_px + 8, rpg_py + 20) == 3) {
            rpg_hp[0] = rpg_mhp[0]; rpg_hp[1] = rpg_mhp[1];
            rpg_mp[0] = rpg_mmp[0]; rpg_mp[1] = rpg_mmp[1];
            rpg_set_ow_msg(RPG_T_FOUNTAIN);
            rpg_sfx(4, SFX_ZAP, 0x1C00, 114);
            rpg_refresh_top();
            scene_events++;
            return;
        }
        /* Check Treasure Chest */
        if (rpg_chests[(u16)rpg_room * 4] && !(rpg_chest_mask & (1 << rpg_room))) {
            s16 cx = (s16)rpg_chests[(u16)rpg_room * 4 + 1] * 16 + 8;
            s16 cy = (s16)rpg_chests[(u16)rpg_room * 4 + 2] * 16 + 32 + 8;
            s16 adx = (rpg_px + 8) - cx; if (adx < 0) adx = -adx;
            s16 ady = (rpg_py + 8) - cy; if (ady < 0) ady = -ady;
            if (adx + ady < 32) {
                u8 rew = rpg_chests[(u16)rpg_room * 4 + 3];
                rpg_chest_mask |= (u8)(1 << rpg_room);
                scene_upgrades |= (u16)(1 << rpg_room);
                if (rew == 1) {
                    rpg_atk_bonus += 3;
                    rpg_set_ow_msg(RPG_T_CHEST_CHARM);
                } else {
                    rpg_tonics += 2;
                    rpg_set_ow_msg(RPG_T_CHEST_ITEMS);
                }
                rpg_sfx(5, SFX_CLANG, 0x1A80, 116);
                rpg_room_dirty = 1;
                rpg_refresh_top();
                scene_events++;
#ifdef HAS_SCENE_SAVES
                rpg_write_save(rpg_room, rpg_lv, rpg_xp, rpg_chest_mask, rpg_defeat_mask, 0);
#endif
                return;
            }
        }
    }

    /* Check Roaming Enemy Encounters (2 slots per room) */
    for (i = 0; i < 2; i++) {
        u8 eid = rpg_encs[(u16)rpg_room * 6 + i * 3];
        if (eid == 255 || (rpg_defeat_mask & ((u16)1 << (rpg_room * 2 + i)))) continue;
        {
            s16 ex = (s16)rpg_encs[(u16)rpg_room * 6 + i * 3 + 1];
            s16 ey = (s16)rpg_encs[(u16)rpg_room * 6 + i * 3 + 2];
            s16 bob = (s16)((((rpg_tick >> 3) + i * 7) & 15) < 8 ? 2 : -2);
            s16 adx = (rpg_px + 8) - (ex + (rpg_e_boss[eid] ? 16 : 8));
            s16 ady = (rpg_py + 8) - (ey + bob + (rpg_e_boss[eid] ? 16 : 8));
            if (adx < 0) adx = -adx;
            if (ady < 0) ady = -ady;
            if (adx < (rpg_e_boss[eid] ? 24 : 15) && ady < (rpg_e_boss[eid] ? 24 : 15)) {
                rpg_start_battle(eid, i);
                return;
            }
        }
    }
}

static void rpg_step(void) {
    u16 pad = pad_keys[0];
    u16 prev = players[0].held;
    u16 trig = pad & ~prev;
    players[0].held = pad;
    rpg_tick++;
    if (rpg_fade_t) rpg_fade_t--;

    if (rpg_mode) rpg_step_battle(trig);
    else rpg_step_overworld(pad, trig);

    players[0].x = rpg_px;
    players[0].y20 = rpg_py * 20;
    rpg_sfx_flush();
}

static void rpg_draw(void) {
    u8 oam = 0, i;
    u8 hide = title || clear;

    if (!hide) {
        if (!rpg_mode) {
            /* Overworld: Lyra + NPC + Roaming Encounters + Chest Star-Sparkle */
            u16 ltile = 0;
            u8 lflip = 0;
            if (rpg_dir == 2) ltile = 4;
            else if (rpg_dir == 1) ltile = (rpg_walk_f & 8) ? 204 : 6; /* hero_side_walk */
            else if (rpg_dir == 3) { ltile = (rpg_walk_f & 8) ? 204 : 6; lflip = 1; }
            else ltile = (rpg_walk_f & 8) ? 2 : 0;
            rpg_oam(oam++, rpg_px, rpg_py, ltile, 0, 0, lflip);

            if (rpg_npcs[(u16)rpg_room * 4]) {
                rpg_oam(oam++, (s16)rpg_npcs[(u16)rpg_room * 4 + 1],
                        (s16)rpg_npcs[(u16)rpg_room * 4 + 2], 8, 1, 0, 0);
            }
            for (i = 0; i < 2; i++) {
                u8 eid = rpg_encs[(u16)rpg_room * 6 + i * 3];
                if (eid == 255 || (rpg_defeat_mask & ((u16)1 << (rpg_room * 2 + i)))) continue;
                {
                    s16 ex = (s16)rpg_encs[(u16)rpg_room * 6 + i * 3 + 1];
                    s16 ey = (s16)rpg_encs[(u16)rpg_room * 6 + i * 3 + 2];
                    s16 bob = (s16)((((rpg_tick >> 3) + i * 7) & 15) < 8 ? 2 : -2);
                    if (rpg_e_boss[eid]) {
                        rpg_oam(oam++, ex, ey + bob, 140, 7, 1, 0);
                    } else {
                        rpg_oam(oam++, ex, ey + bob, rpg_e_owt[eid], rpg_e_pal[eid], 0, (rpg_tick & 32) ? 1 : 0);
                    }
                }
            }
            if (rpg_chests[(u16)rpg_room * 4] && !(rpg_chest_mask & (1 << rpg_room))) {
                if ((rpg_tick & 16) == 0) {
                    s16 cx = (s16)rpg_chests[(u16)rpg_room * 4 + 1] * 16;
                    s16 cy = (s16)rpg_chests[(u16)rpg_room * 4 + 2] * 16 + 24;
                    rpg_oam(oam++, cx, cy, 14, 2, 0, 0);
                }
            }
        } else {
            /* Battle Scene: Triangle Lunge/Hop Curves, Floating OAM Damage Numbers, Timed-Hit Star, Intent & Charge Orbs! */
            s16 lx0 = 0, ly0 = 0, lx1 = 0, ly1 = 0, elx = 0, ely = 0;
            u16 hpal0 = (rpg_b_hflash && (rpg_b_hflash & 2)) ? 3 : 0;
            u16 hpal1 = (rpg_b_hflash && (rpg_b_hflash & 2)) ? 3 : 1;
            u16 epal = (rpg_b_eflash && (rpg_b_eflash & 2)) ? 3 : rpg_e_pal[rpg_b_enemy];
            s16 ebob = (s16)((rpg_tick & 32) ? 2 : 0);
            if (rpg_b_phase == RPGB_H_ACT) {
                u8 li = (u8)((24 - rpg_b_timer) > 15 ? 15 : (24 - rpg_b_timer));
                if (rpg_b_actor == 0) { lx0 = -rpg_lunge_x[li]; ly0 = rpg_lunge_y[li]; }
                else { lx1 = -rpg_lunge_x[li]; ly1 = rpg_lunge_y[li]; }
            } else if (rpg_b_phase == RPGB_E_TURN && rpg_b_timer >= 6 && rpg_b_timer <= 22) {
                u8 ei = (u8)(22 - rpg_b_timer);
                if (ei > 15) ei = 15;
                elx = rpg_lunge_x[ei];
                ely = rpg_lunge_y[ei];
            }

            /* Floating Outlined JRPG Damage / Crit / Heal OAM Numbers (top priority!) */
            if (rpg_pop_t) {
                u8 pi = (u8)(30 - rpg_pop_t);
                s16 py = rpg_pop_y + rpg_pop_arc[pi > 15 ? 15 : pi];
                u8 v = rpg_pop_val, tens = 0;
                u16 ppal = (rpg_pop_kind == 1 && (rpg_tick & 2)) ? 2 : 3;
                s16 px = rpg_pop_x;
                while (v >= 10) { v -= 10; tens++; }
                if (rpg_pop_kind == 2) {
                    rpg_oam(oam++, px - 12, py, 196, 3, 0, 0); /* '+' heal prefix */
                } else if (rpg_pop_kind == 1) {
                    rpg_oam(oam++, px + 18, py - 2, 198, ppal, 0, 0); /* '!' crit star */
                }
                if (tens) {
                    rpg_oam(oam++, px - 2, py, rpg_dig_tile[tens > 9 ? 9 : tens], ppal, 0, 0);
                    rpg_oam(oam++, px + 8, py, rpg_dig_tile[v], ppal, 0, 0);
                } else {
                    rpg_oam(oam++, px + 3, py, rpg_dig_tile[v], ppal, 0, 0);
                }
            }

            /* Converging Timed-Hit Timing Star Ring on enemy during Attack lunge! */
            if (rpg_b_phase == RPGB_H_ACT && rpg_b_act_kind == 0 && rpg_b_timer > 10) {
                s16 sep = (s16)((rpg_b_timer - 10) << 1);
                s16 tx = rpg_e_boss[rpg_b_enemy] ? 70 : 64;
                s16 ty = rpg_e_boss[rpg_b_enemy] ? 96 : 104;
                u16 tpal = (rpg_b_timer <= 19) ? 3 : 2;
                rpg_oam(oam++, tx - sep, ty, 200, tpal, 0, 0);
                rpg_oam(oam++, tx + sep, ty, 200, tpal, 0, 0);
            }

            /* Pre-rolled Enemy Intent Indicator (!) over targeted hero during CMD/ARTS */
            if (rpg_b_phase == RPGB_CMD || rpg_b_phase == RPGB_ARTS) {
                s16 iy = (rpg_tick & 8) ? -2 : 0;
                if (rpg_b_boss_charge) {
                    if (rpg_hp[0] > 0) rpg_oam(oam++, 182, 74 + iy, 198, (rpg_tick & 2) ? 3 : 2, 0, 0);
                    if (rpg_hp[1] > 0) rpg_oam(oam++, 202, 98 + iy, 198, (rpg_tick & 2) ? 3 : 2, 0, 0);
                } else {
                    u8 it = rpg_hp[rpg_b_etgt] ? rpg_b_etgt : (rpg_b_etgt ^ 1);
                    rpg_oam(oam++, it == 0 ? 182 : 202, (it == 0 ? 74 : 98) + iy, 198, 2, 0, 0);
                }
            }

            /* 4 converging Charge Orbs orbiting Eclipse Weaver during charge! */
            if (rpg_b_ehp > 0 && rpg_e_boss[rpg_b_enemy] && rpg_b_boss_charge) {
                s16 r = (s16)(22 - ((rpg_tick & 15)));
                rpg_oam(oam++, 70 - r, 96 - r, 202, (rpg_tick & 2) ? 3 : 2, 0, 0);
                rpg_oam(oam++, 70 + r, 96 - r, 202, (rpg_tick & 2) ? 2 : 3, 0, 0);
                rpg_oam(oam++, 70 - r, 96 + r, 202, (rpg_tick & 2) ? 2 : 3, 0, 0);
                rpg_oam(oam++, 70 + r, 96 + r, 202, (rpg_tick & 2) ? 3 : 2, 0, 0);
            }

            /* Spell / Starlight Slash FX */
            if (rpg_b_fx_t) {
                s16 fxx = rpg_e_boss[rpg_b_enemy] ? 64 : 58;
                s16 fxy = rpg_e_boss[rpg_b_enemy] ? 92 : 98;
                rpg_oam(oam++, fxx + ((rpg_b_fx_t & 2) ? 3 : -3), fxy, 132,
                        (rpg_b_fx_t & 2) ? 3 : 2, 1, (rpg_b_fx_t & 4) ? 1 : 0);
            }

            /* Heroes: Lyra & Cael on right side of Observatory floor */
            if (rpg_hp[0] > 0) rpg_oam(oam++, 174 + lx0, 90 + ly0, 76, hpal0, 1, 0);
            if (rpg_hp[1] > 0) rpg_oam(oam++, 194 + lx1, 114 + ly1, 128, hpal1, 1, 0);

            /* Enemy or Colossal 64x64 Eclipse Weaver Boss on left side */
            if (rpg_b_ehp > 0) {
                if (rpg_e_boss[rpg_b_enemy]) {
                    u16 base = rpg_b_boss_charge ? 264 : 256;
                    s16 bx = 46 + elx + (rpg_b_eflash ? ((rpg_b_eflash & 2) ? -3 : 3) : 0);
                    s16 by = 72 + ely + ebob;
                    rpg_oam(oam++, bx,      by,      base,      epal, 1, 0);
                    rpg_oam(oam++, bx + 32, by,      base + 4,  epal, 1, 0);
                    rpg_oam(oam++, bx,      by + 32, base + 64, epal, 1, 0);
                    rpg_oam(oam++, bx + 32, by + 32, base + 68, epal, 1, 0);
                } else {
                    s16 ex = 56 + elx + (rpg_b_eflash ? ((rpg_b_eflash & 2) ? -3 : 3) : 0);
                    rpg_oam(oam++, ex, 98 + ely + ebob, rpg_e_btt[rpg_b_enemy], epal, 1, 0);
                }
            }
        }
    }

    ct_oam_hide_range(oam, 28);
    oam_update_flag = 1;
    telemetry[CT_T_EVENTS] = scene_events;
    telemetry[CT_T_LIVE] = rpg_mode;
    telemetry[CT_T_TAKEN] = scene_taken;
    telemetry[CT_T_LAST_ACTOR] = rpg_lv;
    telemetry[CT_T_LAST_PLAYER] = active;
    telemetry[CT_T_LOST] = 0;
    telemetry[CT_T_LEVEL] = rpg_room;
    telemetry[CT_T_UPGRADES] = scene_upgrades;
#ifdef HAS_SCENE_SAVES
    telemetry[CT_T_SAVED] = rpg_saved;
#else
    telemetry[CT_T_SAVED] = 0;
#endif
    telemetry[CT_T_SHOTS_FIRED] = scene_shots_fired;
}

static void rpg_vblank(void) {
    if (title || clear || blanked) {
        ct_frame_begin();
        return;
    }
#if RPG_BACKDROPS > 1
    if (rpg_bg_step > 1) {
        /* Three VBlanks with the screen off while the fight's backdrop loads:
         * each half of the tiles (up to 8,160 bytes), then the map and palette. */
        u8 k = rpg_bg_want;
        u16 half = (rpg_bg_size[k] >> 1) & 0xFFFE;
        REG_INIDISP = 0x80;
        if (rpg_bg_step == 4) {
            dmaCopyVram(rpg_bg_chr[k], SKY_ADDR, half);
        } else if (rpg_bg_step == 3) {
            dmaCopyVram(rpg_bg_chr[k] + half, SKY_ADDR + (half >> 1), rpg_bg_size[k] - half);
        } else {
            dmaCopyVram(rpg_bg_map[k], SKYMAP_ADDR, 2048);
            dmaCopyCGram(rpg_bg_pal[k], 80, 96);
            rpg_bg_loaded = k;
        }
        rpg_bg_step = rpg_bg_step == 2 ? 0 : rpg_bg_step - 1;
        ct_frame_begin();
        return;
    }
    if (rpg_bg_step) {
        dmaCopyCGram(rpg_bg_pal[rpg_bg_want], 80, 96);
        rpg_bg_step = 0;
    }
#endif
    /* Instant hardware PPU layer flip + smooth REG_INIDISP brightness fade (1..15, never 0!) */
    REG_TM = rpg_mode ? 0x16 : 0x15;
    {
        u8 br = (u8)(rpg_fade_t >= 14 ? 1 : (15 - rpg_fade_t));
        REG_INIDISP = br;
    }
    REG_BG1HOFS = 0; REG_BG1HOFS = 0;
    REG_BG1VOFS = 0; REG_BG1VOFS = 0;
    REG_BG2HOFS = 0; REG_BG2HOFS = 0;
    REG_BG2VOFS = 0; REG_BG2VOFS = 0;

    if (rpg_room_dirty) {
        dmaCopyVram((u8 *)(rpg_room_maps + (u16)rpg_room * 640), STREETMAP_ADDR + 128, 1280);
        /* Stamp opened chest metatile (id 8 -> tiles 33..36, pal 4) if chest in this room was looted! */
        if (rpg_chests[(u16)rpg_room * 4] && (rpg_chest_mask & (1 << rpg_room))) {
            u16 tx = rpg_chests[(u16)rpg_room * 4 + 1];
            u16 ty = rpg_chests[(u16)rpg_room * 4 + 2];
            u16 addr = STREETMAP_ADDR + 128 + (ty << 6) + (tx << 1);
            u16 t0 = 0x1000 | 33, t1 = 0x1000 | 34, t2 = 0x1000 | 35, t3 = 0x1000 | 36;
            REG_VMAIN = 0x80;
            REG_VMADDL = addr & 255; REG_VMADDH = addr >> 8;
            REG_VMDATAL = t0 & 255; REG_VMDATAH = t0 >> 8;
            REG_VMDATAL = t1 & 255; REG_VMDATAH = t1 >> 8;
            addr += 32;
            REG_VMADDL = addr & 255; REG_VMADDH = addr >> 8;
            REG_VMDATAL = t2 & 255; REG_VMDATAH = t2 >> 8;
            REG_VMDATAL = t3 & 255; REG_VMDATAH = t3 >> 8;
        }
#ifdef LVLHUD_SIZE
        dmaCopyVram(ct_lvlhud + (u16)rpg_room * 44, HUDMAP_ADDR + 32 + 2, 22);
        dmaCopyVram(ct_lvlhud + (u16)rpg_room * 44 + 22, HUDMAP_ADDR + 64 + 2, 22);
#endif
        rpg_room_dirty = 0;
        ct_frame_begin();
        return;
    }
    if (rpg_win_dirty) {
        dmaCopyVram((u8 *)rpg_win_buf, HUDMAP_ADDR + 20 * 32, 512);
        rpg_win_dirty = 0;
        rpg_log_dirty = 0;
#ifdef LVLDLG_SIZE
        if (!rpg_mode && !rpg_ow_msg_t) {
            dmaCopyVram(ct_lvldlg + (u16)rpg_room * 56, HUDMAP_ADDR + 26 * 32 + 2, 56);
        }
#endif
    } else if (rpg_log_dirty && rpg_mode) {
        dmaCopyVram((u8 *)(rpg_win_buf + 32 + 2), HUDMAP_ADDR + 21 * 32 + 2, 56);
        rpg_log_dirty = 0;
    }
    if (rpg_top_dirty) {
        if (rpg_mode) {
            dmaCopyVram((u8 *)rpg_top_r1, HUDMAP_ADDR + 32 + 2, 56);
            dmaCopyVram((u8 *)rpg_top_r2, HUDMAP_ADDR + 64 + 2, 56);
        } else {
            /* From column 11: the battle nameplate and gauge reach columns 11..13. */
            dmaCopyVram((u8 *)(rpg_top_r1 + 11), HUDMAP_ADDR + 32 + 13, 34);
            dmaCopyVram((u8 *)(rpg_top_r2 + 11), HUDMAP_ADDR + 64 + 13, 34);
#ifdef LVLHUD_SIZE
            dmaCopyVram(ct_lvlhud + (u16)rpg_room * 44, HUDMAP_ADDR + 32 + 2, 22);
            dmaCopyVram(ct_lvlhud + (u16)rpg_room * 44 + 22, HUDMAP_ADDR + 64 + 2, 22);
#endif
        }
        rpg_top_dirty = 0;
    }
    if (rpg_dlg_dirty && !rpg_mode) {
        dmaCopyVram((u8 *)rpg_dlg_buf, HUDMAP_ADDR + 26 * 32 + 2, 56);
        rpg_dlg_dirty = 0;
    }
    ct_frame_begin();
}

/* ------------------------------------------------------------------------
 * Session flow: title, pause, co-op join, game over and clear.
 * ---------------------------------------------------------------------- */

static void spawn(Hero *p, s16 x) {
    p->x = x;
    p->y20 = 191 * 20;
    p->held = 0;
    p->grounded = 1;
}

static void reset_stage(void) {
    spawn(&players[0], 40);
    spawn(&players[1], 72);
    active = 1;
    ticks = clear = paused = grade = bonus = result_dirty = 0;
    hud = HUDMAP_ADDR;
    hearts = 3;
    rpg_reset();
}

static void show_title(void) {
    reset_stage();
    title = 1;
    hud = INTRO_ADDR;
    ct_title_open(ct_saved);
}

static void step(void) {
    u16 go = ct_session_step(&title, &paused, clear, hearts);
    if (go == CT_SESSION_RESET)
        reset_stage();
    if (go >= CT_SESSION_HOLD)
        return;
    if (go != CT_SESSION_PLAY) { /* the title ended */
        hud = HUDMAP_ADDR;
#ifdef HAS_SCENE_SAVES
        if (go == CT_SESSION_CONTINUE && rpg_saved) {
            rpg_lv = (u8)(rpg_sv_lv ? rpg_sv_lv : 1);
            {   /* the saved level's maximum HP and MP, full */
                u8 l;
                for (l = 1; l < rpg_lv; l++)
                    rpg_level_up();
                rpg_hp[0] = rpg_mhp[0]; rpg_hp[1] = rpg_mhp[1];
                rpg_mp[0] = rpg_mmp[0]; rpg_mp[1] = rpg_mmp[1];
            }
            rpg_xp = (u8)rpg_sv_xp;
            rpg_chest_mask = (u8)rpg_sv_chest;
            rpg_defeat_mask = rpg_sv_defeat;
            rpg_load_room((u8)rpg_sv_room, (s16)rpg_sv_x, (s16)rpg_sv_y);
        }
#endif
    }
    if (active == 1 && ct_title_join()) {
        active = 2;
        spawn(&players[1], (players[0].x & 255) > 223 ? players[0].x - 20 : players[0].x + 20);
    }
    scene_use = (pad_keys[0] & ~players[0].held & KEY_Y) ? 1 : 0;
    if (active == 2 && (pad_keys[1] & ~players[1].held & KEY_Y))
        scene_use |= 2;
    rpg_step();
}

static void music(void) {
#ifdef HAS_SCORE
    ct_music_frame(title ? 0 : (clear ? CT_CUE_JINGLE : 1), paused, blanked || title);
#endif
    ct_music_publish(telemetry);
}

static void render(void) {
    telemetry[CT_T_SPRITE_DMA] = 0;
    rpg_draw();
    telemetry[CT_T_X1] = players[0].x;
    telemetry[CT_T_Y1] = players[0].y20 / 20;
    telemetry[CT_T_X2] = players[1].x;
    telemetry[CT_T_Y2] = players[1].y20 / 20;
    telemetry[CT_T_CLEAR] = clear;
    telemetry[CT_T_TICKS] = ticks;
    telemetry[CT_T_PLAYERS] = active;
    telemetry[CT_T_PAUSED] = paused;
    telemetry[CT_T_AUDIO] = ct_sound;
    telemetry[CT_T_GROUNDED] = players[0].grounded;
    telemetry[CT_T_TITLE] = title;
    telemetry[CT_T_HEARTS] = hearts;
    telemetry[CT_T_BONUS] = bonus;
    telemetry[CT_T_GRADE] = grade;
    telemetry[CT_T_STREET_X1] = players[0].x;
    telemetry[CT_T_STREET_X2] = players[1].x;
}

/* VBlank work that follows the session: title banner, BG1 reload after it,
 * results panel and the HUD status label. */
static void commit_screen(void) {
    if (title) {
        blanked = 0;
        ct_banner_commit();
        ct_title_commit();
        return;
    }
    blanked = ct_banner_return(ct_colors, 0x17);
    if (result_dirty) {
        dmaCopyVram(ct_resultrows + (grade == 3 ? RESULTROWS_SIZE / 2 : 0), CLEARMAP_ADDR + 224,
                    RESULTROWS_SIZE / 2);
        result_dirty = 0;
    }
    ct_hud_status(!hearts, paused,
                  scene_taken >= SCENE_GOAL && (scene_events & SCENE_REQUIRE) == SCENE_REQUIRE, 0);
}

int main(void) {
    consoleInit();
#ifdef HAS_SCENE_SAVES
    ct_save_setup('C', 'T', 6, RPG_ROOMS, RPG_ROOMS, 0); /* 6: two-byte defeat mask, position */
    rpg_read_saves();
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
#ifdef TITLE_ITEMS /* scene.menu.title.items */
    ct_title_setup(ct_titlerows, TITLE_ROW_BYTES, INTRO_ADDR + TITLE_OFFSET, TITLE_ACTIONS, TITLE_ITEMS);
#endif
    show_title();
#ifdef BANNER_SIZE /* the game has an illustrated title (art.title_banner) */
    ct_banner_setup(ct_banner, BANNER_SIZE, ct_bannermap, ct_bannerpal, STREET_ADDR, STREETMAP_ADDR);
    ct_banner_game(ct_street, STREET_SIZE, ct_streetmap, 4096);
#endif
    ct_hud_setup(ct_labels, HUDMAP_ADDR + 130, PAGE_COUNT);
    ct_hud_map(hud);
    REG_TM = 0x17;
    setScreenOn();
    ct_frame_align(); /* the first update starts on a full visible frame */
    while (1) {
        step();
        music();
        render();
        ct_game_wait();
        commit_screen();
        rpg_vblank(); /* returns once VBlank has ended */
        ct_hud_map(hud);
        ct_scroll_commit(0, 0, !title && !paused);
    }
    return 0;
}
