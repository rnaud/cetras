/* Aurora Run. Positive Z points away from the camera. Each mesh has
 * a 64x48 local viewport. The SNES projects vertices and paints faces. */
#include <snes.h>
#include <snes/audio.h>
#include <snes/hdma.h>


extern void facet(u16 a, u16 b, u16 c, u16 ink);
volatile u16 probe[24];
s16 x, y, bank, pitch, tx, ty, range, aiming, spin;
s16 sx, sy, laser_x, laser_y, eshot_x, eshot_y, eshot_z, eshot_vx, eshot_vy;
s16 eshot2_x, eshot2_y, eshot2_z, eshot2_vx, eshot2_vy;
s16 pick_x, pick_y, pick_z;
u16 mode, tick, age, score, lost, firing, last, paused, boom, ready, seq;
u16 eshot_live, eshot2_live, hit_flash, boss_hp, boss_flash, pick_live, boost_ticks;
u8 rock_dead[6];
u16 projected[40], clipped, turns, sounds, nose, redraws, previous_pose;
#include "scene.h"
#define PORT(n) (*(volatile u8 *)(n))

/* Vertices follow the bevels of the hangar sheet. The wing tips and
 * engine bells are near the camera, the cockpit and nose farther out. */
extern void project_hull(s16 pitch_angle, s16 roll_angle);
#define FACE(a,b,c,k) facet(projected[a],projected[b],projected[c],k)
static void point(u16 i, s16 rx, s16 ry, s16 depth, u16 cx) {
    s16 u,v,m;
    m = scale[depth];
    u = 32 + ((rx*m)>>6);
    v = 24 + ((ry*m)>>6);
    if (u<0 || u>63 || v<0 || v>47) {
        clipped++;
        if (u<0) u=0;
        if (u>63) u=63;
        if (v<0) v=0;
        if (v>47) v=47;
    }
    projected[i] = (v<<8) | (u+cx);
}

static void pilot(void) {
    project_hull(pitch+12,bank&127);
    paint_hull();
    nose = projected[0];
    sx = projected[15];
    sy = projected[16];
}

static void drone(void) {
    u16 k,i;
    s16 dx,dz,xx,yy;
    /* Rotating hexagonal equator and two poles. Cull the rear half
     * using the projected winding of each pair of visible faces. */
    point(0,0,-16,range,64);
    point(1,0,16,range,64);
    for (i=2;i<8;i++) {
        k = (spin+(i-2)*128/6)&127;
        dx = sine[k]>>2;
        dz = sine[(k+32)&127]>>2;
        point(i,dx,0,range+dz,64);
    }
    projected[8]=projected[2];
    for (i=2;i<8;i++) {
        if ((projected[i]&255)<(projected[i+1]&255)) continue;
        FACE(0,i,i+1,i);
        FACE(1,i,i+1,10-i);
    }
    xx = (sine[(spin+32)&127]>>4);
    yy = (sine[spin&127]>>4);
    point(9,-26,yy,range+xx,64);
    point(10,26,-yy,range-xx,64);
    point(11,0,-5,range-17,64);
    point(12,0,5,range-17,64);
    point(13,-5,0,range-17,64);
    point(14,5,0,range-17,64);
    FACE(9,11,13,10); FACE(10,12,14,4);
    FACE(9,12,13,3); FACE(10,11,14,11);
    FACE(11,12,13,11); FACE(11,12,14,13);
}

