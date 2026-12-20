/* Data-driven entities: enemies, pickups and projectiles described by ROM
 * tables instead of C.
 *
 * The game supplies three tables of 16-bit words (tools generate them from
 * game.json):
 *
 *   const u16 ct_kinds[]    CT_KIND_WORDS words per kind (CT_K_* fields)
 *   const u16 ct_states[]   CT_STATE_WORDS words per state (CT_S_* fields)
 *   const u16 ct_volleys[]  volleys: a count, then CT_VOLLEY_WORDS per shot
 *
 * A kind names its first state. Each state runs for CT_S_TIME updates (0:
 * until something else moves it on), then hands over to CT_S_NEXT. A state
 * says how the entity moves (CT_MOVE_*) and which volley it fires. A hit can
 * switch state (CT_S_ON_HIT), and so can falling to CT_K_LOW_HP hit points
 * once (CT_K_LOW_STATE): that is how a boss gets phases.
 *
 * Entities and projectiles live in fixed parallel arrays, as in pool.h.
 * Core moves them, counts their timers and spawns projectiles; it knows no
 * gravity rules, tiles or players. The game decides what touching an entity
 * does (CT_KF_* flags say what the data asked for), using CT_ENT_TOUCH and
 * CT_SHOT_TOUCH, which compile inline.
 *
 * Per update:
 *   ct_ent_ticks = ticks; ct_ent_view_lo/hi = fire window;
 *   ct_ent_aim_x/y = target (ct_ent_aim2_x/y and ct_ent_aims = 2 for two)
 *   for each live slot i: ct_entity_think(i); then game contact checks
 *   ct_shot_update(); then game projectile checks
 *
 * Signed table values (offsets, velocities) are stored as two's complement
 * u16 and read back as s16. */
#ifndef CETRAS_ENTITY_H
#define CETRAS_ENTITY_H

#define CT_ENT_MAX 12
#define CT_SHOT_MAX 12

#define CT_KIND_WORDS 32
#define CT_K_FLAGS 0        /* CT_KF_* */
#define CT_K_HP 1           /* hit points at spawn */
#define CT_K_HALF_W 2       /* hitbox half-width */
#define CT_K_HALF_H 3       /* hitbox half-height */
#define CT_K_BOX_DY 4       /* hitbox centre relative to y (signed) */
#define CT_K_SPRITE 5       /* CT_SPRITE(tile, palette, large) */
#define CT_K_FLASH 6        /* updates of hit flash */
#define CT_K_FIRE_DELAY 7   /* first shot after this many updates ... */
#define CT_K_FIRE_STAGGER 8 /* ... plus this many per slot index */
#define CT_K_DEATH 9        /* death effect id, read by the game */
#define CT_K_DAMAGE 10      /* damage dealt on contact (pickups: amount given) */
#define CT_K_STATE 11       /* first state */
#define CT_K_LOW_HP 12      /* 0, or hp at which ... */
#define CT_K_LOW_STATE 13   /* ... the entity switches to this state, once */
#define CT_K_SCORE 14       /* points for the game to award */
#define CT_K_VX 15          /* horizontal velocity at spawn (signed) */
#define CT_K_VY 16          /* vertical velocity at spawn (signed) */
#define CT_K_CLOCK 17       /* own clock (CT_KF_CLOCK) starts at slot index times this */
#define CT_K_GRAVITY 18     /* projectiles: beat on which vy grows by 1 (0: never) */
#define CT_K_LAND 19        /* projectiles: y at which they land (0: never), see ct_shot_update */
#define CT_K_BLINK 20       /* 0, or a second palette + 1 the game may blink to */

#define CT_KF_STOMP 1   /* can be defeated by landing on it */
#define CT_KF_SHOOT 2   /* takes damage from the player's shots */
#define CT_KF_HARM 4    /* hurts on contact */
#define CT_KF_BOSS 8    /* the game's boss rules apply */
#define CT_KF_PICKUP 16 /* collected on contact */
#define CT_KF_CLOCK 32  /* beats and patrol flips follow the entity's own clock, not ct_ent_ticks */
#define CT_KF_FACE 64   /* drawn facing the aim point (a hint for the game's renderer) */
#define CT_KF_WINDOW 128 /* the fire cooldown runs only inside the fire window */
#define CT_KF_ALTERNATE 256 /* odd slots start with CT_K_VX reversed */
#define CT_KF_HALF 512 /* projectiles: velocities count half pixels (see ct_shot_update) */
#define CT_KF_RATE 1024 /* entering a state keeps ct_ent_fire: the rate from spawn
                           (the first state's, or the game's) holds throughout */
/* Free for the game's own rules (kits name them in their kinds schema). */
#define CT_KF_GAME0 0x1000
#define CT_KF_GAME1 0x2000
#define CT_KF_GAME2 0x4000
#define CT_KF_GAME3 0x8000

