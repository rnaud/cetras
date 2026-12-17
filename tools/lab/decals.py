"""Original OBJ illustrations. Large cells start at tile 132 and 192."""
from math import sqrt, cos, sin, tau
from random import Random


def paint(scene, d):
    r = Random(17)
    # Flapping gulls, four-point scintillation, rocket wake, score particles.
    for n, height in enumerate((0,2,5,2)):
        x = n*8
        d.line([(x,56+height),(x+2,57+height),(x+4,60),(x+6,57+height),(x+7,56+height)],1)
        d.line([(x,56+height),(x+4,59),(x+7,56+height)],8)
    for j in range(4):
        x = 35+8*j
        d.line((x-j,59,x+j,59),9)
        d.line((x,59-j,x,59+j),9)
        d.point((x,59),8)
    for j in range(4):
        x = 64+8*j
        d.polygon([(x,56),(x+4,56),(x+2,63-j)],5)
        d.line((x+2,56,x+2,61-j),7)
    d.line((96,59,103,59),10,width=3)
    d.line((96,59,103,59),8)
    d.line((104,59,111,59),5,width=3)
    d.line((104,59,111,59),7)
    d.rectangle((115,56,116,63),8)
    d.rectangle((120,56,127,63),1)
    # One large cloud bank for the mountain, water and aviation scenes.
    for x in range(32,128,4):
        y = round(89 - 8*(1+sin(x*.17)) - r.random()*6)
        for j in range(4):
            d.rectangle((x,min(95,y+j*3),x+3,95),6-j)
            d.line((x,y,x+3,y),7)
    if scene in (0,2,5,7,8):
        for i in range(4):
            x = i*32
            # Backlit cloud wisps, each edge transparent.
            for j in range(17):
                w = r.randrange(1,7)
                u = r.randrange(w,32-w)
                y = round(116 - 10*sin(u*.103) + r.randrange(7))
                d.ellipse((x+u-w,y,x+u+w,y+w),14 if i%2 else 6)
                d.line((x+u-w//2,y,x+u+w//2,y),7)
            d.line((x+3,120,x+27,120),15)
        if scene == 7:
            # The player's racing seaplane seen from behind.
            d.rectangle((0,96,31,127),0)
            d.polygon([(0,114),(12,108),(15,99),(19,108),(31,114),(31,118),
                       (19,116),(18,124),(13,124),(12,116),(0,118)],1)
            d.polygon([(1,114),(15,109),(30,114),(30,116),(14,114),(1,116)],8)
            for x in (3,7,22,26):
                d.line((x,114,x,116),5,width=2)
            d.ellipse((12,104,18,121),5,1)
            d.ellipse((13,105,17,111),9,11)
            d.polygon([(13,117),(15,105),(17,117)],7)
            d.rectangle((13,119,17,122),4)
        if scene == 5:
            # Passenger dirigible.
            d.rectangle((0,96,31,127),0)
            d.ellipse((1,101,30,116),5,1)
            d.ellipse((3,102,25,110),7)
            d.line((2,111,28,111),4)
            d.rectangle((12,116,20,119),2)
            d.polygon([(0,99),(6,105),(6,111),(0,114)],4,1)
            for x in (13,16,19):
                d.point((x,117),7)
        if scene == 0:
            # A separate stretched leap and a compact landing.
            for x in [32,64]:
                d.rectangle((x,64,x+31,95),0)
                d.ellipse((x+5,77,x+21,89),12,1)
                d.ellipse((x+14,71,x+26,82),5,1)
                d.polygon([(x+16,74),(x+3,68),(x+9,68),(x+20,73)],5,1)
                d.polygon([(x+20,74),(x+9,65),(x+15,67),(x+23,74)],12,1)
                d.ellipse((x+3,81,x+9,87),5)
                d.rectangle((x+21,75,x+22,77),1)
                d.line((x+24,79,x+26,78),7)
                d.line([(x,79),(x+8,81),(x+18,81)],8,width=3)
                d.line((x+13,80,x+20,81),9)
                d.rectangle((x+3,86,x+11,89),5,1)
                d.rectangle((x+17,86,x+26,89),5,1)
    elif scene in (3,9):
        # Render several cratered rocks at different scales in a single OBJ bank.
        for i,rad in enumerate((14,10,6,4)):
            x = i*32+15
            for y in range(-rad,rad+1):
                for u in range(-rad,rad+1):
                    if y*y+u*u>rad*rad:
                        continue
                    z = sqrt(rad*rad-u*u-y*y)
                    nl = (-.47*u-.7*y+.4*z)/rad
                    c = min(7,max(1,int(3+4*nl+r.random())))
                    d.point((x+u,111+y),c)
            for _ in range(6):
                u,v = r.randrange(-rad//2,rad//2),r.randrange(-rad//2,rad//2)
                k = max(1,rad//5)
                d.ellipse((x+u-k,111+v-k,x+u+k,111+v+k),2,3)
    elif scene in (1,4,6):
        # A pulsing crystal collecting light along its bevels.
        for i in range(4):
            x = i*32+15
            w = [8,6,3,6][i]
            d.polygon([(x-w,109),(x,99),(x+w,109),(x,123)],1)
            d.polygon([(x-w+1,109),(x,101),(x+w-1,109)],7)
            d.polygon([(x-w+1,109),(x,121),(x+w-1,109)],5)
            d.polygon([(x-w+1,109),(x,104),(x+1,109)],8)
            d.line((x,110,x,119),6)
            d.line((x-w+1,109,x+w-1,109),8)
        if scene==4:
            for i in range(3):
                x = 32+i*32
                d.rectangle((x,64,x+31,95),0)
                for j in range(14):
                    u = r.randrange(1,29)
                    y = 94-r.randrange(5,28)
                    d.polygon([(x+u,y),(x+u-2,95),(x+u+2,95)],r.choice((4,5,6)))
                d.rectangle((x,91,x+31,95),6)
                d.line((x,93,x+31,93),7)
