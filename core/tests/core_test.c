/* Core self-test ROM. Each check writes its result into ct_user, which the
 * harness reads after every frame wait (tools/corelib.py test). reg0..reg11
 * hold values; `clear` becomes 1 once the first phase has run. After 20
 * updates a second phase overwrites reg0..reg11 and sets `section` to 2;
 * after 50 a third (entities) sets it to 3, after 70 a fourth (more entity
 * movement, wind-up, half-pixel projectiles, targets) 4, and after 100 a
 * fifth (session flow, HUD, banner return, OAM ranges, frame align) 5. */
#include "cetras/core.h"

u16 ct_user[16]; /* ticks clear paused section reg0..reg11 */
static u16 published[CT_TELEMETRY_WORDS];

static u8 score[5];
static u16 live[6];
static const u8 no_phrases[2];
static const u16 no_cues[6], no_levels[3];

/* Entity tables. Phase 3: a walker (kind 0), its projectile (1), a hopper
 * (2). Phase 4: a seeker with a wind-up (3), a walker keeping its rate (4),
 * a half-pixel projectile (5), a swayer (6). */
#define NS CT_NO_STATE
#define Z4 0, 0, 0, 0
#define Z12 Z4, Z4, Z4
#define Z16 Z4, Z4, Z4, Z4
#define MV(k) ((k) | CT_V_MVX)
const u16 ct_kinds[7 * CT_KIND_WORDS] = {
    /* flags hp hw hh dy sprite flash delay stagger death damage state low_hp low_state score vx
       vy clock gravity land */
    CT_KF_HARM | CT_KF_SHOOT, 3, 4, 4, (u16)-2, 0, 5, 2, 3, 0, 1, 0, 1, 4, 0, 1, Z4, Z12,
    0, 1, 2, 2, 0, 0, 0, 0, 0, 0, 1, 3, 0, NS, 0, 0, Z4, Z12,
    CT_KF_HARM, 1, 4, 4, 0, 0, 0, 0, 0, 0, 1, 5, 0, NS, 0, 0, Z4, Z12,
    CT_KF_HARM | CT_KF_CLOCK | CT_KF_ALTERNATE | CT_KF_WINDOW, 2, 3, 3, 0, 0, 0, 2, 1, 0, 0, 6, 0, NS, 0, (u16)-1,
    0, 5, 0, 0, Z12,
    CT_KF_RATE, 1, 3, 3, 0, 0, 0, 0, 0, 0, 0, 7, 0, NS, 0, 1, Z4, Z12,
    CT_KF_HALF, 1, 2, 2, 0, 0, 0, 0, 0, 0, 0, 9, 0, NS, 0, 0, Z4, Z12,
    CT_KF_CLOCK, 1, 3, 3, 0, 0, 0, 0, 0, 0, 0, 8, 0, NS, 0, (u16)-3, Z4, Z12,
};
const u16 ct_states[10 * CT_STATE_WORDS] = {
    /* time next move ma mb mc md | fire_cd volley aim aim_vy aim_lo aim_hi wind - | on_hit
       track_zone track_lo track_hi */
    4, 1, CT_MOVE_PATROL, 0xFFFF, NS, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, NS, Z16,
    0, 1, CT_MOVE_BOUNCE, 0xFFFF, 98, 103, 2, 3, 1, CT_AIM_TARGET, 0, 0, 0, 0, 0, 2, Z16,
    0, 2, CT_MOVE_CHASE, 0xFFFF, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, NS, Z16,
    0, 3, CT_MOVE_NONE, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, NS, Z16,
    2, 0, CT_MOVE_NONE, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, NS, Z16, /* low-hp phase */
    0, 5, CT_MOVE_HOP, 0, 3, 4, 1, 0, 0, 0, 0, 0, 0, 0, 0, NS, Z16,
    0, 6, CT_MOVE_SEEK, 0xFFFF, 0, 1, 1, 3, 17, CT_AIM_TARGET, 0, 0, 0, 2, 0, NS, Z16,
    0, 7, CT_MOVE_WALK, 0xFFFF, 10, 14, 2, 0, 0, 0, 0, 0, 0, 0, 0, NS, 2, 40, 60, 0, Z12,
    0, 8, CT_MOVE_SINE, 0xAAAA, 1, 1, CT_STEP_ONE | (CT_STEP_NONE << 8), 0, 0, 0, 0, 0, 0, 0, 0, NS, Z16,
    0, 9, CT_MOVE_NONE, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, NS, Z16,
};
/* Volley 1: three projectiles of kind 1, speed 4 toward the target, vy -2, 0, +2.
 * Volley 17: one of kind 5 at speed 4 along the target's main axis. */
