/* Integer-only arcade helpers. Include after defining s16, u16 and u8.
 * One call per unpaused tick. No PPU, assets, heap or controller globals. */
#ifndef CETRAS_ARCADE_H
#define CETRAS_ARCADE_H
#define ROUND_TICKS 960
#define GHOST_SAMPLES (ROUND_TICKS / 4)
typedef struct {
    u16 score, chain, misses, perfect, best, record_age;
} ArcadeRun;

static void arcade_reset(ArcadeRun *r) {
    r->score = r->chain = r->misses = r->perfect = 0;
}

/* Quality 0 breaks the chain, 1 is a pass, 2 is precise, 3 is a risk bonus. */
static void arcade_grade(ArcadeRun *r, u16 quality) {
    if (!quality) {
        r->chain = 0;
        r->misses++;
    } else {
        r->score += 5 * quality + r->chain;
        r->chain++;
        if (quality > 1) r->perfect++;
    }
}

static u16 arcade_record(ArcadeRun *r, u16 elapsed) {
    if (r->score < r->best || (r->score == r->best && elapsed >= r->record_age))
        return 0;
    r->best = r->score;
    r->record_age = elapsed;
    return 1;
}

/* Score and draw in the same coordinate space. */
static u16 accuracy(s16 actual, s16 goal, s16 radius, s16 perfect) {
    s16 error = actual - goal;
    if (error < 0) error = -error;
    return error > radius ? 0 : (error <= perfect ? 2 : 1);
}

#ifdef ARCADE_MOMENTUM
static s16 approach(s16 value, s16 target, s16 step) {
    if (value < target - step) return value + step;
    if (value > target + step) return value - step;
    return target;
}
#endif

#ifdef ARCADE_BUFFER
static u16 buffered_press(u16 *life, u16 edge, u16 can_act, u16 window) {
    if (edge) *life = window;
    if (!*life) return 0;
    if (can_act) {
        *life = 0;
        return 1;
    }
    (*life)--;
    return 0;
}
#endif

#ifdef ARCADE_GHOST
/* Double buffer the best completed trajectory and the new run. Failure
 * leaves the best run untouched. No bulk copy on the finish frame. */
typedef struct {
    u8 paths[2][GHOST_SAMPLES];
    u16 writing, length;
} ArcadeGhost;

static u16 ghost_step(ArcadeGhost *g, u16 time, u16 x) {
    if (time >= ROUND_TICKS) return 0;
    if (!(time & 3)) g->paths[g->writing][time >> 2] = x;
    if (time >= g->length) return 0;
    return g->paths[g->writing ^ 1][time >> 2];
}

static void ghost_promote(ArcadeGhost *g, u16 length) {
    g->length = length;
    g->writing ^= 1;
}
#endif

#ifdef ARCADE_LINK
static u16 sync_charge(u16 level, u16 aligned, u16 limit) {
    return aligned && level < limit ? level + 1 : level;
}
#endif
#endif
