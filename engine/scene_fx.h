/* Shared scene graphics effects: HDMA water/lighting, particles, fade transitions, attachments. */
#ifdef SCENE_FX_WATER
/* HDMA channel 5 mode 1 writes $2131 (CGADSUB) and $2132 (COLDATA).
 * Splits screen cleanly at SCENE_WATER_LINE while keeping HUD & title clear. */
static u8 fx_water_hdma[16];
#endif

#ifdef SCENE_FX_PARTICLES
static s16 fx_px[SCENE_PARTICLE_COUNT], fx_py[SCENE_PARTICLE_COUNT];
#endif

#ifdef SCENE_FX_FADE
static u16 fx_fade;
#endif

static void scene_fx_init(void) {
#ifdef SCENE_FX_WATER
    fx_water_hdma[0] = 0;
#ifndef PV
    hdmaSetup(5, 1, 0x31, fx_water_hdma);
    hdmaEnable(5);
#endif
#endif
}

static void scene_fx_reset(void) {
#ifdef SCENE_FX_PARTICLES
    u16 i;
    for (i = 0; i < SCENE_PARTICLE_COUNT; i++) {
        fx_px[i] = 28 + i * 38;
        fx_py[i] = 48 + ((i * 31) & 127);
    }
#endif
#ifdef SCENE_FX_FADE
    fx_fade = 0;
#endif
}

static void scene_fx_step(void) {
#ifdef SCENE_FX_PARTICLES
    u16 i;
    for (i = 0; i < SCENE_PARTICLE_COUNT; i++) {
        fx_px[i] += SCENE_PARTICLE_VX;
        fx_py[i] += SCENE_PARTICLE_VY;
#if SCENE_PARTICLE_KIND == 0 || SCENE_PARTICLE_KIND == 3
        if (((ticks + (i << 3)) & 31) < 16)
            fx_px[i] += ((ticks & 3) == 0);
        else
            fx_px[i] -= ((ticks & 3) == 0);
#endif
        if (fx_px[i] < 8)
            fx_px[i] = 246;
        else if (fx_px[i] > 248)
            fx_px[i] = 10;
        if (fx_py[i] < 36)
            fx_py[i] = 200;
        else if (fx_py[i] > 204)
            fx_py[i] = 40;
    }
#endif
#ifdef SCENE_FX_FADE
    if (!title && fx_fade < SCENE_FADE_TICKS)
        fx_fade++;
#endif
}

static void scene_fx_draw(void) {
#if defined(SCENE_FX_PARTICLES) || defined(SCENE_FX_ATTACHMENTS)
    u16 hide = title || clear;
#endif
#ifdef SCENE_FX_PARTICLES
    u16 i;
    for (i = 0; i < SCENE_PARTICLE_COUNT; i++) {
#if defined(HAS_SCENE_SHMUP) || defined(HAS_SCENE_RUNGUN)
        sprite(100 + i, fx_px[i], hide ? 224 : fx_py[i],
               ICON + 1, SCENE_PARTICLE_PAL, 0);
#else
        sprite(33 + i, fx_px[i], hide ? 224 : fx_py[i],
               ICON + 1, SCENE_PARTICLE_PAL, 0);
#endif
    }
#endif
#ifdef SCENE_FX_ATTACHMENTS
    {
        u16 j, own;
        s16 ax, ay;
        for (j = 0; j < SCENE_ATT_COUNT; j++) {
            own = sc_att_owner[j];
            if (hide || (own == 1 && active < 2)) {
                sprite(39 + j, 0, 224, ICON + sc_att_tile[j], sc_att_pal[j], 0);
                continue;
            }
            ax = players[own].x - camera + (players[own].face ? -sc_att_dx[j] : sc_att_dx[j]);
            ay = (players[own].y20 / 20) + sc_att_dy[j];
            sprite(39 + j, ax, ay, ICON + sc_att_tile[j], sc_att_pal[j], players[own].face);
        }
    }
#endif
}

static void scene_fx_vblank(void) {
#ifndef PV
#ifdef SCENE_FX_WATER
    if (title || clear) {
        if (fx_water_hdma[0]) {
            fx_water_hdma[0] = 0;
            REG_CGADSUB = 0;
            REG_COLDATA = 0xe0;
        }
    } else {
#ifdef HAS_SCENE_SHMUP
        u8 top = sh_water[scene_level] ? sh_water[scene_level] : SCENE_WATER_LINE;
#elif defined(HAS_SCENE_WORLD)
        u8 top = sc_lvl_water[scene_level] ? sc_lvl_water[scene_level] : SCENE_WATER_LINE;
#else
        u8 top = SCENE_WATER_LINE;
#endif
        u8 col = SCENE_WATER_CYAN;
#if SCENE_WATER_SHIMMER
        if (ticks & 8)
            col = (col & 0xe0) | (((col & 31) + 2) & 31);
#endif
        if (top <= 127) {
            fx_water_hdma[0] = top;
            fx_water_hdma[1] = 0;
            fx_water_hdma[2] = 0xe0;
            fx_water_hdma[3] = 1;
            fx_water_hdma[4] = SCENE_WATER_CGADSUB;
            fx_water_hdma[5] = col;
            fx_water_hdma[6] = 0;
        } else {
            fx_water_hdma[0] = 127;
            fx_water_hdma[1] = 0;
            fx_water_hdma[2] = 0xe0;
            fx_water_hdma[3] = top - 127;
            fx_water_hdma[4] = 0;
            fx_water_hdma[5] = 0xe0;
            fx_water_hdma[6] = 1;
            fx_water_hdma[7] = SCENE_WATER_CGADSUB;
            fx_water_hdma[8] = col;
            fx_water_hdma[9] = 0;
        }
    }
#elif defined(SCENE_FX_LIGHTING)
    if (title || clear) {
        REG_CGADSUB = 0;
        REG_COLDATA = 0xe0;
    } else {
        REG_CGADSUB = SCENE_LIGHT_CGADSUB;
        REG_COLDATA = SCENE_LIGHT_R;
        REG_COLDATA = SCENE_LIGHT_G;
        REG_COLDATA = SCENE_LIGHT_B;
    }
#endif
#ifdef SCENE_FX_FADE
    if (!title && !blanked && fx_fade < SCENE_FADE_TICKS) {
        u8 bright = (fx_fade * 15) / SCENE_FADE_TICKS;
        if (bright < 1)
            bright = 1;
        REG_INIDISP = bright;
    } else if (!title && !blanked && fx_fade == SCENE_FADE_TICKS) {
        REG_INIDISP = 0x0f;
        fx_fade++;
    }
#endif
#endif
}
