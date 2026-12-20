"""SNES 4bpp art compiler for the CETRAS scrolling action platformer (scene_platformer).

Every input has two routes. The exact route (`<name>.pixels.json`, see
indexed_art.py) packs indexed pixels as drawn. The high-colour route
(`<name>.png`) cuts, scales and quantizes a painted sheet first; each
`*_indexed` function below is that first step, and the `pack_*` functions are
shared by both routes, so `./cetras art quantize` output builds to the same
bytes as the PNG it came from.
"""
import math
import numpy as np

from indexed_art import Indexed, Layout, Role

SPRITES = Layout("platformer_sprites", 32, 32, 4, 2, (
    Role("hero_idle", 0, 0, 32, 32, "hero"),
    Role("hero_walk", 0, 1, 32, 32, "hero"),
    Role("hero_air", 0, 2, 32, 32, "hero"),
    Role("hero_dash", 0, 3, 32, 32, "hero"),
    Role("drone", 1, 0, 32, 32, "enemy"),
    Role("turret", 1, 1, 32, 32, "enemy"),
    Role("gem", 1, 2, 16, 16, "gem"),
    Role("boss", 1, 3, 32, 32, "boss"),
), extra_palettes=("hero_p2",),
    note="Hero faces right. `hero_p2` (optional) is player 2's palette; otherwise it is a regrade of `hero`.")
TILES = Layout("platformer_tiles", 16, 16, 4, 2, (
    Role("floor", 0, 0, 16, 16, "tiles"),
    Role("wall", 0, 1, 16, 16, "tiles"),
    Role("ramp_up", 0, 2, 16, 16, "tiles"),
    Role("bridge", 0, 3, 16, 16, "tiles"),
    Role("spikes", 1, 0, 16, 16, "tiles"),
    Role("flag_off", 1, 1, 16, 16, "tiles"),
    Role("flag_on", 1, 2, 16, 16, "tiles"),
    Role("gem", 1, 3, 16, 16, "tiles"),
), required=True, note="Ramp down is ramp up mirrored. Index 0 shows the sky through the tile.")
SKY = Layout("sky", 256, 168, 1, 1, (Role("base", 0, 0, 256, 168, "sky"),), required=True,
             note="A 128x168 frame is mirrored to 256x168. At most 339 unique 8x8 tiles (H-flips shared).")


def _rgb555(r, g, b):
    return (int(r) >> 3) | ((int(g) >> 3) << 5) | ((int(b) >> 3) << 10)


def _pal_words(rgbs):
    out = [_rgb555(*c) for c in rgbs[:16]]
    while len(out) < 16:
        out.append(0)
    return out


def _tiles_4bpp(grid):
    h, w = grid.shape
    t = grid.reshape(h // 8, 8, w // 8, 8).transpose(0, 2, 1, 3).reshape(-1, 8, 8)
    bits = ((t[:, :, :, None] >> np.arange(4, dtype=np.uint8)) & 1).astype(np.uint8)
    packed = np.packbits(bits, axis=2).reshape(-1, 8, 4)
    out = np.empty((len(t), 32), dtype=np.uint8)
    out[:, 0:16:2] = packed[:, :, 0]
    out[:, 1:16:2] = packed[:, :, 1]
    out[:, 16:32:2] = packed[:, :, 2]
    out[:, 17:32:2] = packed[:, :, 3]
    return out.tobytes()


def _chroma_key_magenta(im):
    from PIL import Image
    arr = np.asarray(im.convert("RGBA"), dtype=np.int32).copy()
    r, g, b = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]
    is_bg = (r > 135) & (b > 135) & (g < 125) & ((r - g) > 55) & ((b - g) > 55)
    is_fringe = (r > 115) & (b > 115) & (g < 130) & ((r + b - 2 * g) > 95)
    mask = is_bg | is_fringe
    arr[mask, 3] = 0
    spill = (~mask) & ((r - g) > 30) & ((b - g) > 26) & (b > 72)
    if np.any(spill):
        arr[spill, 0] = 16
        arr[spill, 1] = 16
        arr[spill, 2] = 24
    return Image.fromarray(arr.astype(np.uint8))


