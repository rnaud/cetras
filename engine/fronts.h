/* Street objectives. Visitors own the playfield until the team rallies.
 * Street positions, cooldowns, pickups and enemies stay at the entry tick.
 * All local coordinates except visitor X are relative to the frozen camera. */
#define RELAY 1
#define DEFEND 2
#define ESCORT 3

typedef struct {
    s16 x, y, dir, bullet, speed;
    u16 wait, hp, low, aim, blink, falls;
} FrontGuard;
static FrontGuard flank[2];
static Shot rounds[2];
static u16 front_wave, front_goal, front_time, front_lives, front_hits, front_kills;
static u16 front_carry, front_done, front_faults, front_shots, front_owner, front_invul;
static u16 front_warning, front_prompt, front_order, front_ready, front_hurt, front_delay;
static u16 front_pose, front_extra, front_upper;
static s16 front_target, front_partner, front_dir;

static void front_reset(void) {
    front_kind = front_wave = front_goal = front_time = front_hits = front_kills = 0;
    front_done = front_lives = front_faults = front_shots = front_owner = front_carry = 0;
    front_pose = front_upper = front_partner = front_target = front_ready = 0;
}

static void clear_field(void) {
    u16 i;
    for (i = 10; i < OAM_COUNT; i++)
        oamMemory[(i << 2) + 1] = 224;
    dot_mask = shown_hearts = label = 0xffff;
}

static void deploy_guard(u16 index, u16 wait) {
    FrontGuard *g = &flank[index];
    u16 east = (front_order == 1 || (front_order == 2 && (front_wave & 1))) ^ index;
    g->dir = east ? -1 : 1;
    g->x = east ? 244 : 12;
    g->falls = (front_order == 2 || (front_order == 3 && index));
    if (g->falls)
        g->x = east ? 199 : 57;
    g->y = g->falls ? 94 : FLOOR;
    g->aim = 70 - level * 6;
    g->blink = g->speed = 0;
    g->wait = wait;
    g->hp = (front_kind == DEFEND ? 4 : 2) + level;
    g->low = (front_wave + index) & 1;
}

static void next_wave(void) {
    front_order = front_orders[(front_done << 3) + front_wave];
    front_wave++;
    front_upper = front_extra = front_carry = front_owner = 0;
    rounds[0].speed = rounds[1].speed = 0;
    front_dir = front_wave & 1 ? 1 : -1;
    front_target = 0;
    front_partner = 0;
    if (front_kind == ESCORT) {
        front_partner = front_dir > 0 ? 26 : 230;
        front_target = 256 - front_partner;
    } else if (front_kind == RELAY) {
        front_partner = 29;
        front_upper = !(front_wave & 1) && front_ledge[front_done];
        front_target = front_upper ? front_ledge[front_done] - camera : 229;
    }
    deploy_guard(0, 0);
    deploy_guard(1, front_order == 3 ? 12 : (front_kind == DEFEND ? 76 : 114));
    note(3400, 90);
}

#ifdef HAS_REGROUP
static u16 street_prompt;
#endif

static void begin_front(void) {
    u16 i;
#ifdef HAS_REGROUP
    if (!front_kind)
        street_prompt = label == 0xffff ? area : label;
#endif
    clear_field();
    front_kind = front_mode[front_done];
    front_goal = front_goals[front_done];
    front_warning = front_ready = front_wave = front_time = front_invul = front_delay = 0;
    front_lives = 3;
    front_prompt = 0xffff;
    for (i = 0; i < 2; i++)
        spawn(&visitors[i], players[i].x);
    next_wave();
}

static void finish_front(void) {
    front_done++;
    front_kind = front_target = front_partner = front_carry = front_ready = 0;
    clear_field();
    bonus += 500;
    note(5880, 105);
}

