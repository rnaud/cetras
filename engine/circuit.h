/* Optional four-lamp boards. One fresh Y press operates a grounded switch.
 * Resolve both controllers before testing the result. A shared pad fires once. */
static u16 standing_pad(Actor *p) {
    u16 i, base;
    s16 d;
    if (!p->grounded)
        return 0;
    base = area << 2;
    for (i = 0; i < 4; i++) {
        d = (p->x & 255) - switch_x[i];
        if (d >= -12 && d <= 12 && p->y20 == switch_y[base + i])
            return i + 1;
    }
    return 0;
}

static void operate(u16 pad) {
    lights ^= ct_wiring[(area << 2) + pad - 1];
    if (presses < 65535)
        presses++;
}

static void board_step(void) {
    u16 one, two, first, second;
    s16 left;
    left = area << 8;
    if (camera < left) {
        /* Stream exactly one new column per update. Consume held buttons. */
        camera += 8;
        players[0].held = pad_keys[0];
        players[1].held = pad_keys[1];
        return;
    }
    one = pad_keys[0] & ~players[0].held;
    two = 0;
    move_actor(&players[0], pad_keys[0]);
    standing1 = standing_pad(&players[0]);
    if (active == 2) {
        two = pad_keys[1] & ~players[1].held;
        move_actor(&players[1], pad_keys[1]);
        standing2 = standing_pad(&players[1]);
    }
    if (lights == 15) {
        if (players[0].x >= left + 240 || (active == 2 && players[1].x >= left + 240)) {
            area++;
            lights = lamp_seed[area];
            standing1 = standing2 = 0;
            left += 256;
            spawn(&players[0], left + 40);
            spawn(&players[1], left + 60);
        }
        return;
    }
    if ((one | two) & KEY_X) {
        lights = lamp_seed[area];
        if (resets < 65535)
            resets++;
        note(1100, 78);
        return;
    }
    first = (one & KEY_Y) ? standing1 : 0;
    second = (two & KEY_Y) ? standing2 : 0;
    if (first)
        operate(first);
    if (second && second != first)
        operate(second);
    if (lights == 15) {
        solved++;
        if (solved == PAGE_COUNT) {
            clear = result_dirty = 1;
            grade = presses == CIRCUIT_PAR && !resets ? 3 : 2;
            hud = CLEARMAP_ADDR;
        }
        note(5400, 100);
    } else if (first || second)
        note(1800 + ((first ? first : second) << 9), 84);
}

static void board_draw(void) {
    u16 i, j, linked, on, focus, wire, tile, color;
    s16 x, y, origin;
    origin = (area << 8) - camera;
    focus = 0;
    if (standing1)
        focus = ct_wiring[(area << 2) + standing1 - 1];
    if (standing2)
        focus |= ct_wiring[(area << 2) + standing2 - 1];
    for (i = 0; i < 4; i++) {
        x = origin + switch_x[i];
        on = lights & (1 << i);
        wire = ct_wiring[(area << 2) + i];
        color = (focus & (1 << i)) && (ticks & 8) ? 3 : 2;
        big(10 + i, x - 16, title || clear ? 224 : 70, on ? 27 : 26, color, 0);
        for (j = 0; j < 4; j++) {
            linked = wire & (1 << j);
            tile = linked ? ICON + 1 : ICON;
            sprite(14 + (i << 2) + j, x - 16 + (j << 3), title || clear ? 224 : 104, tile, 4, 0);
        }
        y = marker_y[(area << 2) + i];
        tile = standing1 == i + 1 || standing2 == i + 1 ? ICON + 2 : ICON + 16;
        sprite(30 + i, x - 4, title || clear ? 224 : y, tile, 4, 0);
    }
    sprite(34, 124, paused ? 48 : 224, ICON + 2, 4, 0);
    sprite(35, 238, !clear && lights == 15 ? 144 : 224, ICON + 3, 4, 0);
}
