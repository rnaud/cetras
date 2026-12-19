/* Optional street arrivals and the next civilian reward. Positions are
 * world pixels. The sprite cache is independent of the persistent actors. */
#ifdef HAS_SIDECAR
u16 bike_hp, bike_t, bike_cd, bike_face, bike_fired, bike_shots, bike_left, bike_flash;
u16 bike_beat, bike_frac, bike_dirty, bike_bank, bike_part, bike_loading, bike_pose;
u16 bike_restore, bike_target, bike_hidden;
s16 bike_x;
Shot bike_burst[4];
#ifdef BIKE_MORE
u16 bike_index;
s16 bike_cue;
#else
#define bike_cue BIKE_CUE
#endif

/* Poses 1..4 are base, drive, action and wreck. Slots 4..7 store two
 * bodies. Four 32x8 rows in slot 3 hold the tops. Only write the hidden
 * half until all six transfers have finished. Keep the dirty flag across
 * resets, so even a partial upload gets restored before the scaffold. */
static void plan_bike(u16 wanted) {
    telemetry[121] = 0;
    if (!wanted) {
        if (!bike_dirty)
            return;
        if (!bike_restore) {
            bike_restore = 1;
            bike_part = bike_pose = bike_loading = 0;
        }
    } else {
        if (bike_restore) {
            bike_restore = 0;
            bike_part = 0;
        }
        if (!bike_loading || (wanted == 4 && bike_loading != 4)) {
            if (wanted == bike_pose)
                return;
            bike_loading = wanted;
            bike_target = bike_bank ^ 1;
            bike_part = 0;
        }
    }
    if (telemetry[30] >= 1024 || blanked || transition)
        return;
    telemetry[121] = bike_part >= (bike_restore ? 8 : 4) ? 128 : 256;
}

static void commit_bike(void) {
    u16 dest, offset;
    if (bike_restore) {
        if (bike_part < 8)
            dest = 64 + (bike_part << 3);
        else
            dest = 12 + ((bike_part - 8) << 4);
        dmaCopyVram(ct_actors + (dest << 5), ACTORS_ADDR + (dest << 4), telemetry[121]);
        if (++bike_part == 12)
            bike_restore = bike_dirty = bike_part = 0;
        return;
    }
    bike_dirty = 1;
    offset = ((bike_loading - 1) << 10) + ((bike_loading - 1) << 8);
#ifdef HAS_CONVOY
    if (truck_stop[bike_index])
        offset += 5120;
#endif
    if (bike_part < 4) {
        dest = 64 + (bike_target << 3) + (bike_part << 4);
        offset += bike_part << 8;
    } else {
        dest = 12 + (bike_target << 5) + ((bike_part - 4) << 4);
        offset += 1024 + ((bike_part - 4) << 7);
    }
    dmaCopyVram(ct_bike + offset, ACTORS_ADDR + (dest << 4), telemetry[121]);
    if (++bike_part == 6) {
        bike_pose = bike_loading;
        bike_bank = bike_target;
        bike_loading = bike_part = 0;
    }
}

static u16 bike_hit(Shot *s, u16 damage) {
    s16 d;
    if (!bike_hp || bike_x < camera - 24 || bike_x > camera + 279 || !bike_pose)
        return 0;
    d = s->x - bike_x;
    if (d < -25 || d > 25 || s->y < FLOOR - 33 || s->y > FLOOR)
        return 0;
    impact = s->x;
    impact_y = FLOOR;
    flash = 6;
    s->speed = 0;
    bike_flash = 4;
    if (bike_hp > damage) {
        bike_hp -= damage;
#ifdef HAS_COMBAT_OVERHAUL
        ov_sfx(7, SFX_CLANG, 0x1300, 82, bike_x - camera);
#endif
        note(1180, 75);
    } else {
        bike_phase = 3;
        bike_hp = bike_t = bike_left = bike_cd = 0;
        defeated++;
#ifdef HAS_COMBAT_OVERHAUL
        add_shake(10, 3);
        add_hitstop(2);
        ov_sfx(6, SFX_BOOM, 0x0900, 124, bike_x - camera);
#endif
        note(240, 125);
    }
    return 1;
}

