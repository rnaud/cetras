"""Small, bank-local SNES backgrounds. All graphics are compiled offline."""
import math
import numpy as np
from PIL import Image
from art import FONT, palette, tiles, words
from . import worlds, raster
from .music import instrument

INK, CREAM, RED, CYAN = (13, 15, 40), (255, 242, 204), (255, 99, 69), (67, 224, 210)


def text(canvas, x, y, label, shade=1, scale=1):
    for i, c in enumerate(label):
        for dy, bits in enumerate(bytes.fromhex(FONT.get(c, ""))):
            for dx in range(5):
                if bits & (16 >> dx):
                    a, b = x + (i * 6 + dx) * scale, y + dy * scale
                    canvas[b:b + scale, a:a + scale] = shade


def quantize(rgb, count):
    q = Image.fromarray(rgb).quantize(count)
    colors = list(zip(*[iter(q.getpalette())] * 3))[:count]
    return np.asarray(q).astype("uint8") + 1, colors


def field(pixels, bits, high, bank=0, front=False):
    """Hi-res map entries address consecutive pairs. Deduplicate the pair as a unit."""
    step = 2 if high else 1
    data = tiles(pixels, bits)
    stride = step * 8 * bits
    cells = {}
    grid = np.zeros((32, 32), dtype="<u2")
    for i in range(0, len(data), stride):
        cell = data[i:i + stride]
        number = cells.setdefault(cell, len(cells) * step)
        if number + step > 1024:
            raise ValueError("background exceeds the tile index range")
        grid.flat[i // stride] = number | (bank << 10) | (int(front) << 13)
    return b"".join(cells), words(grid)


def produce(index, spec, pack=None):
    mode = spec["mode"]
    high = mode in (5, 6)
    width = 512 if high else 256
    cgram = [0] * 256
    blobs, transfers, bases = {}, [], {}
    cursor = 0
    harbor_pack = pack and index==2
    maps = 0x5000 if harbor_pack else 0x7000

    def put(key, data, address):
        for pos in range(0, len(data), 16384):
            part = f"{key}_{pos // 16384}"
            blobs[part] = data[pos:pos + 16384]
            transfers.append((part, address + pos // 2))

    def plane(layer, pixels, bits, bank=0, front=False, banks=None):
        nonlocal cursor
        base = (cursor + 4095) & ~4095
        bases[layer] = base
        gfx, grid = field(pixels, bits, high, bank, front)
        cursor = base + len(gfx) // 2
        if banks is not None:
            m = np.frombuffer(grid,dtype="<u2").copy().reshape(32,32)
            m[:len(banks)] |= banks.astype("uint16")<<10
            grid = words(m)
        if cursor > (maps if pack else 0x6000):
            raise ValueError(f"{spec['id']}: background overlaps OBJ at word {cursor:x}")
        put(f"gfx{layer}", gfx, base)
        put(f"map{layer}", grid, maps + layer * 1024)

    def blank():
        return np.zeros((224, width), dtype="uint8")

    def colors(start, rgb):
        cgram[start:start + len(rgb)] = palette(rgb)

    colors(0, [INK, CREAM, CYAN, RED])
    if pack and index==5:
        from .terminal import layers
        for layer,(gfx,grid) in enumerate(layers(pack)):
            bases[layer] = layer*0x4000
            put(f"gfx{layer}",gfx,bases[layer])
            put(f"map{layer}",grid,maps+1024*layer)
    elif harbor_pack:
        from . import harbor
        for layer,(pixels,banks) in enumerate(harbor.planes(pack)):
            plane(layer,pixels,4,banks=banks)
        cgram[:128] = np.frombuffer(pack["harbor.pal"],dtype="<u2")
    elif mode == 0:
        for n,(pixels,rgb) in enumerate(worlds.pass_layers()):
            colors(1+32*n, rgb)
            plane(n, pixels, 2)
    elif mode == 7:
        data, rgb = raster.lagoon()
        colors(0, [(12,89,198)])
        colors(1, rgb)
        put("affine", data, 0)
    elif index in (1, 2, 5):
        data = {1:worlds.freeway, 2:worlds.harbor, 5:worlds.skyline}[index]()
        for i,(a,pal) in enumerate(data):
            bits = 2 if i == 2 or (mode == 5 and i == 1) else 4
            bank = 7 if i==2 or (mode == 5 and i == 1) else (2 if i else 0)
            colors((bank << bits)+1, pal)
            plane(i, a, bits, bank, bits == 2)
    elif index in (3,4):
        a = blank()
        raw = worlds.planet(256, 144) if mode == 3 else worlds.molten()
        pixels,rgb = quantize(raw, 111)
        a[40:184] = pixels + 16
        colors(17,rgb)
        plane(0, a, 8)
        b = blank()
        for j in range(80):
            x,y = (j*73)%256, (j*67)%224
            if y < 37 or y > 187:
                b[y,x] = 1+j%3
        if mode == 4:
            colors(1, [(14,8,35),(252,105,24),CREAM])
            b[:18,:] = 1
            b[206:,:] = 1
            # A suspended walkway holds steady as columns heave beneath it.
            for x in range(0,256,48):
                b[36:118, x:x+2] = 1
                b[36:118:4, x:x+1] = 2
                b[94:104, x+2:x+8] = 1
                b[96:102, x+3:x+7] = 2
                b[97:100, x+4:x+6] = 3
            b[118:124,:] = 1
            b[118,:] = 2
        else:
            colors(1,[CREAM, CYAN, (142,126,187)])
        text(b, 10, 13, spec["title"], 2, 2)
        plane(1,b,4 if mode==3 else 2,0,True)
    elif mode == 6:
        a = blank()
        colors(1, worlds.inks("140f32 2c2452 473577 6a469a a552ac fe5991 ff9e5b fff2ac 72ffef 3cbdea 3469e1 613acb a483ff ead3ff ffffff"))
        a[:, :] = 1
        a[::8, :] = 2
        a[:, ::16] = 2
        for x in range(0,512,4):
            h = round((55+29*math.cos(x*math.pi/64))*0.25)*4
            for y in range(0,h,4):
                c = 3+((x//32 + y//12)%11)
                a[108-y:111-y, x:x+3] = c
                a[114+y:116+y, x:x+3] = 2 + c//3
            a[107-h:109-h, x:x+3] = 15
            a[111:113,x:x+4] = 8
        plane(0, a, 4)
    elif index == 8:
        a, day, night = worlds.eclipse()
        colors(1,day)
        colors(17,night)
        plane(0, a, 4)
        bases[1] = bases[0]
        put("night", field(a,4,False,1)[1],0x7400)
    elif index == 9:
        a = blank()
        pixels,rgb = quantize(worlds.planet(128,112,True), 15)
        yy,xx = np.indices(a.shape)
        # Keep only the lit disc and its rim over the procedurally shaded nebula.
        mask = ((xx-128)**2+(yy-111)**2) < 51**2
        a[55:167,64:192] = pixels
        a[~mask]=0
        colors(1, rgb)
        plane(0,a,4)
        z = yy-186+xx*.55+10*np.sin(xx/23)+6*np.cos(xx/15+yy/8)
        gas = np.exp(-np.abs(z)/22) * (7+3*np.sin(.13*xx+.06*yy)+2*np.sin(z/4))
        b = (np.clip(gas,0,11)+4).astype("uint8")
        for j in range(168):
            x,y = (j*59)%256, (j*73)%224
            b[y,x] = 1+j%3
        text(b, 13, 14, "TWIN COMETS",1,2)
        colors(17, [CREAM,CYAN,(78,58,156)] + worlds.inks("080921 0f0f33 191647 342060 512875 78398c 8944a8 9767b0 7b7fd4 738add 5fc6f2 f1dcff"))
        plane(1,b,4,1,False)
    if mode in (2,4,6):
        bases[2] = 0
        put("offsets", bytes(2048), maps+2048)
    sheet = worlds.objects(index).copy()
    for n, char in enumerate(" ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789", 64):
        x, y = n%16*8, n//16*8
        sheet[y:y+8,x:x+8] = 1
        text(sheet,x+1,y,char,5)
    put("spark",tiles(harbor.sheet(pack,sheet) if harbor_pack else sheet),0x6000)
    colors(161, worlds.inks("130e2b 392450 623257 ad443d f97538 ffac40 fff99b fffdf6 7be1e5 3a95dd 234789 6639a0 974cc9 ef9cda fec8a8"))
    colors(177, worlds.inks("091633 3c3465 555991 837fa5 afb3e1 dfe4ff ffffee ffffff 87f2fd 51b6eb 4878bb 353678 575091 c1ebf2 e2fffd"))
    colors(129, worlds.inks("100e2c 283764 396397 5adbd5 e5fff9 331a3a a71f57 f34345 ffb452 fff2af 726496 b2c0de"))
    colors(145, worlds.inks("150e26 4b174d d3446a ffaa55 fffce2 25132f 284593 1f9dba 78e2f4 fff6ce 866092 ceabd0"))
    if harbor_pack:
        hull,fish,reflection,catch = harbor.night_inks(pack)
        cgram[144:160],cgram[208:224] = hull,fish
        cgram[224:240],cgram[160:176] = reflection,catch
    blobs["tone"] = instrument(1.5 + index*.19)
    blobs["colors"] = words(cgram)
    return blobs, transfers, bases