const u16 ct_volleys[23] = {
    0, 3, MV(1), (u16)-1, (u16)-2, 4, (u16)-2, MV(1), (u16)-1, (u16)-2, 4, 0, MV(1), (u16)-1, (u16)-2, 4, 2,
    1, 5 | CT_V_AXIS, 0, 0, 4, 0,
};

static void think0(u16 from, u16 to) {
    for (; from <= to; from++) {
        ct_ent_ticks = from;
        ct_entity_think(0);
    }
}

/* Phase 4 data: HUD labels (two pages, goal, game over, paused, one prompt;
 * label k starts with the words k + 1 and k + 20), BG1 tiles and map. */
static u8 labels4[6 * CT_HUD_LABEL_BYTES];
static const u8 bg_tiles[8] = {0x11, 0x22, 0x33, 0x44, 0x55, 0x66, 0x77, 0x88};
static const u8 bg_map[4] = {0x99, 0xaa, 0xbb, 0xcc};
static const u8 bg_pal[2];
static u16 title, paused, aligned;

/* One session update with these pads held; returns its code. */
static u16 session(u16 pad1, u16 pad2, u16 clear, u16 hearts) {
    pad_keys[0] = pad1;
    pad_keys[1] = pad2;
    return ct_session_step(&title, &paused, clear, hearts);
}

static u16 vram_word(u16 addr) {
    u16 lo;
    REG_VMAIN = 0x80;
    REG_VMADDL = (u8)addr;
    REG_VMADDH = (u8)(addr >> 8);
    lo = REG_RDVRAML;
    return lo | ((u16)REG_RDVRAMH << 8);
}

/* Three choices of one word: the row without a save, then idle and lit. */
static const u8 title_words[14] = {9, 0, 1, 0, 2, 0, 3, 0, 4, 0, 5, 0, 6, 0};

/* The same with tall letters: none, START idle and lit, COOP idle and lit. */
static const u8 tall_words[20] = {9, 0, 9, 0, 1, 0, 2, 0, 3, 0, 4, 0, 5, 0, 6, 0, 7, 0, 8, 0};
static const u8 tall_tiles[4] = {0x11, 0x22, 0x33, 0x44};
static const u8 tall_glow[24] = {1, 1, 1, 1, 1, 1, 2, 2, 2, 2, 2, 2, 3, 3, 3, 3, 3, 3, 2, 2, 2, 2, 2, 2};
static const u16 tall_sprite[2] = {8, 10};

/* The menu's three words in VRAM, one nibble each. */
static u16 title_shown(void) {
    ct_title_commit();
    return vram_word(0x7400) | (vram_word(0x7440) << 4) | (vram_word(0x7480) << 8);
}

