"""SNES 4bpp art compiler for scene.rpg (Overworld tiles, Battle backdrop, and OAM heroes/enemies/boss).

`rpg_tiles`, `rpg_overworld` and `rpg_battle_sprites` have two routes (see
indexed_art.py): `<name>.pixels.json` is packed exactly; `<name>.png` is cut,
scaled and quantized first (`rpg_*_indexed`). Both end in `pack_rpg_*`.
The overworld and battle sheets share palette groups, so they must both be
exact or both be PNGs.
"""

from pathlib import Path

import numpy as np
from PIL import Image

from indexed_art import Backdrop, Indexed, Layout, Picture, Role, load_backdrop, tile_overflow

TILES = Layout("rpg_tiles", 16, 16, 5, 2, (
    Role("grass", 0, 0, 16, 16, "grass_water"),
    Role("wall", 0, 1, 16, 16, "wall_plaza"),
    Role("water", 0, 2, 16, 16, "grass_water"),
    Role("fountain", 0, 3, 16, 16, "fountain_bridge"),
    Role("chest_open", 0, 4, 16, 16, "chest_portal"),
    Role("plaza", 1, 0, 16, 16, "wall_plaza"),
    Role("chest", 1, 1, 16, 16, "chest_portal"),
    Role("bridge", 1, 2, 16, 16, "fountain_bridge"),
    Role("portal", 1, 3, 16, 16, "chest_portal"),
), required=True, note="Metatiles 0-8 are grass, wall, water, fountain, plaza, chest, bridge, portal, chest_open. "
                       "Index 0 shows the backdrop colour.")
OVERWORLD = Layout("rpg_overworld", 16, 16, 4, 3, (
    Role("hero_down", 0, 0, 16, 16, "hero"),
    Role("hero_walk", 0, 1, 16, 16, "hero"),
    Role("hero_up", 0, 2, 16, 16, "hero"),
    Role("hero_side", 0, 3, 16, 16, "hero"),
    Role("elder", 1, 0, 16, 16, "ally"),
    Role("wisp", 1, 1, 16, 16, "moth"),
    Role("sentinel", 1, 2, 16, 16, "automaton"),
    Role("rune", 1, 3, 16, 16, "rune"),
    Role("hero_side_walk", 2, 0, 16, 16, "hero"),
), short_rows=1, note="hero_walk is the down walk; hero_side and hero_side_walk face right and are mirrored "
                      "for left (without hero_side_walk, the side walk uses hero_walk). A whole-grid sheet "
                      "may stop after row 1 (64x32).")
BATTLE = Layout("rpg_battle_sprites", 64, 64, 4, 2, (
    Role("moth", 0, 0, 32, 32, "moth"),
    Role("automaton", 0, 1, 32, 32, "automaton"),
    Role("stalker", 0, 2, 32, 32, "stalker"),
    Role("hero_battle", 0, 3, 32, 32, "hero"),
    Role("boss_idle", 1, 0, 64, 64, "boss"),
    Role("boss_attack", 1, 1, 64, 64, "boss"),
    Role("hero2_battle", 1, 2, 32, 32, "ally"),
    Role("boss_small", 1, 2, 32, 32, "boss", x=32),
    Role("slash", 1, 3, 32, 32, "rune"),
), note="32 px roles sit at their cell's top-left; boss_small (the overworld boss) sits right of hero2_battle. "
        "Groups are shared with rpg_overworld.")
SPRITE_SLOTS = dict(
    hero_down=(0, 0), hero_walk=(0, 16), hero_side_walk=(96, 96), hero_up=(0, 32), hero_side=(0, 48), elder=(0, 64), wisp=(0, 80),
    sentinel=(0, 96), rune=(0, 112), moth=(32, 0), automaton=(32, 32), stalker=(32, 64), hero_battle=(32, 96),
    hero2_battle=(64, 0), slash=(64, 32), boss_small=(64, 96), boss_idle=(128, 0), boss_attack=(128, 64),
)
GROUP_PAL = dict(hero=0, ally=1, rune=2, moth=4, automaton=5, stalker=6, boss=7)