static void bike_step(void) {
    u16 i;
    s16 tx, d, other;
    Shot *s;
    if (!bike_phase) {
        if (camera < bike_cue)
            return;
        bike_phase = 1;
        bike_hp = 12;
        bike_cd = 70;
        bike_x = camera + 326;
#ifdef HAS_CONVOY
        if (truck_stop[bike_index]) {
            bike_hp = 30;
            bike_x = truck_stop[bike_index] + 210;
            bike_t = 0;
        }
#endif
        note(385, 86);
    }
    if (bike_flash)
        bike_flash--;
    if (bike_shots)
        for (i = 0; i < 4; i++) {
            s = &bike_burst[i];
            if (s->speed) {
                s->x += s->speed;
                if (s->x < camera || s->x > camera + 255) {
                    s->speed = 0;
                    bike_shots--;
                }
            }
        }
    if (bike_phase == 3) {
        if (bike_t < 201)
            bike_t++;
        else if (bike_x + 80 < camera)
            bike_phase = 4;
        return;
    }
    if (bike_phase == 4 || camera < bike_cue - 64)
        return;
    bike_t++;
#ifdef HAS_CONVOY
    if (truck_stop[bike_index]) {
        /* 210 px in 132 updates. Destruction freezes the arrival mask. */
        if (bike_t <= 132) {
            bike_x -= 1;
            bike_frac += 78;
            if (bike_frac >= 132) {
                bike_frac -= 132;
                bike_x--;
            }
        }
        if (bike_t >= 132)
            bike_phase = 2;
        if (bike_t == 152 || bike_t == 192 || bike_t == 232) {
            i = (bike_index << 2) + (bike_t == 152 ? 1 : (bike_t == 192 ? 2 : 3));
            arrived[i] = 1;
            note(460, 72);
        }
        if (bike_t >= 232) {
            bike_t = 232;
            if (bike_x + 80 < camera) {
                bike_phase = 4;
                bike_hp = 0;
            }
        }
        return;
    }
#endif
    /* Let the rider leave through the right edge on a retreat before
     * handing the five cells back to the scaffold. */
    tx = camera + 192;
    if (tx < bike_cue + 224)
        tx = bike_cue + 224;
    if (bike_x > tx + 2) {
        bike_phase = 1;
        bike_x -= 2;
        if (++bike_frac == 5) {
            bike_frac = 0;
            bike_x--;
        }
        if (!(bike_t & 15))
            note(410, 46);
    } else {
        bike_phase = 2;
        if (bike_x < camera + 128)
            bike_x = camera + 128;
        if (!(bike_t & 1))
            bike_x += (bike_t & 64) ? 1 : -1;
        if (bike_x > tx)
            bike_x = tx;
        if (bike_x < bike_cue + 224)
            bike_x = bike_cue + 224;
        d = players[0].x - bike_x;
        if (active == 2) {
            other = players[1].x - bike_x;
            if ((other < 0 ? -other : other) < (d < 0 ? -d : d))
                d = other;
        }
        if (d < -16 || d > 16)
            bike_face = d > 0;
    }
    if (++bike_beat == 7)
        bike_beat = 0;
    if (bike_cd) {
        bike_cd--;
        if (bike_cd == 30)
            note(1680, 60);
    } else {
        bike_left = 4;
        bike_cd = 150;
    }
    if (bike_left && !bike_beat && bike_x < camera + 256) {
        for (i = 0; i < 4; i++)
            if (!bike_burst[i].speed) {
                bike_burst[i].x = bike_x + (bike_face ? 17 : -17);
                bike_burst[i].y = FLOOR - 18;
                bike_burst[i].speed = bike_face ? 3 : -3;
                bike_left--;
                bike_shots++;
                bike_fired++;
                note(720, 68);
                break;
            }
    }
}

