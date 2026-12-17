/* Volt Vault. All gameplay and rendering are local to this cartridge. */
#include <snes.h>
#include <snes/audio.h>
#include "project.h"
#include "course.h"

extern void burst(u16 active);
volatile u16 ct_user[16];
s16 px, foot4, vy, wall, dx, dy, face;
u16 room, ticks, grounded, grace, buffer, dash, charge, kick, deaths;
u16 pad_last, cleared, paused, jumps, pushes, bursts, pose, ready, started;

#define JUMP4 22
#define GRACE 4
#define BUFFER 5
#define BURST 8

static void tone(u16 pitch) {
    if (ready)
        audioPlaySampleEx(0, 73, AUDIO_PAN_CENTER, pitch);
}

static void spawn(void) {
    px = room == 1 ? 64 : 24;
    foot4 = 192 * 4;
    vy = wall = dx = dy = kick = buffer = dash = face = 0;
    grounded = charge = 1;
    grace = GRACE;
}

static void restart(void) {
    room = deaths = jumps = pushes = bursts = paused = cleared = ticks = 0;
    spawn();
}

static void control(u16 pad, u16 press) {
    s16 h, v;
    h = v = 0;
    if (pad & KEY_RIGHT) h++;
    if (pad & KEY_LEFT) h--;
    if (pad & KEY_DOWN) v++;
    if (pad & KEY_UP) v--;
    if (press & KEY_B) buffer = BUFFER;
    if (dash) {
        if (buffer) buffer--;
        return;
    }
    if (h) face = h < 0;
    if (charge && (press & KEY_Y)) {
        if (!h && !v) h = face ? -1 : 1;
        dx = h * (v ? 5 : 7);
        dy = v * (h ? 5 : 7);
        charge = vy = kick = buffer = grace = 0;
        dash = BURST;
        bursts++;
        tone(4096);
        return;
    }
    if (!kick) dx = h * 2;
    else kick--;
    if (buffer && (grace || wall)) {
        if (!grace) {
            dx = -wall * 3;
            face = dx < 0;
            kick = 7;
            pushes++;
        }
        buffer = grace = 0;
        vy = -JUMP4;
        jumps++;
        tone(2850);
    }
    if (buffer) buffer--;
    if (grace) grace--;
    if (!(pad & KEY_B) && vy < -8) vy = -8;
    if (vy < 24) vy++;
    if (wall && h == wall && vy > 5) vy = 5;
}

/* Sweep X then Y. The tower top is solid, the void below the map resets
 * this room. Downward contact recharges the dash, wall contact does not. */
static void move(void) {
    s16 next, y, end4;
    u16 i, first;
    first = room * PER_ROOM;
    next = px + dx;
    wall = 0;
    for (i = first; i < first + PER_ROOM; i++) {
        if (foot4 <= top[i] * 4 || west[i] == east[i]) continue;
        if (px + 7 <= west[i] && next + 7 >= west[i]) {
            next = west[i] - 7;
            wall = 1;
        }
        if (px - 7 >= east[i] && next - 7 <= east[i]) {
            next = east[i] + 7;
            wall = -1;
        }
    }
    px = next < 10 ? 10 : (next > 246 ? 246 : next);
    end4 = foot4 + (dash ? 4 * dy : vy);
    if (end4 < 40 * 4) {
        end4 = 40 * 4;
        vy = 0;
    }
    grounded = 0;
    for (i = first; i < first + PER_ROOM; i++) {
        if (px + 7 <= west[i] || px - 7 >= east[i]) continue;
        y = top[i] * 4;
        if (foot4 <= y && end4 >= y) {
            end4 = y;
            grounded = 1;
            vy = 0;
            grace = GRACE;
        }
    }
    foot4 = end4;
    if (dash) dash--;
    if (!dash && grounded) charge = 1;
    if (foot4 > 226 * 4) {
        deaths++;
        tone(810);
        spawn();
    }
    if (grounded && px >= goal_x[room] - 10 && px <= goal_x[room] + 10 &&
        foot4 == goal_y[room] * 4) {
        tone(5500);
        if (room + 1 == ROOMS) cleared = 1;
        else {
            room++;
            spawn();
        }
    }
}

static void step(void) {
    u16 pad, press;
    pad = pad_keys[0];
    press = pad & ~pad_last;
    pad_last = pad;
    if (press & KEY_START) {
        if (cleared) restart();
        else if (started) paused = !paused;
        started = 1;
    }
    if (!started || paused || cleared) return;
    if (press & KEY_X) spawn();
    else {
        control(pad, press);
        move();
    }
    if (!(ticks & 63)) tone((ticks & 64) ? 1800 : 1350);
    ticks++;
}

static void address(u16 word) {
    REG_VMAIN = 0x80;
    REG_VMADDL = word;
    REG_VMADDH = word >> 8;
}

static void text_at(u16 offset, const char *s) {
    address(CT_HW_MESSAGES_WORD + offset);
    while (*s) {
        REG_VMDATAL = *s++;
        REG_VMDATAH = 0x24;
    }
}

