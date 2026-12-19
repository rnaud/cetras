/* The officer, throw animation and civilian gift share the street's
 * pause, room and reset lifecycle. Positions stay in world coordinates. */
Shot burst[3], rapid[4];
s16 rapid_rise[4];
u16 rapid_live;

static void reset_specials(void) {
    u16 i;
    for (i = 0; i < GUARDS; i++)
        patrol_hp[i] = patrol_role[i] == 1 ? 3 : 1;
    for (i = 0; i < 3; i++)
        burst[i].speed = 0;
    for (i = 0; i < 4; i++)
        rapid[i].speed = 0;
    thrown = orders = bursts = burst_live = rapid_live = 0;
    throw_owner = throw_tick = arc_phase = arc_tick = pickup = 0;
    ammo[0] = ammo[1] = heavy_fired = heavy_cool = 0;
}

static void toss(u16 k, s16 near) {
    s16 distance = near < 0 ? -near : near;
    arc_vx = distance >> 2;
    if (arc_vx > 40)
        arc_vx = 40;
    arc_x = posts[k] + (patrol_flip[k] ? 6 : -6);
    if (!patrol_flip[k])
        arc_vx = -arc_vx;
    arc_frac = arc_tick = 0;
    arc_y = patrol_floor[k] - 36;
    arc_y20 = arc_y * 20;
    arc_vy = -62;
    arc_phase = 1;
    thrown++;
    note(710, 60);
}

static void arc_step(void) {
    s16 ground, local;
    u16 i, page;
    arc_tick++;
    if (arc_phase <= 2) {
        arc_frac += arc_vx;
        while (arc_frac >= 16) {
            arc_frac -= 16;
            arc_x++;
        }
        while (arc_frac <= -16) {
            arc_frac += 16;
            arc_x--;
        }
        if (arc_x < camera || arc_x > camera + 255) {
            arc_phase = 0;
            return;
        }
        arc_vy += 4;
        ground = FLOOR * 20;
        if (arc_vy > 0) {
            page = (arc_x >> 8) * 6;
            local = arc_x & 255;
            for (i = page; i < page + 6; i += 3)
                if (local >= platforms[i] && local <= platforms[i + 1] &&
                    arc_y20 <= platforms[i + 2])
                    ground = platforms[i + 2];
        }
        arc_y20 += arc_vy;
        arc_y = arc_y20 / 20;
        if (arc_y20 >= ground) {
            arc_y20 = ground;
            arc_y = ground / 20;
            if (arc_phase == 1) {
                arc_vy = -34;
                arc_vx /= 2;
                note(1500, 51);
            }
            arc_phase++;
            arc_tick = 0;
        }
    } else if (arc_phase == 3 && arc_tick > 30) {
        arc_phase = 4;
        arc_tick = 0;
#ifdef HAS_COMBAT_OVERHAUL
        add_shake(6, 2);
        ov_sfx(6, SFX_BOOM, 0x0A00, 120, arc_x - camera);
#endif
        note(280, 120);
    } else if (arc_phase == 4 && arc_tick >= 9)
        arc_phase = 0;
    if (arc_x < camera || arc_x > camera + 255)
        arc_phase = 0;
}

static void issue_order(s16 x) {
    u16 j, k;
    s16 d;
    orders++;
    alarm_patrol(x);
    for (j = 0; j < patrol_used; j++) {
        if (!patrol_slot[j])
            continue;
        k = patrol_slot[j] - 1;
        d = patrol_x[k] - x;
        if (d > -260 && d < 260 && patrol_role[k] != 1 &&
            patrol_time[k] >= WATCH_START && patrol_time[k] < AIM_START &&
            patrol_x[k] == posts[k] && throw_owner != k + 1) {
            patrol_time[k] = AIM_START - 10;
            break;
        }
    }
    note(1320, 68);
}

/* Return true when this role owns the update. The ordinary soldier
 * behavior takes over outside the thrower's range and during recovery. */