/* The title menu, with the screen off: moves, a skipped CONTINUE, choices. */
static void title_menu(void) {
    u16 a, b;
    setScreenOff();
    ct_title_setup(title_words, 2, 0x7400, CT_TITLE_START | (CT_TITLE_COOP << 4) | (CT_TITLE_CONTINUE << 8), 3);
    title = 1;
    ct_title_open(0);
    ct_user[11] = title_shown();             /* START lit, no save */
    a = session(KEY_DOWN, 0, 0, 3);          /* HOLD; on COOP */
    a |= ct_title_at << 4;
    session(0, 0, 0, 3);
    session(KEY_DOWN, 0, 0, 3);              /* skips CONTINUE */
    a |= ct_title_at << 8;
    session(0, 0, 0, 3);
    session(KEY_UP, 0, 0, 3);                /* wraps past it */
    session(KEY_UP, 0, 0, 3);                /* held: no repeat */
    a |= ct_title_at << 12;
    ct_user[12] = a;
    b = session(KEY_A, 0, 0, 3);             /* COOP: BEGIN, player 2 joins once */
    b |= ct_title_join() << 4;
    b |= ct_title_join() << 5;
    session(0, 0, 0, 3);
    title = 1;
    ct_title_open(1);                        /* a save: starts on CONTINUE */
    b |= (title_shown() == 0x631) << 6;
    b |= session(KEY_START, 0, 0, 3) << 8;   /* CONTINUE */
    b |= title << 12;
    ct_user[13] = b;
    /* Tall letters: two-high rows, tiles lent and given back; the sprite and glow. */
    ct_title_letters(tall_tiles, 4, 0x7600, bg_map);
    ct_title_glow(tall_glow);
    ct_title_sprite(tall_sprite, 2, 0x30, 1, 40, 60);
    ct_title_setup(tall_words, 2, 0x7400, CT_TITLE_START | (CT_TITLE_COOP << 4), 2);
    title = 1;
    ct_title_open(0);
    title_shown();
    a = (vram_word(0x7400) == 3) | ((vram_word(0x7420) == 4) << 1);     /* START lit */
    a |= ((vram_word(0x7440) == 5) << 2) | ((vram_word(0x7460) == 6) << 3); /* COOP idle */
    a |= (vram_word(0x7600) == 0x2211) << 4;
    ct_title_leave();
    a |= (vram_word(0x7600) == 0xaa99) << 5;
    ct_title_open(0);                        /* back on the title: up again */
    ct_title_commit();
    a |= (vram_word(0x7600) == 0x2211) << 6;
    session(KEY_DOWN, 0, 0, 3);
    oam_update_flag = 0;
    for (b = 0; b < 8; b++)
        ct_title_draw();                     /* clock 8: second frame, 1 px down */
    a |= (oamMemory[0] == 40) << 7;
    a |= (oamMemory[1] == 60 + 16 + 1) << 8;
    a |= (oamMemory[2] == 10) << 9;
    a |= (oam_update_flag != 0) << 10;
    ct_title_commit();                       /* second glow step, colours 5..7 */
    REG_CGADD = 5;
    b = REG_RDCGRAM;
    b |= (u16)REG_RDCGRAM << 8;
    a |= (b == 0x0202) << 11;
    ct_user[14] = a;
    ct_title_leave();
    ct_title_letters(tall_tiles, 0, 0, bg_map);
    ct_title_glow(0);
    ct_title_sprite(tall_sprite, 0, 0, 0, 0, 0);
    ct_oam_hide(0);
    ct_title_items = 0;
    pad_keys[0] = 0;
    ct_input_frame();
    setScreenOn();
}

/* Phase 5: session flow, HUD label and map, BG1 reload after the banner,
 * OAM ranges and the first-frame wait. */