static u16 road_contact(Actor *p) {
    u16 i;
    s16 d;
    if (p->y20 <= (FLOOR - 18) * 20)
        return 0;
#ifdef HAS_COMBAT_OVERHAUL
    if (p->grounded && (p->held & KEY_DOWN) && !driver)
        return 0;
#endif
    for (i = 0; i < 4; i++) {
        d = p->x - bike_burst[i].x;
        if (bike_burst[i].speed && d >= -6 && d <= 6) {
            bike_burst[i].speed = 0;
            bike_shots--;
            return 1;
        }
    }
    return 0;
}
#endif

#ifdef HAS_SPREAD
u16 pellet_time, spread_cool;
s16 gift_y, spread_x, spread_y, spread_dx, spread_dy;
u16 fan_mask, fan_step;
s16 fan_top;
Shot ray;

static void toss_reward(void) {
    u16 i;
    s16 d;
    if (++gift <= 51)
        return;
    if (gift > 951) {
        gift = 0;
        return;
    }
    gift_y = SPREAD_Y;
    if (gift < 80) {
        d = gift - 52;
        gift_y = SPREAD_Y - 30 + (d * (d - 19)) / 8;
        if (d < 12)
            return;
    }
    for (i = 0; i < active; i++) {
        d = players[i].x - (SPREAD_AT + 12);
        if (d >= -16 && d <= 16 && players[i].y20 >= (gift_y - 16) * 20 &&
            players[i].y20 <= (gift_y + 36) * 20) {
            spread[i] = 30;
            ammo[i] = 0;
            gift = 0;
            note(2380, 94);
            return;
        }
    }
}

