/* Extra OBJ pass. Reserve slots 74..81 for the pickup and 82..107 for scenery. */
static void scenery_init(void) {
    u16 i;
#ifdef DIRECTED
#if SCENE == 7
    for (i = 96; i < 124; i++) oamSetSize(i,1);
#ifdef REEF
    oamSetSize(0,1);
    oamSetSize(1,1);
    for (i = 124; i < 128; i++) oamSetSize(i,1);
#endif
#else
    for (i = 0; i < 3; i++) oamSetSize(i,1);
#endif
#endif
    for (i = 82; i < 90; i++)
        oamSetSize(i, 1);
#if SCENE == 1 || SCENE == 6
    oamSetSize(40, 1);
#elif SCENE == 5
    oamSetSize(108,1);
    oamSetSize(109,1);
    for (i = 45; i <= 47; i++) oamSetSize(i, 1);
#endif
}

static void scenery(void) {
    u16 i, k, a, b, x, y;
    k = phase & 127;
    a = b = x = y = 0;
    (void)k; (void)a; (void)b; (void)x; (void)y;
#ifdef HARBOR
    /* Leave the sky clear. The beam and reflected surface supply the motion. */
    if (clean_view) oamHideRange(41,3);
#elif defined(TERMINAL)
    /* A distant airship crosses the skyline on a slower clock. */
    x = ((phase>>1)+94)&255;
    y = 32+(wave[(phase>>1)&127]>>2);
    oamSet(82,x,y,204,7,2,0);
    if (x>224) oamSet(87,x-256,y,204,7,2,0);
    else oamHide(87);
    /* The lantern pole occupies the front three slots. Its pair of lights
     * warms each coach. Its broken reflection keeps a cool water palette. */
    for (i = 0; i < 3; i++) {
        if (!span || pan < -31 || pan > 255) oamHide(i);
        else oamSet(i,pan,68-(lift>>1)+(i<<5),192+(i<<2),6,3,0);
    }
    if (clean_view || playing!=1) oamHideRange(41,4);
    oamHideRange(108,2);
    for (i = 0; i < 4; i++) {
        s16 gap;
        u16 slot,ink;
        slot = i ? 44+i : 40;
        x = ((playing ? position : phase*2) - (i<<5) - 16)&255;
        gap = (s16)x-pan;
        if (gap<0) gap = -gap;
        if (gap>128) gap = 256-gap;
        ink = !span || gap>64 ? 1 : (gap>40 ? 2 : (gap>18 ? 3 : 4));
        a = 128+(i<<2);
        b = 5;
        y = 207+(wave[(phase*2+i*9)&127]>>3);
        oamSet(slot,x,133,a,ink,3,0);
        oamSet(83+i,x,y,a+256,b,2,0);
        if (x>224) {
            oamSet(108,x-256,133,a,ink,3,0);
            oamSet(109,x-256,y,a+256,b,2,0);
        }
    }
#elif SCENE == 0 || SCENE == 2 || SCENE == 5 || SCENE == 8
    for (i = 0; i < 6; i++) {
        x = (43*i-(phase>>2))&255;
        y = 19 + i*5 + (wave[(k+i*7)&127]>>2);
        oamSet(90+i,x,y,112+((phase>>3)&3),2,2,0);
    }
#if SCENE == 5
#ifdef DIRECTED
    /* A close bridge tower crosses in front of the train. */
    for (i = 0; i < 3; i++) {
        if (!span || pan < -31 || pan > 255) oamHide(i);
        else oamSet(i,pan,68-(lift>>1)+i*32,132+(i<<2),6,3,0);
    }
#define CAR_INK 4
#define MIRROR_INK 5
#else
#define CAR_INK 0
#define MIRROR_INK 3
#endif
    oamSet(82,(phase>>1)&255,18+(wave[k]>>2),192,2,3,0);
    /* Keep the nose at the stopping marker. The trailing cars wrap
     * independently. Reflect across the deck using cool OBJ ink and
     * displace each reflection with the surface wave. */
    oamHideRange(108,2);
    for (i = 0; i < 4; i++) {
        x = ((playing ? position : phase*2) - i*32 - 16)&255;
        a = i == 3 ? OBJ_FLIPX : 0;
        b = (phase*2 + i*9)&127;
        oamSet(40+i+(i ? 4 : 0),x,133,128,CAR_INK,3,a);
        y = 167+(wave[(b+31)&127]>>3);
        oamSet(83+i,x+(wave[b]>>2),y,128,MIRROR_INK,2,a|OBJ_FLIPY);
        if (x > 224) {
            oamSet(108,x-256,133,128,CAR_INK,3,a);
            oamSet(109,x-256+(wave[b]>>2),y,128,MIRROR_INK,2,a|OBJ_FLIPY);
        }
    }
#elif SCENE == 0
    for (i = 0; i < 12; i++) {
        a = (k+i*17)&127;
        oamSet(96+i,(19*i-phase)&255,191-a,116+(a&3),2,2,0);
    }
#elif SCENE == 8
    for (i = 0; i < 6; i++)
        oamSet(82+i,((i*52-(phase>>1))&255)-16,9+(i*13&31),192+((i&3)<<2),3,2,0);
#elif SCENE == 2
    for (i = 0; i < 6; i++) {
        a = (k+41*i)&127;
        oamSet(96+i,80+((a*7)&63),131+i*10,116+((a>>2)&3),2,2,0);
    }
#endif
#elif SCENE == 1
    for (i = 0; i < 10; i++) {
        a = (phase*2+i*19)&63;
        b = 13+a+(a>>1);
        oamSet(90+i,124+((i&1)?b:-b),124+a,116+(a>>4),2,2,0);
    }
#elif SCENE == 3 || SCENE == 9
    for (i = 0; i < 5; i++) {
        a = ((phase>>1) + i*19)&127;
        x = (47*i-(phase>>(i&1)))&255;
        y = 18+(i*35)+(wave[a]>>1);
#if SCENE == 9
        /* Keep the central flight lanes clear at both pad limits. */
        if (i == 2 || i == 3) y = 224;
#endif
        oamSet(82+i,x-16,y,192+((i&3)<<2),3,1,0);
    }
#if SCENE == 3
    for (i = 0; i < 16; i++) {
        a = ((phase>>2)+(i<<3))&127;
        oamSet(90+i,122+(spin[a]>>1),110+(spin[(a+32)&127]>>2),116+(i&1),3,2,0);
    }
#else
    for (i = 0; i < 8; i++) {
        x = 66+(i<<4);
        y = glow ? x1-4 : 224;
        oamSet(90+i,x,y,124+(i&1),2,2,0);
    }
#endif
#elif SCENE == 4
    for (i = 0; i < 3; i++) {
        a = ((phase>>2)+i)&3;
        if (playing == 1 && (leg&1) && i == 1)
            oamSet(83,target-16,fy_jet,132+(a==3?4:a<<2),2,2,0);
        else
            oamSet(82+i,7+i*103,146+(wave[(k+i*21)&127]>>1),132+(a==3?4:a<<2),2,1,0);
    }
#elif SCENE == 6
    for (i = 0; i < 16; i++) {
        a = (k+i*8)&127;
        oamSet(90+i,4+(i<<4),98+(spin[a]>>1),116+((a>>3)&3),2,2,0);
    }
#elif SCENE == 7
#ifdef REEF
    /* lean < 0 steers right: 192 is the bank-right pose, 136 the bank-left
     * one (reef.py fleet rows 2 and 1). */
    a = lean < -1 ? 192 : (lean > 1 ? 136 : 128);
    oamSet(0,x1-16,152+alt,a,pier_hit && (phase&2) ? 7 : 2,3,0);
    oamSet(1,x1+16,152+alt,a+4,pier_hit && (phase&2) ? 7 : 2,3,0);
#else
    /* Separate the two wing tips from the fuselage using the original
     * 8px cells. Empty corners cost no sprite slots on the horizon. */
    for (i = 0; i < 4; i++) {
        oamSet(i,x1+8,152+alt+i*8,193+i*16,2,3,0);
        oamSet(i+4,x1+16,152+alt+i*8,194+i*16,2,3,0);
    }
    for (i = 0; i < 2; i++) {
        oamSet(8+i,x1,160+alt+i*8+(lean>>1),208+i*16,2,3,0);
        oamSet(10+i,x1+24,160+alt+i*8-(lean>>1),211+i*16,2,3,0);
    }
#endif
#ifdef DIRECTED
    /* Reserve the full width only while the truss owns these scanlines.
     * Each 32px cell is cropped from a resized copy of the same span. */
#ifdef REEF
#define PIER_X 16
#define STONE 1
#else
#define PIER_X 0
#define STONE 6
#endif
    if (span) {
        oamHideRange(83,7);
        if (span < 18) {
            y = 35-span;
            for (i = 0; i < 8; i++) {
                a = span < 9 ? 256+((i&1)<<2) : 320+((i%3)<<2);
                oamSet(96+i,i<<5,y,a,STONE,2,0);
            }
            oamHideRange(104,20);
            if (span < 9) {
                for (i = 0; i < 4; i++)
                    oamSet(112+i,32-PIER_X+(i<<6),y+32,264,STONE,2,0);
            } else {
                for (i = 0; i < 3; i++) {
                    oamSet(112+i,80-PIER_X+i*96,y+32,268,STONE,2,0);
                    oamSet(115+i,80-PIER_X+i*96,y+64,268,STONE,2,0);
                }
            }
        } else {
#ifdef REEF
            y = span >= 26 ? 192 : 240-6*(span-18);
#else
            y = span == 31 ? 192 : 240-4*(span-18);
#endif
            for (i = 0; i < 8; i++) {
                a = 384+((i&3)<<2);
                oamSet(96+i,i<<5,y>=225 ? y : 224,a,STONE,2,0);
                oamSet(104+i,i<<5,y>=193 ? y+32 : 224,a+64,STONE,2,0);
            }
            for (i = 0; i < 6; i++) {
                a = (y+64+(i<<5))&255;
                if (a < 192 && i < 3+((span-18)>>2)) {
                    x = span > 26 ? (span-26)*14 : 0;
                    oamSet(112+i,64-PIER_X-x,a,332,STONE,2,0);
                    oamSet(118+i,192-PIER_X+x,a,332,STONE,2,0);
                } else {
                    oamHide(112+i);
                    oamHide(118+i);
                }
            }
        }
    } else {
        oamHideRange(96,28);
#ifndef REEF
        for (i = 0; i < 4; i++)
            oamSet(83+i,((i*66-(phase>>1)+lean*3)&255)-12,
                   1+(i*13&15),196+((i&1)<<2),3,3,0);
        for (i = 0; i < 3; i++)
            oamSet(87+i,((i*85-phase+lean*4)&255)-12,
                   26+lift*4+(i<<2),196+((i&1)<<2),3,2,0);
#endif
    }
#undef STONE
#undef PIER_X
#ifdef REEF
    /* Reflections begin at the same coordinate as the last stone row. */
    oamHideRange(124,4);
    if (span && span<26) {
        b = wave[(phase*3)&127]>>4;
        if (span<9) {
            for (i = 0; i < 4; i++)
                oamSet(124+i,16+(i<<6)+b,y+64,0,6,1,0);
        } else if (span<18) {
            oamSet(124,64+b,y+96,0,6,1,0);
            oamSet(125,160+b,y+96,0,6,1,0);
        } else {
            a = ((y+64)&255)+96+(((span-18)>>2)<<5);
            oamSet(124,48+b,a,204,6,1,0);
            oamSet(125,176+b,a,204,6,1,0);
        }
    }
    if (lift<15)
        oamSet(82,x1+12+lift,173+lift+(alt>>1),200,5,1,0);
    else oamHide(82);
#else
    if (lift<9 && !span)
        oamSet(82,x1+5+lift,164+2*lift,192,5,1,0);
    else oamHide(82);
#endif
#else
    for (i = 0; i < 7; i++)
        oamSet(83+i,((i*44-(phase>>1)+lean*3)&255)-12,1+(i*13&15),196+((i&1)<<2),3,3,0);
#endif
    /* A ring of running lights expands with perspective. */
#ifdef DIRECTED
    /* Keep the projected ring. Drop the redundant reticle on the truss. */
    if (clean_view || playing != 1 || span) oamHideRange(40,4);
#else
    if (clean_view || playing != 1) oamHideRange(40,4);
#endif
    if (playing == 1 && k <= 121) {
#ifdef DIRECTED
        b = k > 104 ? 168+(k-104)*4 : gate_y[phase&1023];
        x = k > 104 ? 22+(k-104)*4 : gate_radius[phase&1023];
#else
        b = k > 104 ? 168+(k-104)*4 : gate_y[k];
        x = k > 104 ? 22+(k-104)*4 : (b>>3)+1;
#endif
        for (i = 0; i < 16; i++) {
            a = i<<3;
            y = b-4+((wave[(a+32)&127]*(s16)x)>>4);
            oamSet(12+i,target-4+((wave[a]*(s16)x)>>4),
                   y<224 ? y : 224,
                   4+(((phase>>2)+i)&1),0,2,0);
        }
    } else oamHideRange(12,16);
#ifndef REEF
    for (i = 0; i < 5; i++)
        oamSet(90+i,x1+14+((lean*(s16)i)>>1),177+i*4,120+((phase+i)&3),2,2,0);
#endif
#endif
    /* Emit a small, finite radial burst at the contact, never on the HUD. */
#if SCENE == 9
    /* The two exhaust trails, ship silhouettes and link already share one row. */
    for (i = 0; i < 4; i++) {
        a = i<<5;
#else
    for (i = 0; i < 8; i++) {
        a = i<<4;
#endif
        x = fx + ((wave[a]*(18-glow))>>3);
        y = fy + ((wave[(a+32)&127]*(18-glow))>>3);
        oamSet(74+i,x-4,glow && y<196 ? y-4 : 224,116+(glow>>3),2,3,0);
    }
}
