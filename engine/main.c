/* CETRAS street runtime. World x is in pixels. Vertical units are 1/20 pixel. */
#include <snes.h>
#include "project.h"
#ifndef PV
#include <snes/audio.h>
#endif

typedef struct {
    s16 x, y20, velocity, face, stride, pose;
    u16 held, grace, buffer, grounded;
#ifdef CREWPAL_SIZE
    u16 spring, bonus_step, fraction;
#endif
#ifdef HAS_MOTION
    u16 idle, landing;
#ifdef HAS_ACTIONS
    u16 action_ticks, angled;
#endif
#endif
} Actor;

Actor players[2], visitors[2];
#ifndef GUARD_CAPACITY
#define GUARD_CAPACITY GUARDS
#endif
#ifdef HAS_CONVOY
u16 arrived[20], descent[GUARD_CAPACITY], outpost_age, level, blasts, rockets[2];
u16 blast_held, power_shot[2];
#ifdef HAS_CAMPAIGN
u16 stage_index, load_phase, completed, album, rescued_total;
#endif
#endif
#ifdef HAS_PATROL
#ifdef HAS_SPECIALS
#ifdef HAS_WALLS
s16 wall_x;
u16 wall_hp, wall_ready, shown_hearts;
static void reset_wall(void);
#if defined(HAS_CAMPAIGN) && defined(HAS_CONVOY)
#ifdef SIGNALS_SIZE
u16 front_kind;
#endif
#ifdef CREWPAL_SIZE
u16 telemetry[200];
#elif defined(GPANEL_SIZE)
u16 telemetry[197];
#elif defined(SCORECARDS_SIZE)
u16 telemetry[190];
#elif defined(SIGNALS_SIZE)
u16 telemetry[183];
#elif defined(HAS_ASSAULT)
u16 telemetry[167];
#elif defined(HAS_COMPONENT)
u16 telemetry[155];
#elif defined(ENDCARDS_SIZE)
u16 telemetry[150];
#else
u16 telemetry[149];
#endif
#ifdef ENDCARDS_SIZE
u16 ending_page, ending_clock, ending_dirty;
#endif
u16 route_request, route_choice, practice, route_dirty;
#else
u16 telemetry[138];
#endif
#elif defined(HAS_SIDECAR) || defined(HAS_SPREAD)
u16 telemetry[128];
#else
u16 telemetry[113];
#endif
#if defined(HAS_SIDECAR) || defined(HAS_SPREAD)
#define HAS_ROAD 1
u16 bike_phase, gift, spread[2], spread_fired, pellets;
static void reset_road(void);
#endif
#define PATROL_SLOTS 5
u16 patrol_hp[GUARD_CAPACITY], throw_owner, throw_tick, thrown, orders, bursts, burst_live;
u16 arc_phase, arc_tick, pickup, ammo[2], heavy_fired, heavy_cool;
s16 arc_x, arc_y, arc_vx, arc_y20, arc_vy, arc_frac, pickup_y;
static void reset_specials(void);
#else
u16 telemetry[95];
#define PATROL_SLOTS 3
#endif
#ifdef HAS_EDGE_RECOIL
u16 edge_id, edge_ticks;
#endif
u16 patrol_used, patrol_drawn;
u16 patrol_slot[PATROL_SLOTS], patrol_time[GUARD_CAPACITY], patrol_flip[GUARD_CAPACITY], volley_wait, last_volley;
u16 patrol_dead[GUARD_CAPACITY], entry_wait[GUARD_CAPACITY];
s16 patrol_x[GUARD_CAPACITY], slope, slope_error, span, impact_y, rise[2];
#elif defined(HAS_HOIST)
#ifdef HAS_CAMPAIGN
u16 telemetry[82];
u16 stage_index, load_phase, completed, album, rescued_total;
#else
u16 telemetry[77];
#endif
u16 hoist_phase, riders, deck_visible, deck_y, can_board;
s16 deck20, old_deck20;
#elif defined(HAS_SCENE)
#if defined(HAS_SCENE_WORLD) || defined(HAS_SCENE_SHMUP) || defined(HAS_SCENE_RUNGUN) || defined(HAS_SCENE_TOPDOWN) || defined(HAS_SCENE_KART) || defined(HAS_SCENE_FIGHTER) || defined(HAS_SCENE_PLATFORMER) || defined(HAS_SCENE_RPG)
u16 telemetry[106];
u16 scene_level, scene_upgrades, scene_shots_fired;
#else
u16 telemetry[102];
#endif
u16 scene_events, scene_live, scene_taken, scene_actor, scene_player, scene_use;
#ifdef HAS_SCENE_SHMUP
static u16 sh_boss_state, sh_ink_ticks;
static void sh_reset(void);
static void sh_step(void);
static void sh_draw(void);
static void sh_vblank(void);
#elif defined(HAS_SCENE_RUNGUN)
static void rg_reset(void);
static void rg_step(void);
static void rg_draw(void);
static void rg_vblank(void);
#elif defined(HAS_SCENE_TOPDOWN)
static u16 td_room, td_boss_alive;
static void td_reset(void);
static void td_step(void);
static void td_draw(void);
static void td_vblank(void);
#elif defined(HAS_SCENE_KART)
static u8 kt_track;
static void kt_boot_vram_p0(void);
static void kt_boot_vram_p1(void);
static void kt_boot_vram_p2(void);
#ifndef BANNER_SIZE
static void kt_boot_vram(void);
#endif
static void kt_reset(void);
static void kt_step(void);
static void kt_draw(void);
static void kt_vblank(void);
#elif defined(HAS_SCENE_FIGHTER)
static void ft_reset(void);
static void ft_step(void);
static void ft_draw(void);
static void ft_vblank(void);
#elif defined(HAS_SCENE_PLATFORMER)
static void pl_reset(void);
static void pl_step(void);
static void pl_draw(void);
static void pl_vblank(void);
#elif defined(HAS_SCENE_RPG)
static void rpg_reset(void);
static void rpg_step(void);
static void rpg_draw(void);
static void rpg_vblank(void);
#elif defined(HAS_SCENE_WORLD)
s16 scene_x[10], scene_y[10];
u16 scene_phase[10], scene_left[10];
static void sc_world_reset(void);
#else
s16 scene_x[SCENE_COUNT], scene_y[SCENE_COUNT];
u16 scene_phase[SCENE_COUNT], scene_left[SCENE_COUNT];
static void scene_reset(void);
#endif
#ifdef HAS_SCENE_FX
static void scene_fx_reset(void);
#endif
#elif defined(HAS_CIRCUIT)
u16 telemetry[72];
u16 lights, presses, solved, standing1, standing2, resets;
#elif defined(HAS_SCORE)
u16 telemetry[66];
#else
u16 telemetry[59];
#endif
#ifdef HAS_SCORE
u16 effect_pitch, effect_level;
#endif
u16 horizon;
u16 upper_hint;
#if defined(PV) || defined(HAS_WALLS)
u16 dot_mask;
#endif
#ifdef PV
u16 scroll_street, scroll_sky;
#endif
#ifdef HAS_SCENE
#define FIRST_CACHED 12
#if defined(HAS_SCENE_SHMUP) || defined(HAS_SCENE_RUNGUN) || defined(HAS_SCENE_TOPDOWN) || defined(HAS_SCENE_KART) || defined(HAS_SCENE_FIGHTER) || defined(HAS_SCENE_PLATFORMER) || defined(HAS_SCENE_RPG)
#define OBJECTS 108
#elif defined(HAS_SCENE_FX) || defined(HAS_SCENE_WORLD)
#ifdef HAS_SCENE_WEAPON
#define OBJECTS 44
#else
#define OBJECTS 42
#endif
#else
#define OBJECTS 33
#endif
#elif defined(HAS_CIRCUIT)
#define FIRST_CACHED 12
#define OBJECTS 36
#elif defined(CHEER_TICKS)
#ifdef HAS_CAMPAIGN
u16 cheers[8];
#ifdef INDEXED_RESCUES
u16 cheer_left;
#endif
#else
u16 cheers[COUNT];
#endif
const u16 hop[] = {0, 3, 6, 8, 10, 11, 12, 11, 10, 8, 6, 3};
#ifdef HAS_PATROL
#define FIRST_CACHED PATROL_CACHED
#else
#define FIRST_CACHED 11
#endif
#ifdef HAS_WALLS
#define OBJECTS 110
#elif defined(HAS_ROAD)
#define OBJECTS 95
#elif defined(HAS_SPECIALS)
#define OBJECTS 71
#elif defined(HAS_PATROL)
#define OBJECTS (GUARD_TOP + 14)
#elif defined(HAS_HOIST)
#define DECK_BASE (GUARD_TOP + 5)
#define OBJECTS (DECK_BASE + 6)
#elif defined(HAS_FINALE)
#define OBJECTS (GUARD_TOP + 5)
#else
#define OBJECTS (GUARD_TOP + 4)
#endif
#else
#define FIRST_CACHED 12
#define OBJECTS (30 + EXTRA)
#endif
#ifdef HAS_MOTION
u16 win_clock, loaded[2], pending[2];
#ifdef HAS_ACTIONS
/* Scroll scheduling follows the underlying motion phase. Action frames
 * use the same physical cache but must not stall a whole run cycle. */
u16 motion_cache[2];
#ifdef HAS_HEAVY_POSES
/* Same controller states, different costume. Keep the seated and win
 * frames at their existing indices. Idle variants share one ready pose. */
const u16 equipped_frame[] = {
    31, 32, 33, 34, 35, 36, 37, 38, 39, 53, 54, 55, 12, 31, 31, 56,
    16, 17, 40, 41, 42, 43, 44, 45, 46, 47, 48, 49, 50, 51, 52
};
#endif
#else
#define motion_cache loaded
#endif
#endif
u16 room, door_hold, near_door, transition, card_player, bonus, grade, room_ticks;
u16 reveal, result_dirty, door_lock, holder, reward_time;
#define ROOM_HUD (SKYMAP_ADDR + 1024)
u16 area, blocked, label, first_column;
u16 graphic_dest, map_dest, reload, blanked;
u8 *graphic_src, *map_src;
u16 title, hud, shown;
u16 active, collected, rescued, card, clear, ticks, paused, last, sound;
s16 camera, car;
typedef struct {
    s16 x, y, speed;
} Shot;
Shot shots[3];
u16 hearts, immunity, struck, removed, defeated, windup, flash;
s16 guard, impact, facing;
#define FLOOR 191
#define ICON 452
#ifdef TOPS0_SIZE
/* OAM 0..3 and 6..9 extend bodies 4 and 5. All of P1 is ahead of P2,
 * even when a jumping player's boots cross the other player's face. */
#ifdef HAS_WALLS
#define EXTRA_LARGE(i) ((i) == 42 || (i) == 47 || (i) == 52 || (i) == 57 || (i) == 71 || (i) == 72 || (i) == 95 || (i) == 96)
#elif defined(HAS_ROAD)
#define EXTRA_LARGE(i) ((i) == 42 || (i) == 47 || (i) == 52 || (i) == 57 || (i) == 71 || (i) == 72)
#elif defined(HAS_SPECIALS)
#define EXTRA_LARGE(i) ((i) == 42 || (i) == 47 || (i) == 52 || (i) == 57)
#elif defined(HAS_PATROL)
#define EXTRA_LARGE(i) ((i) == GUARD_TOP + 4 || (i) == GUARD_TOP + 9)
#elif defined(HAS_FINALE)
#ifdef HAS_HOIST
#define EXTRA_LARGE(i) ((i) == GUARD_TOP + 4)
#else
#define EXTRA_LARGE(i) ((i) == OBJECTS - 1)
#endif
#else
#define EXTRA_LARGE(i) 0
#endif
#ifdef NEUTRAL_SIZE
/* 48-row heroes occupy 0..17 in player order. Move the two civilians
 * and the car just behind them, and use 112..119 for the rescue dots. */
#define BODY 8
#define CIVILIAN 18
#define CAR_OAM 20
#define RESCUE_DOT(i) (112 + (i))
#define LARGE(i) ((i) == 8 || (i) == 9 || ((i) >= 18 && (i) <= 21) || (i) == 27 || EXTRA_LARGE(i))
#elif defined(HAS_SCENE_SHMUP) || defined(HAS_SCENE_RUNGUN) || defined(HAS_SCENE_TOPDOWN) || defined(HAS_SCENE_KART) || defined(HAS_SCENE_FIGHTER) || defined(HAS_SCENE_PLATFORMER) || defined(HAS_SCENE_RPG)
#define LARGE(i) ((i) < 24)
#elif defined(HAS_SCENE)
#define LARGE(i) ((i) == 4 || (i) == 5 || ((i) >= 10 && (i) < 20))
#elif defined(HAS_CIRCUIT)
#define LARGE(i) ((i) == 4 || (i) == 5 || ((i) >= 10 && (i) < 14))
#else
#define LARGE(i)                                                                                   \
    ((i) == 4 || (i) == 5 || (i) == 10 || (i) == 11 || (i) == 16 || (i) == 17 || (i) == 27 ||      \
     EXTRA_LARGE(i))
#endif
#define EXTRA 8
#ifndef NEUTRAL_SIZE
#define BODY 4
#endif
u16 top_cache[2];
#else
#define LARGE(i) ((i) < 4 || (i) == 8 || (i) == 9 || (i) == 19)
#define EXTRA 0
#define BODY 0
#endif

#ifdef HAS_SPARKS
#define OAM_COUNT 126
#ifndef NEUTRAL_SIZE
#define CIVILIAN (EXTRA + 2)
#define CAR_OAM (EXTRA + 8)
#define RESCUE_DOT(i) (EXTRA + 4 + (i) + ((i) >= 4 ? 2 : 0))
#endif
#elif defined(NEUTRAL_SIZE)
#define OAM_COUNT 120
#else
#define OAM_COUNT OBJECTS
#define CIVILIAN (EXTRA + 2)
#define CAR_OAM (EXTRA + 8)
#define RESCUE_DOT(i) (EXTRA + 4 + (i) + ((i) >= 4 ? 2 : 0))
#endif

#ifdef CT_PACKED_OAM
extern void sprite(u16 id, s16 x, s16 y, u16 tile, u16 pal, u16 flip);
extern void big(u16 id, s16 x, s16 y, u16 slot, u16 pal, u16 flip);
#else
static void sprite(u16 id, s16 x, s16 y, u16 tile, u16 pal, u16 flip) {
    if (x < -31 || x > 255)
        y = 224;
#if defined(PV) || defined(HAS_WALLS)
    /* On restarts the second half of the street upload shares a frame
     * with rendering. Hidden entries only need their Y byte parked.
     * oamSet restores all attributes when the object reappears. */
    if (y == 224) {
        oamMemory[(id << 2) + 1] = 224;
        return;
    }
#endif
#ifdef PV
    oamSet(id << 2, x, y, 3, flip, 0, tile, pal);
#else
    oamSet(id, x, y, tile, pal, 3, flip ? OBJ_FLIPX : 0);
#endif
}

static void big(u16 id, s16 x, s16 y, u16 slot, u16 pal, u16 flip) {
    sprite(id, x, y, ((slot & 28) << 4) + ((slot & 3) << 2), pal, flip);
}
#endif

#if defined(HAS_SPECIALS) || defined(NEUTRAL_SIZE)
/* Four adjacent 8x8 objects use consecutive tile IDs. Write the complete
 * row in word pairs. A previous clipped row may have left X sign bits set.
 * The body sprite schedules the OAM transfer. The fast writer delegates
 * only the uncommon edge cases to this implementation. */