#define CT_SPRITE(tile, pal, large) ((u16)((tile) | ((pal) << 9) | ((large) << 12)))
#define CT_SPRITE_TILE(s) ((s) & 0x1FF)
#define CT_SPRITE_PAL(s) (((s) >> 9) & 7)
#define CT_SPRITE_LARGE(s) (((s) >> 12) & 1)

#define CT_STATE_WORDS 32
#define CT_S_TIME 0     /* updates in this state; 0 = stay */
#define CT_S_NEXT 1     /* state after CT_S_TIME */
#define CT_S_MOVE 2     /* CT_MOVE_* */
#define CT_S_MA 3       /* movement parameters, per mode below */
#define CT_S_MB 4
#define CT_S_MC 5
#define CT_S_MD 6
#define CT_S_FIRE_CD 7  /* updates between volleys; 0 = no fire (the cooldown then pauses) */
#define CT_S_VOLLEY 8   /* word offset of the volley in ct_volleys */
#define CT_S_AIM 9      /* CT_AIM_*: what mirrors a volley's CT_V_MX / CT_V_MVX shots */
#define CT_S_AIM_VY 10  /* vertical speed CT_V_AIMY shots add toward the aim point ... */
#define CT_S_AIM_LO 11  /* ... upward when aim y < y + LO (signed) ... */
#define CT_S_AIM_HI 12  /* ... downward when aim y > y + HI (signed) */
#define CT_S_WIND 13    /* updates of wind-up (no movement) before each volley; 0 = none */
#define CT_S_ON_HIT 15  /* state to enter when hit; CT_NO_STATE = stay */
#define CT_S_TRACK_ZONE 16 /* CT_MOVE_WALK: follows the aim point's y by 1 when farther than this ... */
#define CT_S_TRACK_LO 17   /* ... and the new y stays within [LO, HI]; HI = 0: no tracking */
#define CT_S_TRACK_HI 18

#define CT_NO_STATE 0xFFFF

/* A "beat" is a 16-bit pattern: movement steps on updates where bit
 * (clock & 15) is set. 0xFFFF every update, 0x5555 every other one (even
 * clocks), 0xAAAA the odd ones, 0x1111 every fourth. The clock is
 * ct_ent_ticks, or the entity's own clock for CT_KF_CLOCK kinds. */
#define CT_BEAT_EVERY 0xFFFF

/* Movement modes. */
#define CT_MOVE_NONE 0
#define CT_MOVE_PATROL 1  /* MA beat; MB flip mask: vx reverses when (clock & MB) == 0 */
#define CT_MOVE_BOUNCE 2  /* MA beat; MB min x, MC max x, MD speed */
#define CT_MOVE_HOP 3     /* MA beat for vx; MB jump speed, MD gravity; jumps every
                             MC + 1 updates. Lands on its spawn height and turns
                             toward the aim point at each jump. */
#define CT_MOVE_CHASE 4   /* MA beat; MD speed toward the aim point when farther than MC
                             (dead zone); then MB > 0 pushes it and later live slots of
                             the same kind apart by 1 when within MB of each other */
#define CT_MOVE_ADVANCE 5 /* MA beat; moves by vx while more than MB ahead of the aim
                             point in the direction of vx */
#define CT_MOVE_SEEK 6    /* MA beat; MD speed toward the aim point on x, then on y,
                             on each axis only when farther than MC (dead zone) */
#define CT_MOVE_WALK 7    /* MA beat; MD speed in the direction of vx, which reverses
                             instead of stepping outside [MB, MC]; CT_S_TRACK_* */
#define CT_MOVE_SINE 8    /* x steps every update by a CT_STEP_* code: MD's low byte on
                             MA beats, its high byte otherwise; y = spawn y +
                             (sine[(clock >> MB) & 15] >> MC), a sine of height 16 */
#define CT_MOVE_GLIDE 9   /* MA beat: x += vx, y += vy */
#define CT_MOVE_STEER 10  /* MA beat: x += vx; while more than MB ahead of the nearer
                             aim point (chosen before moving) in x, y steps by 1
                             toward its y when farther than MC */

#define CT_STEP_VX 0   /* vx */
#define CT_STEP_EASE 1 /* vx, one slower when |vx| > 1 */
#define CT_STEP_ONE 2  /* one pixel in the direction of vx */
#define CT_STEP_NONE 3 /* stand */

#define CT_AIM_TARGET 0 /* mirrored when the aim point is left of the entity */
#define CT_AIM_LEFT 1   /* always mirrored */
#define CT_AIM_RIGHT 2  /* never mirrored */
#define CT_AIM_FACING 3 /* mirrored when vx < 0 */

