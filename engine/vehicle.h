/* Open-top street car. Positions use the actor's world units, with a
 * signed sixteenth-pixel remainder for acceleration in either direction.
 * A seat holds a one-based controller number, zero means vacant. */
s16 axle, road20, lift, speed16, fraction;
u16 driver, passenger, hull, heat, hot, drift, crossed, boost, nearby;
u16 locked[2], shown_hull, shown_heat;
#ifdef HAS_CONVOY
u16 second_car, ride_load, current_model;
#endif

#ifdef HAS_FINALE
/* Park before the arena so the car has scrolled off before the machine
 * borrows its graphic cells. Steering remains live for a return trip. */
#define PARK_LIMIT (DISTANCE - 332)
#else
#define PARK_LIMIT (DISTANCE - 32)
#endif

static void brake(void) { speed16 = fraction = drift = crossed = boost = 0; }

static void park(void) {
#ifdef HAS_CONVOY
    if (second_car)
        ride_load = 2;
    second_car = 0;
    current_model = RIDE_KIND;
#endif
    axle = CAR_START;
    road20 = FLOOR * 20;
    lift = driver = passenger = nearby = heat = hot = locked[0] = locked[1] = 0;
#ifdef RIDE_CUE
    axle = hull = 0;
#else
    hull = 8;
#endif
    brake();
}

static void dismount(u16 seat) {
    Actor *p = &players[seat - 1];
    if (driver == seat) {
        driver = passenger;
        if (!driver)
            brake();
    }
    passenger = 0;
    locked[seat - 1] = 1;
    spawn(p, axle);
    p->y20 = road20;
    p->velocity = -JUMP;
    p->pose = 9;
    p->grounded = 0;
    p->held = pad_keys[seat - 1];
    if (immunity < 40)
        immunity = 40;
    note(3072, 74);
}

/* Keep unused seats joinable. A held exit chord must not put the
 * same player straight back into the car on the next landing. */
static void street_actor(u16 seat, Actor *p, u16 pad) {
    s16 old, d;
    u16 fresh;
    if (seat == driver || seat == passenger) {
        fresh = pad & ~p->held;
        if ((fresh & KEY_L) ||
            ((fresh & (KEY_B | KEY_DOWN)) && (pad & (KEY_B | KEY_DOWN)) == (KEY_B | KEY_DOWN)))
            dismount(seat);
        return;
    }
    old = p->y20;
    move_actor(p, pad);
    if (locked[seat - 1]) {
        if (p->grounded && !(pad & KEY_DOWN))
            locked[seat - 1] = 0;
        return;
    }
#ifdef HAS_HOIST
    if (riders & (1 << (seat - 1)))
        return;
#endif
    d = p->x - axle;
    if (d < -24 || d > 24 || !hull || road20 != FLOOR * 20)
        return;
    if (d < 0 && (p->x >> 8) != (axle >> 8) && (gates[p->x >> 8] & collected) != gates[p->x >> 8])
        return;
    if (p->y20 == FLOOR * 20) {
        nearby = 1;
#ifdef HAS_COMBAT_OVERHAUL
        if (!(pad & (KEY_DOWN | KEY_A)))
#else
        if (!(pad & KEY_DOWN))
#endif
            return;
    } else if (driver || old > (FLOOR - 20) * 20 || p->y20 < (FLOOR - 20) * 20)
        return;
    if (driver)
        passenger = seat;
    else {
        driver = seat;
#ifdef HAS_COMBAT_OVERHAUL
#ifdef HAS_CONVOY
        /* Differentiate armor hulls per vehicle model (blind armored car = 16, tram = 14) */
        if (current_model == 4 && hull < 16)
            hull = 16;
        else if (current_model == 1 && hull < 14)
            hull = 14;
#endif
#endif
    }
#ifdef GPANEL_SIZE
    garage_add();
#endif
    p->face = 0;
    note(5220, 84);
}

static void steering(u16 pad, u16 fresh) {
    s16 axis = 0, target, rate;
    u16 opposite;
    if (pad & KEY_LEFT)
        axis--;
    if (pad & KEY_RIGHT)
        axis++;
    opposite = (axis < 0 && speed16 > 0) || (axis > 0 && speed16 < 0);
    if ((fresh & KEY_R) && road20 == FLOOR * 20 && !drift && !boost &&
        (speed16 > 26 || speed16 < -26)) {
        drift = 18;
        note(680, 70);
    }
    if (drift) {
        drift--;
        speed16 += speed16 > 0 ? -1 : 1;
        if (!crossed && opposite) {
            crossed = 1;
            note(4300, 70);
        }
        if (!(pad & KEY_R) || !drift) {
            if (crossed && axis && !opposite) {
                boost = 26;
                note(6010, 78);
            }
            drift = crossed = 0;
        }
    } else {
        if (!axis || opposite)
            boost = 0;
        target = boost ? CAR_BOOST16 : CAR_SPEED16;
#ifdef HAS_COMBAT_OVERHAUL
#ifdef HAS_CONVOY
        if (current_model == 0)
            target += 14;
        else if (current_model == 5)
            target += 10;
        else if (current_model == 2)
            target += 4;
#endif
#endif
        if (axis < 0)
            target = -target;
        if (!axis)
            target = 0;
        rate = boost ? 6 : (axis ? CAR_ACCEL16 : CAR_BRAKE16);
        if (boost)
            boost--;
        if (speed16 < target - rate)
            speed16 += rate;
        else if (speed16 > target + rate)
            speed16 -= rate;
        else
            speed16 = target;
    }
    if ((fresh & KEY_B) && road20 == FLOOR * 20) {
#ifdef HAS_CONVOY
#ifdef HAS_COMBAT_OVERHAUL
        lift = current_model == 3 ? -88 : (current_model == 1 ? -40 : (current_model == 5 ? -68 : (current_model == 0 ? -62 : -CAR_JUMP)));
#else
        lift = current_model == 3 ? -88 : (current_model == 1 ? -40 : -CAR_JUMP);
#endif
#else
        lift = -CAR_JUMP;
#endif
        drift = crossed = 0;
        note(2100, 85);
    }
}

