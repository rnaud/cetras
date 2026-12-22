"""Late-eighties Paris display type, status plates and Mode 1 title illustration."""
from pathlib import Path

import numpy as np
from PIL import Image

from art import PANEL_CHARS, tiles, words
import indexed_art

# Seven bit scanlines, left to right. One blank column and one row per cell.
FACE = {
    "A":"1c3663637f6363", "B":"7e63637e63637e", "C":"3e63606060633e",
    "D":"7c66636363667c", "E":"7f60607c60607f", "F":"7f60607c606060",
    "G":"3e63606763633e", "H":"6363637f636363", "I":"3c18181818183c",
    "J":"0f03030303633e", "K":"63666c786c6663", "L":"6060606060607f",
    "M":"63777f6b636363", "N":"63737b6f676363", "O":"3e63636363633e",
    "P":"7e63637e606060", "Q":"3e6363636b663d", "R":"7e63637e6c6663",
    "S":"3e63603e03633e", "T":"7e181818181818", "U":"6363636363633e",
    "V":"63636363361c08", "W":"6363636b7f7763", "X":"6363361c366363",
    "Y":"6666663c181818", "Z":"7f03060c18307f",
    "0":"3e63676b73633e", "1":"1838181818187e", "2":"3e63031e30607f",
    "3":"7e03031e03633e", "4":"0e1e36667f0606", "5":"7f60607e03633e",
    "6":"1e30607e63633e", "7":"7f63060c181818", "8":"3e63633e63633e",
    "9":"3e63633f03063c", "-":"0000003e000000", ".":"00000000001818",
}


def font():
    glyph = np.zeros((128, 8, 8), dtype=np.uint8)
    for ch, encoded in FACE.items():
        rows = np.frombuffer(bytes.fromhex(encoded), dtype=np.uint8)
        dots = (rows[:,None] & (64 >> np.arange(7))) != 0
        cell = glyph[ord(ch)]
        cell[1:,1:][dots] = 1
        cell[1:,:7][dots] = 1
        cell[:7,1:][dots] = 1
        cell[:7,:7][dots] = 2
    glyph[91:] = 1
    for i, ch in enumerate(PANEL_CHARS[:-1],91):
        glyph[i][glyph[ord(ch)] == 2] = 2
    # Corners, rules and dots for the gallery, results and Story album.
    glyph[41:45] = 1
    glyph[41,4,4:] = glyph[41,4:,4] = 2
    glyph[41,3:6,3:6] = 2
    glyph[42,4] = glyph[43,:,4] = 2
    glyph[44,3:5,3:5] = 2
    # Flipped copies bookend each nameplate. Tiles 5 and 6 are gauge cells.
    for y in range(8):
        x = (7-y)//2
        glyph[1,y,x:] = 1
        glyph[1,y,x:x+2] = 2
        glyph[3,y,:min(7,y+1,7-y)] = 2
    glyph[5:7,0:7,:] = 1
    glyph[5,1:6,:7] = 2
    glyph[6,3:4,2:5] = 2
    glyph[7,3:5] = 2
    # Four horizontal offsets for the mirrored Start cursors.
    for phase in range(4):
        glyph[13+phase] = np.roll(glyph[3],phase,axis=1)
    glyph[10,:2] = 1
    glyph[12,1:7,3:5] = 2
    for y in range(3):
        glyph[12,y,3-y:5+y] = 2
    sheet = glyph.reshape(8,16,8,8).transpose(0,2,1,3).reshape(64,128)
    return tiles(sheet,2)


def status(game, blobs):
    grid = np.frombuffer(blobs["hudmap"], dtype="<u2").reshape(32,32).copy()
    grid[1] = 0
    def plate(start, label, ink, trim):
        grid[1,start-1] = trim | 1
        for n,c in enumerate(label,start):
            grid[1,n] = ink | (91+PANEL_CHARS.index(c) if c not in "-." else 42 if c == "-" else 44)
        grid[1,start+len(label)] = trim | 0x4001
    plate(2, game["district"].replace(" - ", " "), 0x2000, 0x2800)
    plate(23, "RESCUE", 0x2400, 0x2400)
    grid[2,2:6] = 0x200a
    grid[2,23:29] = 0x200a
    grid[4,1] = 0x2403
    blobs["hudmap"] = words(grid)
    blobs["hud"] = font()
    for name in ("hullbar", "heatbar", "life"):
        cells = np.frombuffer(blobs[name], dtype="<u2").copy()
        cells[(cells & 1023) == 42] = (0x2800 if name == "hullbar" else 0x2400) | 5
        cells[(cells & 1023) == 46] = 0x2006
        blobs[name] = words(cells)


