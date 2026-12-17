"""Original offline scene generators. Coordinates are native pixels, zero is transparent."""
from math import cos, sin, pi, tau, sqrt
from random import Random

import numpy as np
from PIL import Image, ImageDraw


def inks(s):
    return [tuple(bytes.fromhex(c)) for c in s.split()]


def canvas(width=256, height=224):
    im = Image.new("L", (width, height))
    return im, ImageDraw.Draw(im)


def stars(draw, rng, count, height, colors, width=256):
    for i in range(count):
        x, y = rng.randrange(width), rng.randrange(height)
        color = rng.choice(colors)
        if not i % 20:
            draw.line((x-2, y, x+2, y), color)
            draw.line((x, y-2, x, y+2), color)
        draw.point((x, y), color)


def ridge(rng, w, y, amp, period):
    seed = rng.random() * tau
    return [round(y+amp*(sin(seed+tau*x/period)*.7 + .3*cos(tau*x/37) +
             .12*sin(x*.46)+.06*rng.uniform(-1,1))) for x in range(w)]


def pine(d, x, y, h, color, light):
    d.line((x, y-h, x, y), color)
    for i in range(1, 6):
        dx = max(1, h*i//25)
        v = y-h+h*(i-1)//7
        d.polygon([(x,v),(x-dx,v+h//3),(x,v+h//4),(x+dx,v+h//3)], color)
        if h >= 17:
            d.line((x,v,x-dx,v+h//3),light)


def pass_layers():
    r = Random(355)
    palettes = ("210f30 4d1534 b2373a", "452044 842343 ef4934",
                "a33751 d8493d ff9252", "6c2756 f86543 ffe59b")
    for i in range(4):
        im,d = canvas()
        if i == 3:
            d.rectangle((0,0,255,223),1)
            d.ellipse((63,4,197,138),2)
            d.ellipse((82,23,178,119),3)
            for j in range(40):
                x,y = r.randrange(256),r.randrange(90)
                d.line((x,y,x+r.randrange(6,38),y),1 if j%2 else 2)
            for y in range(60,115,6):
                d.rectangle((70,y,186,y+1),2)
            stars(d,r,44,49,[3])
        else:
            base = [202,157,115][i]
            points = ridge(r,256,base,[10,15,32][i],128)
            for x,y in enumerate(points):
                d.line((x,y,x,224),1)
                d.line((x,y,x,y+2+int(abs(points[x-3]-y)*2)),2)
                if y > points[x-1]:
                    d.point((x,y),3)
            if i < 2:
                for j in range(50 if i else 22):
                    x = r.randrange(256)
                    h = r.randrange(13,48 if i else 73)
                    pine(d,x,points[x]+4,h,1,2 if i else 3)
            if i == 1:
                for x in (37,197):
                    y = points[x]
                    d.rectangle((x-5,y-50,x+5,y+10),1)
                    d.rectangle((x-3,y-47,x+3,y-43),3)
                    d.polygon([(x-12,y-49),(x,y-60),(x+12,y-49)],1)
                    d.line((x,y-66,x,y-59),1)
        yield np.asarray(im), inks(palettes[i])


def freeway():
    r = Random(216)
    a,d = canvas()
    for y in range(136):
        d.line((0,y,255,y),min(7,1+y//19))
    stars(d,r,90,74,[9,12])
    d.ellipse((72,16,184,128),8)
    for y in range(51,128):
        dx = int(sqrt(max(0,56**2-(72-y)**2)))
        if (y-51)%7 >= 1+(y-51)//24:
            d.line((128-dx,y,128+dx,y),9 if y<83 else 10)
        else:
            d.line((128-dx,y,128+dx,y),min(7,1+y//19))
    d.rectangle((0,122,255,224),11)
    for x in range(-540,810,64):
        d.line((128,111,x,224),12)
    for y in (126,129,134,141,152,168,191,221):
        d.line((0,y,255,y),13)
    b,t = canvas()
    for layer in range(2):
        for x in range(0,256,7+layer*4):
            top = r.randrange(60,119) + layer*12
            w = r.randrange(6,17)
            t.rectangle((x,top,x+w,125),1+layer)
            t.line((x,top,x+w,top),4)
            if x%3 == 0:
                t.line((x+3,top,x+3,top-11),1)
                t.point((x+3,top-12),6)
            for y in range(top+3,121,4):
                if r.randrange(3):
                    t.line((x+2,y,x+w-2,y),r.choice([3,3,5,6]))
    t.rectangle((0,123,255,126),7)
    c,p = canvas()
    for x in range(0,256,64):
        p.rectangle((x,102,x+2,137),1)
        p.rectangle((x,103,x+22,105),1)
        p.line((x+6,106,x+22,106),2)
        p.rectangle((x,134,x+53,136),3)
    return ((np.asarray(b),inks("37205f 171036 803386 f79f75 39e8ff e64492 63f1ff")),
            (np.asarray(a),inks("131242 27144e 401654 661f66 ab3071 e14574 fe7459 fff390 ffbd49 ff654e 1c1039 6632aa df46c3")),
            (np.asarray(c),inks("0b102f fffff0 35e7ff")))


def harbor():
    r = Random(920)
    a,d = canvas()
    for y in range(128):
        d.line((0,y,255,y),1 + y//20)
    stars(d,r,130,108,[6,8])
    for rad,col in ((45,4),(39,6),(34,8)):
        d.ellipse((98-rad,65-rad,98+rad,65+rad),col)
    for _ in range(25):
        x,y = r.randrange(256), r.randrange(45,114)
        d.line((x,y,x+r.randrange(7,39),y),r.choice([3,4,5]))
    for x,y in enumerate(ridge(r,256,117,10,85)):
        d.line((x,y,x,129),3)
    for x in range(0,75,7):
        y = r.randrange(112,126)
        d.rectangle((x,y,x+6,128),1)
        d.point((x+3,y+2),9)
    d.polygon([(120,130),(141,120),(172,114),(186,97),(204,98),(220,113),(255,120),(255,134)],1)
    d.polygon([(181,104),(188,49),(198,49),(204,104)],8)
    for y in (63,84):
        d.rectangle((185,y,201,y+9),10)
    d.rectangle((182,43,204,50),1)
    d.rectangle((187,35,199,43),9)
    d.polygon([(182,35),(193,26),(204,35)],1)
    d.line((193,21,193,31),1)
    d.polygon([(185,37),(112,22),(113,31),(185,40)],6)
    d.polygon([(54,115),(68,86),(68,116)],1)
    d.line((69,84,69,123),1)
    d.polygon([(49,119),(81,119),(76,124),(56,124)],1)
    b,w = canvas()
    for y in range(121,224):
        w.line((0,y,255,y),1+max(0,(224-y)//30))
        for j in range(10):
            x = r.randrange(256)
            w.line((x,y,x+r.randrange(4,24),y),r.choice([2,3,4,5]))
        x = 97 + r.randrange(-19,22)
        w.line((x,y,x+r.randrange(6,26),y),r.choice([6,7,8]))
        if not y%3:
            w.line((185,y,198,y),9)
    return ((np.asarray(b), inks("071734 0b2946 114568 175875 267c91 65bbc2 9ddfdb d3f7dd ffd07a")),
            (np.asarray(a), inks("071529 102144 193862 205078 2e728d 59a3ac a1d3c3 e6ffdb ffd061 d84251")))


def planet(w, h, ice=False):
    """Orthographic sphere, view-space normals, oblique rings and a directional light."""
    y,x = np.indices((h,w))
    x = (x-w*.5)/(h*.405)
    y = (y-h*.5)/(h*.405)
    radius = x*x+y*y
    z = np.sqrt(np.maximum(0,1-radius))
    lat = .91*y + .31*x + .26*z
    cloud = np.sin(25*lat+np.sin(45*lat)+np.sin(6*x+y)) + .45*np.sin(77*lat+x*13)
    noise = np.random.default_rng(61).normal(0, .035, radius.shape)
    lit = np.clip(.79*z-.56*x-.41*y,0,1)
    aura = np.exp(-np.abs(radius-1)*4)
    rgb = np.stack([11+58*aura, 10+46*aura, 35+126*aura],axis=2)
    body = np.array([128,187,240] if ice else [244,134,57])
    land = (body + cloud[:,:,None]*[12,36,31])*(.095+lit+noise)[:,:,None]
    land += np.array([40,12,52]) + (1-z[:,:,None])**5 * [65,117,142]
    rgb = np.where((radius<=1)[:,:,None],land,rgb)
    if not ice:
        a,b = .94*x-.342*y, .342*x+.94*y
        ring = np.sqrt(a*a+16*b*b)
        band = (ring>1.25)&(ring<2.05)&((radius>1)|(b>0))&((ring<1.68)|(ring>1.75))
        gold = np.array([255,209,138])*(.6+.22*np.sin(97*ring)+.18*np.sin(31*ring)+noise)[:,:,None]
        rgb = np.where(band[:,:,None],gold,rgb)
    return np.clip(rgb,0,255).astype('uint8')


def molten():
    r = Random(684)
    y,x = np.indices((144,256))
    ridge_y = 110+6*np.cos(x/17)+np.sin(x/4)
    cloud = np.sin(x/18+y/24) + .5*np.cos(x/7-y/12)
    heat = .8*np.exp(-abs(y-ridge_y)/35)+.15*cloud
    colors = np.array([[16,9,38],[63,12,55],[135,16,52],[247,47,24],[255,142,24],[255,247,145]])
    k = np.clip(heat*5,0,4.99)
    rgb = colors[k.astype(int)]*(1-k%1)[:,:,None]+colors[k.astype(int)+1]*(k%1)[:,:,None]
    im = Image.fromarray(rgb.astype('uint8'))
    d = ImageDraw.Draw(im)
    for x in range(0,256,6):
        v = r.randrange(6,53)
        d.polygon([(x-7,0),(x+12,0),(x+3,v)],(26,10,42))
    for x in range(0,256,9):
        y = r.randrange(90,136)
        d.polygon([(x-5,144),(x+4,y),(x+10,144)],(35,10,40))
        d.line((x+4,y,x+8,y+17),(237,47,24))
    for i in range(80):
        x,y = r.randrange(256),r.randrange(25,135)
        d.line((x,y,x+1,y-2),(255,205,70))
    return np.asarray(im)


def skyline():
    r = Random(436)
    a,d = canvas(512)
    for y in range(128):
        d.line((0,y,511,y),1+y//24)
    d.ellipse((288,15,466,104),7)
    for x in range(0,512,12):
        y = r.randrange(49,108)
        d.rectangle((x,y,x+16,122),8)
    for x in range(0,512,24):
        y = r.randrange(37,105)
        d.rectangle((x,y,x+23,126),9)
        d.rectangle((x,y,x+19,126),10)
        d.line((x,y,x+22,y),11)
        d.rectangle((x+2,y-5,x+10,y),9)
        for i in range(5):
            color = r.choice([12,12,13,14])
            for row in range((y//8+1)*8,121,8):
                d.line((x+2+i*4,row,x+2+i*4,row+3),color)
    d.rectangle((0,126,511,224),9)
    for j in range(120):
        x,y = r.randrange(0,32)*16,r.randrange(16,28)*8
        d.line((x,y,x+14,y),r.choice([12,14]))
    c,p = canvas(512)
    for x in range(0,512,128):
        p.rectangle((x,78,x+5,189),1)
        p.line((x+4,82,x+65,153),1,width=2)
        p.line((x+127,82,x+65,153),1,width=2)
        for i in range(0,125,8):
            p.line((x+i,84+int(min(i,128-i)*1.1),x+i,159),1)
    p.rectangle((0,155,511,165),1)
    p.line((0,157,511,157),3)
    for x in range(0,512,16):
        p.line((x,163,x+2,163),2)
    return ((np.asarray(a),inks("342557 733674 b84678 ec6972 fe9763 fbac63 fff0a6 9e4877 160f33 30234e f48067 693864 ffbd75 b15876")),
            (np.asarray(c),inks("0a0924 fe6072 fcd497")))


def eclipse():
    # The two views deliberately share silhouette geometry and have independent palettes.
    a,d = canvas()
    r = Random(437)
    for y in range(224):
        d.line((0,y,255,y),min(7,y//24+1))
    stars(d,r,158,100,[6,8])
    d.ellipse((78,29,159,110),8)
    for i in range(3):
        for x,y in enumerate(ridge(r,256,103+26*i,28,128)):
            d.line((x,y,x,224),9+i*2)
            if x % 3:
                d.line((x,y,x,y+5),10+i*2)
    for x in range(0,256,7):
        pine(d,x,185,r.randrange(12,55),13,14)
    for y in range(183,224):
        d.line((0,y,255,y),14)
        for j in range(6):
            x = r.randrange(256)
            d.line((x,y,x+r.randrange(2,14),y),r.choice([12,13,15]))
    return np.asarray(a), inks("7c3775 a74277 e76c73 ff9260 ffbd6a ffd798 ffe29b fff8b2 c0525a f9aa64 803759 c9554a 451f48 281c41 52375b"), inks("0c0c29 191343 20215b 283676 364f86 417594 63a3bb bbf4db 30416f 738eab 203661 405583 101534 0b122a 192747")



def objects(scene):
    """A 32-pixel hero in the first slot and shared 8-pixel particles at 4..7."""
    a,d = canvas(128,128)
    if scene == 1:
        d.ellipse((1,22,30,28),1)
        d.rectangle((2,16,8,25),1)
        d.rectangle((23,16,29,25),1)
        d.polygon([(0,20),(1,14),(5,13),(9,7),(22,7),(26,13),(30,14),(31,20),(28,23),(3,23)],7)
        d.polygon([(6,14),(10,8),(21,8),(25,14)],1)
        d.polygon([(8,13),(11,9),(20,9),(23,13)],3)
        d.line((11,9,20,9),5)
        d.line((1,14,30,14),8,width=2)
        d.rectangle((2,17,29,20),6)
        d.rectangle((13,19,18,21),10)
        for x in (3,22):
            d.rectangle((x,17,x+6,18),9)
            d.line((x,17,x+5,17),10)
            d.line((x,21,x+4,21),8)
    elif scene == 9:
        d.polygon([(1,2),(14,9),(30,15),(30,17),(14,21),(1,29),(6,17)],1)
        d.polygon([(2,4),(17,12),(29,16),(8,19)],3)
        d.polygon([(5,25),(12,13),(28,16)],4)
        d.polygon([(4,16),(11,11),(18,12),(29,16),(12,19)],12)
        d.polygon([(12,15),(16,12),(23,15)],2)
        d.line((14,14,19,14),5)
        d.rectangle((4,14,9,17),8)
        d.line((4,15,7,15),10)
    elif scene == 2:
        d.polygon([(1,23),(31,23),(26,28),(5,28)],1)
        d.line((2,23,30,23),9)
        d.line((15,3,15,24),6)
        d.polygon([(14,5),(14,21),(2,21)],12)
        d.polygon([(17,8),(17,20),(29,21)],5)
        d.line((15,3,21,4),8)
    elif scene == 3:
        for r in range(14,0,-1):
            d.ellipse((15-r,15-r,15+r,15+r),1 if r>13 else 2)
        d.ellipse((2,2,24,24),11)
        d.ellipse((3,3,18,18),12)
        for x,y in ((7,11),(12,7),(16,19),(20,13)):
            d.ellipse((x-2,y-2,x+2,y+2),3)
    for n,(core,rim) in enumerate(((5,4),(10,8),(9,7),(5,3)),4):
        x = n*8
        d.line((x+1,3,x+5,3),rim)
        d.line((x+3,1,x+3,5),rim)
        d.rectangle((x+2,2,x+4,4),core)
    # High-contrast markers, with an outline on light and dark scenes.
    d.polygon([(67,0),(71,3),(68,7),(66,7),(64,3)],9,1)
    d.line((67,2,67,4),10)
    d.ellipse((72,0,79,7),outline=1,width=3)
    d.ellipse((73,1,78,6),outline=5)
    d.polygon([(83,0),(87,7),(83,5),(80,7)],4,1)
    d.line((83,2,83,4),5)
    d.polygon([(88,7),(88,3),(90,4),(92,0),(95,4),(95,7)],8,1)
    d.line((91,6,92,4),9)
    for x,dx in [(98,3),(109,-3)]:
        for col,w in [(1,3),(5,1)]:
            d.line([(x+dx,1),(x,1),(x,6),(x+dx,6)],col,width=w)
    for x,col in [(112,4),(120,2)]:
        d.rectangle((x,1,x+7,6),col,1)
        d.line((x+1,2,x+5,2),5 if col==4 else 3)
    # A different large player or moving target in the lower rows.
    if scene == 0:
        # Scarfed mountain hare
        d.ellipse((6,77,20,90),1)
        d.ellipse((7,78,19,88),12)
        d.ellipse((4,82,10,87),5)
        d.ellipse((14,71,26,82),1)
        d.ellipse((15,72,25,81),5)
        d.polygon([(16,75),(9,65),(14,66),(20,74)],5,1)
        d.polygon([(20,74),(16,64),(21,66),(23,73)],12,1)
        d.rectangle((21,75,22,77),1)
        d.line([(26,78),(25,79)],7)
        d.line([(1,77),(8,80),(20,81)],8,width=3)
        d.line((12,80,20,81),9)
        d.rectangle((13,88,23,91),5,1)
    elif scene == 2:
        d.polygon([(5,73),(12,79),(5,85)],9,1)
        d.ellipse((10,74,26,84),8,1)
        d.line((14,82,22,82),9,width=2)
        d.rectangle((20,76,23,79),5)
        d.point((22,77),1)
    elif scene == 4:
        d.polygon([(2,85),(10,77),(14,68),(18,68),(22,77),(30,85),(16,83)],1)
        d.polygon([(5,83),(12,78),(15,70),(17,70),(21,78),(27,83)],4)
        d.rectangle((14,74,18,79),2,1)
        d.line((14,74,17,74),5)
        d.line((13,84,19,84),8,width=2)
        d.line((15,86,17,89),9,width=2)
    elif scene == 5:
        d.polygon([(0,74),(22,74),(31,82),(31,85),(0,85)],5,1)
        d.rectangle((1,81,29,83),4)
        for x in range(2,23,5):
            d.rectangle((x,76,x+3,79),2)
        d.line((25,78,28,81),3,width=2)
        d.line((1,83,29,83),8)
        d.rectangle((27,82,29,83),10)
    from .decals import paint
    paint(scene, d)
    return np.asarray(a)
