/* Reusable SNES Mode 7 Kart Racing runtime (scene.kart).
 * Split-screen HDMA (Channels 1..6):
 *   Scanlines 0..79:   Mode 1 (BG2 360-deg parallax horizon + BG3 HUD + OBJ)
 *   Scanlines 80..223: Mode 7 (1024x1024 perspective racetrack + depth-sorted OBJ)
 * Controls: B/Up=Accelerate, Y/Down=Brake, Left/Right=Steer,
 *           L/R=Hop & Drift Mini-Turbo, X/A=Use Item (Nitro / Homing Shell). */

#ifdef HAS_SCENE_SAVES
#ifndef PV
#include <snes/sram.h>
#endif
static u8 kt_journal[2][16];
static u16 kt_jslot, kt_saved, kt_saved_track, kt_saved_laps, kt_best_lap;

static u16 kt_valid_save(u8 *p) {
    if (p[0] != 67 || p[1] != 84 || p[2] != 2 || p[3] != KART_TRACKS)
        return 0;
    if (p[5] >= KART_TRACKS)
        return 0;
    return p[14] == sramChecksum(p, 14) && (p[14] ^ p[15]) == 255;
}

static void kt_read_saves(void) {
    u16 i, delta;
    kt_saved = kt_jslot = kt_saved_track = kt_saved_laps = kt_best_lap = 0;
#ifndef PV
    for (i = 0; i < 2; i++) {
        if (sramLoadOffset(kt_journal[i], 16, i << 4) != SRAM_OK || !kt_valid_save(kt_journal[i]))
            continue;
        delta = (kt_journal[i][4] - kt_journal[kt_jslot][4]) & 255;
        if (!kt_saved || (delta && delta < 128)) {
            kt_saved = 1;
            kt_jslot = i;
            kt_saved_track = kt_journal[i][5];
            kt_saved_laps = kt_journal[i][6];
            kt_best_lap = (u16)kt_journal[i][8] | ((u16)kt_journal[i][9] << 8);
        }
    }
#endif
}

static void kt_write_save(u16 trk, u16 total_laps, u16 cleared) {
#ifndef PV
    u16 next = kt_saved ? (kt_jslot ^ 1) : 0;
    u8 *p = kt_journal[next];
    u16 i;
    for (i = 0; i < 16; i++) p[i] = 0;
    p[0] = 67; p[1] = 84; p[2] = 2; p[3] = KART_TRACKS;
    p[4] = kt_saved ? ((kt_journal[kt_jslot][4] + 1) & 255) : 1;
    p[5] = (u8)(trk < KART_TRACKS ? trk : KART_TRACKS - 1);
    p[6] = (u8)total_laps;
    p[7] = (u8)cleared;
    p[8] = (u8)(kt_best_lap & 255);
    p[9] = (u8)(kt_best_lap >> 8);
    p[14] = sramChecksum(p, 14);
    p[15] = p[14] ^ 255;
    if (sramSaveOffset(p, 16, next << 4) == SRAM_OK) {
        kt_saved = 1;
        kt_jslot = next;
        kt_saved_track = p[5];
        kt_saved_laps = total_laps;
    }
#else
    (void)trk; (void)total_laps; (void)cleared;
#endif
}
#endif

/* HDMA split tables (Channels 1 & 2, ROM) */
static const u8 kt_hdma_bgmode[5] = { 80, 0x09, 1, 0x07, 0 };
static const u8 kt_hdma_tm[5]     = { 80, 0x16, 1, 0x11, 0 };

/* Runtime state */
static u8 kt_hdma_on, kt_hud_dirty, kt_pal_dirty, kt_chr_ready, kt_vram_trk, kt_stream_c, kt_stream_trk;
static u8 kt_lap, kt_max_laps, kt_half, kt_wp, kt_rank;
static u8 kt_ang, kt_cam_ang, kt_drift, kt_drift_dir, kt_hop, kt_boost, kt_spin, kt_item;
static u8 kt_steer_vis, kt_clear_wait, kt_finish_cd, kt_wall_cd, kt_draft, kt_surf;
static s16 kt_x16, kt_y16, kt_vx16, kt_vy16, kt_spd, kt_cam_x, kt_cam_y, kt_cam_ang16;
static u16 kt_tick, kt_total_laps, kt_lap_tick;
static u16 kt_hud_r1[14], kt_hud_r2[14];

/* Rivals (up to 3) */
static s16 kt_rx16[3], kt_ry16[3];
static u8 kt_rang[3], kt_rwp[3], kt_rlap[3], kt_rspin[3], kt_rspd[3];

/* Item boxes & Homing Shell */
static u8 kt_it_cd[6];
static u8 kt_sh_on, kt_sh_ttl, kt_sh_ang;
static s16 kt_sh_x16, kt_sh_y16;

/* 1-per-frame stereo BRR SFX queue */
static u16 kt_sfx_pri, kt_sfx_v, kt_sfx_smp, kt_sfx_pitch, kt_sfx_vol;
static s16 kt_sfx_x;

/* Projected billboard sprite buffer (depth-sorted) */
typedef struct {
    s16 sx, sy;
    u16 tile;
    u8 pal, large, flip;
} KtSpr;
static KtSpr kt_sprs[18];
static u8 kt_spr_n;

/* OAM tile bases for OBJ_SIZE16_L32 */
#define KT_T_KART0    0
#define KT_T_KART1    4
#define KT_T_KART2    8
#define KT_T_SPIN     12
#define KT_T_TREE32   64
#define KT_T_FLAME32  68
#define KT_T_TROPHY32 72
#define KT_T_KART16   128
#define KT_T_KART16T  130
#define KT_T_KARTFAR  132
#define KT_T_ITEMBOX  134
#define KT_T_SHELL    136
#define KT_T_NITRO    138
#define KT_T_DUST     140
#define KT_T_TREE16   142
#define KT_T_STAR     160

static void kt_sfx(u16 voice, u16 sample, u16 pitch, u16 vol, s16 sx) {
#ifdef HAS_ARCADE_SFX
    if (vol >= kt_sfx_pri) {
        kt_sfx_pri = vol;
        kt_sfx_v = voice;
        kt_sfx_smp = sample;
        kt_sfx_pitch = pitch;
        kt_sfx_vol = vol;
        kt_sfx_x = sx;
    }
#else
    (void)voice; (void)sample; (void)sx;
    note(pitch, vol);
#endif
}