static void spread_step(void) {
    u16 i, near_post, bit;
#ifdef HAS_WALLS
    u16 near_wall, damage;
#endif
    s16 y, dy, d;
    Actor *p;
    if (spread_cool)
        spread_cool--;
    if (!spread_cool)
        for (i = 0; i < active; i++) {
#ifdef HAS_COMBAT_OVERHAUL
            u16 idx = (i + ov_spread_turn) % active;
            p = &players[idx];
            if (!spread[idx] || !(p->held & KEY_Y) || !can_fire(idx + 1))
                continue;
            ov_spread_turn ^= 1;
            spread_x = p->x;
            spread_y = p->y20 / 20 - ((p->grounded && (p->held & KEY_DOWN) && !driver) ? 11 : 18);
            spread_dx = p->face ? -7 : 7;
            spread_dy = p->held & KEY_UP ? -4 : 0;
#ifdef HAS_ACTIONS
            p->action_ticks = 10;
            p->angled = spread_dy != 0;
#endif
            spread[idx]--;
            spread_fired++;
            spread_cool = 16;
            pellet_time = 0;
            pellets = 7;
            fan_mask = 127;
            add_shake(3, 1);
            ov_sfx(6, SFX_BOOM, 0x1100, 108, spread_x - camera);
            break;
#else
            p = &players[i];
            if (!spread[i] || !(p->held & KEY_Y) || !can_fire(i + 1))
                continue;
            spread_x = p->x;
            spread_y = p->y20 / 20 - 18;
            spread_dx = p->face ? -7 : 7;
            spread_dy = p->held & KEY_UP ? -4 : 0;
#ifdef HAS_ACTIONS
            p->action_ticks = 10;
            p->angled = spread_dy != 0;
#endif
            spread[i]--;
            spread_fired++;
            spread_cool = 24;
            pellet_time = 0;
            pellets = 7;
            fan_mask = 127;
            note(360, 104);
            break;
#endif
        }
    if (!pellets)
        return;
    spread_x += spread_dx;
    if (++pellet_time > 13 || spread_x < camera || spread_x > camera + 255) {
        pellets = 0;
        return;
    }
    spread_y += spread_dy;
    dy = ((pellet_time * 5) + 4) >> 3;
    fan_top = y = spread_y - 3 * dy;
    fan_step = dy << 8;
    /* The entire fan is one column. Do the horizontal tests once. */
    near_post = 0;
#ifdef HAS_SIDECAR
    if (bike_hp && spread_x >= bike_x - 25 && spread_x <= bike_x + 25)
        near_post = 1;
#endif
    for (i = 0; i < patrol_used; i++)
        if (patrol_slot[i]) {
            d = spread_x - patrol_x[patrol_slot[i] - 1];
            if (d >= -9 && d <= 9) {
                near_post = 1;
                break;
            }
        }
#ifdef HAS_WALLS
    damage = 0;
    near_wall = wall_hp && spread_x >= wall_x - 26 && spread_x <= wall_x + 28 &&
                wall_x <= camera + 255 && wall_ready;
#endif
    if (!near_post && y >= 8 && spread_y + 3 * dy <= FLOOR
#ifdef HAS_WALLS
        && !near_wall
#endif
    )
        return;
#if defined(PV) && defined(HAS_CONVOY)
    /* The comparison compiler spills every argument of damage_post.
     * The rider is always first in this lane. Consume only the contacts
     * needed to defeat it, then pass the remainder through as usual. */
    if (near_post && !near_wall && bike_hp && bike_pose &&
        bike_x >= camera - 24 && bike_x <= camera + 279 &&
        spread_x >= bike_x - 25 && spread_x <= bike_x + 25) {
        d = y;
        for (bit = 1; bit < 128 && damage < bike_hp; bit <<= 1, d += dy) {
            if ((fan_mask & bit) && d >= FLOOR - 33 && d <= FLOOR) {
                fan_mask ^= bit;
                pellets--;
                damage += 2;
            }
        }
        if (damage) {
            ray.x = spread_x;
            ray.y = FLOOR - 18;
            bike_hit(&ray, damage);
            damage = 0;
            if (!pellets)
                return;
        }
    }
#endif
    for (bit = 1; bit < 128; bit <<= 1, y += dy) {
        if (!(fan_mask & bit))
            continue;
        if (y >= 8 && y <= FLOOR) {
#ifdef HAS_WALLS
            if (near_wall && damage < wall_hp && y >= FLOOR - 42 && y <= FLOOR - 2)
                damage += 2;
            else
#endif
            {
                if (!near_post)
                    continue;
                ray.x = spread_x;
                ray.y = y;
                ray.speed = spread_dx;
                damage_post(&ray, 2);
                if (ray.speed)
                    continue;
            }
        }
        fan_mask ^= bit;
        pellets--;
    }
#ifdef HAS_WALLS
    if (damage)
        wall_damage(spread_x, damage);
#endif
}
#endif

static void reset_road(void) {
#ifdef HAS_SIDECAR
    u16 i;
    for (i = 0; i < 4; i++)
        bike_burst[i].speed = 0;
    bike_hp = bike_face = bike_cd = bike_t = bike_flash = bike_left = 0;
    bike_fired = bike_shots = bike_beat = bike_frac = 0;
    bike_x = 0;
#ifdef BIKE_MORE
#ifdef HAS_CONVOY
    for (i = 0; i < 20; i++)
        arrived[i] = 0;
#endif
    bike_index = 0;
    bike_cue = BIKE_CUE;
#endif
#endif
#ifdef HAS_SPREAD
    spread_cool = 0;
#endif
    bike_phase = gift = spread[0] = spread[1] = spread_fired = pellets = 0;
}

