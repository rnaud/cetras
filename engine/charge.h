/* Three rows of (warning, recovery, reverse, counter). Commit the whole
 * sequence at the bell. Hits cannot change the response mid-telegraph. */
#define CHARGE 3
#define SHELL 0
#define HIGH_PAIR 1
#define LOW_SHOT 2
#define DOUBLE_RUSH 3
#define DOUBLE_DROP 4
static u16 follow, second_rush, recovery, reverse_time, cleared_brush;

/* The cab moves a player with it. Only judge the leading edge once per
 * pass, so landing after a clean jump cannot turn that dodge into a hit. */
static void charge_contact(void) {
    u16 i, bit;
    if (immunity)
        return;
    for (i = 0; i < active; i++) {
        bit = 1u << i;
        if ((cleared_brush & bit) || players[i].x < ARENA + bx + 4)
            continue;
        cleared_brush |= bit;
        if (players[i].y20 > (FLOOR - 17) * 20) {
            hit_in_arena(i);
            return;
        }
    }
}

static void charge_begin(u16 second) {
    u16 row;
    cleared_brush = 0;
    second_rush = second;
    if (!second) {
        attack_phase = life * 100 <= BOSS_HP * 36 ? 2 : (life * 100 <= BOSS_HP * 68);
        row = attack_phase << 2;
        wind = charge_plan[row];
        recovery = charge_plan[row+1];
        reverse_time = charge_plan[row+2];
        follow = charge_plan[row+3];
    } else
        wind = 32;
    boss = BELL;
    clock_b = attack_clock = 0;
}

/* Keep the shared rush path and weak point. A short brake cues
 * the second pass. Only the second pass can call in a marked shell. */
static void charge_step(void) {
    u16 i;
    attack_clock++;
    if (boss == BELL) {
        if (clock_b == 1 || clock_b == wind - 20)
            note(second_rush ? 6300 : 5300, 110);
        if (clock_b == wind) {
            clock_b = 0;
            boss = RUSH;
            costume(1);
            note(355, 105);
        }
    } else if (boss == RUSH && clock_b == BOSS_RUSH) {
        boss = STALL;
        clock_b = 0;
        costume(attack_phase ? 2 : 0);
        note(620, 110);
    } else if (boss == STALL) {
        if (bx < 70)
            bx += 6;
        if (clock_b == (follow >= DOUBLE_RUSH && !second_rush ? 30 : recovery)) {
            boss = BACK;
            clock_b = 0;
            if (follow == HIGH_PAIR || follow == LOW_SHOT)
                note(follow == HIGH_PAIR ? 3620 : 1780, 112);
        }
    } else if (boss == BACK) {
        if (bx < 160)
            bx += 2;
        if (follow >= DOUBLE_RUSH && !second_rush) {
            if (clock_b == 48)
                charge_begin(1);
        } else {
            if ((follow == SHELL || follow == DOUBLE_DROP) && clock_b == 28) {
                target = players[active == 2 && (cycle_b & 1)].x - ARENA;
                drop = 1;
                note(4110, 98);
            } else if (drop && ++drop > 36)
                drop = 0;
            if ((clock_b == 30 && (follow == HIGH_PAIR || follow == LOW_SHOT)) ||
                (clock_b == 48 && follow == HIGH_PAIR)) {
                volley[clock_b == 48] = bx + 4;
                volley_count++;
                note(910, 88);
            }
            if (clock_b == reverse_time) {
                cycle_b++;
                charge_begin(0);
            }
        }
    }
    if (boss == RUSH)
        bx = rush_path[clock_b];
    for (i = 0; i < 2; i++)
        volley[i] = volley[i] > 3 ? volley[i]-3 : 0;
}

static void draw_charge(void) {
    s16 y = FLOOR - (follow == HIGH_PAIR ? 40 : 16);
    u16 i;
    if (!stun && !drop && boss >= BELL && boss <= BACK) {
        if (boss == BELL || boss == RUSH) {
            if (boss == RUSH || clock_b >= wind-20)
                warning = 16;
            else if (second_rush)
                warning = 13;
            else
                warning = component_flash ? 9 : (component_life ? 8 : 1);
        } else if (boss == STALL && follow >= DOUBLE_RUSH && !second_rush)
            warning = 14;
        else if (boss == BACK) {
            if (follow >= DOUBLE_RUSH && !second_rush)
                warning = 13;
            else if (follow == HIGH_PAIR && (clock_b < 48 || volley[1]))
                warning = 11;
            else if (follow == LOW_SHOT && clock_b >= 7 && (clock_b < 30 || volley[0]))
                warning = 12;
            else if ((follow == SHELL || follow == DOUBLE_DROP) && clock_b < 28)
                warning = 15;
        }
    }
    for (i = 0; i < 2; i++)
        sprite(43+i, volley[i]-4, volley[i] ? y : 224, ICON+18, 4, 0);
}