def _extract_cell(sheet_rgba, rows, cols, r_idx, c_idx, tw, th, pad=0, align_bottom=True):
    from PIL import Image
    W, H = sheet_rgba.size
    x0, x1 = (c_idx * W) // cols, ((c_idx + 1) * W) // cols
    y0, y1 = (r_idx * H) // rows, ((r_idx + 1) * H) // rows
    cell = sheet_rgba.crop((x0, y0, x1, y1))
    mx, my = max(2, cell.width // 40), max(2, cell.height // 40)
    cell = cell.crop((mx, my, cell.width - mx, cell.height - my))
    bbox = cell.getbbox()
    if not bbox:
        return np.zeros((th, tw, 4), dtype=np.uint8)
    cropped = cell.crop(bbox)
    aw, ah = max(1, tw - pad * 2), max(1, th - pad * 2)
    scale = min(aw / cropped.width, ah / cropped.height)
    nw = max(1, min(aw, int(round(cropped.width * scale))))
    nh = max(1, min(ah, int(round(cropped.height * scale))))
    c_arr = np.asarray(cropped, dtype=np.float32)
    a = c_arr[:, :, 3:4] / 255.0
    pm = np.concatenate([c_arr[:, :, :3] * a, c_arr[:, :, 3:4]], axis=2)
    pm_im = Image.fromarray(np.clip(pm, 0, 255).astype(np.uint8)).resize((nw, nh), Image.Resampling.LANCZOS)
    p_arr = np.asarray(pm_im, dtype=np.float32)
    keep = p_arr[:, :, 3] >= 104
    rgb = np.zeros((nh, nw, 3), dtype=np.uint8)
    if np.any(keep):
        rgb[keep] = np.clip(p_arr[keep, :3] * (255.0 / np.maximum(p_arr[keep, 3:4], 1.0)), 0, 255).astype(np.uint8)
    out = np.zeros((th, tw, 4), dtype=np.uint8)
    ox = (tw - nw) // 2
    oy = (th - pad - nh) if align_bottom else ((th - nh) // 2)
    out[oy : oy + nh, ox : ox + nw, :3] = rgb
    out[oy : oy + nh, ox : ox + nw, 3] = np.where(keep, 255, 0)
    return out


def _quantize_rgba_group(arr_list, extra_colors=()):
    from PIL import Image
    pix = [a[a[:, :, 3] >= 128, :3] for a in arr_list if np.any(a[:, :, 3] >= 128)]
    n_med = max(1, 14 - len(extra_colors))
    if pix:
        strip = Image.fromarray(np.vstack(pix).reshape(1, -1, 3))
        q = strip.quantize(colors=n_med, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
        raw = q.getpalette()[: n_med * 3]
    else:  # every cell of the group is empty: nothing to quantize
        raw = []
    pal = [(16, 18, 28)]
    for i in range(0, len(raw), 3):
        pal.append((raw[i], raw[i + 1], raw[i + 2]))
    for c in extra_colors:
        pal.append(tuple(c))
    pal = [((r >> 3) * 255 // 31, (g >> 3) * 255 // 31, (b >> 3) * 255 // 31) for r, g, b in pal[:15]]
    while len(pal) < 15:
        pal.append((255, 255, 255))
    pal_np = np.array(pal, dtype=np.int32)
    out = []
    for a in arr_list:
        h, w, _ = a.shape
        m = a[:, :, 3] >= 128
        idx = np.zeros((h, w), dtype=np.uint8)
        if np.any(m):
            diff = a[m, :3].astype(np.int32)[:, None, :] - pal_np[None, :, :]
            d2 = diff[:, :, 0] ** 2 * 3 + diff[:, :, 1] ** 2 * 6 + diff[:, :, 2] ** 2 * 2
            idx[m] = np.argmin(d2, axis=1).astype(np.uint8) + 1
        out.append(idx)
    return _pal_words([(0, 0, 0)] + pal), pal, out


def build_platformer_sky(sky_path, hud_colors16):
    """Quantize a 16:9 Nano Banana 3 parallax sky into a seamless mirrored 256x168 Mode 1 BG2 backdrop."""
    from PIL import Image
    if sky_path is None:
        # Clean sunset gradient fallback for bare platformer starter
        grid = np.zeros((168, 256), dtype=np.uint8)
        for y in range(168):
            grid[y, :] = 1 + min(6, y // 24)
        sky_b = _tiles_4bpp(grid)
        pats = [bytes(32)]
        known = {pats[0]: 0}
        nt = np.zeros((32, 32), dtype=np.uint16)
        for ty in range(21):
            for tx in range(32):
                tile = sky_b[(ty * 32 + tx) * 32 : (ty * 32 + tx + 1) * 32]
                if tile not in known:
                    known[tile] = len(pats)
                    pats.append(tile)
                nt[4 + ty, tx] = known[tile] | (1 << 10)
        for r in range(4):
            nt[r, :] = nt[4, :]
        for r in range(25, 28):
            nt[r, :] = nt[24, :]
        nt_b = nt.astype("<u2").tobytes()
        pal = _pal_words([(0, 0, 0), (18, 28, 68), (32, 48, 108), (64, 72, 136), (118, 96, 152), (184, 128, 148), (236, 172, 136), (255, 212, 156)])
        return b"".join(pats), nt_b + nt_b, pal

    return pack_platformer_sky(platformer_sky_indexed(sky_path), strict=False)


def platformer_sky_indexed(sky_path):
    """High-colour step: a painted sky, squeezed to 128x168, mirrored, reduced to 15 colours."""
    from PIL import Image
    im = Image.open(sky_path).convert("RGB")
    half = im.resize((128, 168), Image.Resampling.LANCZOS)
    strip = Image.new("RGB", (256, 168))
    strip.paste(half, (0, 0))
    strip.paste(half.transpose(Image.Transpose.FLIP_LEFT_RIGHT), (128, 0))
    q = strip.quantize(colors=15, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    raw_p = list(q.getpalette()[:45]) + [0] * 45
    pal = [(raw_p[i], raw_p[i + 1], raw_p[i + 2]) for i in range(0, 45, 3)]
    return Indexed({"base": np.asarray(q, dtype=np.uint8) + 1}, {"sky": pal})


def load_platformer_sky(path):
    """Exact step: frame `base` (or the only frame), 256x168 or a 128x168 half that is mirrored.

    Returns None for a sheet of any other size, which keeps the built-in gradient sky as before."""
    import pixels
    from indexed_art import hex_rgb
    sheet = pixels.Sheet(path)
    name = "base" if "base" in sheet.frames else (next(iter(sheet.frames)) if len(sheet.frames) == 1 else None)
    if name is None:
        raise ValueError(f"{path.name}: the platformer sky needs a frame named base")
    data = sheet.frames[name]
    if data.shape not in ((168, 128), (168, 256)):
        return None  # sized for another kit's backdrop (e.g. the starters' shared 256x104 sky)
    if data.shape[1] == 128:
        data = np.hstack([data, data[:, ::-1]])
    extra = sorted(set(sheet.palettes) - {"sky"})
    if extra:
        raise ValueError(f"{path.name}: unknown palette {', '.join(extra)}; the sky has one, named sky")
    return Indexed({"base": data}, {"sky": hex_rgb(sheet.palettes.get("sky", sheet.palette))})


def pack_platformer_sky(ind, strict=True):
    """Pack a 256x168 indexed sky as BG2 tiles (H-flips shared) + a 32x32 map, twice, + BG palette 1.

    The high-colour route silently reuses the left neighbour once 340 tiles are
    used; the exact route (strict) reports it instead."""
    pal_w = _pal_words([(0, 0, 0)] + list(ind.palettes["sky"]))
    raw = _tiles_4bpp(ind.frames["base"])
    rev = bytes(int(f"{b:08b}"[::-1], 2) for b in range(256))
    pats = [bytes(32)]
    known = {pats[0]: 0}
    nt = np.zeros((32, 32), dtype=np.uint16)
    for ty in range(21):
        for tx in range(32):
            tile = raw[(ty * 32 + tx) * 32 : (ty * 32 + tx + 1) * 32]
            if tile not in known:
                if len(pats) >= 340:
                    if strict:
                        raise ValueError("platformer sky: more than 339 unique 8x8 tiles (H-flips count once); "
                                         "simplify it or draw a 128x168 half to be mirrored")
                    tid = int(nt[4 + ty, max(0, tx - 1)] & 0x43FF)
                    nt[4 + ty, tx] = tid | (1 << 10)
                    continue
                n = len(pats)
                pats.append(tile)
                known[tile] = n
                known.setdefault(tile.translate(rev), n | 0x4000)
            nt[4 + ty, tx] = known[tile] | (1 << 10)
    # Fill top ceiling (rows 0..3) and lower bedrock margin (rows 25..27) so open Mega Man X viewport has zero seams!
    for r in range(4):
        nt[r, :] = nt[4 + (3 - r), :] ^ 0x8000
    for r in range(25, 28):
        nt[r, :] = nt[24, :]
    nt_b = nt.astype("<u2").tobytes()
    return b"".join(pats), nt_b + nt_b, pal_w


def build_platformer_tiles(tileset_path=None):
    """Build 10 16x16 platformer metatiles (0=empty, 1=floor, 2=wall, 3=ramp_up, 4=bridge, 5=spikes, 6=flag_off, 7=flag_on, 8=gem, 9=ramp_down) + 16-color BG Pal 2."""
    if tileset_path is None:
        # Procedural cyber tiles fallback for bare starter
        meta = [np.zeros((16, 16), dtype=np.uint8)]  # 0 empty
        m1 = np.full((16, 16), 3, dtype=np.uint8)
        m1[0:3, :] = 10; m1[3, :] = 1; m1[15, :] = 1; m1[:, 0] = 1; m1[:, 15] = 1
        meta.append(m1)
        m2 = np.full((16, 16), 2, dtype=np.uint8)
        m2[0, :] = m2[15, :] = m2[:, 0] = m2[:, 15] = 1; m2[2:14, 2:14] = 3
        meta.append(m2)
        m3 = np.zeros((16, 16), dtype=np.uint8)
        for y in range(16):
            for x in range(16):
                if x + y >= 15:
                    m3[y, x] = 10 if (x + y) <= 17 else 3
        meta.append(m3)
        m4 = np.zeros((16, 16), dtype=np.uint8)
        m4[0:5, :] = 10; m4[5:7, 1:15] = 2
        meta.append(m4)
        m5 = np.zeros((16, 16), dtype=np.uint8)
        for sx in (2, 7, 12):
            m5[6:16, sx : sx + 3] = 12; m5[4:8, sx + 1] = 15
        meta.append(m5)
        m6 = np.zeros((16, 16), dtype=np.uint8); m6[2:16, 7:9] = 4; m6[14:16, 4:12] = 2
        meta.append(m6)
        m7 = m6.copy(); m7[2:7, 6:10] = 10; m7[3:6, 7:9] = 15
        meta.append(m7)
        m8 = np.zeros((16, 16), dtype=np.uint8); m8[3:13, 5:11] = 13; m8[5:11, 7:9] = 15
        meta.append(m8)
        meta.append(m3[:, ::-1].copy())  # 9 ramp down
        pal_w = _pal_words([
            (0, 0, 0), (16, 18, 28), (44, 52, 68), (72, 84, 108), (112, 128, 152),
            (152, 168, 192), (32, 92, 136), (48, 148, 204), (64, 204, 248), (120, 236, 255),
            (72, 232, 255), (180, 32, 48), (244, 68, 72), (248, 196, 40), (255, 232, 128), (255, 255, 255),
        ])
    else:
        return pack_platformer_tiles(platformer_tiles_indexed(tileset_path))

    blocks = []
    for m in meta:
        blocks.extend([m[0:8, 0:8], m[0:8, 8:16], m[8:16, 0:8], m[8:16, 8:16]])
    return _tiles_4bpp(np.vstack(blocks)), pal_w


def platformer_tiles_indexed(tileset_path):
    """High-colour step: key, crop, scale and quantize a painted 4x2 tile sheet."""
    from PIL import Image
    raw_im = Image.open(tileset_path).convert("RGBA")
    # Support either pure-black (#000000) or magenta (#FF00FF) tile sheet backgrounds!
    arr_full = np.asarray(raw_im, dtype=np.int32).copy()
    corner = arr_full[4, 4, :3]
    if corner[0] < 24 and corner[1] < 24 and corner[2] < 24:
        is_bg = (arr_full[:, :, 0] < 16) & (arr_full[:, :, 1] < 16) & (arr_full[:, :, 2] < 16)
        arr_full[is_bg, 3] = 0
        sheet = Image.fromarray(arr_full.astype(np.uint8))
    else:
        sheet = _chroma_key_magenta(raw_im)
    W, H = sheet.size
    cells = []
    for r in range(2):
        for c in range(4):
            x0, x1 = (c * W) // 4, ((c + 1) * W) // 4
            y0, y1 = (r * H) // 2, ((r + 1) * H) // 2
            cell = sheet.crop((x0, y0, x1, y1))
            bb = cell.getbbox()
            if r == 0 and c in (0, 1):
                # Opaque solid cavern stone & amethyst wall blocks: crop to tile artwork & fill 16x16 edge-to-edge!
                sub = cell.crop(bb) if bb else cell
                sub = sub.resize((16, 16), Image.Resampling.LANCZOS)
                arr = np.asarray(sub, dtype=np.uint8).copy()
                arr[:, :, 3] = 255
                cells.append(arr)
            elif r == 0 and c == 2:
                # 45-degree ascending crystal ramp: crop to artwork, keep crisp 45-deg silhouette!
                sub = cell.crop(bb) if bb else cell
                sub = sub.resize((16, 16), Image.Resampling.LANCZOS)
                arr = np.asarray(sub, dtype=np.uint8).copy()
                for yy in range(16):
                    for xx in range(16):
                        if xx + yy < 13:
                            arr[yy, xx, 3] = 0
                        elif xx + yy >= 15:
                            arr[yy, xx, 3] = 255
                cells.append(arr)
            elif r == 0 and c == 3:
                # Floating glowing mushroom-cap bridge: stretch full width 16px across top 9px!
                sub = cell.crop(bb).resize((16, 9), Image.Resampling.LANCZOS) if bb else cell.resize((16, 9))
                arr = np.zeros((16, 16, 4), dtype=np.uint8)
                arr[0:9, 0:16] = np.asarray(sub, dtype=np.uint8)
                cells.append(arr)
            else:
                align_b = (r == 1 and c in (0, 1, 2))
                cells.append(_extract_cell(sheet, 2, 4, r, c, 16, 16, pad=0, align_bottom=align_b))
    _, pal, idx_list = _quantize_rgba_group(cells, extra_colors=[(72, 236, 224), (255, 208, 64), (228, 56, 84)])
    return Indexed({r.name: idx for r, idx in zip(TILES.roles, idx_list)}, {"tiles": pal})


def pack_platformer_tiles(ind):
    """10 16x16 metatiles (0 empty, 1..8 the sheet's roles, 9 ramp down) + BG palette 2."""
    meta = [np.zeros((16, 16), dtype=np.uint8)] + [ind.frames[r.name] for r in TILES.roles]
    meta.append(ind.frames["ramp_up"][:, ::-1].copy())
    blocks = []
    for m in meta:
        blocks.extend([m[0:8, 0:8], m[0:8, 8:16], m[8:16, 0:8], m[8:16, 8:16]])
    return _tiles_4bpp(np.vstack(blocks)), _pal_words([(0, 0, 0)] + list(ind.palettes["tiles"]))


def build_platformer_sprites(sprites_path=None):
    """Build 128x256 4bpp OBJ_SIZE16_L32 platformer sheet + 8 CGRAM palettes."""
    return pack_platformer_sprites(platformer_sprites_indexed(sprites_path) if sprites_path is not None else None)


def platformer_sprites_indexed(sprites_path):
    """High-colour step: key magenta, then crop, scale and quantize each cell of a painted 4x2 sheet."""
    from PIL import Image
    sheet = _chroma_key_magenta(Image.open(sprites_path))
    cells = dict(
        hero_idle=_extract_cell(sheet, 2, 4, 0, 0, 32, 32, pad=1, align_bottom=True),
        hero_walk=_extract_cell(sheet, 2, 4, 0, 1, 32, 32, pad=1, align_bottom=True),
        hero_air=_extract_cell(sheet, 2, 4, 0, 2, 32, 32, pad=1, align_bottom=True),
        hero_dash=_extract_cell(sheet, 2, 4, 0, 3, 32, 32, pad=1, align_bottom=True),
        drone=_extract_cell(sheet, 2, 4, 1, 0, 32, 32, pad=2, align_bottom=False),
        turret=_extract_cell(sheet, 2, 4, 1, 1, 32, 32, pad=1, align_bottom=True),
        gem=_extract_cell(sheet, 2, 4, 1, 2, 16, 16, pad=1, align_bottom=False),
        boss=_extract_cell(sheet, 2, 4, 1, 3, 32, 32, pad=0, align_bottom=True),
    )
    extras = {"gem": [(64, 224, 255), (255, 96, 48), (255, 255, 255)]}
    frames, pals = {}, {}
    for group in SPRITES.groups():
        names = [r.name for r in SPRITES.roles if r.group == group]
        _, pals[group], idx = _quantize_rgba_group([cells[n] for n in names], extra_colors=extras.get(group, ()))
        frames.update(zip(names, idx))
    return Indexed(frames, pals)


def _hero_p2(hero_rgb):
    """Player 2: the hero palette with blues turned emerald."""
    out = [0]
    for r, g, b in hero_rgb:
        if b > r + 20 and b > g + 5:
            out.append(_rgb555(r, min(255, int(b * 0.96)), int(g * 0.72)))
        else:
            out.append(_rgb555(r, g, b))
    return out


SPRITE_SLOTS = dict(hero_idle=(0, 0), hero_walk=(0, 32), hero_air=(0, 64), hero_dash=(0, 96),
                    drone=(32, 0), turret=(32, 32), boss=(32, 64), gem=(64, 0))
GROUP_PAL = dict(hero=0, enemy=2, boss=3, gem=4)


def pack_platformer_sprites(ind):
    """Pack the sheet's roles into the OBJ sheet. A role the sheet leaves out keeps its built-in sprite;
    a palette group with no role given keeps its built-in palette too."""
    obj = np.zeros((256, 128), dtype=np.uint8)
    pals = []
    # Procedural fallback sprites for bare platformer starter
    p0_w = _pal_words([(0, 0, 0), (16, 20, 36), (24, 68, 164), (48, 124, 232), (108, 196, 255), (200, 212, 228), (248, 250, 255), (244, 196, 148), (72, 236, 255), (255, 255, 255)])
    p1_w = _pal_words([(0, 0, 0), (16, 28, 24), (24, 124, 72), (48, 188, 112), (112, 244, 168), (200, 212, 228), (248, 250, 255), (244, 196, 148), (255, 224, 84), (255, 255, 255)])
    p2_w = _pal_words([(0, 0, 0), (20, 16, 24), (64, 72, 88), (112, 124, 144), (172, 184, 204), (220, 44, 48), (255, 112, 72), (255, 224, 88), (255, 255, 255)])
    p3_w = _pal_words([(0, 0, 0), (24, 12, 16), (112, 24, 32), (184, 40, 48), (236, 84, 72), (96, 108, 124), (168, 180, 196), (255, 212, 64), (255, 255, 255)])
    p4_w = _pal_words([(0, 0, 0), (24, 18, 12), (148, 92, 16), (224, 160, 28), (255, 220, 72), (64, 224, 255), (255, 96, 48), (255, 255, 255)])
    for col in range(4):
        h = np.zeros((32, 32), dtype=np.uint8)
        h[4:12, 11:21] = 3; h[6:9, 15:21] = 8; h[12:22, 10:22] = 5; h[14:18, 20:28] = 4; h[22:31, 10:15] = 3; h[22:31, 17:22] = 3
        obj[0:32, col * 32 : (col + 1) * 32] = h
    obj[32:64, 0:32][8:24, 6:26] = 3; obj[32:64, 0:32][12:20, 10:16] = 5
    obj[32:64, 32:64][10:30, 6:26] = 3; obj[32:64, 32:64][12:18, 2:14] = 4
    obj[32:64, 64:96][2:31, 4:28] = 3; obj[32:64, 64:96][8:14, 10:18] = 7
    obj[64:80, 0:16][2:14, 4:12] = 4
    words = [p0_w, p1_w, p2_w, p3_w, p4_w]
    if ind is not None:
        for group, slot in GROUP_PAL.items():
            if not ind.present(SPRITES, group):
                continue
            words[slot] = _pal_words([(0, 0, 0)] + list(ind.palettes[group]))
            for name in ind.present(SPRITES, group):
                y, x = SPRITE_SLOTS[name]
                data = ind.frames[name]
                obj[y : y + data.shape[0], x : x + data.shape[1]] = data
        if ind.present(SPRITES, "hero"):
            p2 = ind.palettes.get("hero_p2")
            words[1] = _pal_words([(0, 0, 0)] + list(p2)) if p2 else _hero_p2(ind.palettes["hero"])
    p0_w, p1_w, p2_w, p3_w, p4_w = words

    # Common crisp 32x32 Explosion Burst (tile 76 -> y=32..63, x=96..127)
    exp = np.zeros((32, 32), dtype=np.uint8)
    for y in range(32):
        for x in range(32):
            r = math.hypot(x - 15.5, y - 15.5)
            if r < 12.5:
                exp[y, x] = 15 if r < 5.0 else (13 if r < 8.5 else (11 if r < 11.0 else 1))
    obj[32:64, 96:128] = exp

    # 16x16 Moving Hover Platform (tile 130 -> y=64..79, x=16..31)
    plat = np.zeros((16, 16), dtype=np.uint8)
    plat[0:2, :] = 1; plat[2:5, 1:15] = 13; plat[5:8, 2:14] = 2; plat[3, 3:13] = 15
    obj[64:80, 16:32] = plat
    # 16x16 Buster Plasma Bolt (tile 132 -> y=64..79, x=32..47)
    bolt = np.zeros((16, 16), dtype=np.uint8)
    bolt[5:11, 2:14] = 13; bolt[6:10, 4:13] = 15
    obj[64:80, 32:48] = bolt
    # 16x16 Enemy Crimson Orb (tile 134 -> y=64..79, x=48..63)
    orb = np.zeros((16, 16), dtype=np.uint8)
    for y in range(16):
        for x in range(16):
            r = math.hypot(x - 7.5, y - 7.5)
            if r < 5.2:
                orb[y, x] = 1 if r > 4.2 else (15 if r < 2.2 else 14)
    obj[64:80, 48:64] = orb
    # 16x16 Heart (tile 136 -> y=64..79, x=64..79)
    hrt = np.zeros((16, 16), dtype=np.uint8)
    hrows = ["01100110", "12211221", "12322221", "12222221", "01222210", "00122100", "00011000"]
    for yy, row in enumerate(hrows):
        for xx, ch in enumerate(row):
            if ch != "0":
                hrt[4 + yy, 4 + xx] = 1 if ch == "1" else (14 if ch == "2" else 15)
    obj[64:80, 64:80] = hrt

    p5_w = _pal_words([
        (0, 0, 0), (16, 20, 36), (32, 84, 152), (48, 148, 224), (72, 220, 255),
        (164, 248, 255), (255, 255, 255), (255, 196, 48), (255, 112, 32), (220, 40, 40),
        (128, 24, 24), (255, 136, 40), (255, 204, 64), (72, 232, 255), (255, 64, 64), (255, 255, 255),
    ])
    p6_w = p5_w
    p7_w = _pal_words([(0, 0, 0)] + [(255, 248, 224)] * 15)

    pals.extend(p0_w)
    pals.extend(p1_w)
    pals.extend(p2_w)
    pals.extend(p3_w)
    pals.extend(p4_w)
    pals.extend(p5_w)
    pals.extend(p6_w)
    pals.extend(p7_w)
    return obj, pals
