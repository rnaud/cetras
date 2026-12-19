/* Cycle rows are [next HP threshold, length, five (action, period) pairs].
 * A stage uses either these rows or a charge pattern, never both. */
#define SEQ_RAM 0
#define SEQ_BURST 1
#define SEQ_SHELL 2
#define SEQ_TROOPS 3
#define SEQ_PUSH 4
#define SEQ_STOMP 5
#define SEQ_PULSE 6
#define SEQ_VENT 7
static u16 seq_action, seq_index, seq_period, seq_pass;
static const u16 seq_slots[] = {43, 44, 45, 46, 48, 49};

/* HP changes take effect at a move boundary. A broken component cancels
 * the current move and restarts its entire warning after the stun. */
static void sequence_begin(void) {
    u16 row = attack_phase * 12;
    clear_attack();
    height_b = seq_pass = 0;
    while (charge_plan[row] && life <= charge_plan[row]) {
        row += 12;
        attack_phase++;
        seq_index = 0;
    }
    if (seq_index >= charge_plan[row+1])
        seq_index = 0;
    row += 2 + (seq_index << 1);
    seq_action = charge_plan[row];
    seq_period = charge_plan[row+1];
    if (seq_action == SEQ_RAM)
        wind = 45;
    else if (seq_action == SEQ_PUSH)
        wind = 38;
    else if (seq_action == SEQ_STOMP)
        wind = 50;
    else if (seq_action == SEQ_PULSE || seq_action == SEQ_VENT)
        wind = 46;
    else if (seq_action == SEQ_TROOPS)
        wind = 10;
    else if (seq_action == SEQ_SHELL && FIGHT == RAILCAR)
        wind = 32;
    else
        wind = 24;
    boss = BELL;
    clock_b = attack_clock = 0;
    costume(attack_phase ? 2 : 0);
    note(seq_action == SEQ_RAM ? 5300 : 3680, 105);
}

static void sequence_fire(u16 index) {
    volley[index] = bx + 4;
    volley_count++;
    note(seq_action == SEQ_STOMP ? 340 : 1010, 104);
}

static void sequence_step(void) {
    u16 t, i;
    s16 goal = 150;
    if (attack_clock == seq_period) {
        seq_index++;
        cycle_b++;
        sequence_begin();
    }
    t = ++attack_clock;
    if (seq_action == SEQ_RAM) {
        if (t == 28)
            note(5300, 110);
        if (t == 45)
            note(355, 112);
        if (t >= 45 && t < 78) {
            boss = RUSH;
            if (bx > 84)
                bx -= 2;
        } else if (t >= 78 && t <= 125) {
            if (t == 78)
                note(620, 110);
            boss = STALL;
        } else if (t > 125) {
            boss = BACK;
            if (bx < 160)
                bx += 2;
        }
        return;
    }
    if (FIGHT == TANK)
        goal = 148 - attack_phase * 17;
    if (FIGHT == WALKER)
        goal = 152 - attack_phase * 13;
    if (seq_action == SEQ_PUSH) {
        if (t >= 38 && t <= 82) {
            boss = RUSH;
            if (t == 38)
                note(355, 112);
            if (bx > goal - 15)
                bx--;
        } else if (t > 82)
            boss = STALL;
        return;
    }
    if (!(ticks & 1)) {
        if (bx < goal)
            bx++;
        if (bx > goal)
            bx--;
    }
    if (t == wind) {
        boss = RUSH;
        costume(1);
    }
    if (seq_action == SEQ_TROOPS) {
        if (t == 10 || t == 162) {
            trooper_age = 0;
            trooper_x = t == 10 ? 100 : 88;
            trooper_y = 84;
            note(2420, 90);
        }
        reinforce();
        if (t == 273)
            boss = STALL;
        return;
    }
    if (seq_action == SEQ_BURST) {
        if (t >= 24 && t <= 64 && !(t & 7))
            sequence_fire((t - 24) >> 3);
        if (t == 81)
            boss = STALL;
    } else if (seq_action == SEQ_STOMP) {
        if (t < 44)
            height_b = t < 34 ? t >> 1 : 17;
        else if (t < 50)
            height_b = (50-t) * 3;
        else if (t == 50) {
            height_b = 0;
            sequence_fire(0);
        }
    } else if (seq_action == SEQ_PULSE) {
        if (t == 46 || t == 61 || t == 76 || t == 91)
            sequence_fire(t == 46 ? 0 : (t == 61 ? 1 : (t == 76 ? 2 : 3)));
#ifdef HAS_COMBAT_OVERHAUL
    } else if (seq_action == SEQ_VENT) {
        /* Distinct steam-vent 3-wave horizontal sweep instead of cloning SEQ_SHELL */
        if (t == 46 || t == 58 || t == 70)
            sequence_fire(t == 46 ? 0 : (t == 58 ? 1 : 2));
#endif
    } else if (t == wind) {
        boss = BACK;
        target = players[active == 2 && (cycle_b & 1)].x - ARENA;
        drop = 1;
        note(440, 116);
    } else if (drop && ++drop > 36)
        drop = 0;
    if ((t == 108 && seq_action >= SEQ_STOMP) || (seq_action == SEQ_SHELL && t == wind+36))
        boss = STALL;
    if (boss == STALL && skin == 1) {
        costume(attack_phase ? 2 : 0);
        note(620, 88);
    }
    for (i = 0; i < 6; i++) {
        if (volley[i])
            volley[i] = volley[i] > 3 ? volley[i] - 3 : 0;
    }
}