static void fire_guard(FrontGuard *g, u16 i) {
    s16 x, d;
    Actor *p;
    if (g->hp && !g->wait) {
        if (g->blink)
            g->blink--;
        if (g->y < FLOOR) {
            g->y += 2;
            if (g->y > FLOOR)
                g->y = FLOOR;
        } else {
            if (g->aim > 36 && !g->falls && g->x >= 12 && g->x <= 244)
                g->x += g->dir;
            if (g->aim == 24)
                note(g->low ? 3100 : 1650, 90);
            if (!--g->aim) {
                g->bullet = g->x;
                g->speed = visitors[i < active ? i : 0].x - camera < g->x ? -3 : 3;
                g->aim = 110;
                g->falls = 1;
                front_shots++;
                note(700, 80);
            }
        }
    } else if (g->wait)
        g->wait--;
    if (!g->speed)
        return;
    x = g->bullet + g->speed;
    g->bullet = x;
    if (x < 1 || x > 255) {
        g->speed = 0;
        return;
    }
    if (front_invul || !front_lives)
        return;
    for (i = 0; i < active; i++) {
        p = &visitors[i];
        d = p->x - camera - x;
        if (d < -7 || d > 7 || p->y20 <= (FLOOR - (g->low ? 12 : 36)) * 20)
            continue;
        if (!g->low && p->grounded && (p->held & KEY_DOWN))
            continue;
        g->speed = 0;
        front_hurt = i;
        front_invul = 90;
        front_hits++;
        if (!--front_lives)
            front_faults++;
        note(390, 118);
        return;
    }
}

static void courier(u16 i) {
    Actor *p = &visitors[i];
    Shot *s = &rounds[i];
    FrontGuard *g;
    u16 j;
    s16 d;
    move_actor(p, pad_keys[i]);
    if (p->x < camera + 16)
        p->x = camera + 16;
    if (p->x > camera + 240)
        p->x = camera + 240;
    if (p->action_ticks)
        p->action_ticks--;
    if (!p->action_ticks && !s->speed && (p->held & KEY_Y)) {
        s->x = p->x - camera;
        s->speed = p->face ? -6 : 6;
#ifdef HAS_COMBAT_OVERHAUL
        s->y = p->y20 / 20 - ((p->grounded && (p->held & KEY_DOWN)) ? 11 : 18);
        p->action_ticks = 7;
        p->angled = (p->held & KEY_UP) != 0;
        ov_sfx(7, SFX_ZAP, 0x1380, 74, s->x);
#else
        s->y = p->y20 / 20 - 18;
        p->action_ticks = 11;
#endif
        note(2050, 70);
    }
    if (!s->speed)
        return;
    s->x += s->speed;
#ifdef HAS_COMBAT_OVERHAUL
    if (p->angled && s->y > 24)
        s->y -= 3;
#endif
    if (s->x < 0 || s->x > 255)
        s->speed = 0;
    for (j = 0; j < 2; j++) {
        g = &flank[j];
        d = s->x - g->x;
        if (!g->hp || g->wait || d < -12 || d > 12 || s->y < g->y - 38 || s->y > g->y)
            continue;
        s->speed = 0;
        g->blink = 5;
        if (!--g->hp) {
            front_kills++;
#ifdef HAS_COMBAT_OVERHAUL
            ov_sfx(6, SFX_BOOM, 0x1100, 102, g->x);
#endif
            note(660, 88);
        } else {
#ifdef HAS_COMBAT_OVERHAUL
            ov_sfx(7, SFX_CLANG, 0x1400, 82, g->x);
#endif
            note(1220, 68);
        }
        return;
    }
}

#ifdef HAS_REGROUP
/* Ease both visitors back to the rendered street formation. Stage the
 * saved actors even when stacked or seated. Never move their hitboxes.
 * At least 16 ticks of cover let the player read the change of control.
 * Long crossings continue until both sets of feet reach their marks. */