static void dreadnought(void) {
    /* Wave 3 3D Polygon Dreadnought Boss: wide swept armored wings, twin
     * prow cannons, and a pulsing central reactor core (clipped-safe inside 64x48). */
    s16 wob = sine[spin & 127] >> 5;
    s16 rz = range < 92 ? 92 : range;
    point(0, 0, -10, rz, 64);
    point(1, 0, 10, rz, 64);
    point(2, -19, -3 + wob, rz + 4, 64);
    point(3, 19, -3 - wob, rz + 4, 64);
    point(4, -15, 8 + wob, rz + 6, 64);
    point(5, 15, 8 - wob, rz + 6, 64);
    point(6, -9, -7, rz - 6, 64);
    point(7, 9, -7, rz - 6, 64);
    point(8, -9, 7, rz - 6, 64);
    point(9, 9, 7, rz - 6, 64);
    point(10, 0, -5, rz - 10, 64);
    point(11, 0, 5, rz - 10, 64);
    point(12, -5, 0, rz - 10, 64);
    point(13, 5, 0, rz - 10, 64);
    FACE(0, 2, 6, 3); FACE(0, 3, 7, 4);
    FACE(2, 4, 8, 5); FACE(3, 5, 9, 6);
    FACE(1, 4, 8, 2); FACE(1, 5, 9, 7);
    FACE(0, 6, 7, 9); FACE(1, 8, 9, 8);
    FACE(6, 8, 12, 10); FACE(7, 9, 13, 11);
    FACE(10, 11, 12, boss_flash ? 15 : 13);
    FACE(10, 11, 13, boss_flash ? 15 : 14);
}

static void mesh(u16 id,s16 px,s16 py,u16 tile,u16 pal) {
    oamSet(id,px-32,py-24,tile,pal,3,0);
    oamSet(id+1,px,py-24,tile+4,pal,3,0);
    oamSet(id+2,px-32,py+8,tile+64,pal,3,0);
    oamSet(id+3,px,py+8,tile+68,pal,3,0);
}