static void maps(void) {
    u16 i, row, x;
    dmaFillVRAM(0, CT_HW_ROOMS_WORD, CT_HW_ROOMS_BYTES);
    for (i = 0; i < ROOMS * PER_ROOM; i++) {
        for (row = top[i]; row < 224; row += 8) {
            address(CT_HW_ROOMS_WORD + ((i / PER_ROOM) << 10) + (row << 2) + (west[i] >> 3));
            for (x = west[i]; x < east[i]; x += 8) {
                REG_VMDATAL = (row == top[i] ? 1 : 3) + ((x >> 3) & 1);
                REG_VMDATAH = 0x10;
            }
        }
    }
    /* Construct all six message maps in forced blank. The live game
     * switches a register instead of drawing text during VBlank. */
    dmaFillVRAM(0, CT_HW_MESSAGES_WORD, CT_HW_MESSAGES_BYTES);
    for (i = 0; i < 6; i++)
        text_at((i << 10) + 34, "VOLT VAULT");
    text_at(66, "B JUMP    Y DASH    X RETRY");
    text_at(330, "PRESS START");
    text_at(1024 + 66, "B JUMP    Y DASH    X RETRY");
    text_at(1024 + 330, "   PAUSED");
    text_at(2048 + 330, "VAULT CLEAR");
    text_at(3072 + 54, "ROOM 1");
    text_at(4096 + 54, "ROOM 2");
    text_at(5120 + 54, "ROOM 3");

}

static void draw(void) {
    u16 i, flags, tile, pal;
    s16 y;
    y = foot4 >> 2;
    pose = cleared ? 12 : (!grounded ? (vy < 0 ? 9 : (dash ? 10 : 11)) :
                           (dx ? 1 + ((ticks >> 2) & 7) : 0));
    tile = ((pose & 28) << 4) + ((pose & 3) << 2);
    flags = face ? OBJ_FLIPX : 0;
    pal = charge ? 0 : 1;
    oamSet(CT_HW_PILOT_SLOT,px-16,y-32,tile,pal,3,flags);
    for (i = 0; i < 4; i++)
        oamSet(CT_HW_PILOT_SLOT+1+i,px-16+8*i,y-40,484+(face ? 3-i : i),pal,3,flags);
    oamSet(CT_HW_GOAL_SLOT,goal_x[room]-16,cleared ? 224 : goal_y[room]-21,396,2,3,0);
    ct_user[0]=ticks; ct_user[1]=cleared; ct_user[2]=paused; ct_user[3]=room;
    ct_user[4]=px; ct_user[5]=y; ct_user[6]=grounded; ct_user[7]=charge;
    ct_user[8]=dash; ct_user[9]=wall+1; ct_user[10]=jumps; ct_user[11]=pushes;
    ct_user[12]=bursts; ct_user[13]=deaths; ct_user[14]=grace; ct_user[15]=buffer;
}

int main(void) {
    u16 old_pose, old_message, msg;
    consoleInit();
    setScreenOff();
    ready = audioInit()==AUDIO_OK && audioLoadSample(0,ct_tone,CT_TONE_SIZE,0)==AUDIO_OK;
    oamInit(OBJ_SIZE8_L32,CT_HW_ACTORS_WORD >> 13);
    oamSetSize(CT_HW_PILOT_SLOT,1);
    oamSetSize(CT_HW_GOAL_SLOT,1);
    setMode(1,8);
    dmaCopyVram(ct_deck,CT_HW_DECK_WORD,CT_DECK_SIZE);
    dmaCopyVram(ct_sky,CT_HW_SKY_WORD,CT_SKY_SIZE);
    dmaCopyVram(ct_skymap,CT_HW_SCENERY_WORD,CT_SKYMAP_SIZE);
    dmaCopyVram(ct_hud,CT_HW_FONT_WORD,CT_HUD_SIZE);
    dmaCopyVram(ct_actors,CT_HW_ACTORS_WORD,CT_ACTORS_SIZE);
    dmaCopyCGram(ct_colors,CT_HW_PALETTE_COLOR,CT_COLORS_SIZE);
    maps();
    bgSetGfxPtr(0,CT_HW_DECK_WORD);
    bgSetGfxPtr(1,CT_HW_SKY_WORD);
    bgSetGfxPtr(2,CT_HW_FONT_WORD);
    bgSetMapPtr(0,CT_HW_ROOMS_WORD,SC_32x32);
    bgSetMapPtr(1,CT_HW_SCENERY_WORD,SC_64x32);
    bgSetMapPtr(2,CT_HW_MESSAGES_WORD,SC_32x32);
    setMainScreen(0x17);
    restart();
    old_message = 99;
    old_pose = started = pad_last = 0;
    setScreenOn();
    while (1) {
        /* Keep one simulation step per visible scan, including quiet frames. */
        while (REG_HVBJOY & 0x80) { }
        step();
        draw();
        WaitForVBlank();
        burst(dash);
        bgSetMapPtr(0,CT_HW_ROOMS_WORD+(room<<10),SC_32x32);
        if (old_pose != pose) {
            dmaCopyVram(ct_tops0 + (pose<<7),CT_HW_ACTORS_WORD+484*16,128);
            old_pose = pose;
        }
        msg = !started ? 0 : (paused ? 1 : (cleared ? 2 : room+3));
        if (old_message != msg) {
            bgSetMapPtr(2,CT_HW_MESSAGES_WORD+(msg<<10),SC_32x32);
            old_message = msg;
        }
    }
}