/* Ram damage is confined to forward motion. The warning and shot use
 * the same lane. A shared guard protects both characters. */
static void sequence_contact(void) {
    u16 i, j, bit;
    s16 x, dx;
    Actor *p;
    if (immunity || stun || boss >= WRECK)
        return;
    for (i = 0; i < active; i++) {
        p = &players[i];
        x = p->x - ARENA;
        if (seq_action == SEQ_RAM || seq_action == SEQ_PUSH) {
            bit = 1u << i;
            if (boss == RUSH && !(seq_pass & bit) && x >= bx - 5) {
                seq_pass |= bit;
                if (p->y20 > (FLOOR-17)*20)
                    hit_in_arena(i);
            }
            continue;
        }
        if (seq_action == SEQ_STOMP) {
            if (p->y20 <= (FLOOR-12)*20)
                continue;
        } else if ((p->grounded && (p->held & KEY_DOWN)) || p->y20 <= (FLOOR-36)*20)
            continue;
        for (j = 0; j < 6; j++) {
            if (!volley[j])
                continue;
            dx = x - volley[j];
            if (dx >= -7 && dx <= 7) {
                volley[j] = 0;
                hit_in_arena(i);
                return;
            }
        }
    }
}

static void draw_sequence(void) {
    u16 i;
    s16 y = FLOOR - (seq_action == SEQ_STOMP ? 12 : 40);
    if (seq_action == SEQ_TROOPS && boss >= BELL && boss <= BACK) {
        draw_assault();
        warning = stun ? 10 : (sentry_shot || (trooper_y && trooper_age >= 70 && trooper_age < 90) ?
                               11 : (boss == STALL ? 3 : 16));
        return;
    }
    /* Slots 47..51 were used by the troop and cap. */
    for (i = 47; i <= 51; i++)
        oamMemory[(i << 2) + 1] = 224;
    for (i = 0; i < 6; i++)
        sprite(seq_slots[i], volley[i]-4, volley[i] ? y : 224, ICON+18, 4, 0);
    if (boss < BELL || boss > BACK || stun || drop)
        return;
    /* A late hit can clear the last bolt while an earlier one is still live. */
    if (boss == STALL && (seq_action == SEQ_PULSE || seq_action == SEQ_BURST)) {
        for (i = 0; i < 6; i++) {
            if (volley[i]) {
                warning = 11;
                return;
            }
        }
    }
    if (boss == STALL)
        warning = 3;
    else if (boss == BACK)
        warning = seq_action == SEQ_VENT ? 1 : 4;
    else if (seq_action == SEQ_RAM || seq_action == SEQ_PUSH)
        warning = seq_action == SEQ_RAM ? 14 : 13;
    else if (seq_action == SEQ_STOMP)
        warning = 12;
    else if (seq_action == SEQ_BURST || seq_action == SEQ_PULSE)
        warning = 11;
    else
        warning = 15;
}
