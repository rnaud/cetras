"""Bank-local, direct HDMA tables. Each animated table fits a 512-byte slot."""
from math import cos, sin, tau, exp, sqrt
from random import Random

import numpy as np

from .worlds import inks


def table(rows):
    # High bit toggles a transfer on every line. End with an explicit terminator.
    assert len(rows) == 224
    return b"".join(bytes([128+len(rows[i:i+112])])+b"".join(rows[i:i+112])
                    for i in (0,112)) + bytes(1)


def zones(rows):
    """Use hold counts for a few large constant bands. No per-line DMA."""
    data = bytearray()
    start = 0
    while start<len(rows):
        end = start+1
        while end<len(rows) and end-start<127 and rows[start]==rows[end]:
            end += 1
        data.append(end-start)
        data.extend(rows[start])
        start = end
    return bytes(data)+bytes(1)


def pair(value):
    return (round(value)&65535).to_bytes(2, "little")


def bend(y, t):
    return round(49*sin(t)*sin((y-127)*.035)+8*sin(t*2)*sin((y-127)*.07))


def coast(j):
    return round(64+sin(j*tau/64)*9+cos(j*tau/32)*2)


def aperture(y, t):
    radius = 74 + 13*cos(t*2)
    cx = 128+37*sin(t)
    a = radius**2 - (y-106-8*sin(t*2))**2
    return (int(cx-sqrt(a)),int(cx+sqrt(a))) if a>0 else (255,0)