#ifdef CT_PACKED_OAM
extern void cap_row(u16 id, s16 x, s16 y, u16 tile, u16 attr, u16 flip);
void clipped_row(u16 id, s16 x, s16 y, u16 tile, u16 attr, u16 flip) {
#else
static void cap_row(u16 id, s16 x, s16 y, u16 tile, u16 attr, u16 flip) {
#endif
    u16 *out, *flags, xy, art;
    out = (u16 *)(oamMemory + (id << 2));
    flags = (u16 *)(oamMemory + 512 + (id >> 2));
    xy = (y << 8) | (x & 255);
    art = tile | attr;
    if (flip) {
        art |= 0x4000;
        out[1] = art + 3;
        out[3] = art + 2;
        out[5] = art + 1;
        out[7] = art;
    } else {
        out[1] = art;
        out[3] = art + 1;
        out[5] = art + 2;
        out[7] = art + 3;
    }
    if (x >= 0 && x <= 231) {
        *flags &= ~(0x55 << ((id & 3) << 1));
        out[0] = xy;
        out[2] = xy + 8;
        out[4] = xy + 16;
        out[6] = xy + 24;
    } else {
        /* A clipped cell needs the ninth X bit. Do not wrap at x=256. */
        art = (x < 0 || x > 255) ? 1 : 0;
        if (x < -8 || x > 247)
            art |= 4;
        if (x < -16 || x > 239)
            art |= 16;
        if (x < -24 || x > 231)
            art |= 64;
        *flags = (*flags & ~(0x55 << ((id & 3) << 1))) | (art << ((id & 3) << 1));
        xy = y << 8;
        out[0] = xy | (x & 255);
        out[2] = x > 247 ? 0xe000 : xy | ((x + 8) & 255);
        out[4] = x > 239 ? 0xe000 : xy | ((x + 16) & 255);
        out[6] = x > 231 ? 0xe000 : xy | ((x + 24) & 255);
    }
}
#endif

#ifdef HAS_PROGRESS
#include "progress.h"
#endif

static void note(u16 pitch, u16 volume) {
#ifdef HAS_SCORE
    if (pitch && volume >= effect_level) {
        effect_pitch = pitch;
        effect_level = volume;
    }
#elif !defined(PV)
    if (sound && pitch)
        audioPlaySampleEx(0, volume, AUDIO_PAN_CENTER, pitch);
#endif
}

#ifdef HAS_ARCADE_SFX
#define SFX_BOOM  4
#define SFX_ZAP   5
#define SFX_CLANG 6
#define SFX_ROAR  7
static u16 shake_ticks, shake_mag, hitstop_ticks;

static void add_shake(u16 dur, u16 mag) {
    if (dur > shake_ticks) shake_ticks = dur;
    if (mag > shake_mag) shake_mag = mag;
}

static void add_hitstop(u16 dur) {
    if (dur > hitstop_ticks) hitstop_ticks = dur;
}

static void sfx_play(u16 voice, u16 sample, u16 pitch, u16 volume, s16 screen_x) {
#ifndef PV
    u16 pan;
    if (!sound || !pitch)
        return;
    pan = screen_x <= 16 ? 2 : (screen_x >= 240 ? 13 : (u16)(1 + (screen_x >> 4)));
    if (pan > 14) pan = 14;
    audioPlaySampleOn((u8)voice, (u8)sample, (u8)volume, (u8)pan, pitch);
#else
    (void)voice; (void)sample; (void)pitch; (void)volume; (void)screen_x;
#endif
}
#endif

#ifdef HAS_COMBAT_OVERHAUL
#define OV_TILE_SLASH  (ICON + 32)
#define OV_TILE_FLASH  (ICON + 33)
#define OV_TILE_LOCK   (ICON + 34)
#define OV_TILE_BRK    (ICON + 35)
#define OV_TILE_MORTAR (ICON + 48)
static Shot ov_shots[4], ov_eshots[2];
static s16 ov_rise[4], ov_melee_x, ov_melee_y;
static u16 ov_power[4], ov_main_pwr[2], ov_fire_cd[2], ov_heavy_cool[2], ov_spread_turn;
static u16 ov_melee_cd[2], ov_melee_tick, ov_component_broken, ov_mflash[2];
static s16 ov_mflash_x[2], ov_mflash_y[2];
static u16 ov_roll[2], ov_roll_cd[2];
static u16 ov_molo_live, ov_molo_age, ov_molo_ret, ov_fire_tick;
static s16 ov_molo_x, ov_molo_y, ov_molo_vx, ov_molo_vy, ov_fire_x;
static u16 ov_sfx_pri, ov_sfx_v, ov_sfx_smp, ov_sfx_pitch, ov_sfx_vol;
static s16 ov_sfx_x;
static void ov_free_hostage(u16 hi, u16 who);

static void ov_sfx(u16 voice, u16 sample, u16 pitch, u16 vol, s16 sx) {
    if (vol >= ov_sfx_pri) {
        ov_sfx_pri = vol;
        ov_sfx_v = voice;
        ov_sfx_smp = sample;
        ov_sfx_pitch = pitch;
        ov_sfx_vol = vol;
        ov_sfx_x = sx;
    }
}

static void ov_sfx_flush(void) {
    if (ov_sfx_pri) {
        sfx_play(ov_sfx_v, ov_sfx_smp, ov_sfx_pitch, ov_sfx_vol, ov_sfx_x);
        ov_sfx_pri = 0;
    }
}
#endif

#ifdef CREWPAL_SIZE
#include "crew.h"
#endif

static void spawn(Actor *p, s16 x) {
#ifdef CREWPAL_SIZE
    crew_stats(p, p == &players[1] || p == &visitors[1]);
#endif
    p->x = x;
    p->y20 = FLOOR * 20;
    p->velocity = p->face = p->stride = p->pose = 0;
    p->held = p->grace = p->buffer = 0;
    p->grounded = 1;
#ifdef HAS_MOTION
    p->idle = p->landing = 0;
#ifdef HAS_ACTIONS
    p->action_ticks = p->angled = 0;
#endif
#endif
}

#ifdef HAS_VEHICLE
static void move_actor(Actor *p, u16 pad);
#ifdef GPANEL_SIZE
static void garage_add(void);
#endif
#include "vehicle.h"
#endif
#ifdef SIGNALS_SIZE
static void swap_pose(u8 *src, u16 dest);
static void stage_actors(Actor *pair);
#include "fronts.h"
#endif

#ifdef HAS_FINALE
#include "finale.h"
#ifdef SCORECARDS_SIZE
#include "tour.h"
#endif
#endif

#ifdef HAS_SCORE
#include "score.h"
#endif

#ifdef HAS_PROJECT_HOOKS
#include "hooks.h"
#endif

static void reset_stage(void) {
#ifdef CHEER_TICKS
    u16 i;
    for (i = 0; i < COUNT; i++)
        cheers[i] = 0;
#ifdef INDEXED_RESCUES
    cheer_left = 0;
#endif
#ifdef HAS_PATROL
    patrol_used = volley_wait = last_volley = 0;
#ifdef HAS_EDGE_RECOIL
    edge_id = edge_ticks = 0;
#endif
#ifdef HAS_SPECIALS
    reset_specials();
#ifdef HAS_WALLS
    reset_wall();
#endif
#ifdef HAS_ROAD
    reset_road();
#ifdef HAS_CONVOY
    outpost_age = blasts = rockets[0] = rockets[1] = 0;
    blast_held = power_shot[0] = power_shot[1] = 0;
#endif
#endif
#endif
    slope = slope_error = 0;
    for (i = 0; i < GUARDS; i++) {
        patrol_time[i] = patrol_flip[i] = patrol_dead[i] = 0;
        patrol_x[i] = patrol_start[i];
        entry_wait[i] = patrol_delay[i];
#ifdef HAS_CONVOY
        descent[i] = drop_cue[i] < 0 ? 0 : 144;
#endif
    }
#endif
#endif
#ifdef HAS_FINALE
    boss = life = bx = clock_b = gleam = drop = target = contacts = last_hit = 0;
#ifdef HAS_COMPONENT
    component_life = stun = component_hits = component_player = component_bonus = 0;
    component_flash = component_dirty = 0;
#endif
#ifdef HAS_ASSAULT
    reset_attack();
    wind = height_b = 0;
#endif
    label = 0xffff;
#endif
#ifdef HAS_HOIST
    hoist_phase = riders = 0;
    deck_y = ct_hoist[0];
    deck20 = old_deck20 = deck_y * 20;
    can_board = ct_boardable[0];
#ifdef HAS_CAMPAIGN
    if (!STAGE_LIFT)
        can_board = deck_y = 0;
#endif
#endif
#ifdef HAS_CIRCUIT
    lights = lamp_seed[0];
    presses = solved = standing1 = standing2 = resets = 0;
#endif
#ifdef SIGNALS_SIZE
    front_reset();
#endif
    spawn(&players[0], 40);
    spawn(&players[1], 72);
    active = 1;
#ifdef HAS_MOTION
    win_clock = 0;
#endif
    camera = ticks = collected = rescued = card = clear = paused = 0;
    area = blocked = upper_hint = 0;
    room = door_hold = near_door = transition = card_player = bonus = grade = room_ticks = 0;
    reveal = result_dirty = door_lock = holder = reward_time = 0;
#ifdef ENDCARDS_SIZE
    ending_page = ending_clock = ending_dirty = 0;
#endif
    car = 250;
#ifdef HAS_VEHICLE
    park();
#ifdef HAS_CAMPAIGN
    if (!STAGE_VEHICLE)
        axle = hull = 0;
#endif
#endif
    hud = HUDMAP_ADDR;
#ifdef HAS_COMBAT_OVERHAUL
    hearts = active == 2 ? 5 : 3;
#else
    hearts = 3;
#endif
#ifdef HAS_SCENE
#ifdef HAS_SCENE_SHMUP
    sh_reset();
#ifdef HAS_SCENE_FX
    scene_fx_reset();
#endif
#elif defined(HAS_SCENE_RUNGUN)
    rg_reset();
#ifdef HAS_SCENE_FX
    scene_fx_reset();
#endif
#elif defined(HAS_SCENE_TOPDOWN)
    td_reset();
#ifdef HAS_SCENE_FX
    scene_fx_reset();
#endif
#elif defined(HAS_SCENE_KART)
    kt_reset();
#elif defined(HAS_SCENE_FIGHTER)
    ft_reset();
#elif defined(HAS_SCENE_PLATFORMER)
    pl_reset();
#elif defined(HAS_SCENE_RPG)
    rpg_reset();
#elif defined(HAS_SCENE_WORLD)
    sc_world_reset();
#else
    scene_reset();
#ifdef HAS_SCENE_FX
    scene_fx_reset();
#endif
#endif
#endif
    guard = -1;
    immunity = removed = defeated = windup = flash = 0;
    shots[0].speed = shots[1].speed = shots[2].speed = 0;
#ifdef HAS_COMBAT_OVERHAUL
    ov_shots[0].speed = ov_shots[1].speed = ov_shots[2].speed = ov_shots[3].speed = 0;
    ov_eshots[0].speed = ov_eshots[1].speed = 0;
    ov_fire_cd[0] = ov_fire_cd[1] = ov_heavy_cool[0] = ov_heavy_cool[1] = 0;
    ov_melee_cd[0] = ov_melee_cd[1] = ov_melee_tick = ov_component_broken = 0;
    ov_mflash[0] = ov_mflash[1] = ov_roll[0] = ov_roll[1] = ov_roll_cd[0] = ov_roll_cd[1] = 0;
    ov_molo_live = ov_fire_tick = 0;
    ov_main_pwr[0] = ov_main_pwr[1] = 1;
#ifdef HAS_CONVOY
    /* Faithful liberation-1944 (player.js:37): start every district with 10 Molotov cocktails! */
    blasts = 10;
#endif
#endif
#ifdef PROJECT_RESET
    PROJECT_RESET();
#endif
}

static void show_title(void) {
    reset_stage();
#ifdef CREWPAL_SIZE
    crew_unlocks();
    crew_names = 1;
#endif
    title = 1;
#if defined(HAS_CAMPAIGN) && defined(HAS_CONVOY)
    route_choice = route_request = 0;
    route_dirty = 2;
#endif
    car = 160;
    hud = INTRO_ADDR;
}

static void move_actor(Actor *p, u16 pad) {
    s16 old, floor20, local, dx;
    u16 fresh, was, index, i;
#ifdef HAS_MOTION
    s16 origin;
    origin = p->x;
#endif
    fresh = pad & ~p->held;
    p->held = pad;
    old = p->y20;
    was = p->grounded;
    dx = 0;
    if (pad & KEY_LEFT)
        dx -= SPEED;
    if (pad & KEY_RIGHT)
        dx += SPEED;
#ifdef HAS_COMBAT_OVERHAUL
    /* Faithful liberation-1944 (actions.js:31-49): 22-frame Dodge Roll on A button with bullet i-frames! */
    {
        u16 rpi = (p == &players[1]) ? 1 : 0;
        if (ov_roll_cd[rpi]) ov_roll_cd[rpi]--;
        if (ov_roll[rpi]) {
            ov_roll[rpi]--;
            dx = p->face ? -3 : 3;
            if (!was || (fresh & KEY_B)) ov_roll[rpi] = 0;
        } else if ((fresh & KEY_A) && !ov_roll_cd[rpi] && was && !room
#ifdef HAS_VEHICLE
                   && !driver
#endif
        ) {
            if (dx) p->face = dx < 0;
            ov_roll[rpi] = 22;
            ov_roll_cd[rpi] = 44;
            dx = p->face ? -3 : 3;
            ov_sfx(7, SFX_ZAP, 0x1500, 74, p->x - camera);
        }
    }
#endif
#ifdef HAS_SCENE_WORLD
    if (dx && (scene_upgrades & 1))
        dx += dx < 0 ? -1 : 1;
#endif
#ifdef LOW_START
    if (was && (pad & KEY_DOWN) && !(pad & KEY_B) && !room && dx) {
#ifdef HAS_COMBAT_OVERHAUL
#ifdef CREWPAL_SIZE
        u16 is_p2 = (p == &players[1] || p == &visitors[1]);
        if (crew_pick[is_p2] != 1)
#endif
#endif
        dx = dx < 0 ? -1 : 1;
    }
#endif
#ifdef CREWPAL_SIZE
    /* The bonus is measured in seventeenths of a pixel per moving tick.
     * Crouch, stop and reversal never inherit a fractional step. */
    if (p->bonus_step) {
        if (!dx || (was && (pad & KEY_DOWN) && !(pad & KEY_B) && !room))
            p->fraction = 0;
        else {
            if ((dx < 0) != p->face)
                p->fraction = 0;
            p->fraction += p->bonus_step;
            if (p->fraction >= 17) {
                p->fraction -= 17;
                dx += dx < 0 ? -1 : 1;
            }
        }
    }
#endif
    p->x += dx;
#ifdef HAS_WALLS
#ifdef SIGNALS_SIZE
    if (!front_kind)
#endif
    if (!room && wall_hp && p->x > wall_x - 40 && p->x < wall_x + 20)
        p->x = wall_x - 40;
#endif
#ifdef HAS_CIRCUIT
    if (p->x < camera + 12)
        p->x = camera + 12;
    if (p->x > camera + 244) {
        p->x = camera + 244;
        blocked = lights != 15;
    }
#else
    if (p->x < 12)
        p->x = 12;
    if (room && p->x > 244)
        p->x = 244;
    if (p->x > DISTANCE - 12)
        p->x = DISTANCE - 12;
#endif
    if (dx
#ifdef HAS_COMBAT_OVERHAUL
        && !(pad & (KEY_L | KEY_R))
#endif
    )
        p->face = dx < 0;
    index = p->x >> 8;
#ifndef HAS_COMBAT_OVERHAUL
#ifdef SIGNALS_SIZE
    if (!front_kind)
#endif
    if (!room && (p->x & 255) > 243 && (gates[index] & collected) != gates[index]) {
        p->x = (index << 8) + 244;
        blocked = 1;
    }
#endif
    index = room ? PAGE_COUNT * 6 : index * 6;
    local = p->x & 255;
    if ((fresh & KEY_B) && (pad & KEY_DOWN) && was && old < FLOOR * 20) {
        p->y20 += 20;
        old = p->y20;
        p->grace = p->buffer = was = 0;
    } else if (fresh & KEY_B)
        p->buffer = BUFFER;
    if (p->buffer && (was || p->grace)) {
#ifdef CREWPAL_SIZE
        p->velocity = -p->spring;
#elif defined(HAS_SCENE_WORLD)
        p->velocity = -(JUMP + ((scene_upgrades & 2) ? 14 : 0));
#else
        p->velocity = -JUMP;
#endif
        p->buffer = p->grace = was = 0;
        note(3000, 62);
    }
    if (p->buffer)
        p->buffer--;
#ifdef HAS_COMBAT_OVERHAUL
    /* Variable-height jump: releasing B early dampens ascent for crisp short-hops! */
    if (!was && p->velocity < -26 && !(pad & KEY_B))
        p->velocity = -26;
#endif
    p->velocity += GRAVITY;
    p->y20 += p->velocity;
    floor20 = FLOOR * 20;
    for (i = 0; i < 2; i++) {
        if (local >= platforms[index] && local <= platforms[index + 1] &&
            old <= platforms[index + 2] && p->y20 >= platforms[index + 2])
            floor20 = platforms[index + 2];
        index += 3;
    }
#ifdef HAS_HOIST
    /* Use the previous deck for the crossing test. A descending deck
     * can move faster than gravity on the first update of a step. */
    if (
#ifdef HAS_CAMPAIGN
        STAGE_LIFT &&
#endif
        !room && p->x >= DECK_X - 24 && p->x < DECK_X + 24 && p->velocity >= 0 &&
        old <= old_deck20 && ((was && old == old_deck20) || p->y20 >= deck20)) {
        p->y20 = floor20 = deck20;
        riders |= p == &players[0] ? 1 : 2;
    }
#endif
    p->grounded = p->y20 >= floor20;
    if (p->grounded) {
        p->velocity = p->grace = 0;
        p->y20 = floor20;
    } else if (was)
        p->grace = GRACE;
    else if (p->grace)
        p->grace--;
#ifdef HAS_MOTION
    /* Ground contact is visual only. Never hold input or alter the collision box. */
    if (!p->grounded || origin != p->x) {
        p->idle = p->landing = 0;
    } else {
        if (!was)
            p->landing = LAND_TICKS;
        if (p->landing) {
            p->landing--;
            p->pose = 15;
        } else {
            if (++p->idle >= 4 * IDLE_TICKS)
                p->idle = 0;
#ifdef P1_EXPRESSION
            /* A blink is shorter than a breathing phase. Keep the same cycle. */
            index = (p == &players[0] || p == &visitors[0]) ? P1_EXPRESSION : P2_EXPRESSION;
            p->pose =
                p->idle < IDLE_TICKS
                    ? 0
                    : (p->idle >= 2 * IDLE_TICKS && p->idle < 2 * IDLE_TICKS + index ? 14 : 13);
#else
            p->pose = p->idle < IDLE_TICKS
                          ? 0
                          : (p->idle >= 2 * IDLE_TICKS && p->idle < 3 * IDLE_TICKS ? 14 : 13);
#endif
        }
        return;
    }
    dx = p->x - origin;
    if (dx < 0)
        dx = -dx;
#else
    if (dx)
        dx = SPEED;
#endif
    if (!p->grounded)
        p->pose = p->velocity < -18 ? 9 : (p->velocity > 18 ? 11 : 10);
    else if (dx) {
        p->stride = (p->stride + dx) & 31;
        p->pose = 1 + (p->stride >> 2);
    } else
        p->pose = 0;
}

#ifdef HAS_SCENE
#include "scene.h"
#ifdef HAS_SCENE_SHMUP
#include "scene_shmup.h"
#endif
#ifdef HAS_SCENE_RUNGUN
#include "scene_rungun.h"
#endif
#ifdef HAS_SCENE_TOPDOWN
#include "scene_topdown.h"
#endif
#ifdef HAS_SCENE_KART
#include "scene_kart.h"
#endif
#ifdef HAS_SCENE_FIGHTER
#include "scene_fighter.h"
#endif
#ifdef HAS_SCENE_PLATFORMER
#include "scene_platformer.h"
#endif
#ifdef HAS_SCENE_RPG
#include "scene_rpg.h"
#endif
#ifdef HAS_SCENE_FX
#include "scene_fx.h"
#endif
#if defined(HAS_SCENE_WORLD) && !defined(HAS_SCENE_SHMUP) && !defined(HAS_SCENE_RUNGUN) && !defined(HAS_SCENE_TOPDOWN) && !defined(HAS_SCENE_KART) && !defined(HAS_SCENE_FIGHTER) && !defined(HAS_SCENE_PLATFORMER) && !defined(HAS_SCENE_RPG)
#include "scene_world.h"
#endif
#elif defined(HAS_CIRCUIT)
#include "circuit.h"
#else
static void interact(Actor *p) {
    u16 i;
    s16 d;
#ifdef INDEXED_RESCUES
    if (rescued == COUNT)
        return;
    for (i = first_goal[p->x >> 8]; i < COUNT; i++) {
#else
    for (i = 0; i < COUNT; i++) {
#endif
        d = p->x - goals[i];
        if (d < -12)
            break;
        if (d <= 12 && !(collected & (1 << i))) {
#ifdef CLIMB_LABEL
            if (goal_y[i] != FLOOR) {
                if (!p->grounded || p->y20 != goal_y[i] * 20)
                    break;
            } else if (p->y20 <= 175 * 20)
                break;
#else
            if (p->y20 <= 175 * 20)
                break;
#endif
#ifdef HAS_COMBAT_OVERHAUL
            ov_free_hostage(i, p == &players[1] ? 1 : 0);
#else
            collected |= 1 << i;
            rescued++;
#ifdef HAS_SPECIALS
#ifdef HAS_CONVOY
            if (rescue_gift[i] == 4)
                bonus += 500;
            if (rescue_gift[i] == 2)
                blasts += 2;
            if (rescue_gift[i] == 3)
                rockets[p == &players[0] ? 0 : 1] = 12;
            if (rescue_gift[i] == 0 && goals[i] != HEAVY_AT) {
                /* Direct awards replace the same slot as the tossed pickup.
                 * Otherwise one pad fires both patterns after dismounting. */
                spread[p == &players[0] ? 0 : 1] = 0;
                ammo[p == &players[0] ? 0 : 1] = 120;
            }
#endif
            if (goals[i] == HEAVY_AT)
                pickup = 1;
#ifdef HAS_SPREAD
            if (goals[i] == SPREAD_AT)
                gift = 1;
#endif
#endif
#ifdef CHEER_TICKS
            cheers[i] = CHEER_TICKS;
#ifdef INDEXED_RESCUES
            cheer_left = CHEER_TICKS;
#endif
#endif
            note(4096, 96);
#endif
        }
    }
#ifndef HAS_ROOM
    d = p->x - POSTCARD;
    if (!card && d >= -11 && d <= 11 && p->y20 <= AWN_Y * 20) {
        card = 1;
        card_player = p == players ? 1 : 2;
        bonus = 2000;
        note(5120, 96);
    }
#endif
}

#ifdef HAS_COMBAT_OVERHAUL
static void ov_free_hostage(u16 hi, u16 who) {
    if (collected & (1 << hi))
        return;
    collected |= 1 << hi;
    rescued++;
#ifdef HAS_SPECIALS
#ifdef HAS_CONVOY
    if (rescue_gift[hi] == 4)
        bonus += 500;
    if (rescue_gift[hi] == 2)
        blasts += 5;
    if (rescue_gift[hi] == 3)
        rockets[who] = 15;
    if (rescue_gift[hi] == 0 && goals[hi] != HEAVY_AT) {
        spread[who] = 0;
        ammo[who] = 200;
    }
#endif
    if (goals[hi] == HEAVY_AT) {
        spread[who] = 0;
        ammo[who] = 200;
    }
#ifdef HAS_SPREAD
    if (goals[hi] == SPREAD_AT) {
        ammo[who] = 0;
        spread[who] = 30;
    }
#endif
#endif
#ifdef CHEER_TICKS
    cheers[hi] = CHEER_TICKS;
#ifdef INDEXED_RESCUES
    cheer_left = CHEER_TICKS;
#endif
#endif
    ov_sfx(7, SFX_CLANG, 0x1A00, 108, goals[hi] - camera);
    note(4096, 96);
}
#endif

#ifdef HAS_PATROL
#include "patrol.h"
#endif
#ifdef GPANEL_SIZE
#include "gallery.h"
#endif
static void encounter(void) {
#ifdef HAS_PATROL
    s16 d, hit;
#else
    s16 x, d, hit, previous;
#endif
    u16 i;
    Actor *p;
    Shot *s;
#ifndef HAS_PATROL
    previous = guard;
    guard = -1;
#endif
    if (immunity)
        immunity--;
    if (flash)
        flash--;
#ifdef HAS_ACTIONS
    for (i = 0; i < active; i++)
        if (players[i].action_ticks)
            players[i].action_ticks--;
#endif
#ifdef HAS_PATROL
    spot_patrol();
#ifdef HAS_CONVOY
#ifdef HAS_COMBAT_OVERHAUL
    /* Faithful liberation-1944 (player.js:234-260, combat.js:134-178):
     * X button catches & returns nearby enemy stick-grenades (RETOUR!), or throws
     * an arcing Molotov cocktail that shatters into lingering ground petrol fire! */
    if (!blast_held && ((pad_keys[0] | (active == 2 ? pad_keys[1] : 0)) & KEY_X) && !ov_molo_live) {
        u16 who = (active == 2 && (pad_keys[1] & KEY_X)) ? 1 : 0;
        Actor *tp = &players[who];
        u16 caught = 0;
#ifdef HAS_SPECIALS
        if (arc_phase) {
            s16 gx = arc_x - tp->x;
            if (gx >= -40 && gx <= 40) {
                caught = 1;
                arc_phase = arc_tick = 0;
                ov_molo_live = 1;
                ov_molo_ret = 1;
                ov_molo_age = 0;
                ov_molo_x = tp->x + (tp->face ? -10 : 10);
                ov_molo_y = tp->y20 / 20 - 22;
                ov_molo_vx = tp->face ? -4 : 4;
                ov_molo_vy = -4;
                tp->action_ticks = 9;
                ov_sfx(7, SFX_CLANG, 0x1B00, 110, tp->x - camera);
            }
        }
#endif
        if (!caught && blasts) {
            blasts--;
            ov_molo_live = 1;
            ov_molo_ret = 0;
            ov_molo_age = 0;
            ov_molo_x = tp->x + (tp->face ? -10 : 10);
            ov_molo_y = tp->y20 / 20 - 22;
            ov_molo_vx = tp->face ? -3 : 3;
            ov_molo_vy = -4;
            tp->action_ticks = 9;
            ov_sfx(7, SFX_ZAP, 0x1000, 88, tp->x - camera);
        }
    }
    blast_held = (pad_keys[0] | (active == 2 ? pad_keys[1] : 0)) & KEY_X;
#else
    if (blasts && !blast_held && ((pad_keys[0] | pad_keys[1]) & KEY_X)) {
        blasts--;
        for (i = 0; i < patrol_used; i++) {
            if (!patrol_slot[i])
                continue;
            patrol_dead[patrol_slot[i] - 1] = 1;
            patrol_slot[i] = 0;
            defeated++;
        }
        throw_owner = throw_tick = 0;
        immunity = 42;
        impact = players[0].x;
        impact_y = FLOOR - 20;
        flash = 12;
        note(210, 124);
    }
    blast_held = (pad_keys[0] | pad_keys[1]) & KEY_X;
#endif
#endif
    if (volley_wait)
        volley_wait--;
#else
    for (i = next_post[camera >> 8]; i < GUARDS; i++) {
        x = posts[i] - camera;
        if (x >= 272)
            break;
        if (x >= -15 && !(removed & (1u << i))) {
            guard = i;
            break;
        }
    }
    if (guard != previous)
        windup = 0;
#endif
#ifdef HAS_SPECIALS
#ifdef HAS_WALLS
    if (camera >= WALL_SWAP || wall_live)
        wall_step();
#endif
    special_step();
#endif
    for (i = 0; i < active; i++) {
        p = &players[i];
        s = &shots[i];
#ifdef HAS_COMBAT_OVERHAUL
        if (ov_fire_cd[i]) ov_fire_cd[i]--;
        if (ov_melee_cd[i]) ov_melee_cd[i]--;
        if (ov_mflash[i]) ov_mflash[i]--;
        if (ov_melee_tick && i == 0) ov_melee_tick--;
        /* Close-quarters Bayonet Slash when pressing Y next to an enemy on foot! */
        if (!ov_melee_cd[i] && (p->held & KEY_Y) && !driver) {
            u16 mj, mk, hit_melee = 0;
            s16 mdx, mdy;
            for (mj = 0; mj < patrol_used; mj++) {
                if (!patrol_slot[mj]) continue;
                mk = patrol_slot[mj] - 1;
                mdx = patrol_x[mk] - p->x;
                mdy = POST_Y(mk) - p->y20 / 20;
                if (mdx >= -24 && mdx <= 24 && mdy >= -28 && mdy <= 28) {
                    hit_melee = 1;
                    ov_melee_cd[i] = 14;
                    ov_melee_tick = 7;
                    ov_melee_x = patrol_x[mk];
                    ov_melee_y = POST_Y(mk) - 18;
                    p->action_ticks = 9;
                    impact = patrol_x[mk];
                    impact_y = POST_Y(mk);
                    flash = 9;
                    if (patrol_hp[mk] > 5) {
                        patrol_hp[mk] -= 5;
                    } else {
                        patrol_dead[mk] = 1;
                        defeated++;
                        patrol_slot[mj] = 0;
                        alarm_patrol(impact);
                    }
                    add_hitstop(2);
                    ov_sfx(6, SFX_CLANG, 0x1600, 114, impact - camera);
                    break;
                }
            }
            if (hit_melee)
                goto step_player_shots;
        }
        /* Multi-shot Rifle (3 simultaneous bullets per player) + 6-way aiming + crouch shot height! */
        if (!ov_fire_cd[i] && (p->held & KEY_Y)
#ifdef HAS_SPECIALS
            && !ammo[i]
#ifdef HAS_SPREAD
            && !spread[i]
#endif
#endif
#ifdef HAS_VEHICLE
            && can_fire(i + 1)
#endif
        ) {
            Shot *slot = 0;
            u16 idx = 0;
            if (!shots[i].speed) { slot = &shots[i]; idx = 0; }
            else if (!ov_shots[i << 1].speed) { slot = &ov_shots[i << 1]; idx = 1; }
            else if (!ov_shots[(i << 1) + 1].speed) { slot = &ov_shots[(i << 1) + 1]; idx = 2; }
            if (slot) {
                u16 is_crouch = p->grounded && (p->held & KEY_DOWN) && !driver;
                u16 up_only = (p->held & KEY_UP) && !(p->held & (KEY_LEFT | KEY_RIGHT));
                s16 rs = (p->held & KEY_UP) ? (up_only ? 6 : 4) : ((!p->grounded && (p->held & KEY_DOWN)) ? -4 : 0);
                s16 spd = up_only ? (p->face ? -1 : 1) : (p->face ? -6 : 6);
                u16 pwr = 0;
#ifdef HAS_CONVOY
                if (rockets[i] > 0) {
                    pwr = 1;
                    rockets[i]--;
                }
#endif
                slot->x = p->x;
                slot->y = p->y20 / 20 - (is_crouch ? 11 : 18);
                slot->speed = spd;
                if (idx == 0) {
                    rise[i] = rs;
                    power_shot[i] = pwr;
                } else {
                    u16 oi = (i << 1) + (idx - 1);
                    ov_rise[oi] = rs;
                    ov_power[oi] = pwr;
                }
                ov_fire_cd[i] = (crew_pick[i] == 0) ? 6 : 7;
                ov_mflash[i] = 2;
                ov_mflash_x[i] = p->x + (p->face ? -12 : 12);
                ov_mflash_y[i] = slot->y - 4;
#ifdef HAS_ACTIONS
                p->action_ticks = 9;
                p->angled = rs > 0;
#endif
                ov_sfx(7, pwr ? SFX_ROAR : SFX_ZAP, pwr ? 0x1000 : 0x1300, pwr ? 104 : 72, p->x - camera);
            }
        }
step_player_shots:
        {
            u16 si;
            for (si = 0; si < 2; si++) {
                u16 oi = (i << 1) + si;
                Shot *os = &ov_shots[oi];
                if (!os->speed) continue;
                os->x += os->speed;
                os->y -= ov_rise[oi];
                if (os->x < camera || os->x > camera + 255 || os->y < 8 || os->y > FLOOR)
                    os->speed = 0;
                else if (ov_power[oi])
                    damage_post(os, 12);
                else
                    patrol_hit(os);
            }
        }
#else
        if (!s->speed && (p->held & KEY_Y)
#ifdef HAS_SPECIALS
            && !ammo[i]
#ifdef HAS_SPREAD
            && !spread[i]
#endif
#endif
#ifdef HAS_VEHICLE
            && can_fire(i + 1)
#endif
        ) {
            s->x = p->x;
            s->y = p->y20 / 20 - 18;
            s->speed = p->face ? -6 : 6;
#ifdef HAS_PATROL
#ifdef HAS_CONVOY
            power_shot[i] = rockets[i] > 0;
            if (power_shot[i])
                rockets[i]--;
#endif
            /* Hold the angle chosen at launch, including after a direction change. */
            rise[i] = (p->held & KEY_UP) ? 3 : 0;
#ifdef HAS_ACTIONS
            p->action_ticks = 10;
            p->angled = rise[i];
#endif
#endif
            note(990, 34);
        }
#endif
        if (s->speed) {
            s->x += s->speed;
            if (s->x < camera || s->x > camera + 255)
                s->speed = 0;
#ifdef HAS_PATROL
            s->y -= rise[i];
            if (s->y < 8
#ifdef HAS_COMBAT_OVERHAUL
                || s->y > FLOOR
#endif
            )
                s->speed = 0;
#ifdef HAS_CONVOY
            if (power_shot[i])
                damage_post(s, 6);
            else
#endif
            patrol_hit(s);
#else
            if (guard >= 0 && s->y > FLOOR - 30) {
                d = s->x - posts[guard];
                if (d >= -9 && d <= 9) {
                    impact = posts[guard];
                    flash = 9;
                    removed |= 1u << guard;
                    defeated++;
                    guard = -1;
                    s->speed = 0;
                    note(1440, 90);
                }
            }
#endif
        }
    }
    s = &shots[2];
#ifdef HAS_PATROL
    advance_patrol();
#else
    if (guard >= 0) {
        facing = players[0].x < posts[guard];
        if (++windup >= 64 && !s->speed) {
            windup = 0;
            s->x = posts[guard];
            s->y = FLOOR - 16;
            s->speed = facing ? -3 : 3;
            note(713, 60);
        }
    }
#endif
    if (s->speed) {
        s->x += s->speed;
#ifdef HAS_PATROL
        if (slope)
            follow_slope(s);
#endif
        if (s->x < camera || s->x > camera + 255)
            s->speed = 0;
    }
#ifdef HAS_COMBAT_OVERHAUL
    for (i = 0; i < 2; i++) {
        if (ov_eshots[i].speed) {
            ov_eshots[i].x += ov_eshots[i].speed;
            if (ov_eshots[i].x < camera || ov_eshots[i].x > camera + 255)
                ov_eshots[i].speed = 0;
        }
    }
    if (ov_molo_live) {
        u16 boom_now = 0, mi, mk;
        ov_molo_age++;
        ov_molo_x += ov_molo_vx;
        ov_molo_y += ov_molo_vy;
        if (!(ov_molo_age & 3) && ov_molo_vy < 5)
            ov_molo_vy++;
        if (ov_molo_x < camera - 16 || ov_molo_x > camera + 272) {
            ov_molo_live = 0;
        } else {
            if (ov_molo_y >= FLOOR - 4) boom_now = 1;
            for (mi = 0; mi < patrol_used && !boom_now; mi++) {
                if (!patrol_slot[mi]) continue;
                mk = patrol_slot[mi] - 1;
                if (ov_molo_x >= patrol_x[mk] - 12 && ov_molo_x <= patrol_x[mk] + 12 &&
                    ov_molo_y >= POST_Y(mk) - 32 && ov_molo_y <= POST_Y(mk))
                    boom_now = 1;
            }
#ifdef HAS_WALLS
            if (!boom_now && wall_hp && ov_molo_x >= wall_x - 24 && ov_molo_x <= wall_x + 24 && ov_molo_y >= FLOOR - 36)
                boom_now = 1;
#endif
#ifdef HAS_SIDECAR
            if (!boom_now && bike_hp && ov_molo_x >= bike_x - 26 && ov_molo_x <= bike_x + 26 && ov_molo_y >= FLOOR - 36)
                boom_now = 1;
#endif
            if (boom_now) {
                u16 mdmg = ov_molo_ret ? 9 : 6;
                ov_molo_live = 0;
                impact = ov_molo_x;
                impact_y = ov_molo_y;
                flash = 10;
                add_shake(7, 2);
                ov_sfx(6, SFX_BOOM, 0x0980, 118, ov_molo_x - camera);
                for (mi = 0; mi < patrol_used; mi++) {
                    if (!patrol_slot[mi]) continue;
                    mk = patrol_slot[mi] - 1;
                    if (ov_molo_x >= patrol_x[mk] - 32 && ov_molo_x <= patrol_x[mk] + 32) {
                        if (patrol_hp[mk] > mdmg) patrol_hp[mk] -= mdmg;
                        else { patrol_dead[mk] = 1; patrol_slot[mi] = 0; defeated++; alarm_patrol(ov_molo_x); }
                    }
                }
#ifdef HAS_WALLS
                if (wall_hp && ov_molo_x >= wall_x - 36 && ov_molo_x <= wall_x + 36) {
                    wall_hp = wall_hp > mdmg ? wall_hp - mdmg : 0;
                    if (!wall_hp) { wall_live = 0; defeated++; }
                }
#endif
#ifdef HAS_SIDECAR
                if (bike_hp && ov_molo_x >= bike_x - 36 && ov_molo_x <= bike_x + 36) {
                    bike_hp = bike_hp > mdmg ? bike_hp - mdmg : 0;
                    if (!bike_hp) { bike_phase = 3; bike_t = 0; defeated++; }
                }
#endif
                for (mi = 0; mi < COUNT; mi++) {
                    if (!(collected & (1 << mi)) && ov_molo_x >= goals[mi] - 28 && ov_molo_x <= goals[mi] + 28)
                        ov_free_hostage(mi, 0);
                }
                if (!ov_molo_ret) {
                    ov_fire_x = ov_molo_x;
                    ov_fire_tick = 150;
                }
            }
        }
    }
    if (ov_fire_tick) {
        ov_fire_tick--;
        if (!(ov_fire_tick & 7)) {
            u16 fi, fk;
            for (fi = 0; fi < patrol_used; fi++) {
                if (!patrol_slot[fi]) continue;
                fk = patrol_slot[fi] - 1;
                if (POST_Y(fk) == FLOOR && patrol_x[fk] >= ov_fire_x - 24 && patrol_x[fk] <= ov_fire_x + 24) {
                    if (patrol_hp[fk] > 1) patrol_hp[fk]--;
                    else { patrol_dead[fk] = 1; patrol_slot[fi] = 0; defeated++; alarm_patrol(ov_fire_x); }
                }
            }
        }
    }
#endif
    for (i = 0; i < active && !immunity; i++) {
        p = &players[i];
        d = p->x - s->x;
#ifdef HAS_PATROL
#ifdef HAS_COMBAT_OVERHAUL
        {
            u16 ducked = p->grounded && (p->held & KEY_DOWN) && !driver;
            u16 rolling = ov_roll[i] >= 5 && ov_roll[i] <= 18;
            u16 ei;
            hit = !rolling && s->speed && d >= -6 && d <= 6 && p->y20 > s->y * 20 && p->y20 <= (s->y + 32) * 20 &&
                  !(ducked && s->y <= FLOOR - 14);
            for (ei = 0; ei < 2 && !hit; ei++) {
                if (ov_eshots[ei].speed) {
                    s16 ed = p->x - ov_eshots[ei].x;
                    if (!rolling && ed >= -6 && ed <= 6 && p->y20 > ov_eshots[ei].y * 20 &&
                        p->y20 <= (ov_eshots[ei].y + 32) * 20 &&
                        !(ducked && ov_eshots[ei].y <= FLOOR - 14)) {
                        ov_eshots[ei].speed = 0;
                        hit = 1;
                    }
                }
            }
        }
#else
        hit = s->speed && d >= -6 && d <= 6 && p->y20 > s->y * 20 && p->y20 <= (s->y + 32) * 20;
#endif
        if (patrol_contact(p))
            hit = 1;
#ifdef HAS_SPECIALS
#ifdef HAS_WALLS
        if (wall_live && wall_contact(p))
            hit = 1;
#endif
        if (special_hit(p))
            hit = 1;
#endif
#else
        hit = s->speed && d >= -6 && d <= 6 && p->y20 > 174 * 20;
        if (guard >= 0) {
            d = p->x - posts[guard];
            if (d >= -10 && d <= 10 && p->y20 > 165 * 20)
                hit = 1;
        }
#endif
        if (hit) {
            immunity = 78;
            struck = i;
            s->speed = 0;
#ifdef HAS_COMBAT_OVERHAUL
            add_shake(8, 2);
            ov_sfx(6, SFX_BOOM, 0x0C00, 118, p->x - camera);
#endif
            note(480, 110);
#ifdef HAS_VEHICLE
            if (driver == i + 1 || passenger == i + 1) {
                if (!--hull) {
                    if (passenger)
                        dismount(passenger);
                    dismount(driver);
                }
                return;
            }
#endif
            if (!--hearts) {
#ifdef SCORECARDS_SIZE
                if (run_mode)
                    return;
#endif
#ifdef HAS_COMBAT_OVERHAUL
#ifdef HAS_CAMPAIGN
                /* Retry current district cleanly instead of booting back to Title! */
                hearts = active == 2 ? 5 : 3;
                load_phase = 1;
                return;
#endif
#endif
                show_title();
                return;
            }
        }
    }
}

#ifdef HAS_ROOM
/* Keep the street actors, camera, enemies and timers in place. Either
 * controller can enter. A continuous hold belongs to a single player. */
static void check_door(void) {
    u16 i, candidate;
    s16 d;
    Actor *p;
    near_door = candidate = 0;
    if (card)
        return;
#ifdef HAS_VEHICLE
    if (driver) {
        door_hold = 0;
        return;
    }
#endif
    if (!((pad_keys[0] | pad_keys[1]) & KEY_UP))
        door_lock = 0;
    for (i = 0; i < active; i++) {
        p = &players[i];
        d = p->x - POSTCARD;
        if (d < -12 || d > 12 || !p->grounded || p->y20 != AWN_Y * 20)
            continue;
        near_door = 1;
        if (!door_lock && (p->held & KEY_UP) &&
            !(p->held & (KEY_LEFT | KEY_RIGHT | KEY_Y | KEY_DOWN | KEY_B))) {
            candidate = i + 1;
            break;
        }
    }
    if (candidate != holder || !candidate)
        door_hold = 0;
    holder = candidate;
    if (!candidate || ++door_hold < DOOR_HOLD)
        return;
    spawn(&visitors[0], 30);
    spawn(&visitors[1], 50);
    room = 1;
    door_hold = near_door = holder = room_ticks = 0;
    transition = 3;
    hud = ROOM_HUD;
    note(3840, 85);
}

static void visit(void) {
    u16 i, leave;
    s16 d;
    Actor *p;
    leave = 0;
    room_ticks++;
    if (reward_time) {
        reward_time--;
        if (reward_time == 51)
            note(6090, 78);
        if (reward_time == 42)
            note(7660, 68);
    }
    for (i = 0; i < active; i++) {
        p = &visitors[i];
        move_actor(p, pad_keys[i]);
        d = p->x - CARD_X;
        if (!card && d >= -13 && d <= 13 && p->y20 <= (CARD_Y + 2) * 20) {
            card = 1;
            card_player = i + 1;
            bonus += 2000;
            reveal = 1;
            reward_time = 60;
            note(5120, 96);
        }
        if (p->x >= 230 || (p->x <= 16 && room_ticks > 10))
            leave = 1;
    }
    if (leave && !reward_time) {
        room = 0;
        door_lock = 1;
        reveal = 0;
        transition = 3;
        hud = HUDMAP_ADDR;
        if (immunity < 36)
            immunity = 36;
        note(3072, 84);
    }
}
#endif

static void results(void) {
#ifdef HAS_CAMPAIGN
    completed |= 1u << stage_index;
    if (card)
        album |= 1u << stage_index;
    rescued_total += rescued;
#ifdef HAS_PROGRESS
#ifdef SCORECARDS_SIZE
    if (run_mode)
        tally_run(1);
    else
#endif
    if (!practice)
        checkpoint();
#endif
#endif
    grade = card ? 3 : 2;
    result_dirty = clear = 1;
#ifdef SCORECARDS_SIZE
    if (run_mode)
        result_dirty = 0;
    else
#endif
        hud = CLEARMAP_ADDR;
    note(6144, 100);
}

#endif

static void step(void) {
#ifndef HAS_CIRCUIT
    s16 leader, previous;
#endif
    u16 press;
#ifdef CREWPAL_SIZE
    u16 crew_press = pad_keys[1] & ~crew_last;
    crew_last = pad_keys[1];
#endif
    press = pad_keys[0] & ~last;
    last = pad_keys[0];
    if (transition)
        return;
#ifdef SCORECARDS_SIZE
    if (score_dirty == 1) {
        prepare_record();
        return;
    }
    if (run_end) {
        if (press & KEY_START) {
            route_request = 5;
            load_phase = 1;
        }
        return;
    }
#endif
    if (title) {
#if defined(HAS_CAMPAIGN) && defined(HAS_CONVOY)
#ifdef SCORECARDS_SIZE
#ifdef GPANEL_SIZE
        if (gallery_entry || ((press & KEY_A) && !(press & KEY_START))) {
            gallery_input(press);
            return;
        }
#endif
#ifdef CREWPAL_SIZE
        /* Start + direction is gameplay input. Never switch on that chord. */
        if (!((pad_keys[0] | pad_keys[1]) & KEY_START)) {
            if (press & (KEY_LEFT | KEY_RIGHT))
                crew_input(0, press);
            if (crew_press & (KEY_LEFT | KEY_RIGHT))
                crew_input(1, crew_press);
        }
#endif
        if ((press & (KEY_DOWN | KEY_UP)) && !(press & KEY_START)) {
            tour_choice = (tour_choice + ((press & KEY_DOWN) ? 1 : 2)) % 3;
            route_choice = 0;
            format_points(best[tour_choice], 10);
            if (!route_dirty)
                route_dirty = 1;
            note(3700, 82);
        }
#endif
        if (press & KEY_SELECT) {
#ifdef SCORECARDS_SIZE
            tour_choice = 0;
#endif
            if (++route_choice > TOTAL_DISTRICTS)
                route_choice = 0;
            if (!route_dirty)
                route_dirty = 1;
            note(3200, 82);
        }
#endif
        if (!(press & KEY_START) && !(pad_keys[1] & KEY_START))
            return;
        title = 0;
        hud = HUDMAP_ADDR;
#ifdef HAS_SCENE_SAVES
#ifdef HAS_SCENE_SHMUP
        if (sh_saved && ((pad_keys[0] & KEY_X) || (pad_keys[1] & KEY_X))) {
            sh_power = sh_saved_power;
            if (sh_power) sh_pod_state = 1;
            scene_upgrades = sh_power ? 15 : 0;
            sh_load_stage(sh_saved_stage);
        }
#elif defined(HAS_SCENE_RUNGUN)
        if (rg_saved && ((pad_keys[0] & KEY_X) || (pad_keys[1] & KEY_X))) {
            rg_weapon = rg_saved_weapon;
            scene_upgrades = rg_weapon;
            rg_load_stage(rg_saved_stage);
        }
#elif defined(HAS_SCENE_TOPDOWN)
        if (td_saved && ((pad_keys[0] & KEY_X) || (pad_keys[1] & KEY_X))) {
            scene_upgrades = td_saved_gear;
            if (td_saved_gear & 1) td_has_boom = 1;
            if (td_saved_gear & 2) td_sword_lv = 1;
            if (td_saved_gear & 4) td_keys = 1;
            td_load_room(td_saved_room, TD_START_X, TD_START_Y);
        }
#elif defined(HAS_SCENE_KART)
        if (kt_saved && ((pad_keys[0] & KEY_X) || (pad_keys[1] & KEY_X))) {
            kt_total_laps = kt_saved_laps;
            kt_load_track((u8)kt_saved_track);
        }
#elif defined(HAS_SCENE_FIGHTER)
        if (ft_saved && ((pad_keys[0] & KEY_X) || (pad_keys[1] & KEY_X))) {
            ft_load_stage(ft_saved_stage);
        }
#elif defined(HAS_SCENE_PLATFORMER)
        if (pl_saved && ((pad_keys[0] & KEY_X) || (pad_keys[1] & KEY_X))) {
            pl_load_stage(pl_saved_stage);
        }
#elif defined(HAS_SCENE_RPG)
        if (rpg_saved && ((pad_keys[0] & KEY_X) || (pad_keys[1] & KEY_X))) {
            rpg_lv = (u8)(rpg_sv_lv ? rpg_sv_lv : 1);
            rpg_xp = (u8)rpg_sv_xp;
            rpg_chest_mask = (u8)rpg_sv_chest;
            rpg_defeat_mask = (u8)rpg_sv_defeat;
            rpg_load_room((u8)rpg_sv_room, RPG_START_X, RPG_START_Y);
        }
#else
        if (sc_saved && ((pad_keys[0] & KEY_X) || (pad_keys[1] & KEY_X))) {
            scene_upgrades = sc_saved_upgrades;
            hearts = SCENE_HEARTS + ((scene_upgrades & 4) ? 1 : 0);
            sc_load_level(sc_saved_level);
        }
#endif
#endif
#ifdef HAS_CONVOY
        if (!ticks) {
            level = (pad_keys[0] & KEY_R) ? 2 : ((pad_keys[0] & KEY_L) ? 1 : 0);
#ifdef HAS_PROGRESS
            if ((pad_keys[0] & KEY_X) && saved_game) {
                practice = 0;
#ifdef SCORECARDS_SIZE
                tour_choice = 0;
#endif
                route_request = 2;
                resume_game = 1;
                load_phase = 1;
                if (pad_keys[1] & KEY_START)
                    active = 2;
                return;
            }
#endif
#ifdef HAS_CAMPAIGN
#ifdef SCORECARDS_SIZE
            if (tour_choice) {
                run_mode = tour_choice;
                tour_choice = run_end = score_saved = run_points = practice = 0;
                route_request = 4;
                load_phase = 1;
                if (pad_keys[1] & KEY_START)
                    active = 2;
                return;
            }
#endif
            if (route_choice) {
                practice = route_request = 1;
                load_phase = 1;
                if (pad_keys[1] & KEY_START)
                    active = 2;
                return;
            }
#ifdef CHOICES_SIZE
            /* Starting a new story after losing all hearts in a later
             * district must not inherit its map, totals or practice flag. */
            if (stage_index || practice) {
                route_request = 3;
                load_phase = 1;
                if (pad_keys[1] & KEY_START)
                    active = 2;
                return;
            }
#endif
#endif
        }
#endif
    } else if (press & KEY_START) {
#ifdef SIGNALS_SIZE
        if (front_kind && !front_lives) {
            begin_front();
            return;
        }
#endif
#ifdef HAS_SCENE
        if (!hearts) {
            reset_stage();
            return;
        }
#endif
#ifdef HAS_FINALE
        if (boss == RETRY) {
            start_boss();
            return;
        }
#endif
        if (clear)
#ifdef HAS_CAMPAIGN
            load_phase = 1;
#else
            reset_stage();
#endif
        else
            paused = !paused;
        return;
    }
    if (clear) {
#ifdef SCORECARDS_SIZE
        if (run_mode && ++ending_delay == 156) {
            load_phase = 1;
            return;
        }
#endif
#ifdef ENDCARDS_SIZE
        /* Keep Start responsive on every page, including the district tally. */
        if (!practice && completed == (1u << TOTAL_DISTRICTS) - 1 && ending_page < 2) {
            ending_clock++;
            if (ending_clock == 120 || ending_clock == 330) {
                ending_page = ending_page ? (album == completed ? 3 : 2) : 1;
                ending_dirty = 1;
                note(ending_page == 1 ? 4096 : 6144, 100);
            }
        }
#endif
#ifdef HAS_MOTION
        if (++win_clock >= 2 * WIN_TICKS)
            win_clock = 0;
#endif
        return;
    }
    if (paused)
        return;
#ifdef HAS_COMBAT_OVERHAUL
    if (!title && !clear && hitstop_ticks) {
        hitstop_ticks--;
        ov_sfx_flush();
        return;
    }
#endif
#ifdef HAS_SCENE
    if (!hearts)
        return;
#endif
    blocked = 0;
    if (active == 1 && (pad_keys[1] & KEY_START)) {
#ifdef SIGNALS_SIZE
        if (front_kind) {
            spawn(&visitors[1], visitors[0].x);
#ifdef HAS_REGROUP
            /* Even a join on the last tick needs its own walk back. */
            if (front_ready > 1)
                front_ready = 2;
#endif
        }
#endif
        active = 2;
#ifdef HAS_COMBAT_OVERHAUL
        if (hearts < 5)
            hearts += 2;
        if (hearts > 5)
            hearts = 5;
#endif
        spawn(&players[1], (players[0].x & 255) > 223 ? players[0].x - 20 : players[0].x + 20);
    }
#ifdef HAS_CIRCUIT
    board_step();
#else
#ifdef HAS_SCENE
    scene_use = (pad_keys[0] & ~players[0].held & KEY_Y) ? 1 : 0;
    if (active == 2 && (pad_keys[1] & ~players[1].held & KEY_Y))
        scene_use |= 2;
#endif
#ifdef HAS_FINALE
    if (boss) {
#ifdef HAS_COMBAT_OVERHAUL
        if (hitstop_ticks) {
            hitstop_ticks--;
            ov_sfx_flush();
            return;
        }
        /* Faithful liberation-1944: arcing Molotov Cocktails work in boss fights too! */
        if (!run_mode) {
            u16 key = (pad_keys[0] | (active == 2 ? pad_keys[1] : 0)) & KEY_X;
            if (key && !blast_held && blasts && !ov_molo_live && boss >= BELL && boss <= BACK) {
                u16 who = (active == 2 && (pad_keys[1] & KEY_X)) ? 1 : 0;
                Actor *tp = &players[who];
                blasts--;
                ov_molo_live = 1;
                ov_molo_ret = 0;
                ov_molo_age = 0;
                ov_molo_x = tp->x + (tp->face ? -10 : 10);
                ov_molo_y = tp->y20 / 20 - 22;
                ov_molo_vx = tp->face ? -3 : 3;
                ov_molo_vy = -4;
                ov_sfx(7, SFX_ZAP, 0x1000, 88, tp->x - ARENA);
            }
            blast_held = key;
            if (ov_molo_live) {
                s16 bx_w = ARENA + bx;
                ov_molo_age++;
                ov_molo_x += ov_molo_vx;
                ov_molo_y += ov_molo_vy;
                if (!(ov_molo_age & 3) && ov_molo_vy < 5) ov_molo_vy++;
                if (ov_molo_x < ARENA || ov_molo_x > ARENA + 256) {
                    ov_molo_live = 0;
                } else if (ov_molo_y >= FLOOR - 4 || (ov_molo_x >= bx_w && ov_molo_x <= bx_w + 88 && ov_molo_y >= FLOOR - 64)) {
                    ov_molo_live = 0;
                    ov_fire_x = ov_molo_x;
                    ov_fire_tick = 150;
                    add_shake(8, 2);
                    ov_sfx(6, SFX_BOOM, 0x0900, 120, ov_molo_x - ARENA);
                    if (ov_molo_x >= bx_w - 28 && ov_molo_x <= bx_w + 96) {
                        if (life > 8) life -= 8;
                        else { life = 0; boss = WRECK; clock_b = drop = 0; }
                        gleam = 2;
                    }
                }
            }
            if (ov_fire_tick) {
                ov_fire_tick--;
                if (!(ov_fire_tick & 15) && boss >= BELL && boss <= BACK) {
                    s16 bx_w = ARENA + bx;
                    if (ov_fire_x >= bx_w - 24 && ov_fire_x <= bx_w + 88) {
                        if (life > 1) life--;
                        else { life = 0; boss = WRECK; clock_b = drop = 0; }
                    }
                }
            }
        }
#endif
#ifdef SCORECARDS_SIZE
        if (run_mode == BOSS_RUN) {
            u16 key = (pad_keys[0] | (active == 2 ? pad_keys[1] : 0)) & KEY_X;
            if (key && !blast_held && blasts && !immunity && boss >= BELL && boss <= BACK) {
                blasts--;
                shield_active = shield_dirty = 1;
                immunity = 72;
                struck = active == 2 && (pad_keys[1] & KEY_X) ? 1 : 0;
                note(4400, 118);
            }
            if (shield_active && immunity <= 1) {
                shield_active = 0;
                shield_dirty = 1;
            }
            blast_held = key;
        }
#endif
        boss_step();
#ifdef HAS_COMBAT_OVERHAUL
        ov_sfx_flush();
#endif
        if (boss == DONE)
            results();
        return;
    }
#endif
#ifdef HAS_ROOM
    if (room) {
        visit();
        return;
    }
#endif
#ifdef SIGNALS_SIZE
    if (front_kind) {
        front_step();
        return;
    }
    if (front_done < FRONT_COUNT && camera >= front_camera[front_done]) {
        begin_front();
        return;
    }
#endif
#ifdef HAS_HOIST
    /* Advance only when street input is live. The room and pause freeze the deck. */
#ifdef HAS_CAMPAIGN
    if (STAGE_LIFT) {
#endif
    riders = 0;
    old_deck20 = deck20;
    if (++hoist_phase == HOIST_SIZE)
        hoist_phase = 0;
    deck_y = ct_hoist[hoist_phase];
    deck20 = deck_y * 20;
    can_board = ct_boardable[hoist_phase];
#ifdef HAS_CAMPAIGN
    }
#endif
#endif
#ifdef HAS_VEHICLE
#ifdef HAS_CAMPAIGN
    if (!STAGE_VEHICLE) {
        move_actor(&players[0], pad_keys[0]);
        if (active == 2)
            move_actor(&players[1], pad_keys[1]);
    } else {
#endif
#ifdef RIDE_CUE
    /* Keep a wreck or a parked car in place through a return trip. */
    if (!axle && camera >= RIDE_CUE) {
        axle = CAR_START;
        hull = 10;
    }
#endif
#ifdef HAS_CONVOY
    /* Share two vehicle cells. Passing the second parking spot while
     * driving keeps the first vehicle until the team dismounts. */
    if (!second_car && !driver && camera >= SECOND_CUE && camera < SECOND_RIDE &&
        (!hull || axle + 32 < camera)) {
        second_car = 1;
        axle = SECOND_RIDE;
        current_model = NEXT_KIND;
        road20 = FLOOR * 20;
        lift = hot = heat = 0;
        hull = 10;
        ride_load = 2;
        brake();
    }
#endif
    nearby = 0;
    street_actor(1, &players[0], pad_keys[0]);
    if (active == 2)
        street_actor(2, &players[1], pad_keys[1]);
    if (driver || heat || lift || road20 < FLOOR * 20)
        drive();
#ifdef HAS_CAMPAIGN
    }
#endif
#else
#ifdef HAS_SCENE_SHMUP
    sh_step();
#ifdef HAS_SCENE_FX
    scene_fx_step();
#endif
    return;
#elif defined(HAS_SCENE_RUNGUN)
    rg_step();
#ifdef HAS_SCENE_FX
    scene_fx_step();
#endif
    return;
#elif defined(HAS_SCENE_TOPDOWN)
    td_step();
#ifdef HAS_SCENE_FX
    scene_fx_step();
#endif
    return;
#elif defined(HAS_SCENE_KART)
    kt_step();
    return;
#elif defined(HAS_SCENE_FIGHTER)
    ft_step();
    return;
#elif defined(HAS_SCENE_PLATFORMER)
    pl_step();
    return;
#elif defined(HAS_SCENE_RPG)
    rpg_step();
    return;
#endif
    move_actor(&players[0], pad_keys[0]);
    if (active == 2)
        move_actor(&players[1], pad_keys[1]);
#endif
    leader = players[0].x;
    if (active == 2) {
        if (players[1].x > leader)
            leader = players[1].x;
        if (players[0].x < leader - 218)
            players[0].x = leader - 218;
        if (players[1].x < leader - 218)
            players[1].x = leader - 218;
    }
    area = leader >> 8;
    previous = camera;
#ifdef HAS_PATROL
    /* Requested screen column, still subject to co-op and terrain limits. */
    camera = leader - LEAD_X;
#ifdef FOCUS_LEAD
    /* One extra pixel for every four travelled. Reversing retraces the
     * same ramp. The rear player and the vehicle limits still win. */
    if (leader > FOCUS_IN && leader < FOCUS_OUT) {
        if (leader < FOCUS_START)
            camera += (leader - FOCUS_IN) >> 2;
        else if (leader > FOCUS_END)
            camera += (FOCUS_OUT - leader) >> 2;
        else
            camera = leader - FOCUS_LEAD;
    }
#endif
#elif defined(HAS_SCENE)
#if defined(SCENE_CAM_MODE) && SCENE_CAM_MODE == 1
    camera = (active == 2 ? ((players[0].x + players[1].x) >> 1) : players[0].x) - SCENE_LEAD;
#elif defined(SCENE_CAM_MODE) && SCENE_CAM_MODE == 2
#ifdef SCENE_CAM_LOCK
    camera = SCENE_CAM_LOCK;
#else
    camera = 0;
#endif
#elif defined(SCENE_CAM_MODE) && SCENE_CAM_MODE == 3
#ifndef SCENE_CAM_LEFT
#define SCENE_CAM_LEFT 64
#endif
#ifndef SCENE_CAM_RIGHT
#define SCENE_CAM_RIGHT 160
#endif
    if (leader < previous + SCENE_CAM_LEFT)
        camera = leader - SCENE_CAM_LEFT;
    else if (leader > previous + SCENE_CAM_RIGHT)
        camera = leader - SCENE_CAM_RIGHT;
    else
        camera = previous;
#else
    camera = leader - SCENE_LEAD;
#endif
#else
    camera = leader - 112;
#endif
#if defined(HAS_SCENE) && defined(SCENE_CAM_MODE) && SCENE_CAM_MODE == 2
    if (0) {
#else
    if (active == 2) {
#endif
        if (camera > players[0].x - 12)
            camera = players[0].x - 12;
        if (camera > players[1].x - 12)
            camera = players[1].x - 12;
#ifdef HAS_HOIST
        /* Leave the rear player enough space to see both ends of the deck
         * when their partner waits at the gate. Keep the leader on screen. */
        if (
#ifdef HAS_CAMPAIGN
            STAGE_LIFT &&
#endif
            leader >= DECK_X && leader < DECK_X + 256) {
            if (camera > players[0].x - 48)
                camera = players[0].x - 48;
            if (camera > players[1].x - 48)
                camera = players[1].x - 48;
            if (camera < leader - 230)
                camera = leader - 230;
        }
#endif
    }
    /* A late join can move the target by more than a tile. */
#ifdef HAS_VEHICLE
    if (driver && camera > axle - 32)
        camera = axle - 32;
#endif
#ifdef SCENE_CAM_SPEED
    if (camera > previous + SCENE_CAM_SPEED)
        camera = previous + SCENE_CAM_SPEED;
    if (camera < previous - SCENE_CAM_SPEED)
        camera = previous - SCENE_CAM_SPEED;
#else
    if (camera > previous + 8)
        camera = previous + 8;
    if (camera < previous - 8)
        camera = previous - 8;
#endif
#ifdef SCENE_CAM_MIN
    if (camera < SCENE_CAM_MIN)
        camera = SCENE_CAM_MIN;
#else
    if (camera < 0)
        camera = 0;
#endif
#ifdef SCENE_CAM_MAX
    if (camera > SCENE_CAM_MAX)
        camera = SCENE_CAM_MAX;
#else
    if (camera > DISTANCE - 256)
        camera = DISTANCE - 256;
#endif
#ifdef HAS_MOTION
    /* Two simultaneous cache misses require ten DMA calls including
     * the hats. Postpone the scroll column for one tick in that case. */
    if (active == 2 && players[0].pose >= FIRST_CACHED && players[1].pose >= FIRST_CACHED &&
        motion_cache[0] != players[0].pose && motion_cache[1] != players[1].pose)
        camera = previous;
#endif
#ifdef HAS_SCENE
#if defined(HAS_SCENE_SHMUP) || defined(HAS_SCENE_RUNGUN) || defined(HAS_SCENE_TOPDOWN) || defined(HAS_SCENE_KART) || defined(HAS_SCENE_FIGHTER) || defined(HAS_SCENE_PLATFORMER) || defined(HAS_SCENE_RPG)
#elif defined(HAS_SCENE_WORLD)
    sc_world_step(leader);
#else
    scene_step(leader);
#endif
#ifdef HAS_SCENE_FX
    scene_fx_step();
#endif
#else
#ifdef CHEER_TICKS
#ifdef INDEXED_RESCUES
    /* The most recent rescue always expires last. Older salutes can
     * overlap, so keep advancing all active timers until then. */
    if (cheer_left) {
        cheer_left--;
        for (press = 0; press < COUNT; press++)
            if (cheers[press])
                cheers[press]--;
    }
#else
    for (press = 0; press < COUNT; press++)
        if (cheers[press])
            cheers[press]--;
#endif
#endif
    interact(&players[0]);
    if (active == 2)
        interact(&players[1]);
    encounter();
    if (title)
        return;
#ifdef HAS_ROOM
    check_door();
    if (room)
        return;
#endif
#ifdef HAS_FINALE
#ifdef HAS_CAMPAIGN
    if (STAGE_FINALE) {
#endif
#ifdef HAS_COMBAT_OVERHAUL
    if (camera >= ARENA) {
#else
    if (camera == ARENA && rescued == COUNT) {
#endif
        start_boss();
        return;
    }
#ifdef HAS_CAMPAIGN
    } else
#endif
#endif
#if !defined(HAS_FINALE) || defined(HAS_CAMPAIGN)
    if (leader >= DISTANCE - 20 && rescued == COUNT
#ifdef HAS_VEHICLE
        && !driver
#endif
    )
        results();
#endif
#if !defined(HAS_VEHICLE) || defined(HAS_CAMPAIGN)
#ifdef HAS_CAMPAIGN
    if (!STAGE_VEHICLE) {
#endif
    car -= 2;
    if (car < -64)
        car = 370;
#ifdef HAS_CAMPAIGN
    }
#endif
#endif
#endif
#endif
#ifdef HAS_CAMPAIGN
    if (!STAGE_SCORE && !(ticks & 15))
        note(score[(ticks >> 4) & (NOTES - 1)], 42);
#endif
#ifndef HAS_SCORE
    if (!(ticks & 15))
        note(score[(ticks >> 4) & (NOTES - 1)], 42);
#endif
#ifdef HAS_COMBAT_OVERHAUL
    ov_sfx_flush();
#endif
    ticks++;
}

#ifdef TOPS0_SIZE
static void top_row(u16 i, s16 x, s16 y, u16 pal, u16 flip) {
#ifdef NEUTRAL_SIZE
    u16 first = i ? 10 : 0;
    u16 tile = i << 5;
    u16 attr = 0x3000 | (pal << 9);
#ifdef PV
    u16 *out, xy;
    /* Both strips have identical X coordinates. In the usual forward
     * stance, including the trailing partner at column 12, write their
     * shared sign bits once. Preserve the adjacent bodies and civilians. */
    if (!flip && x >= -8 && x <= 231) {
        if (i) {
            oamMemory[514] = (oamMemory[514] & 15) | (x < 0 ? 16 : 0);
            oamMemory[515] = x < 0 ? 16 : 0;
            oamMemory[516] &= 0xf0;
        } else {
            oamMemory[512] = oamMemory[513] = x < 0 ? 1 : 0;
        }
        out = (u16 *)(oamMemory + (first << 2));
        xy = y << 8;
        attr += tile;
        out[0] = xy | (x & 255);
        out[1] = attr;
        xy += x + 8;
        out[2] = xy;
        out[3] = attr + 1;
        out[4] = xy + 8;
        out[5] = attr + 2;
        out[6] = xy + 16;
        out[7] = attr + 3;
        out[8] = out[0] + 2048;
        out[9] = attr + 16;
        out[10] = xy + 2048;
        out[11] = attr + 17;
        out[12] = xy + 2056;
        out[13] = attr + 18;
        out[14] = xy + 2064;
        out[15] = attr + 19;
        return;
    }
#endif
    cap_row(first, x, y, tile, attr, flip);
    cap_row(first + 4, x, y + 8, tile + 16, attr, flip);
#else
    u16 first = i ? 6 : 0;
    u16 tile = i ? 500 : 484;
#ifdef HAS_SPECIALS
    cap_row(first, x, y, tile, 0x3000 | (pal << 9), flip);
#else
    sprite(first, x, y, tile + (flip ? 3 : 0), pal, flip);
    sprite(first + 1, x + 8, y, tile + (flip ? 2 : 1), pal, flip);
    sprite(first + 2, x + 16, y, tile + (flip ? 1 : 2), pal, flip);
    sprite(first + 3, x + 24, y, tile + (flip ? 0 : 3), pal, flip);
#endif
#endif
}
#endif

#if defined(CHEER_TICKS) && !defined(HAS_PATROL)
/* Slot 11 in the OBJ atlas starts at tile 140. The roof follows the
 * two guard poses, with the same horizontal flip as the car body. */
static void cast_rows(s16 gx) {
#if GUARD_TOP > 38 && (!defined(HAS_VEHICLE) || defined(HAS_CAMPAIGN))
    s16 cy = room ? 224 : FLOOR - 40;
#endif
    s16 gy = (room || guard < 0) ? 224 : FLOOR - 40;
    u16 t = windup > 35 ? 156 : 140;
    DRAW_ROOF
    sprite(GUARD_TOP + 0, gx - 16, gy, t + (facing ? 0 : 3), 6, !facing);
    sprite(GUARD_TOP + 1, gx - 8, gy, t + (facing ? 1 : 2), 6, !facing);
    sprite(GUARD_TOP + 2, gx, gy, t + (facing ? 2 : 1), 6, !facing);
    sprite(GUARD_TOP + 3, gx + 8, gy, t + (facing ? 3 : 0), 6, !facing);
}
#endif

/* Give both faces room when two heroes stand at the same world point.
 * Offsets never enter collision, rescue, camera or movement calculations. */
#ifdef HAS_SPARKS
#include "feedback.h"
#endif
static void stage_actors(Actor *pair) {
    s16 a = pair[0].x, b = pair[1].x;
    s16 dy, middle, edge;
#ifdef HAS_VEHICLE
#ifdef SIGNALS_SIZE
    if (!front_kind || pair == players)
#endif
    if (driver) {
        dy = pair[0].y20 - pair[1].y20;
        if (active == 2 && !passenger && dy > -320 && dy < 320) {
            if (driver == 1 && b > axle - 16 && b < axle + 18)
                b = b <= axle ? axle - 16 : axle + 18;
            if (driver == 2 && a > axle - 16 && a < axle + 18)
                a = a <= axle ? axle - 16 : axle + 18;
        }
        telemetry[32] = driver == 1 ? axle + 1 : (passenger ? axle - 16 : a);
        telemetry[33] = driver == 2 ? axle + 1 : (passenger ? axle - 16 : b);
        return;
    }
#endif
    if (active == 2 && a - b < 16 && b - a < 16) {
        dy = pair[0].y20 - pair[1].y20;
        if (dy < 240 && dy > -240) {
            edge = room ? 0 : camera;
            middle = (a + b) >> 1;
            if (middle < edge + 20)
                middle = edge + 20;
            if (middle > edge + 236)
                middle = edge + 236;
            a = a <= b ? middle - 8 : middle + 8;
            b = middle + middle - a;
        }
    }
#ifdef SIGNALS_SIZE
    /* Keep a narrow lane for the messenger's head when the party bunches
     * up. As with the two hero rule, this affects presentation only. */
    if (front_kind == ESCORT && front_partner) {
        middle = camera + front_partner;
        if (pair[0].y20 > (FLOOR - 26)*20 && a > middle - 16 && a < middle + 16) {
            if (active == 2 && b > middle - 30 && b < middle + 30)
                a = a < b ? middle - 16 : middle + 16;
            else
                a = a < middle ? middle - 16 : middle + 16;
        }
        if (active == 2 && pair[1].y20 > (FLOOR - 26)*20 && b > middle - 16 && b < middle + 16) {
            if (a > middle - 30 && a < middle + 30)
                b = b < a ? middle - 16 : middle + 16;
            else
                b = b < middle ? middle - 16 : middle + 16;
        }
    }
#endif
    telemetry[32] = a;
    telemetry[33] = b;
}

#ifdef HAS_HOIST
static void draw_hoist(void) {
    s16 x, y;
    u16 i;
    x = DECK_X - 24 - camera;
    if (room || title || clear || x < -47 || x >= 256) {
        if (!deck_visible)
            return;
        deck_visible = 0;
        for (i = 0; i < 6; i++)
            oamMemory[((DECK_BASE + i) << 2) + 1] = 224;
        return;
    }
    deck_visible = 1;
    y = deck_y;
    sprite(DECK_BASE, x, y, 172, 4, 0);
    sprite(DECK_BASE + 1, x + 8, y, 173, 4, 0);
    sprite(DECK_BASE + 2, x + 16, y, 174, 4, 0);
    sprite(DECK_BASE + 3, x + 24, y, 174, 4, 1);
    sprite(DECK_BASE + 4, x + 32, y, 173, 4, 1);
    sprite(DECK_BASE + 5, x + 40, y, 172, 4, 1);
}
#endif

static void render(void) {
    u16 i, pose, pal;
    s16 x, y;
    Actor *p;
    telemetry[30] = 0;
#ifdef HAS_SCENE_SHMUP
    sh_draw();
#ifdef HAS_SCENE_FX
    scene_fx_draw();
#endif
    telemetry[0] = players[0].x;
    telemetry[1] = players[0].y20 / 20;
    telemetry[2] = players[1].x;
    telemetry[3] = players[1].y20 / 20;
    goto record_state;
#elif defined(HAS_SCENE_RUNGUN)
    rg_draw();
#ifdef HAS_SCENE_FX
    scene_fx_draw();
#endif
    telemetry[0] = players[0].x;
    telemetry[1] = players[0].y20 / 20;
    telemetry[2] = players[1].x;
    telemetry[3] = players[1].y20 / 20;
    goto record_state;
#elif defined(HAS_SCENE_TOPDOWN)
    td_draw();
#ifdef HAS_SCENE_FX
    scene_fx_draw();
#endif
    telemetry[0] = players[0].x;
    telemetry[1] = players[0].y20 / 20;
    telemetry[2] = players[1].x;
    telemetry[3] = players[1].y20 / 20;
    goto record_state;
#elif defined(HAS_SCENE_KART)
    kt_draw();
    telemetry[0] = players[0].x;
    telemetry[1] = players[0].y20 / 20;
    telemetry[2] = players[1].x;
    telemetry[3] = players[1].y20 / 20;
    goto record_state;
#elif defined(HAS_SCENE_FIGHTER)
    ft_draw();
    telemetry[0] = players[0].x;
    telemetry[1] = players[0].y20 / 20;
    telemetry[2] = players[1].x;
    telemetry[3] = players[1].y20 / 20;
    goto record_state;
#elif defined(HAS_SCENE_PLATFORMER)
    pl_draw();
    telemetry[0] = players[0].x;
    telemetry[1] = players[0].y20 / 20;
    telemetry[2] = players[1].x;
    telemetry[3] = players[1].y20 / 20;
    goto record_state;
#elif defined(HAS_SCENE_RPG)
    rpg_draw();
    telemetry[0] = players[0].x;
    telemetry[1] = players[0].y20 / 20;
    telemetry[2] = players[1].x;
    telemetry[3] = players[1].y20 / 20;
    goto record_state;
#endif
#ifdef HAS_ROAD
    telemetry[121] = 0;
#endif
#ifdef HAS_WALLS
    telemetry[133] = 0;
#endif
#ifdef SIGNALS_SIZE
#ifdef HAS_REGROUP
    if (front_ready > 1) {
        telemetry[32] = visitors[0].x;
        telemetry[33] = visitors[1].x;
    } else
#endif
    if (front_kind)
        stage_actors(visitors);
    else
#endif
    stage_actors(room ? visitors : players);
    for (i = 0; i < 2; i++) {
        p = room ? &visitors[i] : &players[i];
#ifdef SIGNALS_SIZE
        if (front_kind)
            p = &visitors[i];
#endif
        y = p->y20 / 20;
        pose = clear ? 12 : p->pose;
#ifdef HAS_MOTION
        if (clear && win_clock >= WIN_TICKS)
            pose = 16;
#ifdef HAS_ACTIONS
        if (i < active && pose >= FIRST_CACHED)
            motion_cache[i] = pose;
        /* Preserve jump, landing, seated and win poses. The motion controller
         * keeps its stride phase while only the rendered frame changes. */
        if (p->action_ticks && !room && !clear && !title) {
            if (pose >= 1 && pose <= 8)
                pose += 20;
            else if (!pose || pose == 13 || pose == 14) {
                if (p->angled)
                    pose = p->action_ticks > 5 ? 30 : 29;
                else
                    pose = p->action_ticks > 7 ? 18 : (p->action_ticks > 4 ? 19 : 20);
            }
        }
#ifdef HAS_HEAVY_POSES
#ifdef SIGNALS_SIZE
        if (!front_kind) {
#endif
        if (ammo[i] && !room)
            pose = equipped_frame[pose];
#ifdef MOTIONEXT0_SIZE
        else if (spread[i] && !room && !clear && pose != 17)
            pose = equipped_frame[pose] + 26;
#endif
#ifdef SIGNALS_SIZE
        }
#endif
#endif
#endif
#ifdef LOW_START
        if ((p->held & KEY_DOWN) && p->grounded && pose != 17 && !room && !title && !clear) {
            pose = LOW_START + (p->action_ticks > 5);
#ifdef HAS_HEAVY_POSES
#ifdef SIGNALS_SIZE
            if (!front_kind) {
#endif
            if (ammo[i])
                pose += 2;
#ifdef HAS_SPREAD
            else if (spread[i])
                pose += 4;
#endif
#ifdef SIGNALS_SIZE
            }
#endif
#endif
        }
#endif
#ifdef HAS_ACTIONS
        /* A costume or action can miss the cache even when the underlying
         * stride didn't change. If a street column and both bodies are due,
         * retain P2's entire displayed pose for this tick. Never mix a new
         * head with an old body or delay movement and collision checks. */
        if (i && pending[0] && active == 2 && pose >= FIRST_CACHED &&
            (camera >> 3) != first_column && !room && !title && !clear)
            pose = loaded[1];
#endif
        pending[i] = 0;
        if (i < active && pose >= FIRST_CACHED && loaded[i] != pose) {
            pending[i] = pose;
            telemetry[30] += 512;
        }
#endif
        telemetry[28 + i] = pose;
#ifdef STANCE_REACH
        /* Shift the cell, not the feet. Use the displayed pose after any
         * deferred P2 transfer. The pixel verifier consumes this origin. */
        if ((pose >= 18 && pose <= 20)
#ifdef HAS_HEAVY_POSES
            || (pose >= 40 && pose <= 42)
#ifdef HAS_SPREAD
            || (pose >= 66 && pose <= 68)
#endif
#endif
        )
            telemetry[32 + i] += p->face ? -STANCE_REACH : STANCE_REACH;
#endif
#ifdef NEUTRAL_SIZE
        /* Slot zero now holds both heads. Stream P1's neutral body
         * through the usual cache. Zero is reserved for "no transfer". */
        if (!i && !pose) {
            if (loaded[0]) {
                pending[0] = 255;
                telemetry[30] += 512;
            }
            pose = 12;
        }
#endif
        if (pose >= FIRST_CACHED)
            pose = 12;
        /* Health and cooldown belong to the team. The warm impact cue belongs
         * to one hero. Never blank either player's silhouette. */
        pal = !room && i == struck && immunity >= 69 ? 7 : i;
#ifdef SCORECARDS_SIZE
        if (shield_active)
            pal = (immunity & 4) ? 7 : i;
#endif
#ifdef SIGNALS_SIZE
        if (front_kind)
            pal = i == front_hurt && front_invul > 80 ? 7 : i;
#endif
        x = (s16)telemetry[32 + i] - (room ? 0 : camera) - 16;
#ifdef TOPS0_SIZE
        if ((i < active || title) && top_cache[i] != telemetry[28 + i])
#ifdef NEUTRAL_SIZE
            telemetry[30] += 256;
        top_row(i, x, (i < active || title) ? y - 48 : 224, pal, p->face);
#else
            telemetry[30] += 128;
        top_row(i, x, (i < active || title) ? y - 40 : 224, pal, p->face);
#endif
#endif
        big(BODY + i, x, (i < active || title) ? y - 32 : 224, 13 * i + pose, pal, p->face);
        telemetry[i * 2] = p->x;
        telemetry[i * 2 + 1] = y;
    }
    telemetry[31] = 0;
    upper_hint = 0;
#ifdef SIGNALS_SIZE
    if (front_kind) {
        draw_front();
        goto record_state;
    }
#endif
#ifdef HAS_HOIST
#ifdef HAS_CAMPAIGN
    if (STAGE_LIFT)
#endif
    draw_hoist();
    telemetry[72] = hoist_phase;
    telemetry[73] = deck_y;
    telemetry[74] = riders;
    telemetry[75] = DECK_BASE;
    telemetry[76] = can_board;
#endif
    /* Keep both players current during the blanked street reload.
     * The next pass rebuilds scenery before the display comes back on. */
    if (blanked == 1)
        goto record_state;
#ifdef HAS_SCENE
#if defined(HAS_SCENE_SHMUP) || defined(HAS_SCENE_RUNGUN) || defined(HAS_SCENE_TOPDOWN) || defined(HAS_SCENE_KART) || defined(HAS_SCENE_FIGHTER) || defined(HAS_SCENE_PLATFORMER) || defined(HAS_SCENE_RPG)
#elif defined(HAS_SCENE_WORLD)
    sc_world_draw();
#else
    scene_draw();
#endif
#ifdef HAS_SCENE_FX
    scene_fx_draw();
#endif
#elif defined(HAS_CIRCUIT)
    board_draw();
#else
#if defined(PV) || defined(HAS_WALLS)
    pose = room || title ? 0xffff : collected;
#ifdef SCORECARDS_SIZE
    if (run_mode == BOSS_RUN)
        pose = dot_mask;
#endif
    if (pose != dot_mask) {
        dot_mask = pose;
        for (i = 0; i < COUNT; i++)
            sprite(RESCUE_DOT(i), 183 + i * 8, room || title ? 224 : 19,
                   ICON + 1, (collected & (1 << i)) ? 4 : 5, 0);
    }
#endif
    /* Minimum spacing is 144px. Three 32px figures cannot intersect
     * the viewport at once. Adjacent rescues alternate the two slots. */
    oamMemory[(CIVILIAN << 2) + 1] = 224;
    oamMemory[((CIVILIAN + 1) << 2) + 1] = 224;
#ifdef INDEXED_RESCUES
    for (i = first_goal[camera >> 8]; i < COUNT; i++) {
        if (goals[i] > camera + 271)
            break;
#else
    for (i = 0; i < COUNT; i++) {
#endif
#if !defined(PV) && !defined(HAS_WALLS)
        sprite(RESCUE_DOT(i), 183 + i * 8, room || title ? 224 : 19, ICON + 1,
               (collected & (1 << i)) ? 4 : 5, 0);
#endif
        x = goals[i] - camera;
        if (room || title || x < -15 || x > 271)
            continue;
        y = goal_y[i] - 32;
#ifdef CHEER_TICKS
        if (cheers[i] && !room && !clear) {
            telemetry[31] |= 1 << i;
            pose = CHEER_TICKS - cheers[i];
            /* Six frames up, six frames down, then hold the salute. */
            if (pose < 12)
                y -= hop[pose];
            big(CIVILIAN + (i & 1), x - 16, y, 24, 3, 0);
            continue;
        }
#endif
        if (collected & (1 << i))
            continue;
#ifdef CLIMB_LABEL
        if (goal_y[i] != FLOOR && x >= 0 && x < 256)
            upper_hint = i + 1;
#endif
        big(CIVILIAN + (i & 1), x - 16, y, 28, 3, 0);
    }
#ifdef HAS_ROOM
    if (room) {
        big(CAR_OAM, 0, 224, 27, 2, 1);
        big(CAR_OAM + 1, 0, 224, 26, 2, 1);
        y = CARD_Y - 20 + ((room_ticks >> 3) & 3);
        sprite(EXTRA + 16, CARD_X - 4, card ? 224 : y, ICON, 4, 0);
        sprite(EXTRA + 17, 235, 143, ICON + 3, 4, 0);
        sprite(EXTRA + 27, 10, 143, ICON + 3, 4, 1);
        sprite(EXTRA + 28, CARD_X - 15, card ? 224 : y - 5, ICON + 19, 4, 0);
        sprite(EXTRA + 29, CARD_X + 8, card ? 224 : y + 3, ICON + 2, 4, 0);
    } else {
#ifdef HAS_WALLS
        oamMemory[35 * 4 + 1] = oamMemory[36 * 4 + 1] = oamMemory[37 * 4 + 1] = 224;
#else
        sprite(EXTRA + 27, 0, 224, ICON, 4, 0);
        sprite(EXTRA + 28, 0, 224, ICON, 4, 0);
        sprite(EXTRA + 29, 0, 224, ICON, 4, 0);
#endif
#endif
#ifdef HAS_VEHICLE
#ifdef HAS_CAMPAIGN
        if (!STAGE_VEHICLE) {
            big(CAR_OAM, car, FLOOR - 32, 27, 2, 1);
            big(CAR_OAM + 1, car + 32, FLOOR - 32, 26, 2, 1);
        } else {
#endif
        if (!title)
            car = axle - camera - 32;
        y = hull ? road20 / 20 - 32 : 224;
#ifdef HAS_CONVOY
        if (ride_load)
            y = 224;
#endif
#ifdef HAS_WALLS
        if (car < -63 || car > 255 || y == 224) {
            oamMemory[CAR_OAM * 4 + 1] = oamMemory[(CAR_OAM + 1) * 4 + 1] = 224;
        } else
#endif
        {
            big(CAR_OAM, car, y, 26, 2, 0);
            big(CAR_OAM + 1, car + 32, y, 27, 2, 0);
        }
#ifdef HAS_CAMPAIGN
        }
#endif
#elif defined(CHEER_TICKS)
    big(CAR_OAM, car, FLOOR - 32, 27, 2, 1);
    big(CAR_OAM + 1, car + 32, FLOOR - 32, 26, 2, 1);
#else
    big(EXTRA + 8, car, 156, 27, 2, 1);
    big(EXTRA + 9, car + 32, 156, 26, 2, 1);
#endif
#ifdef HAS_ROOM
        y = AWN_Y - 48 + ((ticks >> 3) & 3);
#else
    y = AWN_Y - 21;
#endif
        sprite(EXTRA + 16, card ? 165 : POSTCARD - camera - 4,
               title || (clear && !card) ? 224 : (card ? 9 : y), ICON, 4, 0);
        sprite(EXTRA + 17, blocked ? 10 : 239, (clear || title) ? 224 : 115 + ((ticks >> 3) & 3),
               ICON + 3, 4, blocked);
#ifdef HAS_ROOM
    }
#endif
    sprite(EXTRA + 18, 124, paused ? 50 : 224, ICON + 2, 4, 0);
#ifdef HAS_PATROL
    telemetry[82] = 0;
#ifdef HAS_SPECIALS
    telemetry[101] = 0;
#endif
    telemetry[87] = !room && shots[2].speed;
    for (i = 0; i < patrol_used; i++)
        draw_patrol(i);
#ifdef HAS_EDGE_RECOIL
    /* The impact cannot reserve a live slot, block a hit or delay an arrival. */
    if (edge_ticks && i < PATROL_SLOTS) {
        patrol_slot[i] = edge_id;
        draw_patrol(i);
        patrol_slot[i] = 0;
        i++;
    }
#endif
    pose = i;
    for (; i < patrol_drawn; i++) {
        patrol_slot[i] = 0;
        draw_patrol(i);
    }
    patrol_drawn = pose;
#ifdef HAS_SPECIALS
    draw_specials();
#ifdef HAS_ROAD
    draw_road();
#endif
#ifdef HAS_WALLS
    draw_wall();
#endif
#endif
    telemetry[93] = telemetry[87] ? shots[2].x : 0;
    telemetry[94] = telemetry[87] ? shots[2].y : 0;
#else
    x = guard < 0 ? 0 : posts[guard] - camera;
#ifdef CHEER_TICKS
    cast_rows(x);
#endif
    big(EXTRA + 19, x - 16, room || guard < 0 ? 224 : FLOOR - 32, windup > 35 ? 31 : 30, 6,
        !facing);
#endif
#ifdef HAS_WALLS
    /* The heart icons own these three slots, including during the finale. */
    pose = room || title ? 0 : hearts;
    if (shown_hearts != pose) {
        shown_hearts = pose;
        for (i = 0; i < 3; i++)
            sprite(EXTRA + 20 + i, 15 + i * 10, i >= pose ? 224 : 19, ICON + 16, 4, 0);
    }
#endif
    for (i = 0; i < 3; i++) {
#ifndef HAS_WALLS
        sprite(EXTRA + 20 + i, 15 + i * 10, (room || title || i >= hearts) ? 224 : 19, ICON + 16, 4,
               0);
#else
        if (!shots[i].speed || room) {
            oamMemory[((EXTRA + 23 + i) << 2) + 1] = 224;
            continue;
        }
#endif
        /* Materialize indexed operands before the call. Inlining both
         * lookups clobbered the OAM index in the comparison compiler. */
        x = shots[i].x - camera - 4;
        y = !room && shots[i].speed ? shots[i].y - 4 : 224;
        sprite(EXTRA + 23 + i, x, y, i == 2 ? ICON + 18 : ICON + 17, 4, 0);
    }
#ifdef HAS_COMBAT_OVERHAUL
    /* Render extra multi-shot rifle bullets (110..113), extra enemy shots (114..115),
     * bayonet slash flash (116), and Co-op hearts 4..5 (117..118). */
    for (i = 0; i < 4; i++) {
        if (!room && !title && ov_shots[i].speed) {
            x = ov_shots[i].x - camera - 4;
            y = ov_shots[i].y - 4;
            sprite(110 + i, x, y, ICON + 17, 4, 0);
        } else {
            oamMemory[((110 + i) << 2) + 1] = 224;
        }
    }
    for (i = 0; i < 2; i++) {
        if (!room && !title && !boss && ov_eshots[i].speed) {
            x = ov_eshots[i].x - camera - 4;
            y = ov_eshots[i].y - 4;
            sprite(114 + i, x, y, ICON + 18, 4, 0);
        } else {
            oamMemory[((114 + i) << 2) + 1] = 224;
        }
    }
    if (!room && !title && ov_melee_tick)
        sprite(116, ov_melee_x - camera - 4, ov_melee_y, OV_TILE_SLASH, 4, (ov_melee_tick & 2) ? 1 : 0);
    else
        oamMemory[(116 << 2) + 1] = 224;
    for (i = 0; i < 2; i++) {
        if (!room && !title && hearts > 3 + i)
            sprite(117 + i, 45 + i * 10, 19, ICON + 16, 4, 0);
        else
            oamMemory[((117 + i) << 2) + 1] = 224;
        /* OAM 119..120: Dedicated starburst muzzle flash */
        if (!room && !title && i < active && ov_mflash[i])
            sprite(119 + i, ov_mflash_x[i] - camera - 4, ov_mflash_y[i], OV_TILE_FLASH, 4, players[i].face);
        else
            oamMemory[((119 + i) << 2) + 1] = 224;
    }
    /* OAM 121: HUD Aim-Lock (L/R) badge | OAM 122: HUD Boss Armor-Break badge */
    if (!room && !title && ((players[0].held & (KEY_L | KEY_R)) || (active == 2 && (players[1].held & (KEY_L | KEY_R)))))
        sprite(121, 114, 19, OV_TILE_LOCK, 4, 0);
    else
        oamMemory[(121 << 2) + 1] = 224;
    if (!room && !title && boss && ov_component_broken)
        sprite(122, 126, 19, OV_TILE_BRK, 4, 0);
    else
        oamMemory[(122 << 2) + 1] = 224;
    /* OAM 123: Arcing Molotov Cocktail / Returned Enemy Grenade */
    if (!room && !title && ov_molo_live)
        sprite(123, ov_molo_x - (boss ? ARENA : camera) - 4, ov_molo_y - 4, OV_TILE_MORTAR, 4, (ticks & 2) ? 1 : 0);
    else
        oamMemory[(123 << 2) + 1] = 224;
    /* OAM 124: Lingering Ground Petrol Fire Patch from shattered Molotov */
    if (!room && !title && ov_fire_tick)
        sprite(124, ov_fire_x - (boss ? ARENA : camera) - 4 + ((ticks & 2) ? 2 : -2), FLOOR - 10, (ticks & 4) ? OV_TILE_FLASH : OV_TILE_MORTAR, 4, (ticks & 2) ? 1 : 0);
    else
        oamMemory[(124 << 2) + 1] = 224;
#endif
#ifdef HAS_PATROL
    x = impact - camera - 4;
    y = !room && flash ? impact_y - 23 : 224;
    sprite(EXTRA + 26, x, y, ICON + 19, 4, 0);
#elif defined(PV)
    x = impact - camera - 4;
    y = !room && flash ? FLOOR - 23 : 224;
    sprite(EXTRA + 26, x, y, ICON + 19, 4, 0);
#else
    sprite(EXTRA + 26, impact - camera - 4, !room && flash ? FLOOR - 23 : 224, ICON + 19, 4, 0);
#endif
#ifdef HAS_FINALE
    if (boss)
        draw_boss();
#endif
#ifdef HAS_SPARKS
    feedback();
#endif
#endif
record_state:
#ifdef HAS_CIRCUIT
    telemetry[66] = lights;
    telemetry[67] = presses;
    telemetry[68] = solved;
    telemetry[69] = standing1;
    telemetry[70] = standing2;
    telemetry[71] = resets;
#endif
    telemetry[4] = room ? 0 : camera;
    telemetry[5] = rescued;
    telemetry[6] = card;
    telemetry[7] = clear;
    telemetry[8] = ticks;
    telemetry[9] = active;
    telemetry[10] = paused;
    telemetry[11] = sound;
    telemetry[12] = room ? visitors[0].grounded : players[0].grounded;
    telemetry[13] = room ? visitors[0].pose : players[0].pose;
#ifdef SIGNALS_SIZE
    if (front_kind) {
        telemetry[12] = visitors[0].grounded;
        telemetry[13] = visitors[0].pose;
    }
#endif
    telemetry[14] = title;
    telemetry[15] = hearts;
    telemetry[16] = defeated;
    telemetry[17] = area;
    telemetry[18] = blocked;
    telemetry[19] = room;
    telemetry[20] = door_hold;
    telemetry[21] = transition;
    telemetry[22] = card_player;
    telemetry[23] = bonus;
    telemetry[24] = grade;
    telemetry[25] = players[0].x;
    telemetry[26] = players[1].x;
    telemetry[27] = camera;
#ifdef HAS_VEHICLE
    telemetry[34] = axle;
    telemetry[35] = road20 / 20;
    telemetry[36] = driver;
    telemetry[37] = passenger;
    telemetry[38] = speed16 < 0 ? -speed16 : speed16;
    telemetry[39] = speed16 < 0;
    telemetry[40] = hull;
    telemetry[41] = heat;
    telemetry[42] = hot;
    telemetry[43] = drift;
    telemetry[44] = crossed;
    telemetry[45] = boost;
#endif
    telemetry[46] = collected;
    telemetry[47] = upper_hint;
#ifdef HAS_FINALE
    telemetry[49] = boss;
    telemetry[50] = life;
    telemetry[51] = bx;
    telemetry[52] = clock_b;
    telemetry[53] = gleam;
    telemetry[54] = drop;
    telemetry[55] = target;
    telemetry[56] = contacts;
    telemetry[57] = last_hit;
    telemetry[58] = boss && (part < 6
#ifdef HAS_COMPONENT
        || component_dirty
#endif
        ) && telemetry[30] < 1024 ? 512 : 0;
#endif
}

/* Map columns wrap every 64 tiles. Pattern slots wrap every 33.
 * Only the edge entering the next viewport can require an upload. */
static void prepare_scroll(void) {
    u16 left, n;
#if defined(HAS_SCENE_SHMUP) || defined(HAS_SCENE_RUNGUN) || defined(HAS_SCENE_TOPDOWN) || defined(HAS_SCENE_KART) || defined(HAS_SCENE_FIGHTER) || defined(HAS_SCENE_PLATFORMER) || defined(HAS_SCENE_RPG)
    /* Hardware wraps 512px SC_64x32 BG1/BG2 tilemaps seamlessly forever without DMA blanks. */
    horizon = room ? 0 : (camera >> 1);
    telemetry[48] = horizon & 255;
    map_dest = 0;
    return;
#endif
    left = camera >> 3;
#ifdef SCENE_SKY_SHIFT
    horizon = room ? 0 : (camera >> SCENE_SKY_SHIFT);
#elif defined(SKY_TRAVEL)
    horizon = room ? 0 : sky_offsets[left];
#else
    horizon = room ? 0 : left;
#endif
    telemetry[48] = horizon;
    map_dest = 0;
    if (left == first_column)
        return;
    if (left + 1 < first_column) {
        reload = 1;
        first_column = 0;
        return;
    }
    n = left > first_column ? left + 32 : left;
    first_column = left;
    if (n > LAST_COLUMN)
        return;
#if defined(HAS_CAMPAIGN) || COLUMN_BYTES > 0
    graphic_src = column_data(n);
    graphic_dest = STREET_ADDR + 16 + (n % SLOTS) * (COLUMN_BYTES / 2);
#endif
    map_src = column_map(n);
    map_dest = STREETMAP_ADDR + 320 + (n & 31) + ((n & 32) << 5);
}

static void resume_screen(void) {
#ifdef PV
    /* setScreenOn waits another frame on PVSnesLib. Already in VBlank. */
    mirrorINIDISP = 15;
    REG_INIDISP = 15;
#else
    setScreenOn();
#endif
}

#ifdef HAS_ROOM
/* BG2 and the unused street UI maps form one 16 KiB pattern region.
 * Two blank frames allow both transfers without touching the street ring. */
static void swap_room(void) {
    if (transition == 3) {
        setScreenOff();
        if (room)
            dmaCopyVram(ct_interior, SKY_ADDR, INTERIOR_SIZE / 2);
        else
            dmaCopyVram(ct_sky, SKY_ADDR, SKY_SIZE);
    } else if (transition == 2) {
        if (room) {
            dmaCopyVram(ct_interior + INTERIOR_SIZE / 2, SKY_ADDR + INTERIOR_SIZE / 4,
                        INTERIOR_SIZE / 2);
            dmaCopyVram(ct_roommap, SKYMAP_ADDR, ROOMMAP_SIZE);
            dmaCopyVram(ct_roomhud, ROOM_HUD, ROOMHUD_SIZE);
            dmaCopyCGram(ct_roompal, 0, ROOMPAL_SIZE);
        } else {
            dmaCopyVram(ct_skymap, SKYMAP_ADDR, SKYMAP_SIZE);
            dmaCopyVram(ct_hudmap, HUDMAP_ADDR, HUDMAP_SIZE);
            dmaCopyVram(ct_intro, INTRO_ADDR, INTRO_SIZE);
            dmaCopyCGram(ct_colors, 0, ROOMPAL_SIZE);
            label = 0xffff;
        }
    } else {
        bgSetMapPtr(1, SKYMAP_ADDR, room ? SC_32x32 : SC_64x32);
#ifdef PV
        videoMode = room ? 0x16 : 0x17;
        REG_TM = videoMode;
#else
        setMainScreen(room ? 0x16 : 0x17);
#endif
        resume_screen();
    }
    transition--;
}
#endif

#ifdef HAS_MOTION
/* Each 32x32 frame has four 128-byte strips in the 16-tile-wide OBJ atlas.
 * The cache survives restarts, so a later win must select its actual frame. */
#if !defined(HAS_SCENE_SHMUP) && !defined(HAS_SCENE_RUNGUN) && !defined(HAS_SCENE_TOPDOWN) && !defined(HAS_SCENE_KART) && !defined(HAS_SCENE_FIGHTER) && !defined(HAS_SCENE_PLATFORMER) && !defined(HAS_SCENE_RPG)
static void swap_pose(u8 *src, u16 dest) {
    dmaCopyVram(src, dest, 128);
    dmaCopyVram(src + 128, dest + 256, 128);
    dmaCopyVram(src + 256, dest + 512, 128);
    dmaCopyVram(src + 384, dest + 768, 128);
}
#ifdef CREWPAL_SIZE
/* Slot 0 and slot 13 stay resident for idle. Only replace them while the
 * display is blank. The ordinary pose cache supplies the other 88 frames. */
static void crew_install(void) {
    u16 a = crew_pick[0], b = crew_pick[1];
    swap_pose(ct_crewidle + (a << 9), ACTORS_ADDR);
    swap_pose(ct_crewidle + (b << 9), ACTORS_ADDR + 196 * 16);
    dmaCopyVram(crew_tops[0], ACTORS_ADDR + 484 * 16, 128);
    dmaCopyVram(crew_tops[1], ACTORS_ADDR + 500 * 16, 128);
    dmaCopyCGram(ct_crewpal + (a << 5), 128, 32);
    if (a == b)
        b += 4;
    dmaCopyCGram(ct_crewpal + (b << 5), 144, 32);
    top_cache[0] = top_cache[1] = loaded[0] = loaded[1] = 0;
    crew_dirty = 0;
}
#define ct_tops0 crew_tops[0]
#define ct_tops1 crew_tops[1]
#define ct_motion0 crew_motion[0]
#define ct_motion1 crew_motion[1]
#define ct_motionext0 crew_ext[0]
#define ct_motionext1 crew_ext[1]
#endif
static void commit_poses(void) {
#ifdef TOPS0_SIZE
    if (top_cache[0] != telemetry[28]) {
        top_cache[0] = telemetry[28];
#ifdef NEUTRAL_SIZE
        dmaCopyVram(ct_tops0 + (top_cache[0] << 8), ACTORS_ADDR + 0 * 16, 128);
        dmaCopyVram(ct_tops0 + (top_cache[0] << 8) + 128, ACTORS_ADDR + 16 * 16, 128);
#else
        dmaCopyVram(ct_tops0 + (top_cache[0] << 7), ACTORS_ADDR + 484 * 16, 128);
#endif
    }
    if ((active > 1 || title) && top_cache[1] != telemetry[29]) {
        top_cache[1] = telemetry[29];
#ifdef NEUTRAL_SIZE
        dmaCopyVram(ct_tops1 + (top_cache[1] << 8), ACTORS_ADDR + 32 * 16, 128);
        dmaCopyVram(ct_tops1 + (top_cache[1] << 8) + 128, ACTORS_ADDR + 48 * 16, 128);
#else
        dmaCopyVram(ct_tops1 + (top_cache[1] << 7), ACTORS_ADDR + 500 * 16, 128);
#endif
    }
#endif
#ifdef NEUTRAL_SIZE
    if (pending[0] == 255) {
        swap_pose(ct_neutral, ACTORS_ADDR + 192 * 16);
        loaded[0] = 0;
    } else
#endif
    if (pending[0]) {
#ifdef MOTIONEXT0_SIZE
        if (pending[0] >= 57)
            swap_pose(ct_motionext0 + ((pending[0] - 57) << 9), ACTORS_ADDR + 192 * 16);
        else
#endif
            swap_pose(ct_motion0 + ((pending[0] - FIRST_CACHED) << 9), ACTORS_ADDR + 192 * 16);
        loaded[0] = pending[0];
    }
    if (pending[1]) {
#ifdef MOTIONEXT0_SIZE
        if (pending[1] >= 57)
            swap_pose(ct_motionext1 + ((pending[1] - 57) << 9), ACTORS_ADDR + 388 * 16);
        else
#endif
            swap_pose(ct_motion1 + ((pending[1] - FIRST_CACHED) << 9), ACTORS_ADDR + 388 * 16);
        loaded[1] = pending[1];
    }
}
#endif
#endif

#ifdef BANNER_SIZE
/* The illustration borrows the BG1 ring and left tilemap while on the
 * title. Use the existing forced-blank street reload on a direct Start. */
#define MENU_ADDR (INTRO_ADDR + 6 * 32)
static u16 banner_phase, cursor_tick;
static void commit_banner(void) {
#ifdef CREWPAL_SIZE
    if (crew_names && banner_phase >= 2) {
        dmaCopyVram(ct_crewlabels + (crew_pick[0] << 5), INTRO_ADDR + 25 * 32, 32);
        dmaCopyVram(ct_crewlabels + 128 + (crew_pick[1] << 5), INTRO_ADDR + 25 * 32 + 16, 32);
        crew_names = 0;
    }
#endif
    if (!banner_phase) {
        setScreenOff();
        setMainScreen(0x05);
        dmaCopyVram(ct_banner, STREET_ADDR, BANNER_SIZE / 2);
        banner_phase = 1;
    } else if (banner_phase == 1) {
        dmaCopyVram(ct_banner + BANNER_SIZE / 2, STREET_ADDR + BANNER_SIZE / 4, BANNER_SIZE / 2);
        dmaCopyVram(ct_bannermap, STREETMAP_ADDR, BANNERMAP_SIZE);
        dmaCopyCGram(ct_bannerpal, 0, BANNERPAL_SIZE);
        banner_phase = 2;
    } else if (banner_phase == 2) {
        resume_screen();
        banner_phase = 3;
        cursor_tick = 0;
    } else {
#ifdef CHOICES_SIZE
        /* Slide the cursors without blinking the letters or changing the
         * seven illustration palettes. The menu strip owns the gaps. */
        u16 offset = (cursor_tick++ >> 3) & 7;
        if (offset > 3)
            offset = 7 - offset;
        REG_VMAIN = 0x80;
        REG_VMADDL = (MENU_ADDR + 9*32 + 4) & 255;
        REG_VMADDH = (MENU_ADDR + 9*32 + 4) >> 8;
        REG_VMDATAL = 13 + offset;
        REG_VMDATAH = 0x24;
        REG_VMADDL = (MENU_ADDR + 9*32 + 27) & 255;
        REG_VMADDH = (MENU_ADDR + 9*32 + 27) >> 8;
        REG_VMDATAL = 13 + offset;
        REG_VMDATAH = 0x64;
#endif
    }
}
#else
#define MENU_ADDR INTRO_ADDR
#endif

static void commit_scroll(void) {
    u16 next_label;
#if defined(HAS_CAMPAIGN) && defined(HAS_CONVOY)
#ifdef SCORECARDS_SIZE
    if (score_dirty == 2) {
        commit_record();
        return;
    }
    if (shield_dirty) {
        REG_VMAIN = 0x80;
        REG_VMADDL = (HUDMAP_ADDR + 32 + 28) & 255;
        REG_VMADDH = (HUDMAP_ADDR + 32 + 28) >> 8;
        REG_VMDATAL = 48 + blasts;
        REG_VMDATAH = 0x24;
#ifdef BANNER_SIZE
        REG_VMDATAL = shield_active ? 114 : 127;
        REG_VMDATAH = 0x24;
#else
        REG_VMDATAL = shield_active ? 88 : 0;
        REG_VMDATAH = 0x24;
#endif
        shield_dirty = 0;
    }
#endif
    if (title && route_dirty) {
#ifdef CHOICES_SIZE
#ifdef SCORECARDS_SIZE
        if (tour_choice) {
            dmaCopyVram(ct_choices + (TOTAL_DISTRICTS + tour_choice) * 192, MENU_ADDR + 9 * 32, 192);
            display_points(MENU_ADDR + 11*32 + 16, 5, 0x20);
        } else
#endif
            dmaCopyVram(ct_choices + route_choice * 192, MENU_ADDR + 9 * 32, 192);
        if (route_dirty == 2) {
            /* Only validated journal entries index the saved district,
             * difficulty and card masks. Album cells use the results font. */
            if (saved_game) {
                u8 *save = journal[journal_slot];
                u16 row = 1 + (save[5] - 1) * 3 + save[9];
                dmaCopyVram(ct_saves + row * 192, MENU_ADDR + 13 * 32, 192);
                dmaCopyVram(ct_albumrow + (save[7] << 4), MENU_ADDR + 15 * 32 + 20, 16);
            } else
                dmaCopyVram(ct_saves, MENU_ADDR + 13 * 32, 192);
        }
#else
        REG_VMAIN = 0x80;
#ifdef PV
        REG_VMADDLH = MENU_ADDR + 21 * 32 + 25;
#else
        REG_VMADDL = (MENU_ADDR + 21 * 32 + 25) & 255;
        REG_VMADDH = (MENU_ADDR + 21 * 32 + 25) >> 8;
#endif
        REG_VMDATAL = route_choice ? 48 + route_choice : 45;
        REG_VMDATAH = 0x24;
#endif
        route_dirty = 0;
    }
#endif
#ifdef BANNER_SIZE
    if (title) {
        reload = blanked = 0;
        commit_banner();
        return;
    }
    if (banner_phase) {
        setScreenOff();
        setMainScreen(0x17);
        dmaCopyCGram(ct_colors, 0, BANNERPAL_SIZE);
#ifdef CREWPAL_SIZE
        if (crew_dirty)
            crew_install();
#endif
        reload = 1;
        banner_phase = 0;
    }
#endif
    if (blanked == 1) {
#ifdef HAS_SCENE_KART
        kt_boot_vram_p1();
#else
        dmaCopyVram(ct_street + STREET_SIZE / 2, STREET_ADDR + STREET_SIZE / 4, STREET_SIZE / 2);
#ifndef PV
        dmaCopyVram(ct_streetmap, STREETMAP_ADDR, STREETMAP_SIZE);
#endif
#endif
        blanked = 2;
    } else if (blanked == 2) {
#ifdef HAS_SCENE_KART
        kt_boot_vram_p2();
#endif
        resume_screen();
        blanked = 0;
    }
    if (reload) {
        /* Returning to the start after defeat or replay needs a full load. */
        setScreenOff();
#ifdef HAS_SCENE_KART
        kt_boot_vram_p0();
#else
        dmaCopyVram(ct_street, STREET_ADDR, STREET_SIZE / 2);
#ifdef PV
        /* Pair the tile map transfer with the cheaper hidden pass. */
        dmaCopyVram(ct_streetmap, STREETMAP_ADDR, STREETMAP_SIZE);
#endif
#endif
        reload = 0;
        blanked = 1;
    } else if (map_dest) {
#if defined(HAS_CAMPAIGN) || COLUMN_BYTES > 0
        dmaCopyVram(graphic_src, graphic_dest, COLUMN_BYTES);
#endif
#ifdef PV
        dmaCopyVram7(map_src, map_dest, MAP_BYTES, 0x81, 0x1801);
#else
        REG_VMAIN = 0x81;
        REG_VMADDL = map_dest;
        REG_VMADDH = map_dest >> 8;
        dmaTransfer(0, 1, map_src, 0x18, MAP_BYTES);
#endif
        REG_VMAIN = 0x80;
    }
#ifdef SIGNALS_SIZE
    if (front_kind) {
        front_hud();
        return;
    }
#endif
#ifdef HAS_ROOM
    if (transition) {
        swap_room();
        if (room || transition)
            return;
    }
    if (room) {
        if (reveal) {
            dmaCopyVram(ct_portrait, SKYMAP_ADDR + 128, PORTRAIT_SIZE);
            dmaCopyVram(ct_foundhud, ROOM_HUD + 128, FOUNDHUD_SIZE);
            reveal = 0;
        }
        return;
    }
#endif
    if (result_dirty) {
#if defined(HAS_CIRCUIT) || defined(HAS_SCENE)
        dmaCopyVram(ct_resultrows + (grade == 3 ? RESULTROWS_SIZE / 2 : 0), CLEARMAP_ADDR + 224,
#else
        dmaCopyVram(ct_resultrows + (card ? RESULTROWS_SIZE / 2 : 0), CLEARMAP_ADDR + 224,
#endif
                    RESULTROWS_SIZE / 2);
#ifdef HAS_CAMPAIGN
        dmaCopyVram(ct_albumrow + (album << 4), CLEARMAP_ADDR + 401, 16);
#endif
        result_dirty = 0;
    }
#ifdef ENDCARDS_SIZE
    if (ending_dirty) {
        /* Only the text inside the results panel changes. Leave album row 12 intact. */
        dmaCopyVram(ct_endcards + (ending_page - 1) * (ENDCARDS_SIZE / 3),
                    CLEARMAP_ADDR + 5 * 32, ENDCARDS_SIZE / 3);
        ending_dirty = 0;
    }
#endif
#ifdef HAS_FINALE
    if (boss) {
#ifdef HAS_VEHICLE
        if (shown_heat)
            commit_meters();
#endif
        commit_boss();
        return;
    }
#endif
#ifdef HAS_SCENE
#ifdef HAS_SCENE_WORLD
    next_label = !hearts ? PAGE_COUNT + 1 : (paused ? PAGE_COUNT + 2 :
        (scene_taken >= sc_lvl_goal[scene_level] && (scene_events & sc_lvl_req[scene_level]) == sc_lvl_req[scene_level] ? PAGE_COUNT : area));
#else
    next_label = !hearts ? PAGE_COUNT + 1 : (paused ? PAGE_COUNT + 2 :
        (scene_taken >= SCENE_GOAL && (scene_events & SCENE_REQUIRE) == SCENE_REQUIRE ? PAGE_COUNT : area));
#endif
#ifdef SCENE_PROMPTS
    /* Compiled event lookup. Leave loss, pause and exit prompts in front. */
    if (next_label < PAGE_COUNT && sc_prompt[scene_events])
        next_label = PAGE_COUNT + 2 + sc_prompt[scene_events];
#endif
#elif defined(HAS_CIRCUIT)
    next_label = lights == 15 ? PAGE_COUNT : (blocked ? PAGE_COUNT + 1 : area);
#else
    next_label = near_door ? PAGE_COUNT + 1 : (blocked ? PAGE_COUNT : area);
#ifdef HAS_VEHICLE
    /* Coalesce meter and prompt changes after a double pose upload. */
    if (telemetry[30] >= 1024)
        return;
    next_label = road_prompt(next_label);
    commit_meters();
#endif
#ifdef CLIMB_LABEL
    if (upper_hint && !near_door) {
        next_label = blocked ? CLIMB_LABEL + 2 : CLIMB_LABEL;
#ifdef HAS_VEHICLE
        /* A partner on foot can climb while the driver covers the street. */
        if (driver && !blocked && (passenger || active == 1))
            next_label = CLIMB_LABEL + 1;
#endif
    }
#endif
#endif
#ifdef HAS_HOIST
    if (
#ifdef HAS_CAMPAIGN
        STAGE_LIFT &&
#endif
        upper_hint == DECK_GOAL && !near_door) {
        next_label = can_board ? DECK_LABEL : DECK_LABEL + 5;
        if (blocked)
            next_label = DECK_LABEL + 3;
#ifdef HAS_VEHICLE
        if (driver && (passenger || active == 1))
            next_label = DECK_LABEL + 2;
#endif
        if (riders)
            next_label = deck_y == DECK_HIGH ? DECK_LABEL + 1 : DECK_LABEL + 4;
    }
#endif
    if (label != next_label) {
        label = next_label;
        dmaCopyVram(ct_labels + label * 24, HUDMAP_ADDR + 130, 24);
    }
}

/* PVSnesLib's setScreenOn also calls WaitForVBlank before the first
 * update. Give the debugger a probe shared only by the two game paths. */
#ifdef HAS_FRAME_METER
#include "cadence.h"
#elif defined(PV)
void ct_game_wait(void) {
    WaitForVBlank();
}
#else
#define ct_game_wait WaitForVBlank
#endif

#ifdef HAS_CAMPAIGN
#include "campaign.h"
#endif

int main(void) {
    u16 i;
#ifdef HAS_CAMPAIGN
    stage_index = load_phase = completed = album = rescued_total = 0;
    bind_assets(0);
    bind_route(0);
#endif
#if defined(PV) || defined(HAS_WALLS)
    dot_mask = 0xfffe; /* No street or title mask has been uploaded yet. */
#endif
#ifdef PV
    setScreenOff();
    oamInit();
    oamInitGfxAttr(0x6000, OBJ_SIZE8_L32);
#ifdef HAS_PROGRESS
    read_progress();
#endif
#ifdef HAS_SCENE_SAVES
#ifdef HAS_SCENE_SHMUP
    sh_read_saves();
#elif defined(HAS_SCENE_RUNGUN)
    rg_read_saves();
#elif defined(HAS_SCENE_TOPDOWN)
    td_read_saves();
#elif defined(HAS_SCENE_KART)
    kt_read_saves();
#elif defined(HAS_SCENE_FIGHTER)
    ft_read_saves();
#elif defined(HAS_SCENE_PLATFORMER)
    pl_read_saves();
#elif defined(HAS_SCENE_RPG)
    rpg_read_saves();
#else
    sc_read_saves();
#endif
#endif
#else
    consoleInit();
#ifdef SCORECARDS_SIZE
    run_mode = tour_choice = run_end = score_dirty = shield_dirty = score_saved = run_points = 0;
    read_records();
#ifdef GPANEL_SIZE
    garage_read();
#endif
#endif
#ifdef HAS_PROGRESS
    read_progress();
#endif
#ifdef HAS_SCENE_SAVES
#ifdef HAS_SCENE_SHMUP
    sh_read_saves();
#elif defined(HAS_SCENE_RUNGUN)
    rg_read_saves();
#elif defined(HAS_SCENE_TOPDOWN)
    td_read_saves();
#elif defined(HAS_SCENE_KART)
    kt_read_saves();
#elif defined(HAS_SCENE_FIGHTER)
    ft_read_saves();
#elif defined(HAS_SCENE_PLATFORMER)
    pl_read_saves();
#elif defined(HAS_SCENE_RPG)
    rpg_read_saves();
#else
    sc_read_saves();
#endif
#endif
#ifdef CREWPAL_SIZE
    crew_bind(0, 0);
    crew_bind(1, 1);
    crew_dirty = crew_last = 0;
#endif
    sound = (audioInit() == AUDIO_OK && audioLoadSample(0, ct_tone, TONE_SIZE, 0) == AUDIO_OK);
#ifdef HAS_SCORE
    if (!sound || !load_score()) {
        audio_faults = 1;
        sound = 0;
    }
#endif
#ifdef HAS_ARCADE_SFX
    if (sound) {
        if (audioLoadSample(SFX_BOOM, ct_sfxboom, SFXBOOM_SIZE, 0) != AUDIO_OK ||
            audioLoadSample(SFX_ZAP, ct_sfxzap, SFXZAP_SIZE, 0) != AUDIO_OK ||
            audioLoadSample(SFX_CLANG, ct_sfxclang, SFXCLANG_SIZE, 0) != AUDIO_OK ||
            audioLoadSample(SFX_ROAR, ct_sfxroar, SFXROAR_SIZE, 0) != AUDIO_OK) {
#ifdef HAS_SCORE
            audio_faults++;
#endif
        }
    }
#endif
#ifdef HAS_SCENE_TOPDOWN
    oamInit(OBJ_SIZE8_L16, 3);
#elif defined(HAS_SCENE_KART) || defined(HAS_SCENE_FIGHTER) || defined(HAS_SCENE_PLATFORMER) || defined(HAS_SCENE_RPG)
    oamInit(OBJ_SIZE16_L32, 3);
#else
    oamInit(OBJ_SIZE8_L32, 3);
#endif
#endif
    setMode(BG_MODE1, 8);
    upload();
    bgSetGfxPtr(0, STREET_ADDR);
#if defined(HAS_SCENE_KART) && !defined(BANNER_SIZE)
    kt_boot_vram();
    bgSetGfxPtr(1, 0x4000);
#else
    bgSetGfxPtr(1, SKY_ADDR);
#endif
    bgSetGfxPtr(2, HUD_ADDR);
    bgSetMapPtr(0, STREETMAP_ADDR, SC_64x32);
    bgSetMapPtr(1, SKYMAP_ADDR, SC_64x32);
    for (i = 0; i < OAM_COUNT; i++) {
        /* oamInit cleared the table. Park each entry below the screen
         * without rebuilding all attributes before the first VBlank. */
        oamMemory[(i << 2) + 1] = 224;
#ifdef PV
        oamSetEx(i << 2, LARGE(i), 0);
#else
        oamSetSize(i, LARGE(i));
#endif
    }
#ifdef HAS_PATROL
    patrol_drawn = 0;
#endif
#ifdef HAS_SCENE_FX
    scene_fx_init();
#endif
    show_title();
#ifdef BANNER_SIZE
    banner_phase = 0;
#endif
#ifdef HAS_MOTION
    loaded[0] = loaded[1] = 12;
#ifdef HAS_ACTIONS
    motion_cache[0] = motion_cache[1] = 12;
#endif
#endif
    label = 0xffff;
    shown = hud;
    bgSetMapPtr(2, hud, SC_32x32);
#ifdef PV
    videoMode = 0x17;
    REG_TM = 0x17;
    bgSetScroll(0, 0, 0xffff);
    bgSetScroll(1, 0, 0xffff);
    bgSetScroll(2, 0, 0xffff);
#else
    setMainScreen(0x17);
#ifdef HAS_TRAFFIC_LAYER
    traffic_init();
#endif
#endif
    setScreenOn();
#if (defined(HAS_CONVOY) && defined(HAS_CAMPAIGN)) || defined(HAS_SCENE)
    /* Binding all route tables and reading SRAM can finish late in the
     * display period. Start the first update on a full visible frame. */
    while (!(REG_HVBJOY & 0x80)) {
    }
    while (REG_HVBJOY & 0x80) {
    }
#endif
    while (1) {
#ifdef HAS_CAMPAIGN
        if (!load_phase) {
            step();
#ifdef SCORECARDS_SIZE
            if (run_mode && !run_end && !clear && !load_phase &&
                (!hearts || boss == RETRY
#ifdef SIGNALS_SIZE
                 || (front_kind && !front_lives)
#endif
                )) {
                tally_run(0);
                note(350, 118);
            }
#endif
        }
#ifdef GPANEL_SIZE
        if (gallery_entry) {
            gallery_prepare();
            campaign_state();
            while (REG_HVBJOY & 0x80) {
            }
            ct_game_wait();
            gallery_commit();
            continue;
        }
#endif
        if (load_phase) {
            change_district();
            continue;
        }
        campaign_state();
#else
        step();
#endif
#ifdef HAS_SCORE
        score_frame();
#endif
#ifdef PROJECT_TICK
        PROJECT_TICK();
#endif
        render();
#ifdef PROJECT_DRAW
        PROJECT_DRAW();
#endif
        prepare_scroll();
#ifdef HAS_FRAME_METER
        meter_prepare();
#endif
        ct_game_wait();
#ifdef PROJECT_VBLANK
        PROJECT_VBLANK();
#endif
#ifdef HAS_TRAFFIC_LAYER
        traffic_commit();
#endif
        commit_scroll();
#ifdef HAS_SCENE_FX
        scene_fx_vblank();
#endif
#ifdef HAS_SCENE_SHMUP
        sh_vblank();
#elif defined(HAS_SCENE_RUNGUN)
        rg_vblank();
#elif defined(HAS_SCENE_TOPDOWN)
        td_vblank();
#elif defined(HAS_SCENE_KART)
        kt_vblank();
#elif defined(HAS_SCENE_FIGHTER)
        ft_vblank();
#elif defined(HAS_SCENE_PLATFORMER)
        pl_vblank();
#elif defined(HAS_SCENE_RPG)
        rpg_vblank();
#elif defined(HAS_SCENE_WORLD)
        sc_world_vblank();
#endif
#ifdef HAS_FRAME_METER
        meter_commit();
#endif
#if defined(HAS_MOTION) && !defined(HAS_SCENE_SHMUP) && !defined(HAS_SCENE_RUNGUN) && !defined(HAS_SCENE_TOPDOWN) && !defined(HAS_SCENE_KART) && !defined(HAS_SCENE_FIGHTER) && !defined(HAS_SCENE_PLATFORMER) && !defined(HAS_SCENE_RPG)
        commit_poses();
#ifdef HAS_CONVOY
#ifdef SIGNALS_SIZE
        if (!front_kind)
#endif
        if (ride_load && !blanked && !transition && !boss && !room &&
            telemetry[30] < 640 && !telemetry[121] && !telemetry[133]) {
            ride_load--;
            swap_pose(ct_rides + (second_car << 10) + (ride_load << 9),
                      ACTORS_ADDR + ((392 + (ride_load << 2)) << 4));
        }
#endif
#ifdef HAS_SIDECAR
        if (telemetry[121])
            commit_bike();
#endif
#ifdef HAS_WALLS
        if (telemetry[133])
            commit_wall();
#endif
#endif
        if (hud != shown) {
            shown = hud;
            bgSetMapPtr(2, shown, SC_32x32);
        }
#ifdef PV
        /* The PV register writes are immediate. Match the one-update
         * sprite latch and compensate for the first hidden PPU scanline. */
        bgSetScroll(0, scroll_street, 0xffff);
        bgSetScroll(1, scroll_sky, 0xffff);
        scroll_street = camera;
        scroll_sky = horizon;
#else
#ifdef HAS_ARCADE_SFX
        if (shake_ticks && !title && !paused) {
            s16 sx = (shake_ticks & 1) ? (s16)shake_mag : -(s16)shake_mag;
            s16 sy = (shake_ticks & 2) ? (s16)shake_mag : -(s16)shake_mag;
            shake_ticks--;
            if (!shake_ticks) shake_mag = 0;
            bgSetScrollX(0, (u16)(camera + sx));
            bgSetScrollX(1, (u16)(horizon + (sx >> 1)));
            bgSetScrollY(0, (u16)sy);
            bgSetScrollY(1, (u16)(sy >> 1));
        } else {
            bgSetScrollX(0, camera);
            bgSetScrollX(1, horizon);
            bgSetScrollY(0, 0);
            bgSetScrollY(1, 0);
        }
#else
        bgSetScrollX(0, camera);
        bgSetScrollX(1, horizon);
#endif
#endif
    }
    return 0;
}