static u16 special_actor(u16 k, s16 near) {
    u16 t, i;
    s16 x = patrol_x[k], d;
    t = patrol_time[k];
    if (patrol_role[k] == 1) {
        patrol_flip[k] = near > 0;
        t++;
        if (t == 38)
            issue_order(x);
        if (t == 99 || t == 117 || t == 135) {
            for (i = 0; i < 3; i++)
                if (!burst[i].speed)
                    break;
            if (i != 3) {
                burst[i].x = x;
                burst[i].y = FLOOR - 16;
                burst[i].speed = near > 0 ? 3 : -3;
                bursts++;
                burst_live++;
                note(810, 57);
            }
        }
        patrol_time[k] = t >= 155 ? 0 : t;
        return 1;
    }
    if (throw_owner == k + 1) {
        throw_tick++;
        if (throw_tick == 22)
            toss(k, near);
        if (throw_tick >= 41) {
            throw_owner = throw_tick = 0;
            patrol_time[k] = WATCH_START;
        }
        return 1;
    }
    d = near < 0 ? -near : near;
    if (!throw_owner && !arc_phase && d > 80 && d < 240 &&
        t >= AIM_START - 1 && t < AIM_START) {
        throw_owner = k + 1;
        patrol_flip[k] = near > 0;
        throw_tick = 0;
        note(1140, 55);
        return 1;
    }
    return 0;
}

static void update_gift(void) {
    u16 i;
    s16 d;
    if (++pickup <= 51)
        return;
    /* Salute first, then a short toss and a 900-update pickup window. */
    if (pickup > 951) {
        pickup = 0;
        return;
    }
    pickup_y = HEAVY_Y;
    if (pickup < 80) {
        d = pickup - 52;
        pickup_y = HEAVY_Y - 30 + (d * (d - 19)) / 8;
        if (d < 12)
            return;
    }
    for (i = 0; i < active; i++) {
        d = players[i].x - (HEAVY_AT + 12);
        if (d >= -16 && d <= 16 && players[i].y20 >= (pickup_y - 16) * 20 &&
            players[i].y20 <= (pickup_y + 36) * 20) {
            ammo[i] = 200;
#ifdef HAS_SPREAD
            spread[i] = 0;
#endif
            pickup = 0;
            note(2180, 94);
            return;
        }
    }
}

static void heavy_step(void) {
    u16 i, j;
    Shot *s;
    Actor *p;
#ifdef HAS_COMBAT_OVERHAUL
    for (i = 0; i < active; i++) {
        if (ov_heavy_cool[i])
            ov_heavy_cool[i]--;
        p = &players[i];
        if (ov_heavy_cool[i] || !ammo[i] || !(p->held & KEY_Y) || !can_fire(i + 1))
            continue;
        for (j = 0; j < 4; j++)
            if (!rapid[j].speed)
                break;
        if (j == 4)
            continue;
        s = &rapid[j];
        s->x = p->x;
        s->y = p->y20 / 20 - ((p->grounded && (p->held & KEY_DOWN) && !driver) ? 11 : 18);
        s->speed = p->face ? -8 : 8;
        rapid_rise[j] = (p->held & KEY_UP) ? 4 : ((!p->grounded && (p->held & KEY_DOWN)) ? -4 : 0);
#ifdef HAS_ACTIONS
        p->action_ticks = 10;
        p->angled = rapid_rise[j] > 0;
#endif
        ov_heavy_cool[i] = 5;
        ammo[i]--;
        rapid_live++;
        heavy_fired++;
        ov_sfx(7, SFX_ZAP, 0x1500, 74, p->x - camera);
    }
#else
    if (heavy_cool)
        heavy_cool--;
    if (!heavy_cool)
        for (i = 0; i < active; i++) {
            p = &players[i];
            if (!ammo[i] || !(p->held & KEY_Y))
                continue;
            for (j = 0; j < 4; j++)
                if (!rapid[j].speed)
                    break;
            if (j == 4 || !can_fire(i + 1))
                break;
            s = &rapid[j];
            s->x = p->x;
            s->y = p->y20 / 20 - 18;
            s->speed = p->face ? -8 : 8;
            rapid_rise[j] = p->held & KEY_UP ? 4 : 0;
#ifdef HAS_ACTIONS
            p->action_ticks = 10;
            p->angled = rapid_rise[j];
#endif
            heavy_cool = 5;
            ammo[i]--;
            rapid_live++;
            heavy_fired++;
            note(980, 42);
            break;
        }
#endif
    for (i = 0; i < 4; i++) {
        s = &rapid[i];
        if (!s->speed)
            continue;
        s->x += s->speed;
        s->y -= rapid_rise[i];
        if (s->x < camera || s->x > camera + 255 || s->y < 8)
            s->speed = 0;
        else
            patrol_hit(s);
        if (!s->speed)
            rapid_live--;
    }
}

