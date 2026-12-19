/* Visual-only effects. All geometry is relative to existing contact and
 * projectile state. Reuse resident icon tiles, with no extra VRAM uploads. */
static void feedback(void) {
    u16 i, age, shape;
    s16 x, y, dx, dy;
    Shot *s;
    /* Slots 120..125 are small objects even in the 48-row cast. */
    oamMemory[481] = oamMemory[485] = oamMemory[489] = 224;
    oamMemory[493] = oamMemory[497] = oamMemory[501] = 224;
    if (room || title || clear || transition || boss == RETRY)
        return;
#ifdef HAS_COMBAT_OVERHAUL
    /* Keep impact sparks live during busy street battles; cap secondary sparks below! */
    if (!boss && driver && bike_pose)
        return;
#else
    if (!boss && (driver || patrol_used >= 3 || bike_pose || wall_drawn == 2))
        return;
#endif
    for (i = 0; i < active; i++) {
        s = &shots[i];
        if (!s->speed)
            continue;
        x = s->x - camera - 4;
        y = s->y - 4;
        if (s->speed > 0)
            x -= 5;
        else
            x += 5;
        if (!boss && rise[i])
            y += 2;
#ifdef HAS_COMPONENT
        if (boss && rise[i] && s->y > FLOOR - height_b - 42)
            y += 2;
#endif
        /* The front remains tied to collision. The taper always trails
         * the shot, including after the player turns around. */
        sprite(120 + i, x, y, ICON + 17, 5, s->speed < 0);
    }
    if (boss == WRECK && clock_b < 96) {
        /* Four staggered bursts move across the wreck as it breaks up. */
        age = clock_b % 24;
        x = bx + 18 + ((clock_b / 24) << 4);
        y = FLOOR - height_b - 24 - ((clock_b / 24) & 1) * 18;
#ifdef HAS_COMPONENT
    } else if (boss && component_flash) {
        age = (9 - component_flash) * 2;
        x = bx + 12;
        y = FLOOR - height_b - 46;
#endif
    } else if (boss && gleam) {
        age = gleam == 2 ? 1 : 4;
        x = bx + 19;
        y = FLOOR - height_b - 28;
    } else if (!boss && arc_phase == 4) {
        age = arc_tick * 2;
        x = arc_x - camera - 4;
        y = arc_y - 10;
    } else if (!boss && flash) {
        age = 2 * (12 - flash);
        x = impact - camera - 4;
        y = impact_y - 23;
    } else
        return;
    if (x < -16 || x > 267 || y < 32)
        return;
    dx = 3 + age;
    dy = 2 + age - (age * age >> 5);
    shape = age < 10 ? ICON + 19 : ICON + 1;
    sprite(122, x - dx, y - dy, shape, 4, 1);
    sprite(123, x + dx, y - dy, shape, 4, 0);
#ifdef HAS_COMBAT_OVERHAUL
    if (age < 18 && (boss || patrol_used < 3)) {
#else
    if (age < 18) {
#endif
        sprite(124, x - (dx >> 1), y - dy - 8, ICON + 19, 5, 0);
        sprite(125, x + (dx >> 1), y + (age >> 1), ICON + 19, 5, 1);
    }
}