static void label(u16 id,u16 tile,u16 px,u16 py) {
    oamSet(id,px,py,192+tile,0,3,0);
}
static void sound(u16 hz,u16 strength,u16 pan) {
    if (ready) {
        audioPlaySampleEx(0,strength,pan,hz);
        sounds++;
    }
}
static void reset(void) {
    u16 i;
    score=lost=firing=age=boom=paused=eshot_live=eshot2_live=hit_flash=0;
    boss_hp=2; boss_flash=pick_live=boost_ticks=0;
    for (i=0;i<6;i++) rock_dead[i]=0;
    x=128; y=178; bank=pitch=0; range=202;
    mode=1; turns++;
}
static void control(u16 pad) {
    s16 dx,dy;
    if ((pad&KEY_B) && !(last&KEY_B) && mode!=1) reset();
    if ((pad&KEY_START) && !(last&KEY_START) && mode==1) paused^=1;
    last=pad;
    if (paused) return;
    tick++;
    spin=(spin+3)&127;
    if (mode==1) {
        dx=(pad&KEY_RIGHT ? 1:0)-(pad&KEY_LEFT ? 1:0);
        dy=(pad&KEY_DOWN ? 1:0)-(pad&KEY_UP ? 1:0);
        x+=dx*5; y+=dy*4;
        if (x<34) x=34;
        if (x>222) x=222;
        if (y<124) y=124;
        if (y>196) y=196;
        if (hit_flash) hit_flash--;
        if (boss_flash) boss_flash--;
        if (boost_ticks) boost_ticks--;
        if (bank<dx*9) bank++;
        if (bank>dx*9) bank--;
        if (pitch<dy*5) pitch++;
        if (pitch>dy*5) pitch--;
        age++;
    } else {
        bank=sine[tick&127]>>3;
        x=128+(sine[(tick+20)&127]>>1);
        y=178+(sine[(tick*2)&127]>>3);
    }
    if (boom) {
        if (firing) firing--;
        if (!--boom) {
            if (score>=5) mode=2;
            else if (score==4) boss_hp=2;
            range=202;
        }
        return;
    }
    if (mode==1) {
        range-=2;
        /* Wave 2+: spawn Shield/Turbo pickup drifting down the flight lane */
        if (score>=1 && !pick_live && range==170) {
            pick_live=1;
            pick_z=176;
            pick_x=128+((sine[(score*41+24)&127])>>2);
            pick_y=156+(sine[(score*23)&127]>>3);
        }
        if (pick_live) {
            pick_z-=3;
            if (pick_z<=48) {
                s16 px=pick_x-x, py=pick_y-y;
                if (px<0) px=-px;
                if (py<0) py=-py;
                pick_live=0;
                if (px<=22 && py<=20) {
                    if (lost) lost--;
                    boost_ticks=90;
                    sound(4800,104,x>>4);
                }
            }
        }
        if (range==152 && !eshot_live) {
            /* Drones fire single aimed bolt; Wave 3 Dreadnought fires twin spread salvos! */
            eshot_live=1;
            eshot_z=152;
            eshot_x=tx;
            eshot_y=ty;
            eshot_vx=(x-tx)>>4;
            eshot_vy=(y-ty)>>4;
            if (score==4 && !eshot2_live) {
                eshot2_live=1;
                eshot2_z=152;
                eshot2_x=tx+10;
                eshot2_y=ty;
                eshot2_vx=eshot_vx+1;
                eshot2_vy=eshot_vy;
                eshot_x-=10;
                eshot_vx-=1;
            }
            sound(2200,72,tx>>4);
        }
        if (range<79) {
            range=202;
            if (++lost==3) mode=3;
            sound(512,96,8);
        }
    } else {
        range=104+(sine[tick&127]>>2);
        eshot_live=eshot2_live=pick_live=0;
    }
    if (eshot_live) {
        eshot_z-=5;
        eshot_x+=eshot_vx;
        eshot_y+=eshot_vy;
        if (eshot_z<=48) {
            s16 ex=eshot_x-x, ey=eshot_y-y;
            if (ex<0) ex=-ex;
            if (ey<0) ey=-ey;
            eshot_live=0;
            if (mode==1 && ex<=14 && ey<=12 && !hit_flash) {
                hit_flash=10;
                if (++lost==3) mode=3;
                sound(440,120,8);
            }
        }
    }
    if (eshot2_live) {
        eshot2_z-=5;
        eshot2_x+=eshot2_vx;
        eshot2_y+=eshot2_vy;
        if (eshot2_z<=48) {
            s16 ex=eshot2_x-x, ey=eshot2_y-y;
            if (ex<0) ex=-ex;
            if (ey<0) ey=-ey;
            eshot2_live=0;
            if (mode==1 && ex<=14 && ey<=12 && !hit_flash) {
                hit_flash=10;
                if (++lost==3) mode=3;
                sound(440,120,8);
            }
        }
    }
    /* A rail in camera space. Aiming follows both axes of the pilot. */
    dx=sine[((score+lost)*37+(age>>1)+16)&127];
    dy=sine[(age*2+32)&127]>>2;
    tx=128+((dx*scale[range])>>6);
    ty=91+((dy*scale[range])>>6);
    aiming=x-tx;
    if (aiming<0) aiming=-aiming;
    dy=y-86-ty;
    if (dy<0) dy=-dy;
    if (firing) firing--;
    if (mode==1 && (pad&KEY_Y) && !firing) {
        firing=boost_ticks ? 3 : 5;
        laser_x=x; laser_y=y;
        sound(boost_ticks ? 4320 : 3680,75,x>>4);
        if (aiming<=(score==4 ? 22 : 16) && dy<=(score==4 ? 18 : 14) && range<=148) {
            if (score==4 && boss_hp>1) {
                boss_hp--;
                boss_flash=6;
                sound(1480,108,tx>>4);
            } else {
                score++;
                boom=11;
                eshot_live=eshot2_live=0;
                sound(744,115,8);
            }
        }
    }
}