/* Volleys: ct_volleys[v] is the shot count, then per shot CT_VOLLEY_WORDS
 * words: projectile kind | CT_V_* flags, dx, dy, vx, vy (signed, written
 * for a volley aimed right). */
#define CT_VOLLEY_WORDS 5
#define CT_V_MX 0x100   /* mirrored (CT_S_AIM): dx and vx change sign */
#define CT_V_MVX 0x200  /* mirrored (CT_S_AIM): vx changes sign, dx stays */
#define CT_V_MY 0x400   /* aim point above (aim y < y): dy and vy change sign */
#define CT_V_AIMY 0x800 /* vy adds the state's CT_S_AIM_VY toward the aim point */
#define CT_V_AXIS 0x1000 /* fly along the aim point's main axis: when it is farther
                            vertically, vy = vx (sign as CT_V_MY) and vx = 0;
                            otherwise as CT_V_MX */

/* Supplied by the game. */
extern const u16 ct_kinds[];
extern const u16 ct_states[];
extern const u16 ct_volleys[];

#define CT_KIND(k, field) ct_kinds[((k) << 5) + (field)]
#define CT_STATE(s, field) ct_states[((s) << 5) + (field)]

/* Entity slots. ct_ent_live is 0 for a free slot; bit 0 marks a live
 * entity and bit 1 that its low-hp state has run. CT_ENT_HELD keeps a slot
 * taken without thinking or touching (a game's death animation, say):
 * spawning skips it and CT_MOVE_CHASE ignores it. */
#define CT_ENT_HELD 4
extern u16 ct_ent_live[CT_ENT_MAX], ct_ent_kind[CT_ENT_MAX], ct_ent_hp[CT_ENT_MAX];
extern u16 ct_ent_flash[CT_ENT_MAX], ct_ent_cd[CT_ENT_MAX], ct_ent_state[CT_ENT_MAX];
extern u16 ct_ent_timer[CT_ENT_MAX], ct_ent_aux[CT_ENT_MAX], ct_ent_clock[CT_ENT_MAX];
extern u16 ct_ent_arg[CT_ENT_MAX]; /* per-spawn value for the game; 0 at spawn */
extern u16 ct_ent_wind[CT_ENT_MAX]; /* wind-up updates left before a volley (CT_S_WIND) */
extern s16 ct_ent_x[CT_ENT_MAX], ct_ent_y[CT_ENT_MAX], ct_ent_vx[CT_ENT_MAX], ct_ent_vy[CT_ENT_MAX];
extern s16 ct_ent_home_y[CT_ENT_MAX];
/* Copied from the kind at spawn, so that hit tests and drawing read RAM. */
extern u16 ct_ent_flags[CT_ENT_MAX], ct_ent_sprite[CT_ENT_MAX], ct_ent_hw[CT_ENT_MAX], ct_ent_hh[CT_ENT_MAX];
extern s16 ct_ent_dy[CT_ENT_MAX];
/* Copied from the state on entry: CT_S_MOVE, CT_S_MA..MD, CT_S_FIRE_CD. A
 * game may change ct_ent_fire after spawning (a per-spawn fire rate). */
extern u16 ct_ent_move[CT_ENT_MAX], ct_ent_ma[CT_ENT_MAX], ct_ent_mb[CT_ENT_MAX], ct_ent_mc[CT_ENT_MAX];
extern u16 ct_ent_md[CT_ENT_MAX], ct_ent_fire[CT_ENT_MAX];
extern u16 ct_ent_n; /* slots in use: 0..ct_ent_n-1 */

/* Projectiles fired by entities (or spawned by the game). ct_shot_live is
 * 1 for a flying projectile, CT_SHOT_LANDED for one that landed this update
 * and CT_SHOT_HIT + t for one that hit target t (see ct_shot_update). */
#define CT_SHOT_LANDED 2
#define CT_SHOT_HIT 3
extern u16 ct_shot_live[CT_SHOT_MAX], ct_shot_kind[CT_SHOT_MAX];
extern s16 ct_shot_x[CT_SHOT_MAX], ct_shot_y[CT_SHOT_MAX], ct_shot_vx[CT_SHOT_MAX], ct_shot_vy[CT_SHOT_MAX];
extern u16 ct_shot_hw[CT_SHOT_MAX], ct_shot_hh[CT_SHOT_MAX], ct_shot_sprite[CT_SHOT_MAX];
extern u16 ct_shot_gravity[CT_SHOT_MAX], ct_shot_land[CT_SHOT_MAX];
/* CT_KF_HALF projectiles: nonzero ct_shot_half; ct_shot_fx/fy hold the half
 * pixel (0 or 1) beyond ct_shot_x/y. */
extern u16 ct_shot_half[CT_SHOT_MAX], ct_shot_fx[CT_SHOT_MAX], ct_shot_fy[CT_SHOT_MAX];
extern s16 ct_shot_dy[CT_SHOT_MAX];
extern u16 ct_shot_n;