#define RALLY_END 18
static void regroup(void) {
    u16 i, placed = 1;
    s16 dx, dy;
    Actor *p;
    stage_actors(players);
    for (i = 0; i < active; i++) {
        p = &visitors[i];
        dx = (s16)telemetry[32+i] - p->x;
        dy = players[i].y20 - p->y20;
        p->held = p->action_ticks = 0;
        p->pose = 0;
        if (dx) {
            p->face = dx < 0;
            if (dx > 3 || dx < -3) {
                dx = dx > 0 ? 3 : -3;
                placed = 0;
            }
            p->x += dx;
            p->stride = (p->stride + 3) & 31;
            p->pose = 1 + (p->stride >> 2);
        } else
            p->face = players[i].face;
        if (dy) {
            if (dy > 60 || dy < -60) {
                dy = dy > 0 ? 60 : -60;
                placed = 0;
            }
            p->y20 += dy;
            p->pose = dy > 0 ? 11 : 9;
        }
        p->grounded = p->y20 == FLOOR * 20;
    }
    if (front_ready < RALLY_END - 1 || placed)
        front_ready++;
}
#endif

static void front_step(void) {
    u16 i, done = 0;
    s16 x, d;
    if (!front_lives)
        return;
#ifdef HAS_REGROUP
    if (front_ready > 1) {
        if (front_ready == RALLY_END)
            finish_front();
        else
            regroup();
        return;
    }
#endif
    front_time++;
    if (front_invul)
        front_invul--;
    front_warning = 0;
    for (i = 0; i < active; i++)
        courier(i);
    if (!front_ready && !front_delay) {
        for (i = 0; i < 2; i++) {
            fire_guard(&flank[i], i);
            if (flank[i].hp && !flank[i].wait && flank[i].aim <= 24)
                front_warning = flank[i].low ? 8 : 7;
        }
        if (!front_lives)
            return;
        if (front_kind == DEFEND)
            done = !flank[0].hp && !flank[1].hp;
        else if (front_kind == ESCORT) {
            front_owner = 0;
            for (i = 0; i < active; i++) {
                d = visitors[i].x - camera - front_partner;
                if (d >= -38 && d <= 38)
                    front_owner = i + 1;
            }
            if (front_owner && !(front_time & 1))
                front_partner += front_dir;
            if (!front_extra && (front_dir > 0 ? front_partner >= 128 : front_partner <= 128)) {
                front_extra = 1;
                front_order = (front_order + 1) & 3;
                if (!flank[0].hp && !flank[0].speed)
                    deploy_guard(0, 0);
                if (!flank[1].hp && !flank[1].speed)
                    deploy_guard(1, 57);
            }
            done = front_partner == front_target;
        } else {
            for (i = 0; i < active; i++) {
                x = visitors[i].x - camera;
                d = x - front_target;
                if (d < -12 || d > 12 || (front_upper ? visitors[i].y20 > 166 * 20 :
                                          visitors[i].y20 < 174 * 20))
                    continue;
                if (!front_carry) {
                    front_upper = 0;
                    front_carry = front_owner = i + 1;
                    front_target = front_partner;
                    note(4430, 90);
                } else if (front_carry == i + 1)
                    done = 1;
            }
        }
        if (done) {
            front_delay = 22;
            front_carry = 0;
            flank[0].speed = flank[1].speed = 0;
            note(5150, 100);
        }
    } else if (front_delay) {
        if (!--front_delay) {
            if (front_wave < front_goal)
                next_wave();
            else {
                front_ready = 1;
                front_target = players[0].x - camera;
                front_partner = 0;
            }
        }
    } else {
        for (i = 0; i < active; i++) {
            d = visitors[i].x - camera - front_target;
            if (!front_pose && d >= -12 && d <= 12) {
#ifdef HAS_REGROUP
                front_ready = 2;
                front_target = 0;
                rounds[0].speed = rounds[1].speed = 0;
                /* Start at the prior visible origins, including stance
                 * reach. Applying the two-hero offset again would swap
                 * sides abruptly as the two paths cross. */
                for (i = 0; i < active; i++)
                    visitors[i].x = telemetry[32+i];
                regroup();
#else
                finish_front();
#endif
                return;
            }
        }
    }
}