def strips(menu):
    menu = menu.copy()
    for key in ("choices","saves"):
        rows = np.frombuffer(menu[key],dtype="<u2").reshape(-1,3,32).copy()
        rows[:,:,2] = rows[:,:,29] = 0
        if key == "choices":
            rows[:,0,4] = 0x2403
            rows[:,0,27] = 0x6403
            rows[0,1] = 0x207f
            rows[:,1] |= 0x0800
        else:
            rows[0] = 0x207f
            for j, ch in enumerate("P2 START TO JOIN", 8):
                rows[0,1,j] = 0x2000 | (91+PANEL_CHARS.index(ch))
            rows[0,1,4:7] = 0x2807
            rows[0,1,25:28] = 0x2c07
        menu[key] = words(rows)
    # Keep the gauge legible in Rush when it replaces the rescue markers.
    menu["scorecards"] = menu["scorecards"][:-16] + words(
        [0x2401] + [0x2400 | (91+PANEL_CHARS.index(ch)) for ch in "GUARD "] + [0x2435,0x247f,0x6401])
    return menu


def title(menu):
    grid = np.zeros((32,32),dtype="<u2")
    for y, key in ((15,"choices"),(19,"saves")):
        grid[y:y+3] = np.frombuffer(menu[key],dtype="<u2",count=96).reshape(3,32)
    grid[23,2:4] = [0x240c,0xa40c]
    for y,x,key,action in ((23,4,"","MODE"), (23,11,"SEL","STAGE"), (23,22,"A","GALLERY"),
                           (25,2,"B","JUMP"), (25,12,"Y","FIRE"), (25,22,"X","BLAST")):
        for i,c in enumerate(key+" "+action,x):
            if c != " ":
                grid[y,i] = (0x2400 if i < x+len(key) else 0x2000) | ord(c)
    return words(grid)


def palette(pixels):
    image = Image.fromarray(pixels.reshape(-1,8,3))
    colors = image.quantize(colors=15, method=Image.Quantize.MEDIANCUT).getpalette()
    return np.asarray(colors[:45]+[0]*(45-len(colors[:45])), dtype=np.int32).reshape(15,3)


BANNER = indexed_art.Backdrop(
    "title_banner", ((256, 112), (256, 224)), layers=tuple(f"banner{i}" for i in range(1, 8)),
    note="Each 8x8 tile is drawn in exactly one layer frame `banner1`..`banner7`, and takes that "
         "layer's palette (BG palettes 1-7). A sheet with one frame of any other name is all "
         "`banner1`. Index 0 is transparent. 256x112 fills the top half and every tile is stored; "
         "256x224 fills the screen and may use 639 different tiles (mirrored tiles count once).")
FULL_TILES = 640  # BG1 tile numbers in the video memory the title borrows; tile 0 is blank


