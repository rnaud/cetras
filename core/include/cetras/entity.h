/* Data-driven entities: enemies, pickups and projectiles described by ROM
 * tables instead of C.
 *
 * The game supplies two tables of 16-bit words (tools generate them from
 * game.json):
 *
 *   const u16 ct_kinds[]   CT_KIND_WORDS words per kind (CT_K_* fields)
 *   const u16 ct_states[]  CT_STATE_WORDS words per state (CT_S_* fields)
 *
 * A kind names its first state. Each state runs for CT_S_TIME updates (0:
 * until something else moves it on), then hands over to CT_S_NEXT. A state
 * says how the entity moves (CT_MOVE_*) and what it fires. A hit can switch
 * state (CT_S_ON_HIT), and so can falling to CT_K_LOW_HP hit points once
 * (CT_K_LOW_STATE): that is how a boss gets phases.
 *
 * Entities and projectiles live in fixed parallel arrays, as in pool.h.
 * Core moves them, counts their timers and spawns projectiles; it knows no
 * gravity, tiles or players. The game decides what touching an entity does
 * (CT_KF_* flags say what the data asked for), using CT_ENT_TOUCH and
 * CT_SHOT_TOUCH, which compile inline.
 *
 * Per update:
 *   ct_ent_ticks = ticks; ct_ent_view_lo/hi = fire window; ct_ent_aim_x = x
 *   for each live slot i: ct_entity_think(i); then game contact checks
 *   ct_shot_update(); then game projectile checks
 *
 * Signed table values (offsets, velocities) are stored as two's complement
 * u16 and read back as s16. */
#ifndef CETRAS_ENTITY_H
#define CETRAS_ENTITY_H

#define CT_ENT_MAX 8
#define CT_SHOT_MAX 8

#define CT_KIND_WORDS 16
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

#define CT_KF_STOMP 1   /* can be defeated by landing on it */
#define CT_KF_SHOOT 2   /* takes damage from the player's shots */
#define CT_KF_HARM 4    /* hurts on contact */
#define CT_KF_BOSS 8    /* the game's boss rules apply */
#define CT_KF_PICKUP 16 /* collected on contact */

#define CT_SPRITE(tile, pal, large) ((u16)((tile) | ((pal) << 9) | ((large) << 12)))
#define CT_SPRITE_TILE(s) ((s) & 0x1FF)
#define CT_SPRITE_PAL(s) (((s) >> 9) & 7)
#define CT_SPRITE_LARGE(s) (((s) >> 12) & 1)

#define CT_STATE_WORDS 16
#define CT_S_TIME 0     /* updates in this state; 0 = stay */
#define CT_S_NEXT 1     /* state after CT_S_TIME */
#define CT_S_MOVE 2     /* CT_MOVE_* */
#define CT_S_MA 3       /* movement parameters, per mode below */
#define CT_S_MB 4
#define CT_S_MC 5
#define CT_S_MD 6
#define CT_S_FIRE_CD 7  /* updates between volleys; 0 = no fire (the cooldown then pauses) */
#define CT_S_FIRE_N 8   /* projectiles per volley */
#define CT_S_FIRE_SPEED 9
#define CT_S_FIRE_SPREAD 10 /* vertical speed step between projectiles */
#define CT_S_FIRE_DX 11 /* spawn offset from the entity (signed) */
#define CT_S_FIRE_DY 12
#define CT_S_AIM 13     /* CT_AIM_* */
#define CT_S_SHOT 14    /* kind of the projectile */
#define CT_S_ON_HIT 15  /* state to enter when hit; CT_NO_STATE = stay */

#define CT_NO_STATE 0xFFFF

/* Movement modes. A "step mask" m moves on updates where (ticks & m) == 0:
 * 0 every update, 1 every other one, 3 every fourth. */
#define CT_MOVE_NONE 0
#define CT_MOVE_PATROL 1 /* MA step mask; MB flip mask: vx reverses when (ticks & MB) == 0 */
#define CT_MOVE_BOUNCE 2 /* MA step mask; MB min x, MC max x, MD speed */
#define CT_MOVE_HOP 3    /* MA step mask for vx; MB jump speed, MD gravity; jumps every
                            MC + 1 updates. Lands on its spawn height and turns
                            toward the aim point at each jump. */
#define CT_MOVE_CHASE 4  /* MA step mask; MD speed toward the aim point */