static void draw_front(void) {
    u16 i, j, slot, walk, flip;
    s16 x, y;
    FrontGuard *g;
    for (i = 0; i < 2; i++) {
        g = &flank[i];
        slot = i ? 47 : 42;
        if (front_ready || front_delay || g->wait || !g->hp) {
            for (j = slot; j <= slot + 4; j++)
                oamMemory[(j << 2) + 1] = 224;
        } else {
            x = g->x - 16;
            y = g->y - 32;
            flip = visitors[0].x - camera < g->x;
            walk = !g->falls && g->aim > 36 ? (front_time >> 3) & 3 : 0;
            if (g->aim <= 24 || g->aim > 102) {
                big(slot, x, y, 31, g->blink ? 7 : 6, flip);
                cap_row(slot + 1, x, y - 8, 156, 0x3c00, flip);
            } else {
                big(slot, x, y, 17 + walk, g->blink ? 7 : 6, flip);
                cap_row(slot + 1, x, y - 8, 256 + (walk << 4), 0x3c00, flip);
            }
        }
        sprite(53 + i, g->bullet - 4, g->speed ? (g->low ? 175 : 151) : 224, ICON+18, 4, 0);
        sprite(55 + i, rounds[i].x - 4, rounds[i].speed ? rounds[i].y - 4 : 224, ICON+17, 4, 0);
        sprite(58 + i, g->x - 4, !front_ready && !front_delay && g->hp && !g->wait &&
               (g->aim <= 24 || g->blink) ? g->y - 50 : 224, ICON+19, 4, 0);
    }
    sprite(65, front_partner - 4, front_partner ? 143 : 224, ICON + 1, 4, 0);
    big(CIVILIAN, front_partner - 16, front_partner ? FLOOR - 32 : 224,
        front_delay ? 24 : 28, 3, front_dir < 0);
    x = front_target;
    y = 121 + ((front_time >> 3) & 3);
    sprite(60, x - 4, x && !front_delay ? y : 224, ICON+3, 4, x < 128);
    if (front_carry) {
        x = visitors[front_carry-1].x - camera;
        y = visitors[front_carry-1].y20 / 20 - 50;
    } else
        y = front_upper ? 138 : 173;
    sprite(61, x - 4, front_kind == RELAY && !front_ready && !front_delay ? y : 224, ICON, 4, 0);
    for (i = 0; i < 3; i++)
        sprite(62 + i, 15 + 10*i, i < front_lives ? 19 : 224, ICON+16, 4, 0);
    for (i = 0; i < front_goal; i++)
        sprite(75 + i, 183 + 8*i, 19, ICON+1, i+1 < front_wave || front_ready ||
               (front_delay && i+1 == front_wave) ? 4 : 5, 0);
    telemetry[82] = telemetry[83] = telemetry[84] = telemetry[88] = telemetry[95] = telemetry[96] = 0;
}

static void front_hud(void) {
    u16 text, pose = 0;
    if (front_partner) {
        pose = 1;
        if (front_kind == ESCORT && front_owner)
            pose = 2 + ((front_time >> 3) & 7);
    }
    if (pose != front_pose && telemetry[30] < 1024) {
        swap_pose(ct_runner + (pose << 9), ACTORS_ADDR + (448 << 4));
        front_pose = pose;
    }
    if (!front_lives)
        text = 5;
    else if (paused)
        text = 9;
#ifdef HAS_REGROUP
    else if (front_ready == RALLY_END) {
        /* Restore a frame early, before the two street pose transfers. */
        if (front_prompt != 0xffff) {
            dmaCopyVram(ct_labels + street_prompt * 24, HUDMAP_ADDR + 130, 24);
            front_prompt = 0xffff;
        }
        return;
    } else if (front_ready > 1)
        text = 11;
#endif
    else if (front_ready)
        text = 6;
    else if (front_warning)
        text = front_warning;
    else if (front_kind == DEFEND)
        text = 2;
    else if (front_kind == ESCORT)
        text = front_owner ? 4 : 3;
    else
        text = front_upper ? 10 : (front_carry ? 1 : 0);
    if (text != front_prompt) {
        front_prompt = text;
        dmaCopyVram(ct_signals + text * 24, HUDMAP_ADDR + 130, 24);
    }
}