static void kt_sfx_flush(void) {
#ifdef HAS_ARCADE_SFX
    if (kt_sfx_pri) {
        sfx_play(kt_sfx_v, kt_sfx_smp, kt_sfx_pitch, kt_sfx_vol, kt_sfx_x);
        kt_sfx_pri = 0;
    }
#endif
}

static void kt_oam(u16 id, s16 x, s16 y, u16 tile, u16 pal, u16 large, u16 flip) {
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

static void kt_dma_m7_chunk(const u8 *src, u16 vram_word, u16 nbytes, u8 b_reg, u8 vmain) {
    u32 addr = (u32)src;
    REG_VMAIN = vmain;
    REG_VMADDL = (u8)(vram_word & 0xFF);
    REG_VMADDH = (u8)(vram_word >> 8);
    *(vu8 *)0x4300 = 0x00;
    *(vu8 *)0x4301 = b_reg;
    *(vu8 *)0x4302 = (u8)(addr & 0xFF);
    *(vu8 *)0x4303 = (u8)((addr >> 8) & 0xFF);
    *(vu8 *)0x4304 = (u8)((addr >> 16) & 0xFF);
    *(vu8 *)0x4305 = (u8)(nbytes & 0xFF);
    *(vu8 *)0x4306 = (u8)(nbytes >> 8);
    REG_MDMAEN = 0x01;
    REG_VMAIN = 0x80;
}

static void kt_dma_m7_plane(const u8 *src, u8 b_reg, u8 vmain) {
    kt_dma_m7_chunk(src, 0, 0x4000, b_reg, vmain);
}

static void kt_hdma_stop(void) {
#ifndef PV
    hdmaDisableMask(0x7E);
    REG_BGMODE = 0x09;
    REG_TM = 0x16;
#endif
    kt_hdma_on = 0;
}

static const u8 *kt_hs_ptr(u8 a) {
    u16 idx = (u16)(a & 63);
    u16 off = (idx << 8) + (idx << 6); /* idx * 320 */
    return (a & 64) ? (ct_m7hs1 + off) : (ct_m7hs0 + off);
}

static const u8 *kt_hf_ptr(u8 a) {
    u16 idx = (u16)(a & 63);
    u16 off = (idx << 8) + (idx << 6); /* idx * 320 */
    return (a & 64) ? (ct_m7hf1 + off) : (ct_m7hf0 + off);
}

static void kt_hdma_start(void) {
#ifndef PV
    u8 a = kt_cam_ang >> 1;
    u8 q = (u8)((a - 32) & 127);
    hdmaSetup(HDMA_CHANNEL_1, HDMA_MODE_1REG,    HDMA_DEST_BGMODE, kt_hdma_bgmode);
    hdmaSetup(HDMA_CHANNEL_2, HDMA_MODE_1REG,    HDMA_DEST_TM,     kt_hdma_tm);
    hdmaSetup(HDMA_CHANNEL_3, HDMA_MODE_1REG_2X, HDMA_DEST_M7A,    kt_hs_ptr(a));
    hdmaSetup(HDMA_CHANNEL_4, HDMA_MODE_1REG_2X, HDMA_DEST_M7B,    kt_hf_ptr(a));
    hdmaSetup(HDMA_CHANNEL_5, HDMA_MODE_1REG_2X, HDMA_DEST_M7C,    kt_hs_ptr(q));
    hdmaSetup(HDMA_CHANNEL_6, HDMA_MODE_1REG_2X, HDMA_DEST_M7D,    kt_hf_ptr(q));
    hdmaEnableMask(0x7E);
#endif
    kt_hdma_on = 1;
}

static u8 kt_atan2(s16 dx, s16 dy) {
    u16 ax = (u16)(dx < 0 ? -dx : dx);
    u16 ay = (u16)(dy < 0 ? -dy : dy);
    u8 oct;
    if (ax == 0 && ay == 0) return 0;
    if (ay >= ax) {
        oct = (u8)((ax * 32) / (ay ? ay : 1));
        if (dy < 0) return dx >= 0 ? oct : (u8)(256 - oct);
        return dx >= 0 ? (u8)(128 - oct) : (u8)(128 + oct);
    } else {
        oct = (u8)((ay * 32) / (ax ? ax : 1));
        if (dx >= 0) return dy < 0 ? (u8)(64 - oct) : (u8)(64 + oct);
        return dy < 0 ? (u8)(192 + oct) : (u8)(192 - oct);
    }
}

static u16 kt_glyph(char c, u16 attr) {
    if (c >= 'A' && c <= 'Z') return attr | (u16)c;
    if (c >= '0' && c <= '9') return attr | (u16)c;
    if (c == '-') return attr | 45;
    if (c == '.') return attr | 46;
    if (c == '/') return attr | 47;
    return 0;
}

static void kt_put_row(u16 *row, u16 col, const char *s, u16 attr) {
    while (*s && col < 14) {
        row[col++] = kt_glyph(*s++, attr);
    }
}

static void kt_refresh_hud(void) {
    u16 i, spd_bars;
    char s1[15], s2[15];
    for (i = 0; i < 14; i++) {
        kt_hud_r1[i] = 0;
        kt_hud_r2[i] = 0;
    }
    /* Top-Left floating telemetry (Row 1, cols 1..12): "1ST  LAP 1/2" */
    s1[0]=(char)('1' + kt_rank);
    s1[1]=kt_rank==0?'S':(kt_rank==1?'N':(kt_rank==2?'R':'T'));
    s1[2]=kt_rank==0?'T':(kt_rank==1?'D':(kt_rank==2?'D':'H'));
    s1[3]=' '; s1[4]=' ';
    s1[5]='L'; s1[6]='A'; s1[7]='P'; s1[8]=' ';
    s1[9]=(char)('1' + kt_lap); s1[10]='/'; s1[11]=(char)('0' + kt_max_laps);
    s1[12]=0;
    kt_put_row(kt_hud_r1, 0, s1, 0x2400);
    for (i = 5; i < 12; i++) if (kt_hud_r1[i]) kt_hud_r1[i] = (kt_hud_r1[i] & 0xE3FF) | 0x2000;

    /* Top-Right floating F-Zero/SMK RPM bar (Row 2, cols 21..30): "SPD [======]" */
    s2[0]='S'; s2[1]='P'; s2[2]='D'; s2[3]=' ';
    s2[4]=0;
    kt_put_row(kt_hud_r2, 0, s2, 0x2000);
    spd_bars = (u16)(kt_spd > 0 ? (kt_spd >> 3) : 0);
    if (spd_bars > 6) spd_bars = 6;
    for (i = 0; i < 6; i++) {
        kt_hud_r2[4 + i] = (i < spd_bars)
            ? ((kt_boost ? 0x2400 : 0x2800) | 28)
            : (0x2C00 | 27);
    }
    kt_hud_dirty = 1;
}

static void kt_apply_track_pal(u8 trk);

static void kt_boot_vram_p0(void) {
    kt_dma_m7_plane(ct_m7chr, 0x19, 0x80);
}

static void kt_boot_vram_p1(void) {
    kt_dma_m7_plane(kt_m7maps[kt_track], 0x18, 0x00);
}

static void kt_boot_vram_p2(void) {
#ifdef HAS_KART_PER_TRACK_SKY
    dmaCopyVram(kt_skys[kt_track], 0x4000, 4096);
    dmaCopyVram(kt_skymaps[kt_track], SKYMAP_ADDR, SKYMAP_SIZE);
    kt_stream_c = 12;
#else
    dmaCopyVram(ct_sky, 0x4000, SKY_SIZE);
    dmaCopyVram(ct_skymap, SKYMAP_ADDR, SKYMAP_SIZE);
    kt_stream_c = 8;
#endif
    kt_chr_ready = 1;
    kt_vram_trk = kt_track;
    kt_apply_track_pal(kt_track);
}

#ifndef BANNER_SIZE
static void kt_boot_vram(void) {
    kt_boot_vram_p0();
    kt_boot_vram_p1();
    kt_boot_vram_p2();
}
#endif

static void kt_apply_track_pal(u8 trk) {
    REG_BG12NBA = 0x40;
    REG_BG2SC = ((SKYMAP_ADDR >> 10) << 2) | 1;
    dmaCopyCGram(ct_lvlpal + ((u16)trk << 8), 0, 256);
#ifdef LVLHUD_SIZE
    dmaCopyVram(ct_lvlhud + (u16)trk * 22, HUDMAP_ADDR + 64 + 1, 22);
#endif
    dmaCopyVram((u8 *)kt_hud_r1, HUDMAP_ADDR + 32 + 1, 24);
    dmaCopyVram((u8 *)kt_hud_r2, HUDMAP_ADDR + 64 + 21, 20);
    kt_hud_dirty = 0;
    kt_pal_dirty = 0;
    kt_vram_trk = trk;
}

static void kt_load_track(u8 trk) {
    u16 i, base_wp = (u16)trk << 4;
    s16 sx, sy, fx, fy, rx, ry;
    u8 nr;
    kt_track = trk;
    scene_level = trk;
    kt_lap = 0;
    kt_lap_tick = 0;
    kt_max_laps = kt_trk_laps[trk];
    kt_half = 0;
    kt_wp = 1;
    kt_rank = 0;
    kt_ang = kt_trk_ang[trk];
    kt_cam_ang = kt_ang;
    kt_cam_ang16 = (s16)((u16)kt_ang << 4);
    kt_spd = 0;
    kt_vx16 = 0;
    kt_vy16 = 0;
    kt_drift = 0;
    kt_drift_dir = 0;
    kt_hop = 0;
    kt_boost = 0;
    kt_spin = 0;
    kt_item = 0;
    kt_steer_vis = 0;
    kt_sh_on = 0;
    kt_finish_cd = 0;
    kt_wall_cd = 0;
    kt_draft = 0;
    kt_surf = 1;
    for (i = 0; i < 6; i++) kt_it_cd[i] = 0;

    /* Place Player Kart just behind Start/Finish waypoint 0 */
    sx = (s16)kt_wp_x[base_wp];
    sy = (s16)kt_wp_y[base_wp];
    fx = kt_sin[kt_ang];
    fy = -kt_cos[kt_ang];
    rx = kt_cos[kt_ang];
    ry = kt_sin[kt_ang];
    kt_x16 = (s16)((sx - ((fx * 18) >> 7)) << 4);
    kt_y16 = (s16)((sy - ((fy * 18) >> 7)) << 4);
    kt_cam_x = (kt_x16 >> 4) - ((fx * 42) >> 7);
    kt_cam_y = (kt_y16 >> 4) - ((fy * 42) >> 7);

    /* Stagger Rival Karts on starting grid */
    nr = kt_trk_rivals[trk];
    for (i = 0; i < 3; i++) {
        if (i < nr) {
            s16 ahead = (s16)(6 + (s16)i * 12);
            s16 side = (i == 0) ? -14 : (i == 1 ? 14 : -10);
            s16 gx = sx + ((fx * ahead + rx * side) >> 7);
            s16 gy = sy + ((fy * ahead + ry * side) >> 7);
            kt_rx16[i] = (s16)(gx << 4);
            kt_ry16[i] = (s16)(gy << 4);
            kt_rang[i] = kt_ang;
            kt_rwp[i] = 1;
            kt_rlap[i] = 0;
            kt_rspin[i] = 0;
            kt_rspd[i] = (u8)(kt_trk_rspd[trk] + (i == 0 ? 3 : (i == 2 ? -2 : 0)));
        } else {
            kt_rx16[i] = 0;
            kt_ry16[i] = 0;
        }
    }

    kt_refresh_hud();
    if (trk != kt_vram_trk) {
        kt_stream_trk = trk;
        kt_stream_c = 0;
    }
    kt_pal_dirty = 1;
    players[0].x = kt_x16 >> 4;
    players[0].y20 = (kt_y16 >> 4) * 20;
}

static void kt_reset(void) {
    kt_tick = 0;
    kt_total_laps = 0;
    kt_clear_wait = 0;
    kt_sfx_pri = 0;
    scene_events = 0;
    scene_taken = 0;
    scene_upgrades = 0;
    scene_live = 0;
    scene_shots_fired = 0;
    hearts = 3;
    kt_load_track(0);
}

static void kt_step(void) {
    u16 pad = pad_keys[0];
    u16 prev = players[0].held;
    u16 trig = pad & ~prev;
    u16 base_wp = (u16)kt_track << 4;
    u8 wpc = kt_trk_wpc[kt_track];
    u8 nr = kt_trk_rivals[kt_track];
    u8 itc = kt_trk_itc[kt_track];
    const u8 *surf_tbl = kt_surfs[kt_track];
    s16 px, py, max_spd, fx, fy;
    u8 surf, i, rank;

    players[0].held = pad;
    kt_tick++;
    kt_lap_tick++;
    if (kt_clear_wait) {
        kt_clear_wait--;
        if (!kt_clear_wait) {
            if (kt_track + 1 < KART_TRACKS) {
                kt_load_track((u8)(kt_track + 1));
            } else {
                kt_hdma_stop();
                grade = kt_rank == 0 ? 3 : 2;
                bonus = kt_total_laps * 100;
                result_dirty = clear = 1;
                hud = CLEARMAP_ADDR;
            }
        }
        kt_sfx_flush();
        return;
    }

    /* Steering + Drift Hop (L / R) */
    kt_steer_vis = 0;
    if (kt_spin) {
        kt_spin--;
        kt_ang = (u8)(kt_ang + 12);
        if (kt_spd > 12) kt_spd -= 2;
    } else {
        if ((trig & (KEY_L | KEY_R)) && !kt_hop && kt_spd > 18) {
            kt_hop = 8;
            kt_sfx(4, SFX_ZAP, 0x1500, 88, 128);
        }
        if (kt_hop) kt_hop--;

        if ((pad & (KEY_L | KEY_R)) && kt_spd > 20 && (kt_drift || (pad & (KEY_LEFT | KEY_RIGHT)))) {
            if (!kt_drift) kt_drift_dir = (pad & KEY_RIGHT) ? 1 : 2;
            if (kt_drift < 60) kt_drift++;
        } else {
            if (kt_drift >= 46) {
                /* Tier-2 Cyan Overdrive Surge! */
                kt_boost = 54;
                scene_events++;
                kt_sfx(5, SFX_ROAR, 0x1580, 124, 128);
            } else if (kt_drift >= 20) {
                /* Tier-1 Amber Mini-Turbo! */
                kt_boost = 34;
                scene_events++;
                kt_sfx(5, SFX_ROAR, 0x1200, 112, 128);
            }
            kt_drift = 0;
            kt_drift_dir = 0;
        }

        if (kt_drift) {
            /* Locked drift direction with counter-steering arc control! */
            if (kt_drift_dir == 1) {
                if (pad & KEY_RIGHT) kt_ang = (u8)(kt_ang + 3);
                else if (pad & KEY_LEFT) kt_ang = (u8)(kt_ang);
                else kt_ang = (u8)(kt_ang + 1);
                kt_steer_vis = 3;
            } else {
                if (pad & KEY_LEFT) kt_ang = (u8)(kt_ang - 3);
                else if (pad & KEY_RIGHT) kt_ang = (u8)(kt_ang);
                else kt_ang = (u8)(kt_ang - 1);
                kt_steer_vis = 4;
            }
        } else if (pad & KEY_LEFT) {
            kt_ang = (u8)(kt_ang - 2);
            kt_steer_vis = 2;
        } else if (pad & KEY_RIGHT) {
            kt_ang = (u8)(kt_ang + 2);
            kt_steer_vis = 1;
        }

        /* Use held item (X or A) */
        if ((trig & (KEY_X | KEY_A)) && kt_item) {
            if (kt_item == 1) {
                kt_boost = 48;
                scene_events++;
                kt_sfx(5, SFX_ROAR, 0x1480, 120, 128);
            } else if (kt_item == 2) {
                kt_sh_on = 1;
                kt_sh_ttl = 90;
                kt_sh_ang = kt_ang;
                kt_sh_x16 = kt_x16;
                kt_sh_y16 = kt_y16;
                scene_shots_fired++;
                kt_sfx(4, SFX_ZAP, 0x1780, 104, 128);
            }
            kt_item = 0;
            kt_refresh_hud();
        }
    }

    /* Query Mode 7 track surface beneath kart */
    px = kt_x16 >> 4;
    py = kt_y16 >> 4;
    if (px < 16) px = 16; if (px > 1007) px = 1007;
    if (py < 16) py = 16; if (py > 1007) py = 1007;
    surf = surf_tbl[((u16)(py >> 4) << 6) | (u16)(px >> 4)];
    kt_surf = surf;

    if (surf == 3) {
        if (kt_boost < 36) {
            kt_boost = 44;
            scene_events++;
            kt_sfx(5, SFX_ROAR, 0x1380, 114, 128);
        }
    }

    /* Acceleration / Brake / Surface drag */
    if (kt_boost) {
        kt_boost--;
        max_spd = 66;
    } else if (surf == 0) {
        max_spd = 24;
    } else {
        max_spd = 46;
    }

    if (!kt_spin) {
        if (pad & (KEY_B | KEY_UP)) {
            if (kt_spd < max_spd) kt_spd += (kt_boost ? 4 : 2);
            else if (kt_spd > max_spd) kt_spd -= 2;
        } else if (pad & (KEY_Y | KEY_DOWN)) {
            if (kt_spd > -12) kt_spd -= 3;
        } else {
            if (kt_spd > 0) kt_spd--;
            else if (kt_spd < 0) kt_spd++;
        }
    }

    /* True slip-angle drift velocity vector: razor-sharp on dry asphalt, wide powerslide in drift & loose off-road! */
    fx = kt_sin[kt_ang];
    fy = -kt_cos[kt_ang];
    {
        s16 tvx = (s16)((fx * kt_spd) >> 7);
        s16 tvy = (s16)((fy * kt_spd) >> 7);
        if (kt_drift) {
            kt_vx16 += (s16)((tvx - kt_vx16) >> 3);
            kt_vy16 += (s16)((tvy - kt_vy16) >> 3);
        } else if (surf == 0) {
            kt_vx16 += (s16)((tvx - kt_vx16) >> 2);
            kt_vy16 += (s16)((tvy - kt_vy16) >> 2);
        } else {
            kt_vx16 = tvx;
            kt_vy16 = tvy;
        }
        kt_x16 += kt_vx16;
        kt_y16 += kt_vy16;
    }

    /* Forgiving outer arena wall bounce with 12-frame cooldown (no dead-stop trap!) */
    if (kt_wall_cd) kt_wall_cd--;
    {
        u8 hit_w = 0;
        if (kt_x16 < (40 << 4)) { kt_x16 = 40 << 4; if (kt_vx16 < 0) kt_vx16 = (s16)(-kt_vx16 >> 1); hit_w = 1; }
        if (kt_x16 > (984 << 4)) { kt_x16 = 984 << 4; if (kt_vx16 > 0) kt_vx16 = (s16)(-kt_vx16 >> 1); hit_w = 1; }
        if (kt_y16 < (40 << 4)) { kt_y16 = 40 << 4; if (kt_vy16 < 0) kt_vy16 = (s16)(-kt_vy16 >> 1); hit_w = 1; }
        if (kt_y16 > (984 << 4)) { kt_y16 = 984 << 4; if (kt_vy16 > 0) kt_vy16 = (s16)(-kt_vy16 >> 1); hit_w = 1; }
        if (hit_w && !kt_wall_cd) {
            kt_wall_cd = 12;
            kt_spd = (s16)((kt_spd * 3) >> 2);
#ifdef HAS_ARCADE_SFX
            add_shake(4, 1);
#endif
            kt_sfx(4, SFX_CLANG, 0x1000, 96, 128);
        }
    }

    px = kt_x16 >> 4;
    py = kt_y16 >> 4;

    /* Lagged Mode 7 chase camera with speed/boost pull-back! */
    {
        s8 adiff = (s8)(kt_ang - kt_cam_ang);
        s16 cfx, cfy, cdist;
        kt_cam_ang16 = (s16)((kt_cam_ang16 + (adiff << 1)) & 4095);
        kt_cam_ang = (u8)((kt_cam_ang16 >> 4) & 255);
        cfx = kt_sin[kt_cam_ang];
        cfy = -kt_cos[kt_cam_ang];
        cdist = kt_boost ? 48 : (kt_spd > 36 ? 43 : 39);
        kt_cam_x = px - ((cfx * cdist) >> 7);
        kt_cam_y = py - ((cfy * cdist) >> 7);
    }

    /* Waypoint & Lap progression */
    {
        s16 wx = (s16)kt_wp_x[base_wp + kt_wp];
        s16 wy = (s16)kt_wp_y[base_wp + kt_wp];
        s16 ddx = px - wx;
        s16 ddy = py - wy;
        if (ddx < 0) ddx = -ddx;
        if (ddy < 0) ddy = -ddy;
        if (ddx + ddy < 124) {
            if (kt_wp >= (wpc >> 1)) kt_half = 1;
            kt_wp++;
            if (kt_wp >= wpc) kt_wp = 0;
        }
        if (kt_finish_cd) kt_finish_cd--;
        if (kt_half && !kt_finish_cd) {
            s16 fdx = px - (s16)kt_wp_x[base_wp];
            s16 fdy = py - (s16)kt_wp_y[base_wp];
            if (fdx < 0) fdx = -fdx;
            if (fdy < 0) fdy = -fdy;
            if (fdx + fdy < 112) {
                kt_half = 0;
                kt_wp = 1;
                kt_finish_cd = 60;
#ifdef HAS_SCENE_SAVES
                if (!kt_best_lap || kt_lap_tick < kt_best_lap) kt_best_lap = kt_lap_tick;
#endif
                kt_lap_tick = 0;
                kt_lap++;
                kt_total_laps++;
                scene_taken = kt_total_laps;
                scene_events++;
                kt_sfx(5, SFX_CLANG, 0x1900, 118, 128);
                if (kt_lap >= kt_max_laps) {
                    kt_lap = (u8)(kt_max_laps - 1);
#ifdef HAS_SCENE_SAVES
                    kt_write_save(kt_track + 1, kt_total_laps, kt_track + 1 >= KART_TRACKS ? 1 : 0);
#endif
                    kt_clear_wait = 24;
                    if (kt_track + 1 < KART_TRACKS) {
                        kt_stream_trk = (u8)(kt_track + 1);
                        kt_stream_c = 0; /* Pre-stream 8 x 2KB Mode 7 map chunks cleanly in VBlank! */
                    }
                    kt_sfx(5, SFX_BOOM, 0x1400, 124, 128);
                }
                kt_refresh_hud();
            }
        }
    }

    /* Item Box pickups */
    for (i = 0; i < itc; i++) {
        if (kt_it_cd[i]) {
            kt_it_cd[i]--;
        } else {
            s16 ix = (s16)kt_it_x[(u16)kt_track * 6 + i];
            s16 iy = (s16)kt_it_y[(u16)kt_track * 6 + i];
            s16 dx = px - ix;
            s16 dy = py - iy;
            if (dx < 0) dx = -dx;
            if (dy < 0) dy = -dy;
            if (dx + dy < 32) {
                kt_it_cd[i] = 150;
                if (!kt_item) {
                    kt_item = (kt_rank == 0 && (kt_tick & 1)) ? 1 : ((kt_tick & 1) ? 2 : 1);
                }
                scene_events++;
                kt_sfx(4, SFX_ZAP, 0x1880, 102, 128);
                kt_refresh_hud();
            }
        }
    }

    /* Homing Shell update */
    if (kt_sh_on) {
        kt_sh_ttl--;
        if (!kt_sh_ttl) {
            kt_sh_on = 0;
        } else {
            u8 best = 0xFF;
            s16 best_d = 320;
            s16 shx = kt_sh_x16 >> 4;
            s16 shy = kt_sh_y16 >> 4;
            for (i = 0; i < nr; i++) {
                s16 ddx = (kt_rx16[i] >> 4) - shx;
                s16 ddy = (kt_ry16[i] >> 4) - shy;
                s16 ad = (ddx < 0 ? -ddx : ddx) + (ddy < 0 ? -ddy : ddy);
                if (ad < best_d) { best_d = ad; best = i; }
            }
            if (best != 0xFF) {
                u8 want = kt_atan2((kt_rx16[best] >> 4) - shx, (kt_ry16[best] >> 4) - shy);
                s8 diff = (s8)(want - kt_sh_ang);
                if (diff > 4) kt_sh_ang += 4;
                else if (diff < -4) kt_sh_ang -= 4;
                else kt_sh_ang = want;
                if (best_d < 24) {
                    kt_rspin[best] = 42;
                    kt_sh_on = 0;
                    scene_events++;
#ifdef HAS_ARCADE_SFX
                    add_shake(10, 2);
                    add_hitstop(1);
#endif
                    kt_sfx(5, SFX_BOOM, 0x1000, 118, 128);
                }
            }
            kt_sh_x16 += (s16)((kt_sin[kt_sh_ang] * 78) >> 7);
            kt_sh_y16 += (s16)((-kt_cos[kt_sh_ang] * 78) >> 7);
        }
    }

    /* Rival AI Kart update (rubber-banding + hairpin braking + slipstream drafting + bumps) */
    rank = 0;
    {
        u16 p_prog = ((u16)kt_lap << 4) + (kt_wp ? kt_wp : wpc);
        u8 drafting = 0;
        for (i = 0; i < nr; i++) {
            s16 rpx = kt_rx16[i] >> 4;
            s16 rpy = kt_ry16[i] >> 4;
            u16 r_prog = ((u16)kt_rlap[i] << 4) + (kt_rwp[i] ? kt_rwp[i] : wpc);
            if (kt_rspin[i]) {
                kt_rspin[i]--;
                kt_rang[i] = (u8)(kt_rang[i] + 14);
            } else {
                s16 twx = (s16)kt_wp_x[base_wp + kt_rwp[i]] + (i == 0 ? -12 : (i == 1 ? 12 : 0));
                s16 twy = (s16)kt_wp_y[base_wp + kt_rwp[i]] + (i == 0 ? 8 : (i == 1 ? -8 : 0));
                s16 ddx = twx - rpx;
                s16 ddy = twy - rpy;
                s16 ad = (ddx < 0 ? -ddx : ddx) + (ddy < 0 ? -ddy : ddy);
                u8 want = kt_atan2(ddx, ddy);
                s8 diff = (s8)(want - kt_rang[i]);
                s16 eff_spd = (s16)kt_rspd[i];
                if (diff > 4) kt_rang[i] += 4;
                else if (diff < -4) kt_rang[i] -= 4;
                else kt_rang[i] = want;

                /* Hairpin braking + subtle rubber-banding */
                if (diff > 24 || diff < -24) eff_spd = (s16)((eff_spd * 3) >> 2);
                if (p_prog > r_prog + 2) eff_spd += 4;
                else if (r_prog > p_prog + 3 && eff_spd > 24) eff_spd -= 4;

                kt_rx16[i] += (s16)((kt_sin[kt_rang[i]] * eff_spd) >> 7);
                kt_ry16[i] += (s16)((-kt_cos[kt_rang[i]] * eff_spd) >> 7);
                if (ad < 48) {
                    kt_rwp[i]++;
                    if (kt_rwp[i] >= wpc) {
                        kt_rwp[i] = 0;
                        kt_rlap[i]++;
                    }
                }
            }
            {
                s16 bdx = px - (kt_rx16[i] >> 4);
                s16 bdy = py - (kt_ry16[i] >> 4);
                s8 rdiff = (s8)(kt_rang[i] - kt_ang);
                if (rdiff > -24 && rdiff < 24 && bdx > -48 && bdx < 48 && bdy > -48 && bdy < 48 && kt_spd > 30) {
                    drafting = 1;
                }
                if (bdx > -18 && bdx < 18 && bdy > -18 && bdy < 18) {
                    kt_x16 += bdx << 3;
                    kt_y16 += bdy << 3;
                    kt_rx16[i] -= bdx << 3;
                    kt_ry16[i] -= bdy << 3;
                    if ((kt_tick & 7) == 0) kt_sfx(4, SFX_CLANG, 0x1100, 92, 128);
                }
            }
            if (r_prog > p_prog) rank++;
        }
        if (drafting && !kt_boost) {
            kt_draft++;
            if (kt_draft >= 40) {
                kt_draft = 0;
                kt_boost = 28;
                scene_events++;
                kt_sfx(4, SFX_ZAP, 0x1700, 108, 128);
            }
        } else if (kt_draft) {
            kt_draft--;
        }
    }
    if (rank != kt_rank || (kt_tick & 7) == 0) {
        kt_rank = rank;
        kt_refresh_hud();
    }

    players[0].x = px;
    players[0].y20 = py * 20;
    scene_upgrades = (u16)kt_item | ((u16)(3 - kt_rank) << 2);
    scene_live = nr;
    kt_sfx_flush();
}

static void kt_push_world_spr(s16 ox, s16 oy, u8 kind, u8 pal, u8 spin, s8 rel_a) {
    s16 rx, ry, fwd, lat, sx, sy;
    u8 dy;
    KtSpr *sp;
    if (kt_spr_n >= 18) return;
    rx = ox - kt_cam_x;
    ry = oy - kt_cam_y;
    if (rx < -300 || rx > 300 || ry < -300 || ry > 300) return;
    fwd = ((rx >> 1) * kt_sin[kt_cam_ang] - (ry >> 1) * kt_cos[kt_cam_ang]) >> 6;
    if (fwd < 26 || fwd > 276) return;
    lat = ((rx >> 1) * kt_cos[kt_cam_ang] + (ry >> 1) * kt_sin[kt_cam_ang]) >> 6;
    dy = kt_dy_lut[fwd];
    sy = 64 + (s16)dy;
    if (sy < 74 || sy > 218) return;
    sx = 128 + (((lat >> 1) * (s16)kt_sx_lut[fwd]) >> 6);
    if (sx < -24 || sx > 280) return;

    sp = &kt_sprs[kt_spr_n++];
    sp->sx = sx;
    sp->sy = sy;
    sp->pal = pal;
    sp->flip = 0;

    if (kind == 0) {
        if (dy >= 86) {
            sp->large = 1;
            if (spin) sp->tile = KT_T_SPIN;
            else if (rel_a > 14) { sp->tile = KT_T_KART1; }
            else if (rel_a < -14) { sp->tile = KT_T_KART1; sp->flip = 0x40; }
            else sp->tile = KT_T_KART0;
            sp->sx -= 16; sp->sy -= 28;
        } else if (dy >= 42) {
            sp->large = 0;
            if (rel_a > 14) { sp->tile = KT_T_KART16T; }
            else if (rel_a < -14) { sp->tile = KT_T_KART16T; sp->flip = 0x40; }
            else sp->tile = KT_T_KART16;
            sp->sx -= 8; sp->sy -= 14;
        } else {
            sp->large = 0;
            sp->tile = KT_T_KARTFAR;
            sp->sx -= 8; sp->sy -= 12;
        }
    } else if (kind == 1) {
        sp->large = 0;
        sp->tile = KT_T_ITEMBOX;
        sp->sx -= 8; sp->sy -= 14;
    } else if (kind == 2) {
        sp->large = 0;
        sp->tile = KT_T_SHELL;
        sp->sx -= 8; sp->sy -= 12;
    } else {
        if (dy >= 68) {
            sp->large = 1;
            sp->tile = KT_T_TREE32;
            sp->sx -= 16; sp->sy -= 30;
        } else {
            sp->large = 0;
            sp->tile = KT_T_TREE16;
            sp->sx -= 8; sp->sy -= 15;
        }
    }
}

static void kt_draw(void) {
    u8 i, j, oam = 0;
    u8 hide = title || clear;
    u8 nr = kt_trk_rivals[kt_track];
    u8 itc = kt_trk_itc[kt_track];
    u16 ptile;
    u8 pflip = 0;
    s16 px_scr = 112 + (s16)(((s8)(kt_ang - kt_cam_ang)) >> 1);
    s16 py_scr = 172 - (kt_hop ? 5 : 0) + ((kt_surf == 0 && kt_spd > 10 && (kt_tick & 2)) ? 1 : 0);

    if (!hide) {
        /* OAM 0: Player Kart (32x32, shifts slightly into lagged chase camera!) */
        if (kt_spin) {
            ptile = KT_T_SPIN;
            pflip = (kt_tick & 4) ? 0x40 : 0;
        } else if (kt_steer_vis == 1) {
            ptile = KT_T_KART1;
        } else if (kt_steer_vis == 2) {
            ptile = KT_T_KART1; pflip = 0x40;
        } else if (kt_steer_vis == 3) {
            ptile = KT_T_KART2;
        } else if (kt_steer_vis == 4) {
            ptile = KT_T_KART2; pflip = 0x40;
        } else {
            ptile = KT_T_KART0;
        }
        kt_oam(oam++, px_scr, py_scr, ptile, 0, 1, pflip);

        /* OAM 1: Turbo afterburner flame, off-road dust cloud, or drift/draft sparks */
        if (kt_boost) {
            kt_oam(oam++, px_scr + ((kt_tick & 2) ? 1 : -1), py_scr + 12,
                   KT_T_FLAME32, 4, 1, (kt_tick & 2) ? 0x40 : 0);
        } else if (kt_surf == 0 && kt_spd > 10) {
            kt_oam(oam++, px_scr + ((kt_tick & 4) ? 2 : 16), py_scr + 20,
                   KT_T_DUST, 6, 0, (kt_tick & 4) ? 0x40 : 0);
        } else if (kt_drift > 4) {
            /* Amber sparks at Tier 1 (20f), flashing electric-cyan Overdrive sparks at Tier 2 (46f)! */
            u16 spal = kt_drift >= 46 ? ((kt_tick & 2) ? 5 : 4) : (kt_drift >= 20 ? 4 : 7);
            kt_oam(oam++, px_scr + ((kt_drift_dir == 1) ? -8 : 24), py_scr + 16,
                   KT_T_STAR, spal, 0, 0);
        } else if (kt_draft > 12) {
            kt_oam(oam++, px_scr + 8, py_scr + 20, KT_T_STAR, 5, 0, 0);
        }

        /* OAM 2: HUD Held Item Badge */
        if (kt_item) {
            kt_oam(oam++, 228, 10, kt_item == 1 ? KT_T_NITRO : KT_T_SHELL,
                   kt_item == 1 ? 4 : 5, 0, 0);
        }

        /* Collect and project 3D world sprites */
        kt_spr_n = 0;
        for (i = 0; i < nr; i++) {
            kt_push_world_spr(kt_rx16[i] >> 4, kt_ry16[i] >> 4, 0, (u8)(1 + i), kt_rspin[i], (s8)(kt_rang[i] - kt_cam_ang));
        }
        for (i = 0; i < itc; i++) {
            if (!kt_it_cd[i]) {
                kt_push_world_spr((s16)kt_it_x[(u16)kt_track * 6 + i],
                                  (s16)kt_it_y[(u16)kt_track * 6 + i], 1, 5, 0, 0);
            }
        }
        if (kt_sh_on) {
            kt_push_world_spr(kt_sh_x16 >> 4, kt_sh_y16 >> 4, 2, 5, 0, 0);
        }
        for (i = 0; i < 8; i++) {
            kt_push_world_spr((s16)kt_pr_x[(u16)kt_track * 8 + i],
                              (s16)kt_pr_y[(u16)kt_track * 8 + i], 3, 6, 0, 0);
        }

        /* Sort by sy DESCENDING so nearer sprites get lower OAM slots */
        for (i = 1; i < kt_spr_n; i++) {
            KtSpr tmp = kt_sprs[i];
            j = i;
            while (j > 0 && kt_sprs[j - 1].sy < tmp.sy) {
                kt_sprs[j] = kt_sprs[j - 1];
                j--;
            }
            kt_sprs[j] = tmp;
        }

        for (i = 0; i < kt_spr_n && oam < 27; i++) {
            KtSpr *sp = &kt_sprs[i];
            kt_oam(oam++, sp->sx, sp->sy, sp->tile, sp->pal, sp->large, sp->flip);
        }
    }

    while (oam < 27) {
        oamMemory[(oam << 2) + 1] = 224;
        oam++;
    }

    /* Live 32x32 Track Minimap + Racer Blips (OAM 27..31, Super Mario Kart / F-Zero bottom-right corner!) */
    if (!hide) {
        s16 mmx = 216, mmy = 182;
        kt_oam(27, mmx + ((kt_x16 >> 9) & 31) - 2, mmy + ((kt_y16 >> 9) & 31) - 2, 164, 0, 0, 0);
        for (i = 0; i < 3; i++) {
            if (i < nr) {
                kt_oam(28 + i, mmx + ((kt_rx16[i] >> 9) & 31) - 2,
                       mmy + ((kt_ry16[i] >> 9) & 31) - 2, 164, (u16)(1 + i), 0, 0);
            } else {
                oamMemory[((28 + i) << 2) + 1] = 224;
            }
        }
        kt_oam(31, mmx, mmy, (u16)(192 + ((kt_track & 3) << 2)), 7, 1, 0);
    } else {
        for (i = 27; i < 32; i++) oamMemory[(i << 2) + 1] = 224;
    }

#ifndef PV
    oam_update_flag = 1;
#endif
    telemetry[66] = scene_events;
    telemetry[67] = scene_live;
    telemetry[68] = scene_taken;
    telemetry[69] = kt_rank;
    telemetry[70] = active;
    telemetry[71] = 0;
    telemetry[102] = kt_track;
    telemetry[103] = scene_upgrades;
#ifdef HAS_SCENE_SAVES
    telemetry[104] = kt_saved;
#else
    telemetry[104] = 0;
#endif
    telemetry[105] = scene_shots_fired;
}

static void kt_vblank(void) {
    s16 hofs, vofs;
    if (title || clear || blanked) {
        if (kt_hdma_on) kt_hdma_stop();
#if !defined(BANNER_SIZE) && !defined(PV)
        if (title) REG_TM = 0x16;
#endif
#ifndef PV
        while (REG_HVBJOY & 0x80) {
        }
#endif
        return;
    }
#ifdef HAS_KART_PER_TRACK_SKY
    if (kt_stream_c < 12) {
        if (kt_stream_c < 8) {
            u16 off = (u16)kt_stream_c << 11; /* 2,048 bytes per VBlank = 12 scanlines -> 0 skipped! */
            kt_dma_m7_chunk(kt_m7maps[kt_stream_trk] + off, off, 0x0800, 0x18, 0x00);
        } else if (kt_stream_c < 10) {
            u16 chunk = (u16)(kt_stream_c - 8);
            dmaCopyVram(kt_skys[kt_stream_trk] + (chunk << 11), 0x4000 + (chunk << 10), 2048);
        } else {
            u16 chunk = (u16)(kt_stream_c - 10);
            dmaCopyVram(kt_skymaps[kt_stream_trk] + (chunk << 11), SKYMAP_ADDR + (chunk << 10), 2048);
        }
        kt_stream_c++;
        if (kt_stream_c == 12) {
            kt_vram_trk = kt_stream_trk;
            kt_pal_dirty = 1;
        }
    }
#else
    if (kt_stream_c < 8) {
        u16 off = (u16)kt_stream_c << 11; /* 2,048 bytes per VBlank = 12 scanlines -> 0 skipped! */
        kt_dma_m7_chunk(kt_m7maps[kt_stream_trk] + off, off, 0x0800, 0x18, 0x00);
        kt_stream_c++;
        if (kt_stream_c == 8) kt_vram_trk = kt_stream_trk;
    }
#endif
    if (kt_pal_dirty) {
        kt_apply_track_pal(kt_track);
    }

    /* Start every frame in Mode 1 for scanlines 0..79 (Sky + HUD) */
    REG_BGMODE = 0x09;
    REG_TM = 0x16;
    REG_M7SEL = 0x00;

    /* Set Mode 7 camera pivot (M7X, M7Y) and scroll (BG1HOFS, BG1VOFS) */
    hofs = kt_cam_x - 128;
    vofs = kt_cam_y - 64;
    REG_M7X = (u8)(kt_cam_x & 0xFF);
    REG_M7X = (u8)((u16)kt_cam_x >> 8);
    REG_M7Y = (u8)(kt_cam_y & 0xFF);
    REG_M7Y = (u8)((u16)kt_cam_y >> 8);
    REG_BG1HOFS = (u8)(hofs & 0xFF);
    REG_BG1HOFS = (u8)((u16)hofs >> 8);
    REG_BG1VOFS = (u8)(vofs & 0xFF);
    REG_BG1VOFS = (u8)((u16)vofs >> 8);

    /* 360-degree seamless parallax horizon on Mode 1 BG2 (tracks lagged chase camera!) */
    {
        u16 sky_x = (u16)kt_cam_ang << 1;
        REG_BG2HOFS = (u8)(sky_x & 0xFF);
        REG_BG2HOFS = (u8)(sky_x >> 8);
        REG_BG2VOFS = 0;
        REG_BG2VOFS = 0;
    }

#ifndef PV
    if (!kt_hdma_on) {
        kt_hdma_start();
    } else {
        u8 a = kt_cam_ang >> 1;
        u8 q = (u8)((a - 32) & 127);
        hdmaSetTable(HDMA_CHANNEL_3, kt_hs_ptr(a));
        hdmaSetTable(HDMA_CHANNEL_4, kt_hf_ptr(a));
        hdmaSetTable(HDMA_CHANNEL_5, kt_hs_ptr(q));
        hdmaSetTable(HDMA_CHANNEL_6, kt_hf_ptr(q));
    }
#endif

    if (kt_hud_dirty) {
        static const char *const it_lbl[4] = { "-----", "AETHR", "PULSE", "SURGE" };
        const char *il = kt_item == 1 ? it_lbl[1] : (kt_item == 2 ? it_lbl[2] : (kt_boost ? it_lbl[3] : it_lbl[0]));
        u16 ic;
        u8 ia = (kt_item || kt_boost) ? 0x24 : 0x20;
        dmaCopyVram((u8 *)kt_hud_r1, HUDMAP_ADDR + 32 + 1, 24);
        dmaCopyVram((u8 *)kt_hud_r2, HUDMAP_ADDR + 64 + 21, 20);
        REG_VMAIN = 0x80;
        REG_VMADDL = (HUDMAP_ADDR + 32 + 26) & 255;
        REG_VMADDH = (HUDMAP_ADDR + 32 + 26) >> 8;
        for (ic = 0; ic < 5; ic++) {
            char ch = il[ic];
            REG_VMDATAL = ch == '-' ? 45 : (u8)ch;
            REG_VMDATAH = ia;
        }
        kt_hud_dirty = 0;
    }
#ifndef PV
    if (kt_clear_wait) {
        while (REG_HVBJOY & 0x80) {
        }
    }
#endif
}