static void draw(void) {
    u16 i,k;
    s16 dx,dy,z,m;
    /* A native 128x48 bitplane surface in high WRAM. Clear through the
     * WRAM port with a fixed ROM source, outside the VRAM upload. */
    k=1+((bank+9)<<4)+pitch+5;
    if (previous_pose!=k) {
        PORT(0x2181)=0; PORT(0x2182)=32; PORT(0x2183)=1;
        dmaTransfer(1,8,ct_zero,0x80,3072);
        pilot();
        previous_pose=k;
        redraws++;
    } else {
        /* Leave the already shaded left half of each row untouched. */
        for (i=32;i<44;i+=2) {
            PORT(0x2181)=0; PORT(0x2182)=i+1; PORT(0x2183)=1;
            dmaTransfer(1,8,ct_zero,0x80,256);
        }
    }
    mesh(0,x,y,0,hit_flash && (tick&1) ? 3 : (boost_ticks && (tick&2) ? 2 : 0));
    if (eshot_live && mode==1)
        oamSet(66,eshot_x-4,eshot_y-4,128,3,3,0);
    else oamHide(66);
    if (eshot2_live && mode==1)
        oamSet(67,eshot2_x-4,eshot2_y-4,128,3,3,0);
    else oamHide(67);
    if (pick_live && mode==1)
        oamSet(68,pick_x-4,pick_y-4,132,(tick&2)?4:2,3,0);
    else oamHide(68);
    if (boom) {
        oamHideRange(4,4);
        oamSet(8,tx-16,ty-16,136,3,3,(tick&1)?OBJ_FLIPX:0);
        for (i=0;i<6;i++) {
            k=(i*21+tick)&127;
            dx=(sine[k]*(13-boom))>>5;
            dy=(sine[(k+32)&127]*(13-boom))>>5;
            oamSet(60+i,tx+dx-4,ty+dy-4,128,2,3,0);
        }
    } else {
        if (score==4 && mode==1) dreadnought();
        else drone();
        mesh(4,tx,ty,8,boss_flash ? 3 : (score==4 ? 2 : 1));
        oamHide(8);
        oamHideRange(60,6);
    }
    oamSet(9,x-16,y-102,140,range<=145 ? 4:6,3,0);
    for (i=0;i<2;i++) {
        k=i ? sy:sx;
        oamSet(10+i,x-36+(k&255),y-22+(k>>8)+(tick&1),132,2,3,0);
    }
    if (firing && !boom) {
        for (i=0;i<4;i++)
            oamSet(12+i,laser_x-4+((i&1)?5:-5),laser_y-10-((6-firing)*13)-(i<<2),128,2,3,0);
    } else oamHideRange(12,4);
    for (i=0;i<16;i++) {
        z=164-((tick*4+i*37)&127);
        dx=(((s16)((i*53)&127)-64)*scale[z])>>5;
        dy=(((s16)((i*33)&63)-32)*scale[z])>>5;
        if (dx< -130 || dx>130 || dy< -100 || dy>108) oamHide(16+i);
        else oamSet(16+i,124+dx,104+dy,128,2,2,0);
    }
    /* Project scenery from two outside lanes. Size follows the same
     * camera depth as position, with a mip chosen from the rock sheet. */
    for (i=0;i<6;i++) {
        z=210-((tick*3+i*31)%180);
        if (z>204) rock_dead[i]=0;
        m=scale[z];
        dx=((i&1 ? 76:-78)*m)>>6;
        dy=((i==0 || i==3 ? -42:(i<3 ? 49:22))*m)>>6;
        dx-=(x-128)>>3;
        if (rock_dead[i] || dx< -143 || dx>143) oamHide(48+i);
        else {
            s16 rx=128+dx, ry=102+dy;
            if (mode==1 && firing==5 && z<=135) {
                s16 adx=rx-laser_x, ady=ry-(laser_y-86);
                if (adx<0) adx=-adx;
                if (ady<0) ady=-ady;
                if (adx<=18 && ady<=18) {
                    rock_dead[i]=1;
                    sound(920,90,rx>>4);
                    oamHide(48+i);
                    continue;
                }
            }
            if (mode==1 && z<=44 && !hit_flash) {
                s16 hdx=rx-x, hdy=ry-y;
                if (hdx<0) hdx=-hdx;
                if (hdy<0) hdy=-hdy;
                if (hdx<=14 && hdy<=14) {
                    rock_dead[i]=1;
                    hit_flash=10;
                    if (++lost==3) mode=3;
                    sound(440,120,8);
                    oamHide(48+i);
                    continue;
                }
            }
            k=(m-24)>>3;
            if (k>7) k=7;
            oamSet(48+i,112+dx,86+dy,256+((k&4)<<4)+((k&3)<<2),
                   5,2,i&1 ? OBJ_FLIPX:0);
        }
    }
    label(32,score+27,10,14);
    label(33,5+27,50,14);
    label(34,3-lost+27,238,14);
    label(54,15,26,14);
    label(55,6,34,14);
    label(56,8,202,14);
    label(57,21,210,14);
    label(58,12,218,14);
    label(59,12,226,14);
    k=paused ? 4:mode;
    for (i=0;i<12;i++) label(35+i,captions[k*12+i],80+i*8,14);
}