#define CT_AIM_TARGET 0 /* toward ct_ent_aim_x */
#define CT_AIM_LEFT 1
#define CT_AIM_RIGHT 2
#define CT_AIM_FACING 3 /* the sign of vx */

/* Supplied by the game. */
extern const u16 ct_kinds[];
extern const u16 ct_states[];

#define CT_KIND(k, field) ct_kinds[((k) << 4) + (field)]
#define CT_STATE(s, field) ct_states[((s) << 4) + (field)]

/* Entity slots. ct_ent_live is 0 for a free slot; bit 0 marks a live entity
 * and bit 1 that its low-hp state has run. */
extern u16 ct_ent_live[CT_ENT_MAX], ct_ent_kind[CT_ENT_MAX], ct_ent_hp[CT_ENT_MAX];
extern u16 ct_ent_flash[CT_ENT_MAX], ct_ent_cd[CT_ENT_MAX], ct_ent_state[CT_ENT_MAX];
extern u16 ct_ent_timer[CT_ENT_MAX], ct_ent_aux[CT_ENT_MAX];
extern s16 ct_ent_x[CT_ENT_MAX], ct_ent_y[CT_ENT_MAX], ct_ent_vx[CT_ENT_MAX], ct_ent_vy[CT_ENT_MAX];
extern s16 ct_ent_home_y[CT_ENT_MAX];
/* Copied from the kind at spawn, so that hit tests and drawing read RAM. */
extern u16 ct_ent_flags[CT_ENT_MAX], ct_ent_sprite[CT_ENT_MAX], ct_ent_hw[CT_ENT_MAX], ct_ent_hh[CT_ENT_MAX];
extern s16 ct_ent_dy[CT_ENT_MAX];
/* Copied from the state on entry: CT_S_MOVE, CT_S_MA..MD, CT_S_FIRE_CD. */
extern u16 ct_ent_move[CT_ENT_MAX], ct_ent_ma[CT_ENT_MAX], ct_ent_mb[CT_ENT_MAX], ct_ent_mc[CT_ENT_MAX];
extern u16 ct_ent_md[CT_ENT_MAX], ct_ent_fire[CT_ENT_MAX];
extern u16 ct_ent_n; /* slots in use: 0..ct_ent_n-1 */

/* Projectiles fired by entities. */
extern u16 ct_shot_live[CT_SHOT_MAX], ct_shot_kind[CT_SHOT_MAX];
extern s16 ct_shot_x[CT_SHOT_MAX], ct_shot_y[CT_SHOT_MAX], ct_shot_vx[CT_SHOT_MAX], ct_shot_vy[CT_SHOT_MAX];
extern u16 ct_shot_hw[CT_SHOT_MAX], ct_shot_hh[CT_SHOT_MAX];
extern s16 ct_shot_dy[CT_SHOT_MAX];
extern u16 ct_shot_n;

/* Set by the game before thinking. */
extern u16 ct_ent_ticks;
extern s16 ct_ent_view_lo, ct_ent_view_hi; /* entities fire only when lo < x < hi */
extern s16 ct_ent_aim_x;
/* Projectiles outside [lo, hi] x [top, bottom] are removed. */
extern s16 ct_shot_lo, ct_shot_hi, ct_shot_top, ct_shot_bottom;

/* Use `entities` entity slots and `shots` projectile slots (at most
 * CT_ENT_MAX and CT_SHOT_MAX) and free them all. */
void ct_entity_init(u16 entities, u16 shots);
/* Take the first free slot for `kind` at (x, y); returns its index, or
 * ct_ent_n if every slot is taken. hp, vx, fire delay and state come from
 * the kind. */
u16 ct_entity_spawn(u16 kind, s16 x, s16 y);
/* One update of slot i: hit flash, state timer, movement, firing. */
void ct_entity_think(u16 i);
/* ct_entity_think for every live slot. */
void ct_entity_update(void);
/* Damage slot i: starts its hit flash, follows CT_S_ON_HIT and the low-hp
 * state. Returns 1 if it survives, 0 if it died (its slot is freed). */
u16 ct_entity_damage(u16 i, u16 amount);
/* Switch slot i to `state` now: restarts its timer and movement counter. */
void ct_entity_enter(u16 i, u16 state);
/* Move every projectile and remove those outside the bounds. */
void ct_shot_update(void);
/* Internal: fire the volley of the state at ct_states[b] from slot i. */
void ct_entity_fire(u16 i, u16 b);
/* Live entity slots. */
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