def _bgr555(r, g, b):
    return ((int(b) >> 3) << 10) | ((int(g) >> 3) << 5) | (int(r) >> 3)


def _pal_words(rgb_list):
    return [_bgr555(r, g, b) for r, g, b in rgb_list]


def _tiles_4bpp(index):
    height, width = index.shape
    t = index.reshape(height // 8, 8, width // 8, 8).transpose(0, 2, 1, 3)
    p = np.packbits(t[..., None] >> np.arange(4) & 1, axis=3)
    return p.reshape(-1, 8, 2, 2).transpose(0, 2, 1, 3).tobytes()


def _chroma_key_magenta(im):
    arr = np.asarray(im.convert("RGBA"), dtype=np.int32).copy()
    r, g, b = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]
    is_bg = (r > 150) & (b > 150) & (g < 118) & ((r - g) > 65) & ((b - g) > 65)
    is_fringe = (r > 135) & (b > 135) & (g < 125) & ((r + b - 2 * g) > 120)
    mask = is_bg | is_fringe
    arr[mask, 3] = 0
    spill = (~mask) & ((r - g) > 52) & ((b - g) > 52) & (r > 105) & (b > 105)
    if np.any(spill):
        lum = (arr[spill, 0] * 3 + arr[spill, 1] * 6 + arr[spill, 2]) // 10
        arr[spill, 0] = np.minimum(arr[spill, 0], lum // 2)
        arr[spill, 1] = np.minimum(arr[spill, 1], lum // 2)
        arr[spill, 2] = np.minimum(arr[spill, 2], lum // 2)
    return Image.fromarray(arr.astype(np.uint8))


def _extract_cell(sheet_rgba, rows, cols, r_idx, c_idx, tw, th, pad=0, align_bottom=True):
    W, H = sheet_rgba.size
    x0, x1 = (c_idx * W) // cols, ((c_idx + 1) * W) // cols
    y0, y1 = (r_idx * H) // rows, ((r_idx + 1) * H) // rows
    cell = sheet_rgba.crop((x0, y0, x1, y1))
    mx, my = max(2, cell.width // 44), max(2, cell.height // 44)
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


def _quantize_rgba_group(arr_list):
    """Quantize a group of RGBA sprites sharing one 15-color SNES 4bpp OBJ palette (index 0 = transparent)."""
    pix = [a[a[:, :, 3] >= 128, :3] for a in arr_list if np.any(a[:, :, 3] >= 128)]
    if not pix:
        return [0] * 16, [np.zeros(a.shape[:2], dtype=np.uint8) for a in arr_list], [(0, 0, 0)] * 15
    all_rgb = np.vstack(pix)
    strip = Image.fromarray(all_rgb.reshape(1, -1, 3))
    q = strip.quantize(colors=14, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    raw = q.getpalette()[: 14 * 3]
    pal = [(16, 14, 28)] + [(raw[i], raw[i + 1], raw[i + 2]) for i in range(0, len(raw), 3)]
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
    return _pal_words([(0, 0, 0)] + pal), out, pal


def _quantize_opaque_15(im_list):
    """Quantize opaque RGB tiles into 15-color BG palette (index 0 reserved for backdrop)."""
    all_rgb = np.vstack([np.asarray(im.convert("RGB")).reshape(-1, 3) for im in im_list])
    strip = Image.fromarray(all_rgb.reshape(1, -1, 3))
    q = strip.quantize(colors=15, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    raw = q.getpalette()[: 15 * 3]
    pal = [(raw[i], raw[i + 1], raw[i + 2]) for i in range(0, len(raw), 3)]
    pal = [((r >> 3) * 255 // 31, (g >> 3) * 255 // 31, (b >> 3) * 255 // 31) for r, g, b in pal[:15]]
    while len(pal) < 15:
        pal.append((248, 248, 255))
    pal_np = np.array(pal, dtype=np.int32)
    out = []
    for im in im_list:
        arr = np.asarray(im.convert("RGB"), dtype=np.int32)
        h, w, _ = arr.shape
        diff = arr.reshape(-1, 1, 3) - pal_np[None, :, :]
        d2 = diff[:, :, 0] ** 2 * 3 + diff[:, :, 1] ** 2 * 6 + diff[:, :, 2] ** 2 * 2
        idx = (np.argmin(d2, axis=1).astype(np.uint8) + 1).reshape(h, w)
        out.append(idx)
    return _pal_words([(12, 14, 38)] + pal), out, pal


def build_rpg_overworld_tiles(tileset_path):
    """Compile 4x2 NB3 tileset into 9 16x16 BG1 metatiles (36 8x8 4bpp tiles) + 4 BG palettes (CGRAM 16..79).
    Metatile IDs:
      0=star_grass, 1=temple_wall, 2=astral_water, 3=heal_fountain,
      4=cobble_plaza, 5=chest_closed, 6=crystal_bridge, 7=sanctum_portal, 8=chest_open
    Palette assignment per metatile (BG Pal 1..4):
      Pal 1: 0 (star_grass), 2 (astral_water)
      Pal 2: 1 (temple_wall), 4 (cobble_plaza)
      Pal 3: 3 (heal_fountain), 6 (crystal_bridge)
      Pal 4: 5 (chest_closed), 7 (sanctum_portal), 8 (chest_open)
    """
    return pack_rpg_tiles(rpg_tiles_indexed(tileset_path))


def rpg_tiles_indexed(tileset_path):
    """High-colour step: centre-crop, trim and scale each cell, derive the open chest from the plaza,
    and quantize each palette group to 15 colours. No file gives flat placeholder tiles."""
    if tileset_path is not None and tileset_path.is_file():
        src = Image.open(tileset_path).convert("RGB")
        W, H = src.size
        raw_tiles = []
        for r in range(2):
            for c in range(4):
                x0, x1 = (c * W) // 4, ((c + 1) * W) // 4
                y0, y1 = (r * H) // 2, ((r + 1) * H) // 2
                cell = src.crop((x0, y0, x1, y1))
                # Center-crop square so 16:9 sheets don't squash tiles horizontally
                s = min(cell.width, cell.height)
                cx, cy = (cell.width - s) // 2, (cell.height - s) // 2
                cell = cell.crop((cx, cy, cx + s, cy + s))
                # Trim 3% border margin to guarantee crisp seamless edges
                m = max(1, s // 36)
                cell = cell.crop((m, m, s - m, s - m)).resize((16, 16), Image.Resampling.LANCZOS)
                raw_tiles.append(cell)
        # Tile 8: Opened treasure chest (cobble_plaza with dimmed open lid center)
        opened = raw_tiles[4].copy()
        op_arr = np.asarray(opened, dtype=np.uint8).copy()
        op_arr[5:12, 4:12] = np.clip(op_arr[5:12, 4:12].astype(np.int32) // 2 + 24, 0, 255).astype(np.uint8)
        op_arr[4:6, 4:12] = (188, 148, 68)
        op_arr[11:12, 4:12] = (156, 118, 48)
        raw_tiles.append(Image.fromarray(op_arr))
    else:
        # Clean procedural fallback for unit tests/starters without NB3 art
        cols_rgb = [
            (32, 92, 68), (88, 80, 108), (28, 78, 152), (68, 208, 224),
            (66, 72, 98), (196, 144, 52), (56, 196, 224), (224, 176, 68), (84, 78, 96),
        ]
        raw_tiles = [Image.new("RGB", (16, 16), c) for c in cols_rgb]

    order = ("grass", "wall", "water", "fountain", "plaza", "chest", "bridge", "portal", "chest_open")
    cells = dict(zip(order, raw_tiles))
    frames, pals = {}, {}
    for group in TILES.groups():
        names = [n for n in order if n in [r.name for r in TILES.roles if r.group == group]]
        _, idx, pals[group] = _quantize_opaque_15([cells[n] for n in names])
        frames.update(zip(names, idx))
    return Indexed(frames, pals)


def pack_rpg_tiles(ind):
    """9 metatiles as 36 8x8 tiles after a blank tile, + BG palettes 1-4, + each metatile's palette."""
    order = ("grass", "wall", "water", "fountain", "plaza", "chest", "bridge", "portal", "chest_open")
    group = {r.name: r.group for r in TILES.roles}
    groups = TILES.groups()
    # Pack 9 metatiles x 4 8x8 tiles (TL, TR, BL, BR) sequentially into a 16x144 image -> 36 8x8 tiles!
    # Put blank tile 0 first (4bpp zeros) so tile index 1..36 hold the 9 metatiles cleanly!
    chunks = [b"\x00" * 32]
    for name in order:
        mt = ind.frames[name]
        chunks.append(_tiles_4bpp(mt[0:8, 0:8]))
        chunks.append(_tiles_4bpp(mt[0:8, 8:16]))
        chunks.append(_tiles_4bpp(mt[8:16, 0:8]))
        chunks.append(_tiles_4bpp(mt[8:16, 8:16]))
    words = []
    for g in groups:
        words += _pal_words([(12, 14, 38)] + list(ind.palettes[g]))
    return b"".join(chunks), words, [1 + groups.index(group[n]) for n in order]


BATTLE_BG = Backdrop(
    "rpg_battle_bg", ((256, 144),), bands=(("top", 0, 48), ("middle", 48, 96), ("bottom", 96, 144)),
    note="One 256x144 frame (`base` or the only frame), shown in map rows 4-21. Rows 0-47 use palette "
         "`top` (BG palette 5), 48-95 `middle` (6) and 96-143 `bottom` (7); a palette not named is "
         "`palette`. At most 254 unique 8x8 tiles (a tile repeated in the same band is stored once; "
         "no flips). Index 0 is transparent.")
BATTLE_BANDS = ((0, 6, 5, "top"), (6, 12, 6, "middle"), (12, 18, 7, "bottom"))
BATTLE_BG_TILES = 254


def battle_bg_indexed(battle_bg_path):
    """High-colour step: resize the backdrop to 256x144 and give each 48-row band 15 colours.
    Past 254 unique tiles, similar tiles within a band are merged. The picture returned is what
    the kit shows. Without a file, a flat night colour."""
    if battle_bg_path is not None and Path(battle_bg_path).is_file():
        im = Image.open(battle_bg_path).convert("RGB").resize((256, 144), Image.Resampling.LANCZOS)
    else:
        im = Image.new("RGB", (256, 144), (20, 22, 54))
    arr = np.asarray(im, dtype=np.int32)
    # 3 bands: starlit arches (pal 5), pillars and horizon (pal 6), the astrolabe floor (pal 7)
    pals = {}
    pal_nps = {}
    for r0, r1, pid, name in BATTLE_BANDS:
        sub = im.crop((0, r0 * 8, 256, r1 * 8))
        q = sub.quantize(colors=15, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
        raw = q.getpalette()[: 15 * 3]
        p = [(raw[i], raw[i + 1], raw[i + 2]) for i in range(0, len(raw), 3)]
        p = [((r >> 3) * 255 // 31, (g >> 3) * 255 // 31, (b >> 3) * 255 // 31) for r, g, b in p[:15]]
        while len(p) < 15:
            p.append((240, 240, 255))
        pals[name] = p
        pal_nps[pid] = np.array(p, dtype=np.int32)

    # Quantize each 8x8 tile into its band's palette (18 rows x 32 cols = 576 tiles)
    grid_tiles = []
    grid_pals = []
    for ty in range(18):
        pid = 5 if ty < 6 else (6 if ty < 12 else 7)
        pnp = pal_nps[pid]
        for tx in range(32):
            block = arr[ty * 8 : ty * 8 + 8, tx * 8 : tx * 8 + 8]
            diff = block.reshape(-1, 1, 3) - pnp[None, :, :]
            d2 = diff[:, :, 0] ** 2 * 3 + diff[:, :, 1] ** 2 * 6 + diff[:, :, 2] ** 2 * 2
            qtile = (np.argmin(d2, axis=1).astype(np.uint8) + 1).reshape(8, 8)
            grid_tiles.append(qtile)
            grid_pals.append(pid)

    # Deduplicate, then merge similar tiles down to <= 255 (8,192 bytes at SKY_ADDR)
    uniq = [np.zeros((8, 8), dtype=np.uint8)]
    uniq_rgb = [np.zeros((8, 8, 3), dtype=np.int32)]
    uniq_pal = [5]
    mapping = []
    for idx, (qt, pid) in enumerate(zip(grid_tiles, grid_pals)):
        # Exact match first
        found = -1
        for ui in range(1, len(uniq)):
            if uniq_pal[ui] == pid and np.array_equal(uniq[ui], qt):
                found = ui
                break
        if found >= 0:
            mapping.append((found, pid))
        else:
            pnp = pal_nps[pid]
            rgb = pnp[qt - 1]
            mapping.append((len(uniq), pid))
            uniq.append(qt)
            uniq_rgb.append(rgb)
            uniq_pal.append(pid)

    max_tiles = BATTLE_BG_TILES + 1
    if len(uniq) > max_tiles:
        # Fast RGB-space k-medoids / greedy similarity merge within each palette band
        keep = [0]
        # Allocate budget proportionally across the 3 bands (85 tiles each)
        remap = {0: 0}
        for pid, budget in ((5, 84), (6, 85), (7, 85)):
            idxs = [i for i in range(1, len(uniq)) if uniq_pal[i] == pid]
            if len(idxs) <= budget:
                for i in idxs:
                    remap[i] = len(keep)
                    keep.append(i)
            else:
                vecs = np.array([uniq_rgb[i].reshape(-1) for i in idxs], dtype=np.float32)
                # Pick well-spread representatives via farthest-point seeding + nearest assignment
                chosen = [0]
                dmin = np.sum((vecs - vecs[0]) ** 2, axis=1)
                for _ in range(budget - 1):
                    nxt = int(np.argmax(dmin))
                    chosen.append(nxt)
                    dnew = np.sum((vecs - vecs[nxt]) ** 2, axis=1)
                    dmin = np.minimum(dmin, dnew)
                rep_vecs = vecs[chosen]
                rep_ids = []
                for c in chosen:
                    rep_ids.append(len(keep))
                    keep.append(idxs[c])
                for loc_i, orig_i in enumerate(idxs):
                    best_c = int(np.argmin(np.sum((rep_vecs - vecs[loc_i]) ** 2, axis=1)))
                    remap[orig_i] = rep_ids[best_c]
        uniq = [uniq[k] for k in keep]
        mapping = [(remap[ti], pid) for ti, pid in mapping]

    picture = np.zeros((144, 256), dtype=np.uint8)
    for n, (ti, _) in enumerate(mapping):
        ty, tx = divmod(n, 32)
        picture[ty * 8 : ty * 8 + 8, tx * 8 : tx * 8 + 8] = uniq[ti]
    return Picture(dict(base=picture), pals)


def pack_rpg_battle_bg(pic, path=None):
    """BG2 4bpp tiles (<=255 = 8,192 bytes), 32x32 map and BG palettes 5-7 from a picture (exact).
    Tiles are stored in reading order; a tile repeated within its band is stored once."""
    data = pic.frames["base"]
    pals = []
    for _, _, _, name in BATTLE_BANDS:
        pals.extend(_pal_words([(12, 14, 38)] + [tuple(c) for c in pic.palettes[name]]))
    uniq = [np.zeros((8, 8), dtype=np.uint8)]
    known = {}
    tmap = np.zeros((32, 32), dtype="<u2")
    for r0, r1, pid, _ in BATTLE_BANDS:
        for ty in range(r0, r1):
            for tx in range(32):
                cell = data[ty * 8 : ty * 8 + 8, tx * 8 : tx * 8 + 8]
                if not cell.any():
                    ti = 0
                else:
                    key = (pid, cell.tobytes())
                    if key not in known:
                        known[key] = len(uniq)
                        uniq.append(cell)
                    ti = known[key]
                # rows 0..3 stay blank under the top HUD; rows 4..21 hold the arena
                tmap[4 + ty, tx] = (pid << 10) | ti
    if len(uniq) - 1 > BATTLE_BG_TILES:
        raise tile_overflow(path, "rpg_battle_bg", len(uniq) - 1, BATTLE_BG_TILES, "repeats within a band shared")
    chr_bytes = b"".join(_tiles_4bpp(np.ascontiguousarray(t)) for t in uniq)
    return chr_bytes, tmap.tobytes(), pals


def build_rpg_battle_bg(battle_bg_path):
    """Compile the battle backdrop into BG2 tiles, map and BG palettes 5-7: NAME.pixels.json
    exactly, else NAME.png (or a flat colour) through `battle_bg_indexed`."""
    if battle_bg_path is not None and str(battle_bg_path).endswith(".pixels.json"):
        return pack_rpg_battle_bg(load_backdrop(battle_bg_path, BATTLE_BG), battle_bg_path)
    return pack_rpg_battle_bg(battle_bg_indexed(battle_bg_path), battle_bg_path)


def build_rpg_sprites(overworld_path, battle_path):
    """Compile Overworld 16x16 sprites + Battle 32x32 heroes/enemies + 64x64 Boss (2 poses) into 128x256 4bpp OBJ sheet.
    Layout (OBJ_SIZE16_L32):
      y=0..15   (tiles 0,2,4,6,8,10,12,14): Overworld 16x16 (Lyra x4, Elder, Wisp, Sentinel, Star-Rune)
      y=32..63  (tiles 64,68,72,76):        Battle 32x32 (Astral Moth, Brass Automaton, Void Stalker, Lyra Battle)
      y=64..95  (tiles 128,132,136,140):    Battle 32x32 (Cael Battle, Starlight Slash FX, Boss Overworld 32x32, Star Orb 32x32)
      y=128..191 (tiles 256,260,320,324):   Boss 64x64 Idle Pose (4x 32x32 quadrants)
      y=128..191 (tiles 264,268,328,332):   Boss 64x64 Attack/Charge Pose (4x 32x32 quadrants)
    Palettes (CGRAM 128..255, OBJ Pal 0..7):
      Pal 0: Lyra (Overworld + Battle)
      Pal 1: Cael Battle + Weaver Elder NPC
      Pal 2: Starlight Slash FX + Golden Star-Rune
      Pal 3: Hit-Flash White/Gold (used when enemy or hero flashes on damage!)
      Pal 4: Astral Moth (Overworld Wisp + Battle Moth)
      Pal 5: Brass Automaton (Overworld Sentinel + Battle Automaton)
      Pal 6: Void Stalker
      Pal 7: Eclipse Weaver Boss (Idle + Charge + Overworld Boss Avatar)
    """
    return pack_rpg_sprites(rpg_sprites_indexed(overworld_path, battle_path))


def rpg_sprites_indexed(overworld_path, battle_path):
    """High-colour step for both sprite sheets at once (they share palette groups): key magenta, fit each
    cell and quantize each group to 15 colours. A missing sheet gives flat placeholder boxes."""
    if overworld_path is not None and overworld_path.is_file():
        ow = _chroma_key_magenta(Image.open(overworld_path))
        lyra_ow = [_extract_cell(ow, 2, 4, 0, c, 16, 16, pad=0, align_bottom=True) for c in range(4)]
        elder_ow = _extract_cell(ow, 2, 4, 1, 0, 16, 16, pad=0, align_bottom=True)
        wisp_ow  = _extract_cell(ow, 2, 4, 1, 1, 16, 16, pad=0, align_bottom=False)
        sent_ow  = _extract_cell(ow, 2, 4, 1, 2, 16, 16, pad=0, align_bottom=True)
        rune_ow  = _extract_cell(ow, 2, 4, 1, 3, 16, 16, pad=0, align_bottom=False)
    else:
        blank16 = np.zeros((16, 16, 4), dtype=np.uint8)
        blank16[2:14, 3:13] = (140, 160, 255, 255)
        lyra_ow = [blank16.copy() for _ in range(4)]
        elder_ow = wisp_ow = sent_ow = rune_ow = blank16.copy()

    if battle_path is not None and battle_path.is_file():
        bt = _chroma_key_magenta(Image.open(battle_path))
        moth_bt   = _extract_cell(bt, 2, 4, 0, 0, 32, 32, pad=0, align_bottom=False)
        auto_bt   = _extract_cell(bt, 2, 4, 0, 1, 32, 32, pad=0, align_bottom=True)
        wolf_bt   = _extract_cell(bt, 2, 4, 0, 2, 32, 32, pad=0, align_bottom=True)
        lyra_bt   = _extract_cell(bt, 2, 4, 0, 3, 32, 32, pad=0, align_bottom=True)
        boss_idle = _extract_cell(bt, 2, 4, 1, 0, 64, 64, pad=0, align_bottom=True)
        boss_atk  = _extract_cell(bt, 2, 4, 1, 1, 64, 64, pad=0, align_bottom=True)
        boss_ow32 = _extract_cell(bt, 2, 4, 1, 0, 32, 32, pad=0, align_bottom=True)
        cael_bt   = _extract_cell(bt, 2, 4, 1, 2, 32, 32, pad=0, align_bottom=True)
        slash_bt  = _extract_cell(bt, 2, 4, 1, 3, 32, 32, pad=0, align_bottom=False)
    else:
        blank32 = np.zeros((32, 32, 4), dtype=np.uint8)
        blank32[4:28, 4:28] = (200, 160, 255, 255)
        blank64 = np.zeros((64, 64, 4), dtype=np.uint8)
        blank64[6:58, 6:58] = (220, 140, 255, 255)
        moth_bt = auto_bt = wolf_bt = lyra_bt = cael_bt = slash_bt = boss_ow32 = blank32.copy()
        boss_idle = boss_atk = blank64.copy()

    cells = dict(
        hero_down=lyra_ow[0], hero_walk=lyra_ow[1], hero_up=lyra_ow[2], hero_side=lyra_ow[3], hero_battle=lyra_bt,
        elder=elder_ow, hero2_battle=cael_bt, rune=rune_ow, slash=slash_bt, wisp=wisp_ow, moth=moth_bt,
        sentinel=sent_ow, automaton=auto_bt, stalker=wolf_bt, boss_idle=boss_idle, boss_attack=boss_atk,
        boss_small=boss_ow32,
    )
    order = list(cells)
    frames, pals = {}, {}
    for group in GROUP_PAL:
        names = [n for n in order if n in _GROUP_OF and _GROUP_OF[n] == group]
        _, idx, pals[group] = _quantize_rgba_group([cells[n] for n in names])
        frames.update(zip(names, idx))
    return Indexed(frames, pals)


_GROUP_OF = {r.name: r.group for r in OVERWORLD.roles + BATTLE.roles}


def merge_sprites(overworld, battle, names=("rpg_overworld", "rpg_battle_sprites")):
    """Join the exact overworld and battle sheets (either may be None) into one Indexed."""
    sheets = [(n, ind, lay) for n, ind, lay in zip(names, (overworld, battle), (OVERWORLD, BATTLE)) if ind is not None]
    frames, pals = {}, {}
    for _, ind, _ in sheets:
        frames.update(ind.frames)
    for group in GROUP_PAL:
        named = [(n, ind.palettes[group]) for n, ind, _ in sheets if group in ind.named]
        users = [(n, ind.palettes[group]) for n, ind, lay in sheets if ind.present(lay, group)]
        pick = named or users
        if not pick:
            continue
        if any(list(p) != list(pick[0][1]) for _, p in pick):
            raise ValueError(f"{' and '.join(n for n, _ in pick)}: palette group {group} differs between the "
                             f"two sheets; name one palette {group} (or the same one in both)")
        pals[group] = pick[0][1]
    return Indexed(frames, pals)


def pack_rpg_sprites(ind):
    """Pack overworld + battle roles, the hit-flash palette and the damage glyphs. A role left out stays
    empty (the RPG kit has no built-in sprites); a group with no role given gets an all-black palette."""
    obj = np.zeros((256, 128), dtype=np.uint8)
    pals = [0] * 128
    frames = dict(ind.frames)
    if "hero_side_walk" not in frames and "hero_walk" in frames:
        frames["hero_side_walk"] = frames["hero_walk"]  # the kit's side walk before the role existed
    for name, (y, x) in SPRITE_SLOTS.items():
        if name in frames:
            data = frames[name]
            obj[y : y + data.shape[0], x : x + data.shape[1]] = data
    for group, slot in GROUP_PAL.items():
        if group in ind.palettes:
            pals[slot * 16 : slot * 16 + 16] = _pal_words([(0, 0, 0)] + list(ind.palettes[group]))

    # Pal 3: Brilliant Hit-Flash / Critical Spark / Outlined Floating Damage Numbers
    # idx 1 = deep outline, idx 2..9 = bright white, idx 10..12 = radiant gold, idx 13..15 = emerald heal
    pals[48:64] = _pal_words(
        [(0, 0, 0), (16, 12, 28)]
        + [(255, 252, 236)] * 8
        + [(255, 212, 64)] * 3
        + [(80, 248, 168)] * 3
    )

    # Stamp crisp outlined 16x16 JRPG floating damage digits (0..9), '+', '!', Timed-Hit Star, and Charge Orb
    # into unused OBJ rows y=16..31 (tiles 32..46) and y=96..111 (tiles 192..202), rendered with Pal 3 / Pal 2.
    glyphs_5x7 = {
        "0": ["01110", "10001", "10011", "10101", "11001", "10001", "01110"],
        "1": ["00100", "01100", "00100", "00100", "00100", "00100", "01110"],
        "2": ["01110", "10001", "00001", "00110", "01000", "10000", "11111"],
        "3": ["11110", "00001", "00001", "01110", "00001", "00001", "11110"],
        "4": ["00010", "00110", "01010", "10010", "11111", "00010", "00010"],
        "5": ["11111", "10000", "11110", "00001", "00001", "10001", "01110"],
        "6": ["01110", "10000", "11110", "10001", "10001", "10001", "01110"],
        "7": ["11111", "00001", "00010", "00100", "01000", "01000", "01000"],
        "8": ["01110", "10001", "10001", "01110", "10001", "10001", "01110"],
        "9": ["01110", "10001", "10001", "01111", "00001", "00010", "01100"],
        "+": ["00000", "00100", "00100", "11111", "00100", "00100", "00000"],
        "!": ["00100", "00100", "00100", "00100", "00100", "00000", "00100"],
        "*": ["00100", "01110", "11011", "10101", "11011", "01110", "00100"],
        "o": ["00000", "01110", "11111", "11111", "11111", "01110", "00000"],
    }

    def _stamp_outlined_16(ch, fill_idx, hi_idx):
        pat = glyphs_5x7[ch]
        buf = np.zeros((16, 16), dtype=np.uint8)
        for ry, row in enumerate(pat):
            for rx, bit in enumerate(row):
                if bit == "1":
                    y0 = 1 + ry * 2
                    x0 = 3 + rx * 2
                    buf[y0 : y0 + 2, x0 : x0 + 2] = hi_idx if ry < 2 else fill_idx
        out = buf.copy()
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                if dx == 0 and dy == 0:
                    continue
                sh = np.roll(np.roll(buf > 0, dy, axis=0), dx, axis=1)
                out[(out == 0) & sh] = 1
        return out

    slots = [
        ("0", 16, 0, 4, 11), ("1", 16, 16, 4, 11), ("2", 16, 32, 4, 11), ("3", 16, 48, 4, 11),
        ("4", 16, 64, 4, 11), ("5", 16, 80, 4, 11), ("6", 16, 96, 4, 11), ("7", 16, 112, 4, 11),
        ("8", 96, 0, 4, 11), ("9", 96, 16, 4, 11),
        ("+", 96, 32, 14, 4), ("!", 96, 48, 11, 4), ("*", 96, 64, 11, 4), ("o", 96, 80, 11, 4),
    ]
    for ch, sy, sx, fidx, hidx in slots:
        obj[sy : sy + 16, sx : sx + 16] = _stamp_outlined_16(ch, fidx, hidx)

    return obj, pals
