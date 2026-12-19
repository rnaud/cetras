/* One round clock, distinct scene rules. The display uses only the 0.2 tiles. */
#if SCENE == 0
#define ARCADE_BUFFER
#elif SCENE == 1
#define ARCADE_MOMENTUM
#define ARCADE_GHOST
#elif SCENE == 5
#define ARCADE_MOMENTUM
#elif SCENE == 9
#define ARCADE_LINK
#endif
#include "arcade.h"

ArcadeRun run;
#ifdef ARCADE_GHOST
ArcadeGhost ghost;
#endif
u16 playing, points, age, glow, linked, badge, rounds, won, timed_out, fx, fy;
u16 fy_jet, shown, arming, hint, notice, quality, meter, action, target, position, ghost_x;
u16 cycle, leg, bonus_ticks, input_life, sampled, held_time;
s16 velocity, travel;
u16 clean_view, hidden_hud;
#if SCENE == 7
s16 lean, alt;
u16 pier_hit;
#elif SCENE == 2
s16 aim_shift;
#endif

static void mark(u16 id, s16 x, s16 y, u16 tile) {
    oamSet(id,x-4,y-4,tile,0,3,0);
}

#ifdef TERMINAL
#define PROMPT_Y 23
#else
#define PROMPT_Y 205
#endif

static void status(void) {
    u16 i, code, pos;
    if (clean_view && playing == 1 && !stopped) {
        if (!hidden_hud) {
            oamHideRange(30,6);
            oamHideRange(48,26);
            hidden_hud = 1;
            shown = badge = 0;
        }
        return;
    }
    hidden_hud = 0;
    code = playing;
    if (playing == 1) {
        code = hint;
        if (notice) code = quality ? (quality == 1 ? 6 : (quality == 2 ? 5 : 8)) : 7;
#if SCENE == 7
        if (bonus_ticks && quality == 2) code = 10;
#elif SCENE == 5
        if (!velocity && !quality) code = hint;
#endif
    }
    if (stopped) code = 4;
    if (badge != code + 1) {
        badge = code + 1;
        pos = code << 4;
        for (i = 0; i < 16; i++)
            oamSet(48+i,10+(i<<3),PROMPT_Y,captions[pos+i],0,3,0);
    }
    for (i = 0; i < 3; i++)
        mark(64+i,213+i*13,PROMPT_Y+4,i < points ? 8 : 9);
    for (i = 0; i < 6; i++)
        mark(67+i,148+i*8,PROMPT_Y+4,age < (6-i)*160 ? 14 : 15);
    mark(73,192,glow ? 174 + glow : 228,5);
    /* Reserve 30..35 ahead of the scenery so orbiting rocks cannot cover
     * the digits. Keep the cloud bank in Mode 7 on its own scanlines. */
#if defined(DIRECTED) && SCENE == 7
#define SCORE_Y 196
#else
#define SCORE_Y (SCENE == 7 ? 51 : 14)
#endif
    if (!shown || shown != 1 + (run.best<<6) + run.score) {
        shown = 1 + (run.best<<6) + run.score;
        mark(30,199,SCORE_Y,83);
        mark(31,207,SCORE_Y,91+run.score/10);
        mark(32,215,SCORE_Y,91+run.score%10);
        mark(33,228,SCORE_Y,66);
        mark(34,236,SCORE_Y,91+run.best/10);
        mark(35,244,SCORE_Y,91+run.best%10);
    }
#undef SCORE_Y
}

static void begin_round(void) {
    playing = arming = 1;
    points = age = glow = linked = phase = beat = 0;
    cycle = leg = bonus_ticks = input_life = sampled = held_time = 0;
    quality = notice = meter = action = ghost_x = 0;
    hint = 1;
    arcade_reset(&run);
    x1 = 112;
#if SCENE == 7
    lean = 0;
    alt = 0;
    pier_hit = 0;
#elif SCENE == 2
    aim_shift = 0;
#endif
    velocity = 0;
    travel = 0;
#if SCENE == 1
    travel = 128*16;
#elif SCENE == 5
    velocity = 40;
#elif SCENE == 9
    x1 = 87;
    x2 = 135;
#endif
    rounds++;
}

static void judge(u16 grade, u16 x, u16 y) {
    quality = grade;
    notice = 18;
    arcade_grade(&run,grade);
    if (!grade) {
        if (ready) audioPlaySampleOn(6,0,68,8,720);
        return;
    }
    fx = x;
    fy = y;
    glow = 18;
    points++;
    if (ready) audioPlaySampleOn(6,0,100,8,2100+points*750+grade*250);
    if (points == 3) {
        playing = 2;
        won++;
        if (arcade_record(&run,age+1)) {
#ifdef ARCADE_GHOST
            ghost_promote(&ghost,age+1);
#endif
        }
    }
}

