/* CETRAS PPU lab. One native cartridge per data record. */
#include <snes.h>
#include <snes/hdma.h>
#include <snes/audio.h>
#include <snes/sram.h>
#include "scene.h"

volatile u16 probe[30];
u16 phase, tick, stopped, last, previous, ready, x1, x2, beat;
u8 memory[4];
#include "games.h"
#include "spectacle.h"

#define WRITE_PAIR(reg, value) do { reg = (u8)(value); reg = (u8)((value) >> 8); } while (0)

#if MODE == 2 || MODE == 4 || MODE == 6
static void offsets(void) {
    u16 i, v;
    REG_VMAIN = 0x80;
    /* Mode 4 uses bit 15 for Y. The other two use a second map row. */
    REG_VMADDL = MODE == 4 ? 0 : 32;
#ifdef HARBOR
    REG_VMADDH = 0x58;
#else
    REG_VMADDH = 0x78;
#endif
    for (i = 0; i < 32; i++) {
        v = wave[(phase + (i << 2)) & 127];
#ifdef HARBOR
        v = ((s16)v) >> 3;
#elif MODE == 6
        if (pad_keys[0] & KEY_B)
            v = v << 1;
#else
        if (!(pad_keys[0] & KEY_B))
            v = ((s16)v) >> 1;
#endif
        v &= 1023;
        REG_VMDATAL = v;
        REG_VMDATAH = (v >> 8) | (MODE == 4 ? 0xa0 : 0x20);
    }
}
#endif

#if MODE == 7
static void affine(void) {
    s16 b, c, cx, cy;
    b = wave[(phase >> 1)&127] * 2;
    c = -b;
    cx = 512 + wave[(phase >> 1)&127] * 3;
    /* M7B contributes (y - 256) * b / 256 to world X. Pivot at
     * y=168, leaving the player's contact with the course fixed. */
    if (!stopped) {
        if (playing == 1 && (pad_keys[0] & KEY_RIGHT) && !(pad_keys[0] & KEY_LEFT)) {
            if (lean > -4) lean--;
        } else if (playing == 1 && (pad_keys[0] & KEY_LEFT) && !(pad_keys[0] & KEY_RIGHT)) {
            if (lean < 4) lean++;
        } else if (lean) lean += lean > 0 ? -1 : 1;
    }
    b += 32*lean;
    cx += 11*lean;
#ifdef DIRECTED
    c = 0;
    cx += pan;
    cy = (1024 - phase * 3 - 106 + 76 + 5*lift) & 1023;
#else
    cy = (1024 - phase * 3) & 1023;
#endif
    WRITE_PAIR(REG_M7B, b);
    WRITE_PAIR(REG_M7C, c);
    WRITE_PAIR(REG_M7X, cx);
    WRITE_PAIR(REG_M7Y, cy);
    WRITE_PAIR(REG_BG1HOFS, (cx-128));
    WRITE_PAIR(REG_BG1VOFS, (cy-256));
}
#endif

#if SCENE == 9
static void move_ships(void) {
    if (!stopped) {
        if (pad_keys[0] & KEY_UP) x1 -= 2;
        if (pad_keys[0] & KEY_DOWN) x1 += 2;
        if (pad_keys[1] & KEY_UP) x2 -= 2;
        if (pad_keys[1] & KEY_DOWN) x2 += 2;
    }
    if (x1 < 68) x1 = 68;
    if (x1 > 154) x1 = 154;
    if (x2 < 68) x2 = 68;
    if (x2 > 154) x2 = 154;
    if (playing == 1 && age > 1 && !linked && !(pad_keys[1] & (KEY_UP | KEY_DOWN)))
        x2 = x1;
}

/* Choose exhaust density after scoring so even the first flash is budgeted. */
static void comets(void) {
    u16 i, a, b;
    oamSet(0, 36, x1-16, 0, 0, 3, 0);
    oamSet(1, 189, x2-16, 0, 1, 3, OBJ_FLIPX);
    for (i = 0; i < 4; i++) {
        a = (phase - i * 3) & 127;
        b = (a + 32) & 127;
        oamSet(i+2, 36 - i*8, glow && i ? 224 : x1 - 4 + (wave[b] >> 2), 4 + (i & 1), 0, 3, 0);
        oamSet(i+14, 216 + i*8, glow && i ? 224 : x2-4 - (wave[b] >> 2), 4 + (i & 1), 1, 3, 0);
        oamSet(i+26, (a << 1), glow ? 224 : 76 + i*17 + wave[b], 7, i&1, 3, 0);
    }
    if ((pad_keys[0] & KEY_X) && !(last & KEY_X)) {
        memory[0] = 71;
        memory[1] = x1;
        memory[2] = x2;
        memory[3] = x1 ^ x2;
        if (sramSaveOffset(memory, 4, 0) == SRAM_OK) {
            memory[0] = 0;
            if (sramLoadOffset(memory, 4, 0) == SRAM_OK && memory[0] == 71 &&
                memory[1] == x1 && memory[2] == x2 && memory[3] == (x1 ^ x2))
                probe[8] = 1;
        }
    }
    probe[9] = x1;
    probe[10] = x2;
}
#endif