static void road_step(void) {
#ifdef HAS_SIDECAR
#ifdef BIKE_MORE
#ifdef HAS_CONVOY
    /* Release the shared vehicle cache when the next cue is due. */
    if (bike_index < BIKE_MORE && camera >= bike_cues[bike_index] - 64 &&
        (bike_phase == 3 || (!truck_stop[bike_index] && bike_phase == 2))) {
        bike_phase = 4;
        bike_hp = 0;
    }
#endif
    /* One active vehicle. Reuse the cache only after the prior wreck has
     * left the screen. Retain the cue across retreats and the fired count. */
    if (bike_phase == 4 && bike_index < BIKE_MORE &&
        camera >= bike_cues[bike_index] - 64) {
        bike_cue = bike_cues[bike_index++];
#ifdef HAS_CONVOY
        bike_pose = bike_part = bike_loading = 0;
#endif
        bike_phase = bike_face = bike_t = bike_flash = bike_beat = bike_frac = 0;
        bike_x = 0;
    }
#endif
    if (bike_phase != 4 && (bike_phase || camera >= bike_cue))
        bike_step();
#endif
#ifdef HAS_SPREAD
    if (gift)
        toss_reward();
    if (spread[0] || spread[1] || pellets || spread_cool)
        spread_step();
#endif
}

#ifdef HAS_SIDECAR
#ifdef HAS_TRAFFIC_LAYER
#include <snes/hdma.h>
/* Use channel 6. OpenSNES reserves 7 for NMI. Mode 3 writes BG2HOFS
 * twice then BG2VOFS twice. Only edit the live WRAM table in VBlank.
 * The four records select panorama, street, traffic, then street again. */
static u8 road_scroll[21];
static u16 traffic_x, traffic_y, traffic_row, traffic_flash, shown_flash;
#ifdef HAS_ASSAULT
/* HDMA mode 1 pairs $2131 (BG1+BG2 colour math) with $2132 (fixed
 * colour). Keep the HUD and all sprites out of the submerged region.
 * The first 96 lines and the variable shore are separate short runs. */
static u8 tide_table[19];
static void tide_commit(void) {
    if (!depth || title || clear || load_phase || room) {
        if (tide_table[0]) {
            tide_table[0] = 0;
            REG_CGADSUB = 0;
            REG_COLDATA = 0xe0;
        }
        return;
    }
    tide_table[0] = 96;
    tide_table[3] = FLOOR - 96 - depth;
    tide_table[11] = (ticks & 8) ? 0xc7 : 0xca;
    tide_table[14] = (ticks & 8) ? 0xcc : 0xc9;
}
#endif

static void traffic_init(void) {
    road_scroll[0] = 96;
    road_scroll[13] = road_scroll[14] = 255;
    road_scroll[3] = road_scroll[4] = 255;
    road_scroll[5] = 56;
    road_scroll[8] = road_scroll[9] = 255;
    road_scroll[10] = 40;
    road_scroll[15] = 1;
    road_scroll[18] = road_scroll[19] = 255;
    hdmaSetup(6, 3, 0x0f, road_scroll);
    hdmaEnable(6);
#ifdef HAS_ASSAULT
    tide_table[2] = tide_table[5] = 0xe0;
    tide_table[6] = 2;
    tide_table[7] = tide_table[10] = tide_table[13] = tide_table[16] = 3;
    tide_table[8] = 0xd4;
    tide_table[9] = 4;
    tide_table[12] = 6;
    tide_table[15] = 1;
    tide_table[17] = 0xc6;
    hdmaSetup(5, 1, 0x31, tide_table);
    hdmaEnable(5);
#endif
}