def compile_tables(scene, blobs, directed=False, harbor=False, reef=False, terminal=False):
    """Return the C setup and the VBlank table selection for each raster effect."""
    setup, update = [], []
    occupied = set()
    def channel(n, dest, mode, fn, shift=None, bands=False):
        if dest in occupied:
            raise ValueError(f"conflicting HDMA writes to {dest}")
        occupied.add(dest)
        key = f"raster{n}"
        if key in blobs or not 1 <= n <= 7:
            raise ValueError("duplicate or unavailable HDMA channel")
        count = 1 if shift is None else 32
        data = []
        for j in range(count):
            rows = [fn(y,j if isinstance(shift,str) else j*tau/32) for y in range(224)]
            frame = zones(rows) if bands else table(rows)
            stride = 16 if bands else 512
            if len(frame) > stride:
                raise ValueError("HDMA table exceeds slot")
            data.append(frame.ljust(stride,b"\0"))
        blobs[key] = b"".join(data)
        register = {"WH2":"0x28", "CGWSEL":"0x30", "BGMODE":"0x05"}.get(dest,"HDMA_DEST_"+dest)
        setup.append(f"hdmaSetup({n},{mode},{register},ct_{key}); hdmaEnable({n});")
        if count > 1:
            index = shift if isinstance(shift,str) else f"((phase>>{shift})&31)"
            update.append(f"hdmaSetTable({n},ct_{key}+(({index})<<{4 if bands else 9}));")

    def glow(mask, layers, fn, shift=None, n=5):
        setup.append(f"REG_CGWSEL = 0; REG_CGADSUB = {layers}; REG_COLDATA = 0xe0;")
        channel(n,"COLDATA",0,lambda y,t: bytes([mask | min(31,max(0,round(fn(y,t))))]),shift)

    def window(lo, hi):
        lo, hi = max(0,round(lo)), min(255,round(hi))
        return bytes([lo,hi]) if lo<=hi else bytes([255,0])

    def shafts(y,t):
        # Two light shafts through the trees. Both stop at the sun.
        u = y-52
        cx = 125 + u*(.34 + .36*sin(t))
        return window(cx-.10*u,cx+.10*u)

    if scene == 0:
        glow(0x60, 15, lambda y,t: (9+3*sin(t))*exp(-((y-116-12*sin(t)) / 62)**2), 2)
        channel(6,"WH0",1,shafts,2)
        channel(4,"WH2",1,lambda y,t:window(120-.9*(y-52)+18*sin(t),
                                               120-.62*(y-52)+18*sin(t)),2)
        setup.append("REG_WOBJSEL = 0xa0; REG_CGWSEL = 0x10;")
    elif scene == 1:
        # The horizon follows a broad curve. Road edges straighten near the bumper.
        channel(6,"BG2HOFS",2,lambda y,t: pair(0 if y<127 else
                bend(y,t)),2)
        glow(0xa0,2,lambda y,t: 0 if y<127 else
             11*max(0,cos(1100/(y-98)+t))**9,1)
        # The skyline leans with the road above the horizon only.
        channel(4,"BG2VOFS",2,lambda y,t: pair(-min(6,(127-y)/12)*(1-cos(t))*.5
                                                 if 12<y<127 else 0),2)
    elif scene == 2 and harbor:
        # The painted shore ends at row 132. Only the open water moves.
        channel(6,"BG1HOFS",2,lambda y,t: pair(0 if y<136 else
                (sin(y*.42+t)+sin(y*.18-2*t))*((y-132)/39)),2)
        def lantern(y,t):
            u = y-38
            if u<0 or y>122:
                return bytes([255,0])
            slope = .41+.24*sin(t)
            return window(186-u/(slope-.08),186-u/(slope+.08))
        channel(5,"WH0",1,lantern,3)
        # Sky uses the light window. Below the shore, blend selected OBJ
        # palettes with the actual rippling BG1 on the sub screen.
        channel(4,"CGWSEL",1,lambda y,t: bytes([0x10,2] if y<136 else [2,0x50]))
        setup.append("REG_WOBJSEL = 0x20; REG_COLDATA = 0xe2; setSubScreen(1);")
    elif scene == 2:
        channel(6,"BG1HOFS",2,lambda y,t: pair(0 if y<115 else
                (sin(y*.27+t)+sin(y*.077-t*2))*((y-106)/15)),1)
        # Color window 1 clips fixed-color addition to the rotating searchlight.
        def beacon(y,t):
            a,b = sorted(((y-38)/(s+.0001) for s in (.29+.22*sin(t),.49+.22*sin(t))))
            lo,hi = max(0,186-b),min(186,186-a)
            if y < 121:
                return bytes([int(lo),int(hi)]) if lo<=hi else bytes([255,0])
            # Break the reflected light across the same water as the ripples.
            mid = 186 - 82/(.44+.21*sin(t)) + .46*(y-121) + 8*sin(y*.9+t*2)
            width = (9+yswell(y,t))*(1+(y-121)/42)
            return window(mid-width,mid+width)
        def yswell(y,t):
            return 6*sin(1.7*y+t)+3*cos(.46*y-t)
        channel(5,"WH0",1,beacon,2)
        setup.append("REG_WOBJSEL = 0x20; REG_CGWSEL = 0x10; REG_CGADSUB = 3; REG_COLDATA = 0xe7;")
    elif scene == 3:
        glow(0x80,1,lambda y,t: 12*exp(-((y-113-54*cos(t))/22)**2),2)
        # Backlit atmospheric crescent. Limit the blue sweep to one limb.
        def limb(y,t):
            half = sqrt(max(0,59**2-(y-112)**2))
            edge = 128+half
            return window(edge-half*(.6+.45*cos(t)),edge+4) if half else bytes([255,0])
        channel(6,"WH0",1,limb,2)
        setup.append("REG_WOBJSEL = 0x20; REG_CGWSEL = 0x10;")
    elif scene == 4:
        channel(6,"BG1HOFS",2,lambda y,t: pair((sin(.28*y+t*2)+sin(.12*y-t))*3*
                                                  exp(-((y-137)/34)**2)),1)
        glow(0x20,1,lambda y,t: (9+5*cos(t))*exp(-((y-144)/22)**2),1)
        # A vertical convection plume rising from the molten floor.
        channel(4,"BG1VOFS",2,lambda y,t:pair(8*sin(y*.18-2*t)*exp(-((y-130)/31)**2)),1)
    elif scene==5 and terminal:
        # TM and TS switch together. Keep the sky and stone piers still.
        channel(6,"TM",1,lambda y,t: bytes([17,17] if 32<=y<160 else [18,18]),bands=True)
        channel(5,"BG2HOFS",2,lambda y,t: pair(0 if y<196 else
                (sin(y*.83+t)+sin(y*.37-t*2))*((y-194)/7)),2)
        setup.append("REG_CGWSEL = 0; REG_CGADSUB = 0;")
    elif scene == 5:
        # Reflect successive rows of the skyline below the bridge.
        channel(6,"BG1VOFS",2,lambda y,t: pair(0 if y<165 else
                288 - 2*y + 2*sin(t+y*.73)+sin(1.75*y-t)),1)
        channel(5,"BG1HOFS",2,lambda y,t: pair(0 if y<165 else
                sin(t+y*.64)*2+sin(t*2+y*.16)*3),1)
        if directed:
            # A pool of reflected light follows the close truss. Car palettes
            # 4 and 5 participate in color math. Instruments and markers do not.
            def beam(y, step):
                width = 10 + max(0,y-90)*.32
                mid = 9*step-12 + (y-131)*.27
                return window(mid-width,mid+width) if y>=74 else bytes([255,0])
            channel(4,"WH0",1,beam,"light_x")
            glow(0x60,19,lambda y,j: (3+j*.48)*exp(-((y-154)/46)**2),"wash",3)
            setup.append("REG_WOBJSEL = 0x20; REG_CGWSEL = 0x10;")
    elif scene == 6:
        channel(6,"BG1HOFS",2,lambda y,t: pair(15*cos(.047*y+t)+6*sin(y*.11-t*2)),1)
        # A luminous wave rolls out from the center on the sequencer.
        glow(0xc0,1,lambda y,t: 13*max(0,cos(abs(y-111)*.067-t*2))**10,1)
    elif scene == 7 and directed:
        from .direction import coefficients, geometry
        channel(6,"M7A",2,lambda y,j:pair(coefficients(j,y)[0]),"lift")
        channel(5,"M7D",2,lambda y,j:pair(coefficients(j,y)[1]),"lift")
        sky_mask = 18 if reef else 16
        channel(4,"TM",0,lambda y,j:bytes([sky_mask if y<geometry(j)[0] else 17]),"lift",reef)
        if reef:
            channel(2,"BGMODE",0,lambda y,j:bytes([1 if y<geometry(j)[0] else 7]),"lift",True)
            # Half-add the sunlit haze to the distant ground. Near the camera
            # the shadow mixes with the actual sea or island on the sub screen.
            channel(3,"CGWSEL",1,lambda y,j:bytes([0,0x41] if y<geometry(j)[0]+10
                                                  else [2,0x50]),"lift",True)
            setup.append("REG_COLDATA=0x33; REG_COLDATA=0x58; REG_COLDATA=0x9a; setSubScreen(1);")
        else:
            def haze(y,j):
                split = geometry(j)[0]
                return 18*y/split if y<split else max(0,13-(y-split)*.37)
            glow(0x60,33,haze,"lift",3)
    elif scene == 7:
        # The camera samples a horizontal plane, with foreshortening in both axes.
        channel(6,"M7A",2,lambda y,t: pair(256*132/(y+12)))
        channel(5,"M7D",2,lambda y,t: pair(256*19100/((y+12)*(256-y))))
        channel(4,"TM",0,lambda y,t: bytes([16 if y<45 else 17]))
        glow(0x60,33,lambda y,t: y*.41 if y<45 else max(0,12-(y-45)*.39), n=3)
    elif scene == 8:
        channel(6,"WH0",1,lambda y,t:bytes(aperture(y,t)),2)
        # The XOR of two nested windows is a rim. WH0 still masks the day.
        def rim(y,t):
            r = 81+13*cos(2*t)+2*sin(.23*y+3*t)
            cx = 128+37*sin(t)
            d = r*r-(y-106-8*sin(2*t))**2
            return window(cx-sqrt(d),cx+sqrt(d)) if d>0 else bytes([255,0])
        channel(5,"WH2",1,rim,2)
        setup.append("REG_W12SEL = 3; REG_TMW = 1; REG_WOBJSEL = 0xa0; "
                     "REG_WOBJLOG = 8; REG_CGWSEL = 0x10; REG_CGADSUB = 2;")
    elif scene == 9:
        glow(0xc0,1,lambda y,t: (4+3*cos(t))*exp(-((y-105-44*sin(t))/17)**2),1)
        # Orbit behind the ice planet. Leave the title's rows stationary.
        channel(6,"BG2HOFS",2,lambda y,t:pair(min(1,max(0,(y-32)/32))*
                (21*sin(y*.045+t)+11*cos(y*.081-t))),2)
    return ("static void raster_boot(void) {"+" ".join(setup)+"}\n"
            "static void raster_tick(u16 phase) {"+" ".join(update or ["(void)phase;"])+"}")