static void special_step(void) {
    u16 i;
    s16 x;
#ifdef HAS_ROAD
    road_step();
#endif
    if (pickup)
        update_gift();
    if (arc_phase)
        arc_step();
    if (ammo[0] || ammo[1] || rapid_live)
        heavy_step();
    if (burst_live)
        for (i = 0; i < 3; i++) {
            if (!burst[i].speed)
                continue;
            x = burst[i].x + burst[i].speed;
            burst[i].x = x;
            if (x < camera || x > camera + 255) {
                burst[i].speed = 0;
                burst_live--;
            }
        }
}

static u16 special_hit(Actor *p) {
    s16 d;
    u16 i;
#ifdef HAS_SIDECAR
    if (bike_shots && road_contact(p))
        return 1;
#endif
    if (arc_phase == 4 && !arc_tick && p->y20 > (arc_y - 27) * 20 &&
        p->y20 < (arc_y + 27) * 20) {
        d = p->x - arc_x;
        if (d >= -28 && d <= 28)
            return 1;
    }
    if (burst_live && p->y20 > (FLOOR - 16) * 20
#ifdef HAS_COMBAT_OVERHAUL
        && !(p->grounded && (p->held & KEY_DOWN) && !driver)
#endif
    )
        for (i = 0; i < 3; i++) {
            d = p->x - burst[i].x;
            if (burst[i].speed && d >= -6 && d <= 6) {
                burst[i].speed = 0;
                burst_live--;
                return 1;
            }
        }
    return 0;
}

/* OAM 62..70 is exclusively owned by these effects. */
static void draw_specials(void) {
    u16 i, icon;
    s16 x, y;
#ifdef HAS_WALLS
    u16 *out;
#endif
    telemetry[102] = orders;
    telemetry[103] = bursts;
    telemetry[104] = burst_live;
    telemetry[105] = arc_phase;
    telemetry[106] = arc_phase ? arc_x : 0;
    telemetry[107] = arc_phase ? arc_y : 0;
    telemetry[108] = thrown;
    telemetry[109] = pickup;
    telemetry[110] = ammo[0];
    telemetry[111] = ammo[1];
    telemetry[112] = heavy_fired;
#ifdef HAS_WALLS
    oamMemory[249] = oamMemory[253] = oamMemory[257] = oamMemory[261] = oamMemory[265] = 224;
    oamMemory[269] = oamMemory[273] = oamMemory[277] = oamMemory[281] = 224;
#else
    for (i = 62; i < 71; i++)
        oamMemory[(i << 2) + 1] = 224;
#endif
    if (room || title || clear
#ifdef HAS_FINALE
        || boss
#endif
    )
        return;
    if (burst_live)
        for (i = 0; i < 3; i++)
            if (burst[i].speed) {
                x = burst[i].x - camera - 4;
                sprite(62 + i, x, FLOOR - 20, ICON + 18, 4, 0);
            }
    if (arc_phase) {
        icon = arc_phase == 4 ? ICON + 19 : 252;
        x = arc_x - camera - 4;
        /* Both SDKs need the same one-bit flip flag. */
        sprite(65, x, arc_y - 8, icon, arc_phase == 4 ? 4 : 6, (arc_tick >> 2) & 1);
    }
    if (pickup > 51)
        sprite(66, HEAVY_AT + 8 - camera, pickup_y - 10, 253, 6, 0);
    else if (ammo[0] || ammo[1])
        sprite(66, ammo[0] ? 48 : 65, 19, 253, 6, 0);
    if (rapid_live) {
#ifdef HAS_WALLS
        /* Rapid shots already passed the screen test. All four are small.
         * Only clipped left edges need to set a ninth X bit. */
        oamMemory[528] &= ~0x40;
        oamMemory[529] &= ~0x15;
        out = (u16 *)(oamMemory + 67 * 4);
#endif
        for (i = 0; i < 4; i++) {
            if (rapid[i].speed) {
                x = rapid[i].x - camera - 4;
                y = rapid[i].y - 4;
#ifdef HAS_WALLS
                if (x >= 0) {
                    out[0] = (y << 8) | x;
                    out[1] = 0x3800 | (ICON + 17);
                } else
#endif
                    sprite(67 + i, x, y, ICON + 17, 4, 0);
            }
#ifdef HAS_WALLS
            out += 2;
#endif
        }
    }
}