int main(void) {
    u16 i;
    consoleInit();
    setScreenOff();
    ready=audioInit()==AUDIO_OK && audioLoadSample(0,ct_tone,TONE_SIZE,0)==AUDIO_OK;
    oamInit(OBJ_SIZE8_L32,3);
    for (i=0;i<10;i++) oamSetSize(i,1);
    for (i=48;i<54;i++) oamSetSize(i,1);
    setMode(1,0);
    dmaCopyVram(ct_sky0,0,SKY0_SIZE);
    dmaCopyVram(ct_sky1,8192,SKY1_SIZE);
    dmaCopyVram(ct_grid,0x5000,GRID_SIZE);
    dmaFillVRAM(0,0x6000,4096);
    dmaCopyVram(ct_rocks,0x7000,ROCKS_SIZE);
    dmaCopyVram(ct_effects,0x6800,EFFECTS_SIZE);
    dmaCopyVram(ct_glyphs,0x6c00,GLYPHS_SIZE);
    dmaCopyCGram(ct_colors,0,512);
    /* BG1 scroll shares the Mode 7 multiply latch. Use BG2 for
     * per-scanline scroll even though this is a Mode 1 display. */
    bgSetGfxPtr(1,0);
    bgSetMapPtr(1,0x5000,SC_64x32);
    bgSetScroll(1,0,0);
    setMainScreen(18);
    setSubScreen(0);
    hdmaSetup(6,2,HDMA_DEST_BG2HOFS,ct_parallax+8192);
    hdmaEnable(6);
    setScreenOn();
    while (1) {
        control(pad_keys[0]);
        if (!paused) {
            if (!(tick&3)) sound(tune[(tick>>2)&15],67,8);
            draw();
        } else {
            for (i=0;i<12;i++) label(35+i,captions[48+i],80+i*8,14);
        }
        probe[0]=++seq; probe[1]=tick; probe[2]=frame_count;
        probe[3]=mode; probe[4]=score; probe[5]=lost; probe[6]=age;
        probe[7]=x; probe[8]=y; probe[9]=bank+16; probe[10]=pitch+16;
        probe[11]=tx; probe[12]=ty; probe[13]=range;
        probe[14]=boom; probe[15]=firing; probe[16]=paused;
        probe[17]=dma_unsafe_count; probe[18]=clipped; probe[19]=turns;
        probe[20]=sounds; probe[21]=nose;
        probe[22]=redraws; probe[23]=sx;
        hdmaSetTable(6,ct_parallax+(((x-128)/7+16)<<9));
        WaitForVBlank();
        if (!paused) dmaCopyVram((const u8 *)0x7f2000L,0x6000,3072);
    }
}
