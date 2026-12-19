/* Slots hold one-based indices,
 * while timers belong to posts so scrolling back cannot reset a survivor. */
#ifdef HAS_CONVOY
#define POST_Y(k) (patrol_floor[k] - descent[k])
#else
#define POST_Y(k) patrol_floor[k]
#endif
#define ALERT_START 14
#define WATCH_START 49
#define AIM_START 77
#define FIRE_AT 105

static void spot_patrol(void) {
    u16 i, count = 0;
    s16 x;
#ifdef HAS_CONVOY
#ifdef HAS_EDGE_RECOIL
    if (edge_ticks && !--edge_ticks)
        edge_id = 0;
#endif
    x = OUTPOST_X - players[0].x;
    if (active == 2 && players[1].x > players[0].x)
        x = OUTPOST_X - players[1].x;
    if (x >= 76 && x <= 328 && outpost_age < 104) {
        outpost_age++;
        if (outpost_age == 18 && level)
            arrived[17] = 1;
        if (outpost_age == 46)
            arrived[18] = 1;
        if (outpost_age == 104 && level == 2)
            arrived[19] = 1;
    }
#endif
    for (i = next_post[camera >> 8]; i < GUARDS; i++) {
#ifdef HAS_LEFT_ENTRY
        if (camera < post_open[i])
#else
        if (posts[i] - camera >= 272)
#endif
            break;
#ifdef HAS_CONVOY
        if (troop_wave[i] && !arrived[troop_wave[i]])
            continue;
        if (descent[i]) {
            if (camera < drop_cue[i])
                continue;
            if (entry_wait[i]) {
                entry_wait[i]--;
                continue;
            }
#ifdef HAS_COUNTDOWNS
            /* A pre-armed wave can be due while the team is still far away.
             * Wait for the actor center before spending the 72 fall ticks. */
            if (descent[i] == 144 && camera < patrol_cue[i])
                continue;
#endif
            descent[i] -= 2;
            patrol_x[i] = posts[i] + ((descent[i] * drop_drift[i]) >> 4);
        }
#endif
        if (patrol_dead[i])
            continue;
        if (patrol_x[i] != posts[i]
#ifdef HAS_CONVOY
            && !descent[i]
#endif
        ) {
            if (camera < patrol_cue[i])
                continue;
            if (entry_wait[i]) {
                entry_wait[i]--;
                continue;
            }
            /* Approach at 1.25 px per update. Freeze when the team retreats. */
#ifdef HAS_LEFT_ENTRY
            if (patrol_x[i] < posts[i]) {
                patrol_x[i] += 1 + !(ticks & 3);
                if (patrol_x[i] > posts[i])
                    patrol_x[i] = posts[i];
            } else
#endif
            {
                patrol_x[i] -= 1 + !(ticks & 3);
                if (patrol_x[i] < posts[i])
                    patrol_x[i] = posts[i];
            }
        }
        x = patrol_x[i] - camera;
        if (x >= -15 && x < 272 && count < PATROL_SLOTS)
            patrol_slot[count++] = i + 1;
    }
    patrol_used = count;
#ifdef HAS_SPECIALS
    if (throw_owner && (patrol_x[throw_owner - 1] < camera ||
                        patrol_x[throw_owner - 1] > camera + 255))
        throw_owner = throw_tick = 0;
#endif
}

static void alarm_patrol(s16 x) {
    u16 j, k;
    s16 d;
    for (j = 0; j < patrol_used; j++) {
        if (!patrol_slot[j])
            continue;
        k = patrol_slot[j] - 1;
        d = patrol_x[k] - x;
        if (idle_kind[k] && !patrol_time[k] && d > -120 && d < 120)
            patrol_time[k] = idle_kind[k] == 2 ? 1 : 9;
    }
}