static void phase5(void) {
    u8 *m = oamMemory;
    u16 a, b, c, i;
    /* Session: each code is a nibble, oldest in the low bits. */
    title = 1;
    paused = 0;
    a = session(0, 0, 0, 3);                       /* title, no START: HOLD */
    a |= session(KEY_START | KEY_X, 0, 0, 3) << 4; /* CONTINUE, title cleared */
    a |= session(0, 0, 0, 3) << 8;                 /* PLAY */
    a |= session(KEY_START, 0, 0, 3) << 12;        /* pause: HOLD */
    b = session(0, 0, 0, 3);                       /* paused: HOLD */
    b |= session(KEY_START, 0, 0, 3) << 4;         /* unpause: HOLD */
    b |= session(0, 0, 1, 3) << 8;                 /* clear: HOLD */
    b |= session(KEY_START, 0, 1, 3) << 12;        /* START on clear: RESET */
    c = paused;
    title = 1;
    c |= session(0, KEY_START, 0, 3) << 4;         /* pad 2 holding START: BEGIN */
    c |= session(0, KEY_START, 0, 0) << 8;         /* out of hearts: HOLD */
    c |= session(KEY_START, 0, 0, 0) << 12;        /* START on game over: RESET */
    ct_user[4] = a;
    ct_user[5] = b;
    ct_user[6] = c + 2 * title;
    pad_keys[0] = pad_keys[1] = 0;
    ct_input_frame();

    /* HUD: label picks and uploads (screen off), map base. */
    for (i = 0; i < 6; i++) {
        labels4[i * CT_HUD_LABEL_BYTES] = (u8)(i + 1);
        labels4[i * CT_HUD_LABEL_BYTES + 2] = (u8)(i + 20);
    }
    setScreenOff();
    ct_hud_setup(labels4, 0x7000, 2);
    a = ct_hud_label == 0xffff;
    ct_hud_status(0, 0, 0, 1);
    a += 2 * (ct_hud_label == 1 && vram_word(0x7000) == 2);
    ct_hud_status(1, 1, 1, 0);
    a += 4 * (ct_hud_label == 3 && vram_word(0x7001) == 23);
    ct_hud_status(0, 1, 1, 0);
    a += 8 * (ct_hud_label == 4);
    ct_hud_status(0, 0, 1, 0);
    a += 16 * (ct_hud_label == 2 && vram_word(0x7000) == 3);
    ct_hud_map(0x5800);
    a += 32 * (ct_hud_shown == 0x5800);
    ct_user[7] = a;

    /* Banner return: leave, reload BG1 over two calls, then screen on. */
    ct_banner_setup(bg_tiles, 8, bg_map, bg_pal, 0x6000, 0x6800);
    ct_banner_game(bg_tiles, 8, bg_map, 4);
    ct_banner_phase = 3; /* as if the banner were showing */
    a = ct_banner_return(bg_pal, 0x17);
    a += 4 * (ct_banner_phase == 0) + 8 * (vram_word(0x6000) == 0x2211) + 16 * (vram_word(0x6002) != 0x6655);
    b = ct_banner_return(bg_pal, 0x17);
    a += 32 * b + 128 * (vram_word(0x6002) == 0x6655) + 256 * (vram_word(0x6801) == 0xccbb);
    a += 512 * ct_banner_return(bg_pal, 0x17);
    ct_user[8] = a;

    /* OAM ranges: hide [3, 6); empty and reversed ranges do nothing. */
    for (i = 0; i < 10; i++)
        m[(i << 2) + 1] = 7;
    ct_oam_hide_range(3, 6);
    ct_oam_hide_range(8, 8);
    ct_oam_hide_range(9, 7);
    a = 0;
    for (i = 0; i < 10; i++)
        a |= (u16)(m[(i << 2) + 1] == 224) << i;
    ct_user[9] = a;

    ct_user[10] = aligned; /* measured at boot, before the first update */
    title_menu();
    ct_user[15] = 0;
    ct_user[3] = 5;
}

