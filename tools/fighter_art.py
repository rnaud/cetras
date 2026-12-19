"""Nano Banana 3 offline SNES 4bpp art compiler for CETRAS 1v1 arcade fighter (scene_fighter)."""
import math
import numpy as np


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


def _extract_cell(sheet_rgba, rows, cols, r_idx, c_idx, tw, th, align_bottom=True):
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
    scale = min((tw - 2) / cropped.width, (th - 2) / cropped.height)
    nw = max(1, min(tw - 2, int(round(cropped.width * scale))))
    nh = max(1, min(th - 2, int(round(cropped.height * scale))))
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
    oy = (th - 1 - nh) if align_bottom else ((th - nh) // 2)
    out[oy : oy + nh, ox : ox + nw, :3] = rgb
    out[oy : oy + nh, ox : ox + nw, 3] = np.where(keep, 255, 0)
    return out


def compile_stage_bg(bg_path, hud_colors16):
    """Quantize a 4:3 Nano Banana 3 fighting arena PNG into 256x168 4bpp BG1 tiles (<=16KB) + 2KB tilemap + 128-word CGRAM."""
    from PIL import Image
    bg_cgram = [0] * 128
    bg_cgram[0:16] = list(hud_colors16)
    if bg_path is None:
        # Procedural fallback dojo for bare fighter starter
        grid = np.full((168, 256), 2, dtype=np.uint8)
        grid[0:56, :] = 1
        grid[120:168, :] = 4
        grid[120:124, :] = 6
        bg_cgram[32:48] = _pal_words([(0, 0, 0), (36, 28, 64), (72, 48, 92), (120, 72, 96), (132, 92, 52), (176, 124, 68), (232, 184, 96)])
        bg_cgram[48:64] = bg_cgram[32:48]
        bg_cgram[64:80] = bg_cgram[32:48]
        nt = np.zeros((32, 32), dtype=np.uint16)
        raw = _tiles_4bpp(grid)
        pats = [bytes(32)]
        known = {pats[0]: 0}
        for ty in range(21):
            for tx in range(32):
                tile = raw[(ty * 32 + tx) * 32 : (ty * 32 + tx + 1) * 32]
                if tile not in known:
                    known[tile] = len(pats)
                    pats.append(tile)
                nt[4 + ty, tx] = known[tile] | (2 << 10)
        return b"".join(pats).ljust(16384, b"\0")[:16384], nt.astype("<u2").tobytes(), bg_cgram

    im = Image.open(bg_path).convert("RGB").resize((256, 176), Image.Resampling.LANCZOS)
    im_rgb = np.asarray(im, dtype=np.float32)
    rev = bytes(int(f"{b:08b}"[::-1], 2) for b in range(256))

    # Quantize 3 horizontal bands (rows 3..24 = y=24..200) into BG palettes 2, 3, 4
    # with balanced tile budgets (170 tiles per band = 510 <= 511) and RGB-space nearest-tile merge!
    pats = [bytes(32)]
    nt = np.zeros((32, 32), dtype=np.uint16)
    band_specs = (
        (0, 56, 0, 7, 2, 165),     # Sky band (7 rows = 224 tiles -> <=165 unique)
        (56, 120, 7, 15, 3, 185),  # Mid architecture band (8 rows = 256 tiles -> <=185 unique)
        (120, 176, 15, 22, 4, 160),# Arena floor band (7 rows = 224 tiles -> <=160 unique)
    )
    for y0, y1, r0, r1, pal_slot, budget in band_specs:
        band_im = im.crop((0, y0, 256, y1))
        q = band_im.quantize(colors=15, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
        raw_p = list(q.getpalette()[:45]) + [0] * 45
        cols = [(0, 0, 0)] + [(raw_p[i], raw_p[i + 1], raw_p[i + 2]) for i in range(0, 45, 3)]
        bg_cgram[pal_slot * 16 : pal_slot * 16 + 16] = _pal_words(cols)
        idx_grid = np.asarray(q, dtype=np.uint8) + 1
        raw = _tiles_4bpp(idx_grid)
        nrows = r1 - r0
        # RGB representation of each 8x8 tile for perceptual nearest-tile matching
        rgb_band = im_rgb[y0:y1, :, :].reshape(nrows, 8, 32, 8, 3).transpose(0, 2, 1, 3, 4).reshape(-1, 192)
        # Rank tiles by detail variance so flat sky/floor tiles merge first and crisp edges stay exact!
        variances = rgb_band.reshape(-1, 64, 3).var(axis=1).sum(axis=1)
        order = np.argsort(-variances)

        band_known = {}
        band_tids = []
        band_rgbs = []
        overflow = []
        for pos in order:
            ty_rel, tx = divmod(int(pos), 32)
            tile = raw[int(pos) * 32 : (int(pos) + 1) * 32]
            if tile in band_known:
                nt[3 + r0 + ty_rel, tx] = band_known[tile] | (pal_slot << 10)
            elif len(band_tids) < budget and len(pats) < 511:
                tid = len(pats)
                pats.append(tile)
                band_known[tile] = tid
                band_known.setdefault(tile.translate(rev), tid | 0x4000)
                band_tids.append(tid)
                band_rgbs.append(rgb_band[int(pos)])
                nt[3 + r0 + ty_rel, tx] = tid | (pal_slot << 10)
            else:
                overflow.append((ty_rel, tx, int(pos)))

        if overflow and band_rgbs:
            bank_rgb = np.stack(band_rgbs, axis=0)  # (K, 192)
            for ty_rel, tx, pos in overflow:
                d = ((bank_rgb - rgb_band[pos]) ** 2).sum(axis=1)
                best_tid = band_tids[int(np.argmin(d))]
                nt[3 + r0 + ty_rel, tx] = best_tid | (pal_slot << 10)

    tile_bytes = b"".join(pats).ljust(16384, b"\0")[:16384]
    return tile_bytes, nt.astype("<u2").tobytes(), bg_cgram


def _map_fighter_semantic(rgba_arr):
    """Map white-and-crimson NB3 martial artist RGBA into team-recolorable 1..15 semantic indices!
    1=outline, 2=dark hair, 3..5=warm skin ramp, 6..9=gi cloth ramp (recolorable per fighter!),
    10..12=headband/belt/gloves accent (recolorable!), 13..15=energy glow/white highlight."""
    h, w, _ = rgba_arr.shape
    out = np.zeros((h, w), dtype=np.uint8)
    r = rgba_arr[:, :, 0].astype(np.int32)
    g = rgba_arr[:, :, 1].astype(np.int32)
    b = rgba_arr[:, :, 2].astype(np.int32)
    a = rgba_arr[:, :, 3]
    lum = (r * 3 + g * 6 + b) // 10
    for y in range(h):
        for x in range(w):
            if a[y, x] < 128:
                continue
            R, G, B, L = int(r[y, x]), int(g[y, x]), int(b[y, x]), int(lum[y, x])
            if L < 36:
                out[y, x] = 1  # crisp ink outline
            elif B > R + 35 and B > 110:
                # Blue energy spark (blast pose)
                out[y, x] = 15 if L > 185 else 14
            elif R > G + 42 and R > B + 42 and R > 95:
                # Crimson headband / gloves / belt (team accent!)
                if R > 215 and G > 140:
                    out[y, x] = 14  # flame highlight on uppercut
                elif R < 145:
                    out[y, x] = 10
                elif R < 200:
                    out[y, x] = 11
                else:
                    out[y, x] = 12
            elif R > B + 28 and G > B + 10 and R > 115 and G < 215:
                # Warm skin / tanned muscle ramp (preserved across all fighter palettes!)
                if L < 105:
                    out[y, x] = 3
                elif L < 155:
                    out[y, x] = 4
                else:
                    out[y, x] = 5
            elif L < 74 and (R >= B):
                # Dark brown hair
                out[y, x] = 2
            else:
                # Neutral/cream Gi cloth ramp (recolorable White / Cobalt / Emerald / Crimson!)
                if L < 115:
                    out[y, x] = 6
                elif L < 168:
                    out[y, x] = 7
                elif L < 216:
                    out[y, x] = 8
                else:
                    out[y, x] = 9
    return out


def _draw_fx_fireball():
    g = np.zeros((32, 32), dtype=np.uint8)
    for y in range(32):
        for x in range(32):
            dx, dy = (x - 19.0) * 0.9, (y - 16.0) * 1.1
            r = math.hypot(dx, dy)
            if r < 11.5:
                g[y, x] = 1 if r > 10.2 else (15 if r < 4.0 else (14 if r < 6.8 else (12 if r < 9.0 else 10)))
            elif x < 18 and abs(y - 16) < max(0, (x - 2) * 0.6):
                if ((x + y) & 3) != 0:
                    g[y, x] = 14 if abs(y - 16) < 4 else 11
    return g


def _draw_fx_spark():
    g = np.zeros((32, 32), dtype=np.uint8)
    for y in range(32):
        for x in range(32):
            dx, dy = abs(x - 15.5), abs(y - 15.5)
            d = math.hypot(dx, dy)
            star = (dx < 2.5 and dy < 14) or (dy < 2.5 and dx < 14) or (abs(dx - dy) < 2.2 and d < 12)
            if d < 6.5 or star:
                g[y, x] = 15 if d < 4.2 else (14 if d < 8.5 else 11)
    return g


def _draw_fx_guard():
    g = np.zeros((32, 32), dtype=np.uint8)
    for y in range(32):
        for x in range(32):
            dx, dy = (x - 16.0) * 1.4, (y - 16.0) * 0.85
            d = math.hypot(dx, dy)
            if 7.0 <= d <= 12.5:
                g[y, x] = 15 if d < 9.2 else (14 if d < 11.2 else 10)
    return g


def build_fighter_sheet_and_palettes(sprites_path=None):
    """Build 128x256 4bpp OBJ_SIZE16_L32 fighter sheet (8x 48x48 poses + 4x 32x32 FX) + 8 CGRAM palettes."""
    obj = np.zeros((256, 128), dtype=np.uint8)

    if sprites_path is not None:
        from PIL import Image
        sheet = _chroma_key_magenta(Image.open(sprites_path))
        # 8 poses in 4x2 NB3 grid -> packed as 2 cols x 4 rows of 48x48 (y=0..191, x=0..95)
        for p in range(8):
            sr, sc = divmod(p, 4)
            dr, dc = divmod(p, 2)
            rgba = _extract_cell(sheet, 2, 4, sr, sc, 48, 48, align_bottom=(p != 3))
            obj[dr * 48 : (dr + 1) * 48, dc * 48 : (dc + 1) * 48] = _map_fighter_semantic(rgba)
    else:
        # Clean procedural martial artist fallback for bare fighting starter
        for p in range(8):
            dr, dc = divmod(p, 2)
            f = np.zeros((48, 48), dtype=np.uint8)
            f[8:16, 19:29] = 4   # head
            f[9:11, 18:30] = 11  # headband
            f[16:31, 17:31] = 8  # gi torso
            f[28:31, 17:31] = 10 # belt
            f[31:46, 16:23] = 7  # left leg
            f[31:46, 25:32] = 7  # right leg
            if p == 4:
                f[17:22, 31:45] = 12  # punch
            elif p == 5:
                f[22:28, 30:46] = 8   # kick
            elif p == 6:
                f[18:24, 30:42] = 14  # wave
            elif p == 7:
                f[2:18, 26:34] = 14   # uppercut
            obj[dr * 48 : (dr + 1) * 48, dc * 48 : (dc + 1) * 48] = f

    # Row y=192..223 (tiles 384, 388, 392, 396): 32x32 Combat FX!
    obj[192:224, 0:32]  = _draw_fx_fireball()
    obj[192:224, 32:64] = _draw_fx_spark()
    obj[192:224, 64:96] = _draw_fx_guard()
    obj[192:224, 96:128] = _draw_fx_fireball()

    def fighter_pal(gi4, acc3):
        return _pal_words([
            (0, 0, 0),
            (18, 16, 26),     # 1 ink outline
            (64, 38, 26),     # 2 dark hair
            (156, 98, 66),    # 3 skin shadow
            (216, 152, 108),  # 4 skin mid
            (252, 204, 158),  # 5 skin highlight
            gi4[0], gi4[1], gi4[2], gi4[3],  # 6..9 gi cloth ramp
            acc3[0], acc3[1], acc3[2],       # 10..12 headband/belt/gloves
            (255, 164, 36),   # 13 amber flame
            (255, 224, 84),   # 14 gold/energy highlight
            (255, 255, 255),  # 15 pure white
        ])

    pals = []
    # Pal 0: P1 Hero (White Gi + Crimson Headband/Gloves)
    pals.extend(fighter_pal(
        [(132, 132, 148), (188, 188, 200), (232, 232, 240), (252, 252, 255)],
        [(136, 20, 28), (212, 36, 44), (252, 88, 76)],
    ))
    # Pal 1: Rival 1 KAZE (Cobalt Blue Gi + Electric Cyan Trim)
    pals.extend(fighter_pal(
        [(20, 44, 112), (38, 84, 180), (72, 136, 232), (144, 196, 255)],
        [(16, 128, 168), (44, 200, 244), (144, 244, 255)],
    ))
    # Pal 2: Rival 2 VIPER (Shadow Emerald Gi + Solar Gold Trim)
    pals.extend(fighter_pal(
        [(18, 52, 44), (32, 96, 76), (56, 148, 112), (112, 204, 156)],
        [(168, 104, 16), (232, 172, 28), (255, 228, 92)],
    ))
    # Pal 3: Boss IGNIS (Obsidian Crimson Gi + Molten Flame Trim)
    pals.extend(fighter_pal(
        [(44, 18, 32), (88, 28, 48), (144, 40, 60), (208, 72, 80)],
        [(212, 64, 16), (255, 132, 24), (255, 224, 72)],
    ))
    # Pal 4: Blazing Solar Wave Fireball
    pals.extend(fighter_pal(
        [(148, 32, 16), (216, 68, 20), (255, 148, 32), (255, 224, 96)],
        [(196, 44, 20), (255, 120, 28), (255, 212, 64)],
    ))
    # Pal 5: Electric Cyan Lightning Wave & Guard Spark
    pals.extend(fighter_pal(
        [(20, 68, 148), (44, 136, 224), (96, 212, 255), (204, 248, 255)],
        [(28, 112, 196), (72, 196, 255), (188, 248, 255)],
    ))
    # Pal 6: Golden Super Flare & Hit Starburst
    pals.extend(fighter_pal(
        [(184, 104, 16), (236, 164, 28), (255, 216, 68), (255, 250, 180)],
        [(220, 88, 20), (255, 184, 40), (255, 244, 132)],
    ))
    # Pal 7: Bright White Hit-Flash
    pals.extend(_pal_words([(0, 0, 0)] + [(255, 248, 224)] * 15))
    return obj, pals