#if SCENE == 1 || SCENE == 2 || SCENE == 3 || SCENE == 4 || SCENE == 8
static void animate(void) {
    u16 x;
#if SCENE != 3
    u16 i;
#endif
#if SCENE != 2 || defined(HARBOR)
    u16 y;
#endif
#if SCENE == 1
    oamSet(0, x1, 170 + ((phase >> 2) & 1), 0, 0, 3, 0);
    for (i = 1; i <= 8; i++) {
        y = (phase + i*7) & 31;
        x = x1 + (i&1 ? 3 : 22) + (wave[(i*13+phase)&127] >> 3);
        oamSet(i, x, 189+(y>>1), 5+(i&1), 0, 3, 0);
    }
#elif SCENE == 2
#ifdef HARBOR
    /* The waterline stays clear of the distant shore in every pose. */
    x = 50 + (wave[(phase>>1)&127] >> 1);
    y = 90 + (wave[phase&127] >> 3);
    for (i = 0; i < 3; i++) {
        u16 cell, left;
        cell = (action==1 ? 384 : (action==2 || glow ? 128 : 256)) + i*4;
        left = x+i*32;
        oamSet(i+3,left,y,cell,1,3,0);
        oamSet(i+6,left,y+32,cell+64,1,3,0);
        /* Lower OAM indices let a wave pass in front of the keel. */
        oamSet(i,left+(wave[(phase*2+i*8)&127]>>3),y+58,
               i == 0 ? 140 : (i == 1 ? 204 : 460),6,3,0);
    }
    {
        s16 tip, dx, cursor, next, span, hook, fish;
        u16 count, pose, ink;
        hook = target;
        fish = action==2 ? hook : position;
        count = action==2 ? 11 : (action ? 8 : 0);
        ink = 5;
        pose = (phase>>3)&3;
        if (glow && !action) {
            /* Shorten the line as the catch breaks the surface. Pull it
             * toward the rod so the final line never needs a steep tile. */
            count = 3 + (glow>>1);
            if (count>11) count = 11;
            fish = hook = x+70+(((s16)(fx-x-70)*(s16)count)/11);
            ink = glow<15 ? 2 : 5;
            pose = (glow>>1)&3;
        }
        if (playing==1 || glow)
            oamSet(40,fish-16,y+(glow && !action ? 2+(count<<3) : 90)-16,
                   268+((pose==3 ? 1 : pose)<<6),ink,3,0);
        else oamHide(40);
        if (count) {
            /* Fixed-point line from the current rod tip to the lure. */
            tip = x + (action==1 ? 85 : 70);
            y += action==1 ? 24 : 2;
            dx = ((hook-tip)*256)/(s16)count;
            cursor = 0;
            for (i = 0; i < count; i++) {
                next = (cursor+dx)>>8;
                span = next-(cursor>>8);
                oamSet(i+9,tip+(cursor>>8)-(span<0 ? 7 : 0),y+(i<<3),
                       16+(span<0 ? -span : span),3,3,span<0 ? OBJ_FLIPX : 0);
                cursor += dx;
            }
        }
        if (count<11) oamHideRange(9+count,11-count);
        if (action==1) mark(20,hook,y+64,8);
        else oamHide(20);
    }
#else
    x = 108 + (wave[(phase>>1)&127] << 1);
    oamSet(0, x, 103 + (wave[phase&127] >> 2), 0, 0, 3, 0);
    for (i = 1; i <= 12; i++)
        oamSet(i, 24 + i*17, 151 + wave[(phase+i*13)&127], 7, 0, 3, 0);
#endif
#elif SCENE == 3
    x = 110 + (spin[phase & 127] >> 1);
    y = 98 + (spin[(phase+32)&127] >> 2);
    oamSet(0, x, y, 0, 0, 3, 0);
#else
    for (i = 0; i < 24; i++) {
        x = (53*i + wave[(phase+9*i)&127]) & 255;
#if SCENE == 4
        y = 170 - ((phase + i*15)&127);
        oamSet(i, x, y, 5+(i&1), 0, 3, 0);
#else
        y = 32 + ((phase + i*15)&127);
        oamSet(i, x, y, 7, 0, 3, 0);
#endif
    }
#endif
}
#endif