/* Phase 3: entity runtime (spawn, states, movement, volleys, damage, hits). */
static void phase3(void) {
    u16 a, b, c, e;
    ct_entity_init(8, 4);
    ct_ent_view_lo = 0;
    ct_ent_view_hi = 255;
    ct_ent_aim_x = 0;
    ct_shot_lo = 0;
    ct_shot_hi = 255;
    ct_shot_top = 0;
    ct_shot_bottom = 223;
    ct_entity_spawn(0, 100, 50);
    ct_entity_spawn(0, 300, 50);
    think0(1, 8); /* patrol 4 updates, then bounce 98..103 and fire once */
    ct_user[4] = ct_ent_x[0] + 256 * ct_ent_state[0];
    ct_user[5] = ct_ent_vx[0] + 16 * ct_ent_cd[0];
    ct_user[6] = (ct_shot_vy[0] + 2) + 16 * (ct_shot_vy[1] + 2) + 256 * (ct_shot_vy[2] + 2);
    ct_shot_update();
    ct_user[7] = ct_shot_x[0] + 256 * ct_shot_y[0];
    ct_user[8] = (u16)ct_shot_vx[1];
    ct_user[9] = ct_ent_cd[1] + 256 * ct_ent_hp[1];
    a = ct_entity_damage(0, 1); /* on-hit state */
    b = ct_entity_damage(0, 1); /* low-hp state */
    ct_user[10] = a + 2 * b + 4 * (ct_ent_state[0] == 4) + 8 * (ct_ent_flash[0] == 5) + 16 * (ct_ent_live[0] == 3);
    think0(9, 10); /* the low-hp state times out back to state 0 */
    ct_user[11] = ct_ent_state[0] + 16 * ct_ent_timer[0];
    c = ct_entity_damage(0, 1);
    ct_user[12] = c + 2 * ct_ent_live[0] + 4 * ct_entity_count();
    e = ct_entity_spawn(2, 50, 100);
    think0(1, 7);
    ct_user[13] = 100 - ct_ent_y[0];
    think0(8, 11);
    ct_user[13] += 16 * (ct_ent_y[0] == 100 && ct_ent_vy[0] == 0) + 64 * (e == 0);
    ct_user[14] = CT_ENT_TOUCH(1, 306, 48, 2, 1) + 2 * CT_ENT_TOUCH(1, 307, 48, 2, 1) +
                  4 * CT_ENT_TOUCH(1, 300, 54, 2, 1) + 8 * CT_ENT_TOUCH(1, 300, 43, 2, 1);
    ct_user[15] = 16 * CT_SHOT_TOUCH(1, 98, 48, 1, 1);
    ct_shot_x[0] = 300;
    ct_shot_update();
    ct_user[15] += ct_shot_live[0] + ct_shot_live[1] + ct_shot_live[2] + ct_shot_live[3];
    ct_user[3] = 3;
}

/* Phase 4: seek, wind-up, axis volley, half pixels, targets, walk with
 * tracking, kept rate, sine steps, glide, steer at the nearer aim point,
 * ct_entity_at and held slots. */