static void traffic_commit(void) {
#ifdef HAS_ASSAULT
    tide_commit();
#endif
#ifdef SIGNALS_SIZE
    if (front_kind) {
        /* Keep the sky cutoff active. Without HDMA, horizontal scroll
         * exposes the off-screen traffic patterns at the right edge. */
        traffic_y = FLOOR - 39;
        traffic_row = 0xffff;
        traffic_flash = traffic_x = 0;
    }
#endif
    if (room || transition > 1 || (load_phase && load_phase <= LOAD_PARTS + 2)) {
        road_scroll[0] = 0;
        shown_flash = 0;
        return;
    }
    road_scroll[0] = 96;
    road_scroll[1] = horizon;
    road_scroll[2] = horizon >> 8;
    road_scroll[5] = traffic_y - 96;
    road_scroll[11] = traffic_x;
    road_scroll[12] = traffic_x >> 8;
    road_scroll[13] = traffic_row;
    road_scroll[14] = traffic_row >> 8;
    if (traffic_flash != shown_flash) {
        shown_flash = traffic_flash;
        if (traffic_flash)
            dmaCopyCGram(ct_trafficflash, 0, 32);
        else
            dmaCopyCGram(ct_colors, 0, 32);
    }
}

static void draw_bike(void) {
    /* The right map starts at 256 and the vehicle extends 32px either
     * side of the axle. Neither clipped edge can wrap into another copy. */
    traffic_x = 288 + camera - bike_x;
    traffic_y = FLOOR - 39;
    if (bike_pose != 4)
        traffic_y += (bike_t >> 2) & 1;
    /* The hardware counts the first visible row as scanline one. */
    traffic_row = 95 + (bike_bank ? 80 : 0) + (bike_face ? 40 : 0) - traffic_y;
    traffic_flash = bike_flash & 2;
    telemetry[120] = bike_pose;
    if (bike_cd && bike_cd <= 30 && (bike_cd & 4))
        sprite(85, bike_x - camera + (bike_face ? 13 : -21), FLOOR - 22, ICON + 19, 4, 0);
}
#else
static void draw_bike(void) {
    u16 part, tile, pal, shift;
    s16 x, y;
    x = bike_x - camera - 32;
    y = FLOOR - 39 + ((bike_t >> 2) & 1);
    if (bike_pose == 4)
        y = FLOOR - 39;
    pal = bike_flash & 2 ? 7 : 5;
    shift = bike_face ? 1 : 0;
    part = 4 + (bike_bank << 1);
    big(71, x, y + 8, part + shift, pal, bike_face);
    big(72, x + 32, y + 8, part + 1 - shift, pal, bike_face);
    tile = 12 + (bike_bank << 5);
    cap_row(73, x, y, tile + (shift << 4), 0x3000 | (pal << 9), bike_face);
    cap_row(77, x + 32, y, tile + ((1 - shift) << 4), 0x3000 | (pal << 9), bike_face);
    telemetry[120] = bike_pose;
    if (bike_cd && bike_cd <= 30 && (bike_cd & 4))
        sprite(85, x + (bike_face ? 45 : 11), FLOOR - 22, ICON + 19, 4, 0);
}
#endif
#endif

#ifdef HAS_SPREAD
/* All seven objects share one clipped column. Set their X high bits
 * together, preserving the neighboring reward and HUD entries. */
static void draw_pellets(void) {
    s16 x;
    u16 *out, xy, bit;
    x = spread_x - camera - 4;
    out = (u16 *)(oamMemory + (87 << 2));
    oamMemory[512 + 21] &= ~0x40;
    oamMemory[512 + 22] = 0;
    oamMemory[512 + 23] &= ~5;
    if (x < 0) {
        oamMemory[512 + 21] |= 0x40;
        oamMemory[512 + 22] = 0x55;
        oamMemory[512 + 23] |= 5;
    }
    xy = ((u16)(fan_top - 4) << 8) | (x & 255);
    /* Preserve the seven logical contacts. When all seven overlap at
     * one-pixel spacing, tile 255 contains the last five in OAM order. */
    if (fan_step == 256 && fan_mask == 127) {
        out[0] = xy;
        out[1] = 0x3800 | (ICON + 17);
        out[2] = xy + 256;
        out[3] = out[1];
        out[4] = xy + 1024;
        out[5] = 0x3800 | 255;
        return;
    }
    for (bit = 1; bit < 128; bit <<= 1) {
        if (fan_mask & bit) {
            out[0] = xy;
            out[1] = 0x3800 | (ICON + 17);
        }
        xy += fan_step;
        out += 2;
    }
}
#endif