static void ride(u16 seat) {
    Actor *p = &players[seat - 1];
    u16 pad = pad_keys[seat - 1];
    p->x = axle;
    p->y20 = road20;
    p->grounded = road20 == FLOOR * 20;
    p->held = pad;
    p->pose = 17;
    if (pad & (KEY_LEFT | KEY_RIGHT))
        p->face = (pad & KEY_LEFT) != 0;
}

static void drive(void) {
    u16 pad, index;
    s16 delta, previous;
    Actor *walker;
    if (heat) {
        pad = driver ? pad_keys[(passenger ? passenger : driver) - 1] : 0;
        if (hot || !(pad & KEY_Y) || !(ticks & 3)) {
            heat--;
            if (!heat && hot) {
                hot = 0;
                note(5400, 66);
            }
        }
    }
    if (driver) {
        pad = pad_keys[driver - 1];
        steering(pad, pad & ~players[driver - 1].held);
        fraction += speed16;
        delta = fraction < 0 ? -((-fraction) >> 4) : fraction >> 4;
        fraction -= delta * 16;
        previous = axle;
        axle += delta;
#ifdef HAS_WALLS
        if (wall_hp && previous <= wall_x - 68 && axle > wall_x - 68) {
            axle = wall_x - 68;
            brake();
        }
#endif
        index = axle >> 8;
        if ((axle & 255) > 243 && (gates[index] & collected) != gates[index]) {
            axle = (index << 8) + 244;
            blocked = 1;
            /* Leave enough fractional travel to reverse from a standstill. */
            if (speed16 > 0)
                brake();
        }
        if (axle < 32 || axle > PARK_LIMIT) {
            axle = axle < 32 ? 32 : PARK_LIMIT;
            brake();
        }
        if (active == 2 && !passenger) {
            walker = &players[2 - driver];
            /* Stop the separating player without dragging their partner. */
            if (axle > walker->x + 204) {
                if (walker->x < previous - 204)
                    walker->x = previous - 204;
                if (axle > walker->x + 204) {
                    axle = walker->x + 204;
                    brake();
                }
            } else if (axle < walker->x - 204) {
                if (walker->x > previous + 204)
                    walker->x = previous + 204;
                if (axle < walker->x - 204) {
                    axle = walker->x - 204;
                    brake();
                }
            }
        }
    }
    if (lift || road20 < FLOOR * 20) {
#ifdef HAS_CONVOY
        if (current_model == 3 && lift > 12 && driver && (pad_keys[driver - 1] & KEY_B))
            lift = 12;
#endif
        lift += GRAVITY;
        road20 += lift;
        if (road20 >= FLOOR * 20) {
            road20 = FLOOR * 20;
            lift = 0;
            note(575, 60);
        }
    }
    if (driver) {
        ride(driver);
        if (passenger)
            ride(passenger);
    }
}

static u16 can_fire(u16 seat) {
    if (seat != passenger && seat != driver)
        return 1;
#ifdef HAS_COMBAT_OVERHAUL
    if (hot)
        return 0;
    heat += (current_model == 1 || current_model == 4) ? 10 : 12;
#else
    if (hot || (passenger && seat == driver))
        return 0;
    heat += 20;
#endif
    if (heat >= 64) {
        heat = 64;
        hot = 1;
        note(620, 80);
    }
    return 1;
}

static u16 road_prompt(u16 fallback) {
    if (title || clear || blocked || near_door)
        return fallback;
    if (!driver)
        return nearby ? PAGE_COUNT + 2 : fallback;
    if (axle == PARK_LIMIT)
        return PAGE_COUNT + 10;
    if (hot)
        return PAGE_COUNT + 9;
    if (drift)
        return PAGE_COUNT + (crossed ? 7 : 6);
    if (boost)
        return PAGE_COUNT + 8;
    return nearby && !passenger ? PAGE_COUNT + 3 : PAGE_COUNT + 3 + driver;
}

static void commit_meters(void) {
    u16 a = driver ? hull + 1 : 0;
    u16 b = driver ? ((heat + 7) >> 3) + 1 : 0;
    if (shown_hull != a) {
        shown_hull = a;
        dmaCopyVram(ct_hullbar + (a << 5), HUDMAP_ADDR + 144, 32);
    }
    if (shown_heat != b) {
        shown_heat = b;
        dmaCopyVram(ct_heatbar + (b << 5), HUDMAP_ADDR + 176, 32);
    }
}