int main(void) {
    u16 pad, now, press;
    consoleInit();
    setScreenOff();
    ready = audioInit() == AUDIO_OK && audioLoadSample(0, ct_tone, TONE_SIZE, 0) == AUDIO_OK;
#if LAYERS & 16
    oamInit(OBJ_SIZE8_L32, 3);
#ifdef HARBOR
    for (now = 1; now < 9; now++) oamSetSize(now,1);
#endif
#if SCENE == 0 || SCENE == 2 || SCENE == 4 || SCENE == 5
    oamSetSize(40, 1);
#endif
#if SCENE == 9 || SCENE == 1 || SCENE == 2 || SCENE == 3
    oamSetSize(0, 1);
#endif
#endif
#if SCENE == 1
    oamSetSize(45, 1);
#endif
    x1 = 112;
#if SCENE == 9
    oamSetSize(1, 1);
    x1 = 87;
    x2 = 135;
#endif
    setMode(MODE, SCENE == 1 ? 8 : 0);
    load_scene();
    setMainScreen(LAYERS);
    setSubScreen(MODE == 5 || MODE == 6 ? LAYERS : 0);
    scenery_init();
    raster_boot();
    setScreenOn();
    while (1) {
        WaitForVBlank();
        now = frame_count;
        if (tick && (u16)(now - previous) != 1)
            probe[4]++;
        previous = now;
        pad = pad_keys[0];
        if ((pad & KEY_START) && !(last & KEY_START))
            stopped ^= 1;
        if ((pad & KEY_SELECT) && !(last & KEY_SELECT))
            clean_view ^= 1;
        press = (pad & KEY_B) && !(last & KEY_B);
        if (!stopped) {
            if (playing == 1) {
#if SCENE == 3
                phase = age >> 1;
#else
                phase++;
#if SCENE == 7
                if (bonus_ticks) { phase++; bonus_ticks--; }
#elif SCENE == 8
                if (pad & KEY_R) phase++;
#endif
#endif
            } else if (pad & KEY_LEFT) phase -= 2;
            else phase += (pad & KEY_RIGHT) ? 3 : 1;
        }
        if (!stopped && press && playing != 1) {
            begin_round();
            press = 0;
        }
        tick++;
#ifdef DIRECTED
        lift = shot_camera[phase&511] & 31;
        pan = (shot_camera[phase&511]>>5)-128;
        span = shot_light[phase&511]>>5;
        wash = shot_light[phase&511]&31;
#if SCENE == 7
#ifdef REEF
        dmaCopyCGram(ct_grades+(wash<<8),0,256);
        bgSetScroll(1,0,lift<<1);
#else
        dmaCopyCGram(ct_grades+(wash<<6),0,38);
#endif
#else
#ifdef TERMINAL
        dmaCopyCGram(ct_dusk+(wash<<8),0,256);
#else
        light_x = pan < 0 ? 0 : (pan > 248 ? 31 : pan >> 3);
#endif
#endif
#endif
        raster_tick(phase);
#if MODE == 7
        affine();
#elif MODE == 2 || MODE == 4 || MODE == 6
        offsets();
#elif SCENE == 0
        bgSetScrollX(0, phase);
        bgSetScrollX(1, phase >> 1);
        bgSetScrollX(2, phase >> 2);
        bgSetScrollX(3, phase >> 3);
#elif SCENE == 1
        bgSetScrollX(0, phase >> 1);
        bgSetScrollX(2, phase << 1);
#elif MODE == 3
        if (!stopped) {
            REG_MOSAIC = (pad & KEY_B) && !arming && meter < 16 ?
                         ((8-(meter>>1))<<4) | 1 : 1;
        }
#elif MODE == 5 && !defined(TERMINAL)
        bgSetScrollX(0, phase);
        bgSetScrollX(1, phase << 1);
#elif SCENE == 8
        bgSetScrollX(0, phase >> 1);
        bgSetScrollX(1, phase >> 1);
        REG_COLDATA = 0xe0 | (12 + (wave[(phase>>1)&127] >> 2));
#elif SCENE == 9
        move_ships();
#endif
        if (ready && !stopped && !(beat++ & 15)) {
            audioPlaySampleEx(0, 88, beat & 16 ? 5 : 11, tune[(beat >> 4) & 15]);
            if ((beat & 63) == 1)
                audioPlaySampleOn(7, 0, 62, 8, tune[(beat >> 4) & 15] >> 1);
            probe[7]++;
        }
        challenge(press);
#if SCENE == 1 || SCENE == 2 || SCENE == 3 || SCENE == 4 || SCENE == 8
        animate();
#endif
#if SCENE == 9
        comets();
#endif
        status();
        scenery();
        /* Defer a B release during pause to the first live update. */
        last = stopped ? ((pad & ~KEY_B) | (last & KEY_B)) : pad;
        probe[0] = SCENE;
        probe[1] = MODE;
        probe[2] = tick;
        probe[3] = phase;
        probe[5] = stopped;
        probe[6] = pad;
        probe[11] = pad_keys[1];
        probe[12] = points;
        probe[13] = playing;
        probe[14] = age;
        probe[15] = won;
        probe[16] = rounds;
        probe[17] = timed_out;
        probe[18] = run.score;
        probe[19] = run.best;
        probe[20] = run.chain;
        probe[21] = run.misses;
        probe[22] = quality;
        probe[23] = meter;
        probe[24] = action;
        probe[25] = position;
        probe[26] = target;
        probe[27] = ghost_x;
        probe[28] = run.perfect;
        probe[29] = linked;
#ifdef DIRECTED
        probe[9] = lift;
        probe[10] = wash;
        probe[23] = span;
#if SCENE == 7
        probe[29] = gate_y[phase&1023];
        probe[27] = 4+lean;
#else
        probe[29] = pan+128;
#endif
#endif
        while (REG_HVBJOY & 0x80) { }
    }
}