def banner_indexed(path):
    """The high-colour step: resize to 256x112 and give each 8x8 tile one of seven 15-colour
    palettes, refining them with just the pixels that use them. A PNG of exactly 256x224 is a
    full-screen title and keeps its size. Returns the picture as layers."""
    with Image.open(path) as original:
        full = original.size == (256, 224)
        image = original.convert("RGB")
        if not full:
            image = image.resize((256,112),Image.Resampling.LANCZOS)
    th = image.height // 8
    count = th * 32
    rgb = np.asarray(image).reshape(th,8,32,8,3).transpose(0,2,1,3,4).reshape(count,64,3)
    if full:
        rgb = share_tiles(rgb, FULL_TILES - 1)
    groups = np.repeat(np.arange(7),count // 7)
    best = None
    for _ in range(12 if full else 4):
        ramps = np.array([palette(rgb[groups == i]) if np.any(groups == i) else palette(rgb)
                          for i in range(7)]) >> 3
        costs, ids = [], []
        for ramp in ramps:
            delta = rgb[:,:,None,:].astype(np.int32) - (ramp*8+4)
            d = (delta*delta).sum(axis=-1)
            costs.append(d.min(axis=2).sum(axis=1))
            ids.append(d.argmin(axis=2))
        groups = np.argmin(costs,axis=0)
        cost = np.min(costs,axis=0).sum()
        if best is None or cost < best[0]:
            best = cost, groups, np.asarray(ids)[groups,np.arange(count)], ramps
    _, groups, ids, ramps = best
    cells = (ids + 1).astype(np.uint8).reshape(th,32,8,8)
    frames = {}
    for g in range(7):
        layer = np.where((groups.reshape(th,32) == g)[:,:,None,None], cells, 0)
        if layer.any():
            frames[f"banner{g+1}"] = layer.transpose(0,2,1,3).reshape(th * 8,256)
    pals = {f"banner{g+1}": [tuple(int(v) * 8 for v in c) for c in ramps[g]] for g in range(7)}
    return indexed_art.Picture(frames, pals)


def share_tiles(rgb, limit):
    """Tiles (n, 64, 3) with the most alike merged, mirrored or not, until `limit` are different.
    Flat areas go first, and a tile shared by many cells weighs more, so detail stays."""
    n = len(rgb)
    cells = rgb.reshape(n, 8, 8, 3).astype(np.float32)
    views = np.stack([cells, cells[:, :, ::-1], cells[:, ::-1], cells[:, ::-1, ::-1]]).reshape(4, n, -1)
    norm = (views[0] ** 2).sum(axis=1)
    dist = np.stack([norm[:, None] + norm[None] - 2 * views[0] @ v.T for v in views])  # a against b mirrored
    way = dist.argmin(axis=0)
    dist = dist.min(axis=0)
    owner, weight, alive = np.arange(n), np.ones(n), np.ones(n, bool)
    np.fill_diagonal(dist, np.inf)
    for _ in range(max(0, n - limit)):
        # The cell that loses its tile (row) costs its weight times the difference.
        cost = np.where(alive[:, None] & alive[None], dist * weight[:, None], np.inf)
        a, b = np.unravel_index(cost.argmin(), cost.shape)
        alive[a] = False
        weight[b] += weight[a]
        owner[owner == a] = b
    out = rgb.copy()
    for i in np.nonzero(owner != np.arange(n))[0]:
        out[i] = views[way[i, owner[i]], owner[i]].reshape(64, 3).astype(rgb.dtype)
    return out


def pack_banner(pic, path=None):
    """Banner tiles, map and BG palettes 0-7 from a picture given as layers (exact)."""
    layers = {int(name[6:]) - 1: data for name, data in pic.frames.items()}
    th = next(iter(layers.values())).shape[0] // 8
    cells = np.zeros((th,32,8,8), dtype=np.uint8)
    groups = np.zeros((th,32), dtype=np.int64)
    owner = np.full((th,32), -1)
    for g in sorted(layers):
        tile_cells = layers[g].reshape(th,8,32,8).transpose(0,2,1,3)
        used = tile_cells.any(axis=(2,3))
        clash = used & (owner >= 0)
        if clash.any():
            ty, tx = (int(v[0]) for v in np.nonzero(clash))
            where = path.name if path else "title_banner"
            raise ValueError(f"{where}: tile at x={tx*8} y={ty*8} is drawn in both banner{owner[ty,tx]+1} "
                             f"and banner{g+1}; a tile takes one palette")
        owner[used] = g
        groups[used] = g
        cells[used] = tile_cells[used]
    ramps = np.array([[[v >> 3 for v in c] for c in pic.palettes[f"banner{g+1}"]] for g in range(7)])
    pal = np.zeros((8,16),dtype="<u2")
    pal[1:,1:] = ramps @ np.array([1,32,1024])
    pal[0] = [0x1841,0x1841,0x7fff,0,0,0x1841,0x275f,0,0,0x1841,0x7f6d,0,0,0x1841,0x2dbf,0]
    grid = np.zeros((32,32),dtype="<u2")
    if th > 14:
        used, number = [np.zeros((8,8),np.uint8)], {bytes(64): 0}
        for y, x in np.ndindex(th, 32):
            tile = cells[y,x]
            for flip, view in ((0, tile), (0x4000, tile[:,::-1]), (0x8000, tile[::-1]), (0xc000, tile[::-1,::-1])):
                if view.tobytes() in number:
                    break
            else:
                flip = 0
                number[tile.tobytes()] = len(used)
                used.append(tile)
                view = tile
            grid[y,x] = number[view.tobytes()] | flip | (groups[y,x]+1) << 10
        if len(used) > FULL_TILES:
            raise indexed_art.tile_overflow(path, "title_banner", len(used) - 1, FULL_TILES - 1,
                                            "mirrored tiles count once")
        if len(used) % 2:
            used.append(used[0])  # the upload is in two halves
        return dict(banner=tiles(np.array(used).reshape(-1,8)),
                    bannermap=words(grid), bannerpal=words(pal))
    grid[:14] = ((np.arange(448)+1) | ((groups.reshape(-1)+1)<<10)).reshape(14,32)
    return dict(banner=bytes(32)+tiles(cells.reshape(-1,8)),
                bannermap=words(grid), bannerpal=words(pal))


def banner(path):
    """Compile `art.title_banner`: NAME.pixels.json exactly when given that file, else NAME.png
    through `banner_indexed`. Bank 0 is the HUD's."""
    path = Path(path)
    if path.name.endswith(".pixels.json"):
        return pack_banner(indexed_art.load_backdrop(path, BANNER), path)
    return pack_banner(banner_indexed(path), path)