static void phase4(void) {
    u16 r = 0, w2, w3, n;
    ct_entity_init(4, 4);
    ct_ent_view_lo = -1000;
    ct_ent_view_hi = 1000;
    ct_ent_aim_x = 50;
    ct_ent_aim_y = 60;
    ct_ent_aims = 1;
    ct_shot_lo = 0;
    ct_shot_hi = 255;
    ct_shot_top = 0;
    ct_shot_bottom = 223;
    ct_entity_spawn(3, 40, 60);
    ct_entity_spawn(3, 40, 60);
    ct_user[4] = (ct_ent_vx[0] & 15) + 16 * (ct_ent_vx[1] & 15) + 256 * ct_ent_clock[1] + 4096 * ct_ent_cd[1];
    r = ct_entity_think(0);
    r += 2 * ct_entity_think(0); /* cooldown out: wind-up starts */
    w2 = ct_ent_wind[0];
    r += 4 * ct_entity_think(0);
    w3 = ct_ent_wind[0];
    r += 8 * ct_entity_think(0); /* fires along x */
    ct_user[5] = ct_ent_x[0] + 256 * r;
    ct_user[6] = w2 + 16 * w3 + 256 * ct_ent_cd[0];
    ct_shot_vx[0] = 3; /* half pixels */
    ct_shot_vy[0] = -1;
    ct_shot_update();
    ct_shot_update();
    ct_user[7] = ct_shot_x[0] + 256 * ct_shot_y[0];
    ct_shot_vx[0] = 0;
    ct_shot_vy[0] = 0;
    ct_shot_targets = 1;
    ct_shot_tx[0] = 46;
    ct_shot_tlo[0] = 55;
    ct_shot_thi[0] = 65;
    ct_shot_update();
    ct_user[8] = ct_shot_live[0] + 16 * ct_shot_events;
    ct_shot_live[0] = 0;
    ct_shot_targets = 0;
    n = ct_entity_spawn(4, 11, 50);
    ct_entity_think(n);
    ct_entity_think(n); /* turns at 14 */
    ct_entity_think(n);
    ct_user[9] = ct_ent_x[n] + 16 * (ct_ent_vx[n] & 15) + 256 * ct_ent_y[n];
    ct_ent_fire[n] = 7;
    ct_entity_enter(n, 7);
    ct_ent_fire[0] = 9;
    ct_entity_enter(0, 6);
    ct_user[10] = ct_ent_fire[n] + 16 * ct_ent_fire[0];
    n = ct_entity_spawn(6, 100, 80);
    while (ct_ent_clock[n] < 19)
        ct_entity_think(n);
    ct_user[11] = ct_ent_x[n] + 256 * ct_ent_y[n];
    ct_ent_md[n] = CT_STEP_EASE | (CT_STEP_VX << 8);
    ct_entity_think(n);
    ct_entity_think(n);
    ct_ent_vx[n] = -1;
    ct_entity_think(n);
    ct_entity_think(n);
    ct_user[12] = ct_ent_x[n];
    ct_ent_move[n] = CT_MOVE_GLIDE;
    ct_ent_ma[n] = 0xFFFF;
    ct_ent_vx[n] = 2;
    ct_ent_vy[n] = -1;
    ct_entity_think(n);
    ct_user[13] = ct_ent_x[n] + 256 * ct_ent_y[n];
    ct_ent_move[n] = CT_MOVE_STEER;
    ct_ent_mb[n] = 10;
    ct_ent_mc[n] = 2;
    ct_ent_vx[n] = -1;
    ct_ent_aims = 2;
    ct_ent_aim2_x = 80;
    ct_ent_aim2_y = 100;
    ct_entity_think(n); /* 4 ahead of the nearer point: no steering */
    w2 = ct_ent_y[n];
    ct_ent_x[n] = 100;
    ct_entity_think(n); /* 19 ahead: steers down */
    ct_user[14] = w2 + 256 * ct_ent_y[n];
    r = ct_entity_at(41, 60, 0, 0, CT_KF_HARM);
    ct_ent_live[0] = CT_ENT_HELD;
    r += 4 * ct_entity_at(41, 60, 0, 0, CT_KF_HARM);
    r += 16 * ct_entity_at(41, 60, 0, 0, CT_KF_PICKUP);
    ct_user[15] = r;
    ct_user[3] = 4;
}

/* Phase 2: sprite writers (assembly), bands, fx timers, effects, banner. */
static void phase2(void) {
    u8 *m = oamMemory;
    ct_oam8(3, 100, 50, 0x42, 0x35);
    ct_user[4] = m[12] | (m[13] << 8);
    ct_user[5] = m[14] | (m[15] << 8);
    ct_oam8(4, 249, 10, 1, 2);  /* x > 248: hidden */
    ct_oam8(5, -1, 10, 1, 2);   /* x < 0: hidden */
    ct_oam8(6, 0, -5, 1, 2);    /* negative y wraps, still written */
    ct_user[6] = (m[17] == 224) + 2 * (m[21] == 224) + 4 * (m[25] == 251);
    m[514] = 0xf3;
    ct_oam(9, -8, 20, 0x1a3, CT_OBJ_ATTR(2, 3, 0), 1);
    ct_user[7] = m[36] | (m[37] << 8);
    ct_user[8] = m[38] | (m[39] << 8);
    ct_oam(10, 30, 20, 5, 0x30, 0); /* small, on-screen: clears its two bits */
    ct_user[9] = m[514];
    ct_oam(11, -32, 0, 1, 0x30, 1);
    ct_oam(12, 256, 0, 1, 0x30, 1);
    ct_oam(13, 0, -32, 1, 0x30, 1);
    ct_oam(14, -31, -31, 1, 0x30, 1);
    ct_user[10] = (m[45] == 224) + 2 * (m[49] == 224) + 4 * (m[53] == 224) + 8 * (m[57] == 225);
    ct_bands_set(0, 40, 3, 0xe5);
    ct_bands_end(1);
    ct_user[11] = ct_bands[0] + ct_bands[1] * 256;
    ct_user[12] = ct_bands[2] + ct_bands[3] * 256;
    ct_shake(5, 2);
    ct_shake(3, 4);
    ct_hitstop(6);
    ct_hitstop(2);
    ct_user[13] = ct_shake_ticks * 16 + ct_shake_mag;
    ct_user[14] = ct_hitstop_ticks;
    ct_music_song(no_phrases, no_cues, no_cues, no_cues, no_levels);
    ct_note(0x1234, 40);
    ct_note(0x0800, 30); /* quieter: loses to the first */
    ct_music_frame(0, 0, 0);
    ct_banner_commit();  /* never set up: must do nothing */
    ct_music_publish(published);
    ct_user[15] = (ct_music_effect == 0x1234) + 2 * (ct_banner_phase == 0) +
                  4 * (published[CT_T_SFX_PITCH] == 0x1234 &&
                       published[CT_T_AUDIO_FAULTS] == ct_audio_faults);
    ct_user[3] = 2;
}