#ifdef HAS_WALLS
#include "wall.h"
#endif
#ifdef HAS_SIDECAR
static u16 bike_hit(Shot *s, u16 damage);
#endif
#ifdef HAS_SPREAD
static void damage_post(Shot *s, u16 damage) {
#else
static void patrol_hit(Shot *s) {
#endif
    u16 j, k;
    s16 d;
    if (!s->speed)
        return;
#ifdef HAS_WALLS
    if (wall_hp && s->x >= wall_x - 26 && s->x <= wall_x + 28 && wall_hit(s,
#ifdef HAS_SPREAD
            damage
#else
            1
#endif
        ))
        return;
#endif
#ifdef HAS_SIDECAR
    if ((bike_phase == 1 || bike_phase == 2) && bike_hit(s,
#ifdef HAS_SPREAD
                               damage
#else
                               1
#endif
                               ))
        return;
#endif
    for (j = 0; j < patrol_used; j++) {
        if (!patrol_slot[j])
            continue;
        k = patrol_slot[j] - 1;
        d = s->x - patrol_x[k];
        if (d < -9 || d > 9 || patrol_x[k] < camera || patrol_x[k] > camera + 255)
            continue;
        d = POST_Y(k) - s->y;
        if (d <= 0 || d > 32)
            continue;
        impact = patrol_x[k];
        impact_y = POST_Y(k);
        flash = 9;
#ifdef HAS_SPECIALS
#ifdef HAS_SPREAD
        patrol_hp[k] = patrol_hp[k] > damage ? patrol_hp[k] - damage : 0;
        if (patrol_hp[k]) {
#else
        if (--patrol_hp[k]) {
#endif
            s->speed = 0;
#ifdef HAS_COMBAT_OVERHAUL
            ov_sfx(7, SFX_CLANG, 0x1400, 82, impact - camera);
#endif
            note(1220, 72);
            return;
        }
        if (throw_owner == k + 1)
            throw_owner = throw_tick = 0;
#endif
#ifdef HAS_EDGE_RECOIL
        /* A shot can connect on the very first unclipped update. Keep
         * a short visual recoil after the enemy has left combat. */
        if (impact - camera >= 240 || impact - camera < 16) {
            edge_id = k + 1;
            edge_ticks = 10;
        }
#endif
        patrol_dead[k] = 1;
        defeated++;
        patrol_slot[j] = 0;
        s->speed = 0;
        alarm_patrol(impact);
#ifdef HAS_COMBAT_OVERHAUL
        ov_sfx(6, SFX_BOOM, 0x1200, 102, impact - camera);
#endif
        note(1440, 90);
        return;
    }
#ifdef HAS_COMBAT_OVERHAUL
    /* Faithful liberation-1944 (combat.js:66): shooting a tied hostage frees them & awards their drop! */
    for (j = 0; j < COUNT; j++) {
        if (collected & (1 << j)) continue;
        d = s->x - goals[j];
        if (d >= -12 && d <= 12 && s->y <= goal_y[j] && s->y >= goal_y[j] - 36) {
            s->speed = 0;
            ov_free_hostage(j, s == &shots[1] || s == &ov_shots[2] || s == &ov_shots[3] ? 1 : 0);
            return;
        }
    }
#endif
}

#ifdef HAS_SPECIALS
#ifdef HAS_SPREAD
static void patrol_hit(Shot *s) {
    damage_post(s, 1);
}
#endif
#ifdef HAS_ROAD
#include "road.h"
#endif
#include "specials.h"
#endif

static void patrol_step(u16 k) {
    u16 t, i, target = 0;
    s16 x, d, near;
#ifdef HAS_CONVOY
    if (descent[k])
        return;
#endif
    x = patrol_x[k];
    if (x != posts[k] || x < camera || x > camera + 255)
        return;
    near = players[0].x - x;
    if (active == 2) {
        d = players[1].x - x;
        if ((d < 0 ? -d : d) < (near < 0 ? -near : near)) {
            near = d;
            target = 1;
        }
    }
#ifdef HAS_SPECIALS
    if (patrol_role[k] && special_actor(k, near))
        return;
#endif
    t = patrol_time[k];
    if (!t && !idle_kind[k])
        t = WATCH_START;
    if (!t) {
        if (near > -110 && near < 110)
            t = ALERT_START;
        for (i = 0; i < active; i++) {
            d = shots[i].x - x;
            if (shots[i].speed && d > -170 && d < 170)
                t = ALERT_START;
        }
        if (!t)
            return;
        if (idle_kind[k] == 2)
            t -= 11;
        alarm_patrol(x);
    } else if (t < FIRE_AT)
        t++;
    if (t == ALERT_START)
        note(1180, 46);
    if (t <= AIM_START)
        patrol_flip[k] = near > 0;
    /* Commit to the facing shown at aim. One street projectile is shared.
     * Keep the waiting actor out of its aim pose until the lane clears. */
#ifdef HAS_COMBAT_OVERHAUL
    if (t == AIM_START && ((shots[2].speed && ov_eshots[0].speed && ov_eshots[1].speed) || volley_wait))
        t--;
    else if (t == AIM_START)
        volley_wait = 12;
    if (t == FIRE_AT && !volley_wait) {
        /* Faithful liberation-1944 (enemies.js:23): no point-blank ground shots (<40px) so melee works! */
        s16 ad = near < 0 ? -near : near;
        if (ad < 40 && patrol_floor[k] == FLOOR) {
            t = WATCH_START;
        } else {
            Shot *es = 0;
            if (!shots[2].speed) es = &shots[2];
            else if (!ov_eshots[0].speed) es = &ov_eshots[0];
            else if (!ov_eshots[1].speed) es = &ov_eshots[1];
            if (es) {
                last_volley = k + 1;
                es->x = x;
                es->y = patrol_floor[k] - 16;
                es->speed = patrol_flip[k] ? 3 : -3;
                if (es == &shots[2]) {
                    slope = slope_error = 0;
                    if (patrol_floor[k] != FLOOR) {
                        span = ad < 32 ? 32 : ad;
                        slope = (players[target].y20 / 20 - patrol_floor[k]) * 3;
                    }
                }
                volley_wait = 12;
                t = WATCH_START;
                ov_sfx(7, SFX_ZAP, 0x0B80, 68, x - camera);
                note(713, 60);
            }
        }
    }
#else
    if (t == AIM_START && (shots[2].speed || volley_wait))
        t--;
    else if (t == AIM_START)
        volley_wait = FIRE_AT - AIM_START;
    if (t == FIRE_AT && !shots[2].speed && !volley_wait) {
        last_volley = k + 1;
        shots[2].x = x;
        shots[2].y = patrol_floor[k] - 16;
        shots[2].speed = patrol_flip[k] ? 3 : -3;
        slope = slope_error = 0;
        if (patrol_floor[k] != FLOOR) {
            /* One snapshot at launch. Keep the projectile independent of
             * subsequent player movement and scrolling. */
            span = near < 0 ? -near : near;
            if (span < 32)
                span = 32;
            slope = (players[target].y20 / 20 - patrol_floor[k]) * 3;
        }
        volley_wait = 24;
        t = WATCH_START;
        note(713, 60);
    }
#endif
    patrol_time[k] = t;
}

static void advance_patrol(void) {
    u16 i, j = 0;
    /* Rotate priority past the last shooter to avoid starving slot three. */
    if (last_volley)
        for (i = 1; i < patrol_used; i++)
            if (patrol_slot[i - 1] == last_volley)
                j = i;
    for (i = 0; i < patrol_used; i++) {
        if (patrol_slot[j])
            patrol_step(patrol_slot[j] - 1);
        if (++j == patrol_used)
            j = 0;
    }
}

static void follow_slope(Shot *s) {
    slope_error += slope;
    while (slope_error >= span) {
        s->y++;
        slope_error -= span;
    }
    while (slope_error <= -span) {
        s->y--;
        slope_error += span;
    }
    if (s->y < 8 || s->y >= FLOOR)
        s->speed = 0;
}

static u16 patrol_contact(Actor *p) {
    u16 j, k;
    s16 d;
    for (j = 0; j < patrol_used; j++) {
        if (!patrol_slot[j])
            continue;
        k = patrol_slot[j] - 1;
        d = p->x - patrol_x[k];
        if (d >= -10 && d <= 10 && (patrol_time[k] >= WATCH_START || patrol_x[k] != posts[k]) &&
            patrol_x[k] >= camera && patrol_x[k] <= camera + 255) {
            d = p->y20 - POST_Y(k) * 20;
            if (d >= -360 && d <= 360) {
#ifdef HAS_COMBAT_OVERHAUL
#ifdef HAS_VEHICLE
                if (driver && (p == &players[driver - 1] || (passenger && p == &players[passenger - 1])) &&
                    (speed16 >= 20 || speed16 <= -20 || boost || current_model == 4)) {
                    /* Run over regular foot soldiers instead of taking hull damage! */
                    patrol_dead[k] = 1;
                    defeated++;
                    patrol_slot[j] = 0;
                    impact = patrol_x[k];
                    impact_y = POST_Y(k);
                    flash = 9;
                    add_shake(4, 2);
                    ov_sfx(6, SFX_BOOM, 0x1000, 108, impact - camera);
                    return 0;
                }
#endif
#endif
                return 1;
            }
        }
    }
    return 0;
}

/* Reuse the original guard's body and head objects. The second body also
 * belongs to the finale, which draws after the street has been parked. */
static void draw_patrol(u16 j) {
    u16 id, body, head, k, t, flip, tile, slot, state, i;
    s16 x, y;
    u16 field, pose, position;
    if (j < 2) {
        field = 83 + j;
        pose = 85 + j;
    } else if (j == 2) {
        field = 88;
        pose = 89;
    } else {
        field = 92 + j;
        pose = 94 + j;
    }
    position = j < 3 ? 90 + j : 96 + j;
    body = j ? GUARD_TOP - 1 + (j << 2) + j : 27;
    head = j ? body + 1 : GUARD_TOP;
    id = patrol_slot[j];
    if (!id || room || title || clear
#ifdef HAS_FINALE
        || boss
#endif
    ) {
        oamMemory[(body << 2) + 1] = 224;
        for (i = 0; i < 4; i++)
            oamMemory[((head + i) << 2) + 1] = 224;
        telemetry[field] = telemetry[pose] = telemetry[position] = 0;
        return;
    }
    k = id - 1;
    x = patrol_x[k] - camera - 16;
    y = POST_Y(k) - 40;
    flip = patrol_flip[k];
    t = patrol_time[k];
#ifdef HAS_CONVOY
#ifdef HAS_EDGE_RECOIL
    if (id == edge_id) {
        state = 17;
        tile = 160;
        slot = 23;
        y -= hop[10 - edge_ticks];
    } else
#endif
    if (descent[k]) {
        state = 16;
        slot = 30;
        tile = 140;
    } else
#endif
    if (patrol_x[k] != posts[k]) {
        state = 7;
        flip = patrol_start[k] > posts[k];
        i = ((flip ? patrol_start[k] - patrol_x[k] : patrol_x[k] - patrol_start[k]) >> 3) & 3;
        tile = 256 + (i << 4);
        slot = 17 + i;
#ifdef HAS_SPECIALS
#ifdef HAS_CONVOY
    } else if (wall_dirty && (patrol_role[k] == 1 || throw_owner == id || idle_kind[k] == 1)) {
        /* Barrier transfers temporarily own the officer and meal cells. */
        state = 4;
        slot = 30;
        tile = 140;
#endif
    } else if (patrol_role[k] == 1) {
        telemetry[101] = patrol_hp[k];
        state = t < 30 ? 8 : (t < 81 ? 9 : 10);
        if (state == 9 && (t & 4))
            x += flip ? 2 : -2;
        i = (t >= 99 && t < 103) || (t >= 117 && t < 121) || (t >= 135 && t < 139);
        slot = 1 + i;
        tile = i ? 220 : 204;
    } else if (throw_owner == id) {
        state = 11;
        tile = 236;
        slot = 14;
        y -= throw_tick < 22 ? 2 : 0;
#endif
#ifdef DEBATE_SIZE
    } else if (t < ALERT_START && idle_kind[k] >= 4) {
        /* Opposite actors share the same clock, offset by two gestures. */
        flip = idle_kind[k] == 4;
        i = ((ticks >> 3) + (flip << 1)) & 3;
        state = 12 + i;
        slot = (i < 2 ? 9 : 1) + (i & 1);
        tile = debate_heads[i];
        if (!wall_ready || wall_restore != 2) {
            state = 4;
            slot = 30;
            tile = 140;
        }
#endif
    } else if (t < ALERT_START && idle_kind[k] == 3) {
        state = 6;
        i = (ticks >> 4) & 3;
        tile = 12 + (i << 4);
        slot = 4 + i;
    } else if (t < ALERT_START && idle_kind[k]) {
        state = idle_kind[k];
        if (state == 1) {
            tile = (ticks & 16) ? 176 : 128;
            slot = (ticks & 16) ? 9 : 10;
        } else {
            tile = (ticks & 32) ? 172 : 144;
            slot = (ticks & 32) ? 21 : 22;
        }
    } else if (t >= ALERT_START && t < WATCH_START) {
        tile = 160;
        slot = 23;
        state = 3;
        if (t < ALERT_START + 12)
            y -= hop[t - ALERT_START];
    } else if (t >= AIM_START) {
        tile = 156;
        slot = 31;
        state = 5;
    } else {
        tile = 140;
        slot = 30;
        state = 4;
    }
    telemetry[82]++;
    telemetry[field] = id;
    telemetry[pose] = state;
    telemetry[position] = patrol_x[k];
    big(body, x, y + 8, slot, 6, flip);
#ifdef HAS_SPECIALS
    cap_row(head, x, y, tile, 0x3c00, flip);
#else
    sprite(head, x, y, tile + (flip ? 3 : 0), 6, flip);
    sprite(head + 1, x + 8, y, tile + (flip ? 2 : 1), 6, flip);
    sprite(head + 2, x + 16, y, tile + (flip ? 1 : 2), 6, flip);
    sprite(head + 3, x + 24, y, tile + (flip ? 0 : 3), 6, flip);
#endif
}