static void draw_road(void) {
    u16 i, visible;
#ifdef HAS_SIDECAR
    u16 wanted;
#endif
    visible = !room && !clear && !title;
#ifdef HAS_FINALE
    if (boss)
        visible = 0;
#endif
    telemetry[113] = bike_phase;
#ifdef HAS_SIDECAR
    telemetry[114] = bike_x;
    telemetry[115] = bike_hp;
    telemetry[116] = bike_cd <= 30 ? bike_cd : 0;
    telemetry[117] = bike_fired;
    telemetry[118] = bike_shots;
    telemetry[119] = bike_face;
    telemetry[120] = 0;
    telemetry[122] = bike_pose;
    wanted = 0;
    if (bike_phase != 4 && !title && camera >= bike_cue - 64) {
        if (bike_phase == 3)
            wanted = 4;
        else if (bike_left)
            wanted = 3;
        else
            wanted = 1 + ((bike_t >> 3) & 1);
    }
    if ((wanted && (wanted != bike_pose || bike_loading)) || (!wanted && bike_dirty))
        plan_bike(wanted);
    else
        telemetry[121] = 0;
#endif
    telemetry[123] = gift;
    telemetry[124] = spread[0];
    telemetry[125] = spread[1];
    telemetry[126] = spread_fired;
    telemetry[127] = pellets;
#ifdef HAS_SIDECAR
#ifdef HAS_TRAFFIC_LAYER
    traffic_y = FLOOR - 39;
    traffic_row = 0xffff;
    traffic_flash = traffic_x = 0;
#endif
    if (!bike_hidden) {
#ifdef HAS_TRAFFIC_LAYER
        for (i = 81; i < 86; i++)
#else
        for (i = 71; i < 86; i++)
#endif
            oamMemory[(i << 2) + 1] = 224;
        bike_hidden = 1;
    }
#ifdef HAS_SPREAD
    oamMemory[345] = oamMemory[349] = oamMemory[353] = oamMemory[357] = oamMemory[361] = 224;
    oamMemory[365] = oamMemory[369] = oamMemory[373] = oamMemory[377] = 224;
#endif
    if (!visible)
        return;
#if defined(HAS_WALLS) && defined(HAS_VEHICLE) && !defined(HAS_TRAFFIC_LAYER)
    /* Keep the wreck cached for a retreat. Save eight OBJ tiles per
     * line as the next barricade scrolls into the same lane. */
    if (bike_phase == 3 && driver && axle >= bike_x && wall_hp && wall_x - camera <= 290)
        wanted = 0;
#endif
    if (bike_phase && bike_phase < 4 && bike_pose && wanted && bike_x >= camera - 31 &&
        bike_x <= camera + 287) {
        bike_hidden = 0;
        draw_bike();
    }
    if (bike_shots) {
        bike_hidden = 0;
        for (i = 0; i < 4; i++)
            if (bike_burst[i].speed)
                sprite(81 + i, bike_burst[i].x - camera - 4, FLOOR - 22, ICON + 18, 4, 0);
    }
#else
    for (i = 86; i < 95; i++)
        oamMemory[(i << 2) + 1] = 224;
    if (!visible)
        return;
#endif
#ifdef HAS_SPREAD
    if (gift > 51 || spread[0] || spread[1] || pellets) {
        if (gift > 51)
            sprite(86, SPREAD_AT + 8 - camera, gift_y - 10, 254, 5, 0);
        if (spread[0] || spread[1])
            sprite(94, spread[0] ? 48 : 65, 19, 254, 5, 0);
        if (pellets)
            draw_pellets();
    }
#endif
}