/* Set by the game before thinking. */
extern u16 ct_ent_ticks;
extern s16 ct_ent_view_lo, ct_ent_view_hi; /* entities fire only when lo < x < hi */
extern s16 ct_ent_aim_x, ct_ent_aim_y;
/* With ct_ent_aims = 2, a volley aims at whichever of the two aim points is
 * nearer in x (the first on a tie). */
extern s16 ct_ent_aim2_x, ct_ent_aim2_y;
extern u16 ct_ent_aims;
/* Projectiles outside [lo, hi] x [top, bottom] are removed. */
extern s16 ct_shot_lo, ct_shot_hi, ct_shot_top, ct_shot_bottom;
/* Points projectiles can hit (players, say), tested in order after the
 * bounds: target t is hit when |x - ct_shot_tx[t]| <= the projectile's
 * half-width and ct_shot_tlo[t] <= y <= ct_shot_thi[t]. ct_shot_targets
 * says how many (ct_entity_init sets 0). ct_shot_events counts projectiles
 * that landed or hit in the last ct_shot_update, so a game can skip its
 * scan when nothing happened. */
#define CT_SHOT_TARGETS 2
extern s16 ct_shot_tx[CT_SHOT_TARGETS], ct_shot_tlo[CT_SHOT_TARGETS], ct_shot_thi[CT_SHOT_TARGETS];
extern u16 ct_shot_targets, ct_shot_events;

/* Use `entities` entity slots and `shots` projectile slots (at most
 * CT_ENT_MAX and CT_SHOT_MAX) and free them all. */
void ct_entity_init(u16 entities, u16 shots);
/* Take the first free slot for `kind` at (x, y); returns its index, or
 * ct_ent_n if every slot is taken. hp, velocity, fire delay, clock and
 * state come from the kind. */
u16 ct_entity_spawn(u16 kind, s16 x, s16 y);
/* One update of slot i: own clock, hit flash, state timer, movement,
 * firing. Returns 1 if it fired a volley. */
u16 ct_entity_think(u16 i);
/* ct_entity_think for every live slot. */
void ct_entity_update(void);
/* Damage slot i: starts its hit flash, follows CT_S_ON_HIT and the low-hp
 * state. Returns 1 if it survives, 0 if it died (its slot is freed). */
u16 ct_entity_damage(u16 i, u16 amount);
/* Switch slot i to `state` now: restarts its timer and movement counter. */
void ct_entity_enter(u16 i, u16 state);
/* Move every flying projectile: velocity, then gravity (CT_K_GRAVITY on
 * ct_ent_ticks), then landing (y >= CT_K_LAND sets ct_shot_live to
 * CT_SHOT_LANDED), then removal outside the bounds, then the targets
 * (CT_SHOT_HIT + t). The game handles and frees landed and hit slots. */
void ct_shot_update(void);
/* Take the first free projectile slot for `kind`; returns its index, or
 * ct_shot_n if every slot is taken. For games that fire outside volleys. */
u16 ct_shot_spawn(u16 kind, s16 x, s16 y, s16 vx, s16 vy);
/* The first live slot (held ones excepted) with any of `flags` whose hitbox
 * touches the box at (x, y) with half-size (hw, hh), as CT_ENT_TOUCH tests
 * it; ct_ent_n if none. For a shot against a crowd: one call per shot. */
u16 ct_entity_at(s16 x, s16 y, u16 hw, u16 hh, u16 flags);
/* Live entity slots (held ones included). */
u16 ct_entity_count(void);

/* Inline hit tests against a box at centre (x, y) with half-size (hw, hh).
 * Inclusive on both edges. */
#define CT_ENT_TOUCH(i, x, y, hw, hh) \
    (CT_NEAR((x), ct_ent_x[i], (hw) + ct_ent_hw[i]) && \
     CT_NEAR((y), ct_ent_y[i] + ct_ent_dy[i], (hh) + ct_ent_hh[i]))
#define CT_SHOT_TOUCH(i, x, y, hw, hh) \
    (CT_NEAR((x), ct_shot_x[i], (hw) + ct_shot_hw[i]) && \
     CT_NEAR((y), ct_shot_y[i] + ct_shot_dy[i], (hh) + ct_shot_hh[i]))

#ifdef CT_DEBUG
/* Debug builds only: mark the top-left and bottom-right corner of every live
 * hitbox with `tile` (small sprites of `size` pixels, attribute byte `attr`)
 * in OAM entries first..last-1, at screen x = world x - cam_x, and hide the
 * rest of those entries. */
void ct_entity_debug_draw(u16 first, u16 last, s16 cam_x, u16 tile, u16 attr, u16 size);
#endif

#endif