static void challenge(u16 press) {
    u16 pad, held, release, k, x, y, a, b, q;
    s16 axis;
    if (stopped) return;
    if (glow) glow--;
    if (notice) notice--;
    if (playing != 1) return;
    pad = pad_keys[0];
    held = (pad & KEY_B) != 0;
    release = !held && (last & KEY_B);
    if (arming) {
        if (!held) arming = 0;
        held = release = 0;
    }
    axis = (pad & KEY_RIGHT ? 1 : 0) - (pad & KEY_LEFT ? 1 : 0);
    k = cycle;
    x = y = a = b = q = 0;
    hint = 1;
    (void)press; (void)held; (void)release; (void)k; (void)axis;
    (void)x; (void)y; (void)a; (void)b; (void)q; (void)accuracy;

#if SCENE == 0
    /* Quarter-pixel gravity + real continuous rock collision every tick! */
    if (buffered_press(&input_life,press,!travel,5)) velocity = 18;
    else if (!held && velocity > 6) velocity = 6;
    travel += velocity;
    if (travel <= 0) travel = velocity = 0;
    else velocity--;
    position = travel >> 2;
    y = 184 - position;
    if (!k) {
        action = points == 1;
        sampled = 0;
    }
    hint = action ? 10 : 9;
    target = action ? 18 : 6;
    x = 197 - k*3;
    a = x + (action ? 42 : 87);
    mark(40,44,y-23,travel || (age & 8) ? 132 : 128);
    mark(41,x,184,11);
    mark(42,a,184,11);
    mark(43,x+14,action ? 176 : 224,11);
    mark(44,x+28,action ? 176 : 224,11);
    /* Continuous physical hitbox check while either rock (or wide ridge) passes under runner x=44 */
    if (!sampled) {
        u16 hit_rock = 0;
        if (x >= 36 && x <= 52 && position < (action ? 14 : 6)) hit_rock = 1;
        if (action && x+14 >= 36 && x+14 <= 52 && position < 18) hit_rock = 1;
        if (action && x+28 >= 36 && x+28 <= 52 && position < 18) hit_rock = 1;
        if (a >= 36 && a <= 52 && position < (action ? 14 : 6)) hit_rock = 1;
        if (hit_rock) {
            sampled = 1;
            judge(0,44,y);
        }
    }
    if (k == (action ? 72 : 84) && !sampled)
        judge(position >= target || travel == 0 ? 2 : 1,56,y);
#elif SCENE == 1
    /* Brake/carve into a drift with B; continuous crystal collection window! */
    velocity = approach(velocity,axis*(held ? 58 : 44),held ? 5 : (axis ? 6 : 8));
    travel += velocity;
    if (travel < 384) { travel = 384; velocity = 0; }
    if (travel > 3712) { travel = 3712; velocity = 0; }
    position = travel >> 4;
    x1 = position-16;
    ghost_x = ghost_step(&ghost,age,position);
    oamSet(45,ghost_x-16,ghost_x ? 168 : 224,0,1,2,0);
    hint = ghost_x ? 12 : (held ? 9 : 1);
    if (!k) sampled = 0;
    target = racing[(leg&3)*96+k];
    y = k <= 86 ? 58+k+(k>>1) : 239;
    oamSet(40,target-15,sampled || k > 86 ? 224 : y-15,192+(((phase>>2)&3)<<2),2,3,0);
    mark(41,target-12,sampled || k > 86 ? 224 : y,12);
    mark(42,target+12,sampled || k > 86 ? 224 : y,13);
    if (k >= 78 && k <= 86 && !sampled) {
        q = accuracy(position,target,16,6);
        if (q) {
            sampled = 1;
            judge(q,target,y);
        } else if (k == 86) {
            sampled = 1;
            judge(0,target,y);
        }
    }
#elif SCENE == 2
    /* Cast (steerable with Left/Right), bite, continuous Nice -> Trophy reel (zero dead zone!). */
    if (!action && axis) {
        aim_shift += axis * 2;
        if (aim_shift < -36) aim_shift = -36;
        if (aim_shift > 36) aim_shift = 36;
    }
    target = 124 + aim_shift + wave[(phase>>1)&127]*2;
    x = 32 + k*2;
    position = x;
    if (press && !action) action = 1;
    if (action == 1 && held && accuracy(x,target,12,5)) {
        action = 2;
        meter = 0;
        if (ready) audioPlaySampleOn(5,0,90,8,4200);
    }
    if (action == 2) {
        position = x = target;
        meter++;
        hint = meter < 4 ? 9 : (meter < 26 ? 10 : 11);
        if (meter == 26 && ready) audioPlaySampleOn(5,0,110,8,5200);
        if (meter > 45 || release) {
            /* Zero dead zone: 4..25 = Nice (1), 26..45 = Trophy Big Fish (3)! */
            q = (meter >= 26 && meter <= 45) ? 3 : ((meter >= 4 && meter < 26) ? 1 : 0);
#ifdef HARBOR
            judge(q,target,180);
#else
            judge(q,target,167);
#endif
            action = meter = 0;
        }
    } else if (release && action) {
        judge(0,target,167);
        action = 0;
    }
    if (action == 1) hint = 9;
#ifdef HARBOR
    /* animate() handles the underwater fish and the leap after a catch. */
    mark(41,target,196,9);
    mark(42,target,163,10);
    mark(43,target,action == 2 ? 158 : 224,8);
#else
    mark(40,x-12,155,128);
    mark(41,target,167,9);
    mark(42,target,action ? 157 : 137,10);
    mark(43,target,action == 2 ? 148-(meter>>1) : 224,8);
#endif
#elif SCENE == 3
    /* Honest orbital focus & capture: quick snap scores Pass (1), focused scores Perfect (2). */
    a = points == 0 ? 32 : (points == 1 ? 64 : 96);
    x = 126 + (spin[a]>>1);
    y = 114 + (spin[(a+32)&127]>>2);
    position = 126 + (spin[phase&127]>>1);
    target = x;
    if (held && meter < 48) meter++;
    if (held) hint = meter < 8 ? 9 : 10;
    b = meter < 16 ? 32-meter : 16;
    mark(40,x-b,y,12);
    mark(41,x+b,y,13);
    mark(42,x,y-19,8);
    if (release && meter) {
        q = accuracy(position,x,18,7);
        b = accuracy(114+(spin[(phase+32)&127]>>2),y,14,6);
        if (b < q) q = b;
        if (q == 2 && meter < 8) q = 1;
        judge(q,x,y);
        meter = 0;
    }
#elif SCENE == 4
    /* Fire jet blocks odd gates. Hovering over an open even gate is NEVER penalized! */
    if (axis < 0 && x1 > 16) x1 -= 3;
    if (axis > 0 && x1 < 208) x1 += 3;
    position = x1+16;
    target = (leg&3)==0 ? 184 : ((leg&3)==1 ? 76 : ((leg&3)==2 ? 142 : 55));
    if (held && meter < 44) meter++;
    else if (!held && meter) meter = meter > 2 ? meter - 2 : 0;
    action = held && meter >= 4 && meter < 44;
    hint = meter == 44 ? 12 : ((leg&1) ? 10 : 9);
    y = 52+k+(k>>1);
    mark(40,position-12,action ? 128 : 157,128);
    mark(41,target-14,y,12);
    mark(42,target+14,y,13);
    mark(43,target-23,y,11);
    mark(44,target+23,y,11);
    fy_jet = (leg&1) ? y-16 : 224;
    if (k == 78) {
        q = accuracy(position,target,14,6);
        judge((!(leg&1) || action) ? q : 0,target,action ? 140 : 169);
    }
#elif SCENE == 5
    /* Smooth multi-station braking: Right = express throttle, B = brake cleanly at marker. */
    target = points == 0 ? 70 : (points == 1 ? 164 : 64);
    a = velocity;
    velocity = approach(velocity, held ? 0 : (axis > 0 ? 52 : 40), held ? 1 : 2);
    travel = (travel + velocity) & 4095;
    position = travel>>4;
    /* The entire train shares this position in scenery(). */
    mark(43,target,149,9);
    mark(44,target,139,8);
    mark(41,(position+(velocity*(velocity-1)>>5))&255,157,12);
    if (a && !velocity) {
        q = accuracy(position,target,15,5);
        action = q ? 1 : (position < target ? 2 : 3);
        judge(q,target,149);
    }
    if (!velocity) hint = action == 1 ? 10 : (action == 2 ? 11 : 12);
#elif SCENE == 6
    /* Real 2x cadence multi-lane rhythm chart synced directly to the 16-tick sequencer downbeat! */
    k = age & 31;
    {
        u16 lane = (age >> 5) % 3;
        x = 56 + lane*72;
        y = 48 + k*4;
        if (!k) sampled = 0;
        hint = 9 + lane;
        target = 16;
        position = k;
        oamSet(40,x-15,sampled || k > 24 ? 224 : y-15,192+(((phase>>2)&3)<<2),2,3,0);
        mark(41,x-9,112,12);
        mark(42,x+9,112,13);
        mark(43,x,112,9);
        a = pad & ~last & (KEY_LEFT|KEY_B|KEY_RIGHT);
        b = lane == 0 ? KEY_LEFT : (lane == 1 ? KEY_B : KEY_RIGHT);
        if (age && !sampled && ((a && k >= 8) || k == 24)) {
            sampled = 1;
            judge(a == b ? accuracy(k,16,6,2) : 0,x,112);
        }
    }
#elif SCENE == 7
    /* Real 2-axis seaplane flight (Left/Right + Up/Down altitude), manual B boost & pier collision! */
    if (axis < 0 && x1 > 8) x1 -= 2;
    if (axis > 0 && x1 < 216) x1 += 2;
    if ((pad & KEY_UP) && alt > -16) alt--;
    if ((pad & KEY_DOWN) && alt < 14) alt++;
    if (held && !bonus_ticks) bonus_ticks = 2;
    position = x1+16;
    k = phase&127;
#ifdef DIRECTED
    axis = gate_x[phase&1023] + ((lean * (s16)gate_shift[phase&1023]) >> 4);
    /* Real stone aqueduct pier collision when flying under close bridge spans! */
    if (span >= 24 && !pier_hit) {
        s16 px_off = span > 26 ? (span-26)*14 : 0;
        s16 pier_l = 64 - 16 - px_off + 16;
        s16 pier_r = 192 - 16 + px_off + 16;
        if ((position >= pier_l - 14 && position <= pier_l + 14) ||
            (position >= pier_r - 14 && position <= pier_r + 14)) {
            pier_hit = 20;
            judge(0,position,152+alt);
        }
    }
    if (pier_hit) pier_hit--;
#else
    axis = gate_x[(phase&896) + (k>104 ? 104 : k)] + ((lean * (s16)gate_shift[k]) >> 4);
#endif
    target = axis < 17 ? 17 : (axis > 239 ? 239 : axis);
    y = gate_y[phase&1023];
    a = 7+(k>>3);
    if (k > 104) y = 224;
    if (bonus_ticks) hint = 10;
    else if (k >= 64 && k < 104 && !accuracy(position,target,19,6))
        hint = position > target ? 11 : 12;
    mark(40,target-a,y,12);
    mark(41,target+ a,y,13);
    mark(42,target,y,9);
    mark(43,target,k > 104 ? 224 : y-a,8);
    if (k == 104) {
        q = accuracy(position,target,19,6);
        if (q == 2) bonus_ticks = 12;
        judge(q,target,y);
    }
#elif SCENE == 8
    /* Catch works ANYTIME the star is sunlit; fresh emergence scores Perfect (2)! */
    if (axis < 0 && x1 > 8) x1 -= 3;
    if (axis > 0 && x1 < 216) x1 += 3;
    position = x1+16;
    target = (points == 0 ? 54 : (points == 1 ? 201 : 67)) + wave[phase&127];
    a = (phase>>2)&31;
    b = target >= sun_left[a] && target <= sun_right[a];
    if (!b) { action = 1; meter = 0; }
    else if (action == 1) {
        action = 2;
        meter = 30;
    }
    if (meter) {
        meter--;
        if (!meter) action = 0;
    }
    hint = !b ? 10 : (action == 2 ? 11 : 9);
    mark(40,position,110,9);
    mark(41,target,b ? 110 : 224,8);
    if (press) {
        q = b ? accuracy(position,target,15,5) : 0;
        if (q == 2 && action != 2) q = 1;
        if (q) action = meter = 0;
        judge(q,target,110);
    }
#elif SCENE == 9
    /* Active moving comet corridor! Track the live oscillating lane & hold B to link. */
    if (pad_keys[1] & (KEY_UP | KEY_DOWN)) linked = 1;
    target = (points == 0 ? 112 : (points == 1 ? 136 : 88)) + (wave[(phase>>2)&127]>>1);
    position = x1;
    mark(40,78,target,12);
    mark(41,178,target,13);
    mark(42,128,target,8);
    a = accuracy(x1,target,12,5);
    b = linked ? accuracy(x2,target,12,5) : a;
    if (held) meter = sync_charge(meter,a && b,20);
    hint = !a || !b ? 11 : (meter == 20 ? 10 : (held ? 12 : 9));
    mark(43,128,133-(meter<<1),meter == 20 ? 8 : 9);
    if (release && held_time) {
        judge(meter == 20 && a && b ? (a < b ? a : b) : 0,128,target);
        meter = 0;
    }
#endif
    held_time = held ? held_time+1 : 0;
    if (++cycle == 96) { cycle = 0; leg++; }
    if (++age >= ROUND_TICKS && playing == 1) {
        playing = 3;
        timed_out++;
    }
}