def lagoon():
    """A 1024-square, 256-tile archipelago. Different map and character bytes."""
    r = Random(714)
    y,x = np.indices((128,128))
    coastline = (np.sin(x*.14+y*.11)+np.cos(y*.18-x*.07)+.38*np.sin(x*.35+y*.23)
                 +.55*np.cos(x*.27-y*.28)+.17*np.sin(y*.75))
    terrain = np.digitize(coastline, [-1.4,-.65,-.32,-.11,0,.19,.45,.9,1.3,1.7,2])
    tilemap = terrain*16+np.random.default_rng(52).integers(0,16,(128,128))
    for j in range(128):
        # A racing viaduct, striped curbs, landing pads and outlying buildings.
        cx = coast(j)
        tilemap[j,cx-4:cx+5] = [192+j%2,194,195,195,196+j%2,195,195,198,192+j%2]
        if j%32<6:
            tilemap[j,cx+5:cx+13] = [199,200,200,201,202,203,204,199]
        for k in range(4):
            i = r.randrange(128)
            if 7 <= terrain[j,i] <= 9 and abs(i-cx)>6:
                tilemap[j,i] = r.randrange(201,206)
    chars = np.zeros((256,8,8),dtype="uint8")
    for i,a in enumerate(chars):
        group = i//16
        a[:] = 1+group
        if group<12:
            for _ in range(6):
                px,py = r.randrange(8),r.randrange(8)
                a[py,px:px+r.randrange(1,4)] = max(1,group+r.randrange(3))
            if group < 5 and i%7 == 0:
                a[4,3:6] = 6
            if group >= 8:
                a[2:6,3:6] = 12
                a[1:4,2:5] = 9
                a[1,3] = 8
        else:
            a[:]=14
            if i in (192,193):
                a[:] = 16+i%2
            if i in (194,198):
                a[:,3:5] = 17
            if i==196:
                a[:,3:5]=18
            if i>=199:
                a[:]=15
                a[1:7,1:7]=13
                a[1:6,1:6]=17
                a[2:5,2:5]=18 if i%2 else 3
    data = np.empty(32768,dtype="uint8")
    data[::2]=tilemap.ravel()
    data[1::2]=chars.ravel()
    return data.tobytes(), inks("083282 005db3 008ed0 08c3da 55ebde c7fff3 ffdf8e a0e561 49c957 119c56 08744d 0b5448 153155 354269 66778a ff4755 ffffea ffc131")