int main(void) {
    u8 payload[3];
    u16 i, a, b;

    consoleInit();

    /* bcd: 99 tens + 7 tens at the tens digit -> 00 1060; then saturate */
    ct_bcd_add(score, 5, 3, 99);
    ct_bcd_add(score, 5, 3, 7);
    ct_user[4] = (u16)score[1] * 100 + score[2] * 10 + score[3];
    ct_bcd_add(score, 5, 3, 60000);
    ct_user[5] = score[0] + score[1] + score[2] + score[3] + score[4];

    /* pool: take 3, free the middle one, take again -> reuses index 1 */
    a = ct_pool_take(live, 0, 6);
    a = ct_pool_take(live, 0, 6);
    b = ct_pool_take(live, 0, 6);
    live[a] = 0;
    ct_user[6] = ct_pool_take(live, 0, 6);
    ct_user[7] = ct_pool_count(live, 6);

    /* rng is deterministic */
    ct_rng_state = 1;
    a = ct_rng();
    b = ct_rng();
    ct_user[8] = a;
    ct_user[9] = b;

    /* save journal: two stores, load picks the newest; corrupt magic rejected */
    ct_save_setup('C', 'X', 1, 3, 3, 0);
    ct_save_load();
    payload[0] = 1; payload[1] = 42; payload[2] = 7;
    ct_save_store(payload, 3);
    payload[0] = 2; payload[1] = 43;
    ct_save_store(payload, 3);
    ct_saved = 0;
    ct_save_load();
    ct_user[10] = ct_saved;
    ct_user[11] = ct_save_byte(0) * 256 + ct_save_byte(1);
    ct_save_setup('C', 'Y', 1, 3, 3, 0);
    ct_user[12] = ct_save_load();
    ct_save_setup('C', 'X', 1, 3, 2, 0); /* stage 2 now out of range: older slot wins */
    ct_save_load();
    ct_user[13] = ct_save_byte(0);

    /* math */
    ct_user[14] = CT_OVERLAP(10, 10, 18, 14, 8, 4) + 2 * CT_OVERLAP(10, 10, 19, 10, 8, 4);
    ct_user[15] = (u16)CT_CLAMP(-5, 0, 9) + 16 * (u16)CT_ABS(-3);

    setScreenOn();
    /* ct_frame_align returns at the top of a visible frame: outside VBlank,
     * on one of the first scanlines. */
    ct_frame_align();
    (void)REG_STAT78;
    (void)REG_SLHV;
    a = REG_OPVCT;
    a |= (u16)(REG_OPVCT & 1) << 8;
    aligned = !(REG_HVBJOY & 0x80) && a < 4;
    ct_user[1] = 1;
    for (i = 0;; i++) {
        ct_frame_begin();
        ct_user[0] = i;
        if (i == 20)
            phase2();
        if (i == 50)
            phase3();
        if (i == 70)
            phase4();
        if (i == 100)
            phase5();
        ct_game_wait();
    }
    return 0;
}
