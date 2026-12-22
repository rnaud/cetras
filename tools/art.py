"""Compile the horizontal street template to Mode 1 tile, sprite and palette banks."""

import json
import math
from functools import lru_cache

import numpy as np
from PIL import Image
from contract import pages
import scene
import scene_topdown
from motion import map_pose, runtime_frames
from score import arcade_sfx_bank, music_bank
from pixels import Sheet
from streampack import COLUMN_BYTES, MAP_BYTES, SLOTS, compact
import indexed_art
from indexed_art import kit_input
import street_art

# VRAM addresses in words. The panorama and the street use double-width maps.
VRAM = {
    "street": 0,
    "streetmap": 0x2800,
    "hudmap": 0x4800,
    "sky": 0x3000,
    "intro": 0x4C00,
    "hud": 0x5000,
    "skymap": 0x5800,
    "clearmap": 0x5400,
    "actors": 0x6000,
}
FLOOR = 191


def words(data):
    return np.asarray(data, dtype="<u2").tobytes()


def tiles(index, planes=4):
    """PPU plane pairs are interleaved by row, most significant pixel first."""
    height, width = index.shape
    t = index.reshape(height // 8, 8, width // 8, 8).transpose(0, 2, 1, 3)
    p = np.packbits(t[..., None] >> np.arange(planes) & 1, axis=3)
    return p.reshape(-1, 8, planes // 2, 2).transpose(0, 2, 1, 3).tobytes()


def palette(colors):
    return [r // 8 | (g // 8 << 5) | (b // 8 << 10) for r, g, b in colors]


def pack_ramp(pals, pack_key, *names):
    """A sprite pack palette as 15 colours: one name of `names`, exactly 15 "rrggbb" strings.

    A pack palette is written over a 15-entry CGRAM slice; any other length
    would shift every later colour, so it is an error."""
    for name in names:
        if name in pals:
            ramp = pals[name]
            where = f"$.art.{pack_key}.palettes.{name}"
            if not isinstance(ramp, list) or len(ramp) != 15:
                got = len(ramp) if isinstance(ramp, list) else type(ramp).__name__
                raise ValueError(f"{where}: expected 15 colours (index 0 is transparent), got {got}")
            for i, c in enumerate(ramp):
                if not (isinstance(c, str) and len(c) == 6 and all(ch in "0123456789abcdefABCDEF" for ch in c)):
                    raise ValueError(f"{where}[{i}]: expected an rrggbb hex colour, got {c!r}")
            return palette([bytes.fromhex(c) for c in ramp])
    raise ValueError(f"$.art.{pack_key}: missing sprite/palette key (expected one of {names})")


def indexed(images, count=15):
    # Lock one palette for every pose of an actor. Exclude the transparent gutter.
    mapped, rgb = indexed_rgb(images, count)
    return mapped, [0] + palette(rgb)


def indexed_rgb(images, count=15):
    """indexed() with the palette as `count` 8-bit RGB tuples (what an exact sheet stores)."""
    pixels = np.concatenate([np.asarray(im).reshape(-1, 4) for im in images])
    opaque = pixels[pixels[:, 3] >= 110, :3]
    if not len(opaque):
        raise ValueError("art contains no visible pixels")
    q = Image.fromarray(opaque[:, None, :]).quantize(
        count, method=Image.Quantize.MEDIANCUT
    )
    pal = list(q.getpalette()[:45])
    pal.extend([0] * (45 - len(pal)))
    pal = [tuple(pal[i : i + 3]) for i in range(0, 45, 3)]
    mapped = []
    for im in images:
        ids = np.asarray(
            im.convert("RGB").quantize(palette=q, dither=Image.Dither.NONE)
        )
        mapped.append(
            np.where(np.asarray(im)[:, :, 3] < 110, 0, np.minimum(ids, count - 1) + 1).astype(
                "uint8"
            )
        )
    return mapped, pal


def layer(parts):
    # Color index zero is always empty. Share duplicate and flipped tiles across banks.
    patterns = [bytes(32)]
    known = {patterns[0]: 0}
    grid = np.zeros((32, 32), dtype=np.uint16)
    for im, y, bank in parts:
        data = tiles(im)
        for i in range(0, len(data), 32):
            tile = data[i : i + 32]
            if tile not in known:
                n = len(patterns)
                patterns.append(tile)
                flip = (
                    np.frombuffer(tile, dtype="uint8")
                    .reshape(2, 8, 2)[:, ::-1, :]
                    .tobytes()
                )
                known.setdefault(tile, n)
                known.setdefault(flip, n | 0x8000)
                known.setdefault(tile.translate(REVERSE), n | 0x4000)
                known.setdefault(flip.translate(REVERSE), n | 0xC000)
            row, col = i // 1024, i // 32 % 32
            palette_id = bank if isinstance(bank, int) else int(bank[row, col])
            grid[y // 8 + row, col] = known[tile] | (palette_id << 10)
    return b"".join(patterns), words(grid)


def canopy(facade, colors, bounds, material="awning", banks=None):
    """Use one local tile palette to mark the landing line and a scalloped valance."""
    left, right, top = bounds
    if banks is None:
        banks = np.full((7, 32), 4, dtype="uint8")
    timber = material == "timber"
    bank = 7 if timber else 6
    start = 16 * bank
    # The lower street occupies screen lines 128 through 183.
    top -= 128
    bottom = min(56, top + 9)
    old = banks.copy()
    banks[top // 8 : (bottom + 7) // 8, left // 8 : right // 8 + 1] = bank
    local = (old != banks).repeat(8, 0).repeat(8, 1)
    colors[start : start + 16] = colors[64:80]
    # Reuse four shades close to their neighbours in the original stone ramp.
    for old, new in [(2, 1), (5, 4), (7, 8), (12, 13)]:
        facade[local & (facade == old)] = new
    shades = (
        [(255, 236, 158), (188, 116, 54), (115, 58, 36), (52, 24, 30)]
        if timber
        else [(255, 236, 158), (240, 73, 49), (170, 33, 36), (72, 16, 32)]
    )
    for index, word in zip((2, 5, 7, 12), palette(shades)):
        colors[start + index] = word
    for x in range(left, right + 1):
        for dy in range(bottom - top):
            if timber:
                edge = (x - left) % 16
                if dy >= 6 and edge not in (2, 3, 4):
                    continue
                index = (2, 12, 5, 5, 7, 12, 7, 7, 12)[dy]
                if edge == 0 and 1 <= dy <= 5:
                    index = 12
                if edge == 3 and dy == 3:
                    index = 2
                facade[top + dy, x] = index
                continue
            stripe = (x - left + dy // 3) % 10
            if dy == 8 and stripe % 5 in (0, 4):
                continue
            if dy == 0:
                index = 2
            elif dy == 1 or dy == 6:
                index = 12
            elif stripe < 5:
                index = 5 if dy < 5 else 7
            else:
                index = 2 if dy < 5 else 3
            facade[top + dy, x] = index
    return banks


REVERSE = bytes(int(f"{i:08b}"[::-1], 2) for i in range(256))

# 5x7 uppercase font expressed as rows. One tile per letter in the HUD.
FONT = dict(
    zip(
        "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-.",
        [
            "0e11111f111111",
            "1e11111e11111e",
            "0f10101010100f",
            "1e11111111111e",
            "1f10101e10101f",
            "1f10101e101010",
            "0f10101711110f",
            "1111111f111111",
            "0e04040404040e",
            "0702020212120c",
            "11121418141211",
            "1010101010101f",
            "111b1515111111",
            "11191513111111",
            "0e11111111110e",
            "1e11111e101010",
            "0e11111115120d",
            "1e11111e141211",
            "0f10100e01011e",
            "1f040404040404",
            "1111111111110e",
            "11111111110a04",
            "1111111515150a",
            "11110a040a1111",
            "11110a04040404",
            "1f01020408101f",
            "0e11131519110e",
            "040c040404040e",
            "0e11010204081f",
            "1e01010601111e",
            "02060a121f0202",
            "1f10101e01011e",
            "0e10101e11110e",
            "1f010204080808",
            "0e11110e11110e",
            "0e11110f01010e",
            "0000001f000000",
            "00000000000606",
        ],
    )
)


PANEL_CHARS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 "


def album_rows(count):
    """Eight opaque HUD cells per mask. Gold digits identify collected cards."""
    return words([
        (0x2000 | 127) if i >= count else
        (0x2400 | (91 + PANEL_CHARS.index(str(i + 1)))) if mask & (1 << i) else
        (0x2000 | 44)
        for mask in range(1 << count) for i in range(8)
    ])


def checkpoint_menu(stages, tour=False):
    """Two independent three-row strips. Select changes only the top strip."""
    names = [" ".join(s["game"]["district"].replace("-", " ").replace(".", " ").split())
             for s in stages]
    total = 0

    def strip(first, second, third, album=False):
        grid = np.zeros((3, 32), dtype="<u2")
        grid[:, 2:30] = 0x207f
        grid[:, 2] = 0x242b
        grid[:, 29] = 0x642b
        for i, text in enumerate((first, second, third)):
            if len(text) > 26:
                raise ValueError(f"checkpoint menu row too long: {text}")
            start = 5 if i == 2 and album else (32 - len(text)) // 2
            for j, char in enumerate(text, start):
                grid[i, j] = (0x2400 if not i else 0x2000) | (91 + PANEL_CHARS.index(char))
        return words(grid)

    choices = [strip("START  NEW STORY", names[0], "L RESISTANCE   R VETERAN")]
    saves = [strip("NO SAVED STORY", "CLEAR A DISTRICT TO SAVE", "ONE POSTCARD PER DISTRICT")]
    for n, name in enumerate(names, 1):
        choices.append(strip(f"START  PRACTICE {n}", name, "L RESISTANCE   R VETERAN"))
        total += len(stages[n - 1]["game"]["rescue"])
        complete = n == len(names)
        destination = "ALL DISTRICTS CLEAR" if complete else f"NEXT  {n + 1} {names[n]}"
        action = "REPLAY" if complete else "RESUME"
        for mode in ("NORMAL", "RESISTANCE", "VETERAN"):
            saves.append(strip(f"X START {action}  {mode}", destination, f"{total:2} SAFE  CARDS", album=True))
    if tour:
        choices.extend((strip("START  ARCADE", "FULL ROUTE  NO CONTINUE", "BEST  000000"),
                        strip("START  BOSS RUSH", "HEAVY SHOTS  X GUARD", "BEST  000000")))
    menu = dict(choices=b"".join(choices), saves=b"".join(saves))
    if tour:
        # Rows 5..12 replace the Story tally, including its album strip.
        cards = []
        for mode in ("ARCADE", "BOSS RUSH"):
            for status in ("STAGE CLEAR", "RUN OVER", "PARIS LIBERE"):
                grid = np.full((8, 32), 0x207f, dtype="<u2")
                grid[:, :4] = grid[:, 28:] = 0
                grid[:, 4] = 0x242b
                grid[:, 27] = 0x642b
                for row, line in ((0, mode), (1, status), (3, "SCORE  000000"),
                                  (4, "BEST   000000"), (6, "START  NEXT" if status == "STAGE CLEAR"
                                                         else "START  TITLE")):
                    for col, char in enumerate(line, (32 - len(line)) // 2):
                        grid[row, col] = (0x2400 if row in (0, 3, 6) else 0x2000) | (91 + PANEL_CHARS.index(char))
                cards.append(words(grid))
        menu["scorecards"] = b"".join(cards) + words([0x2400 | ord(c) if c != " " else 0
                                                     for c in "GUARD 5 "])
    return menu


def checkpoint_intro(intro, menu, gallery=False):
    """Keep the masthead and reuse the opaque results frame and font."""
    grid = np.frombuffer(intro, dtype="<u2").reshape(32, 32).copy()
    grid[7:] = 0
    grid[8, 3:29] = 0x242a
    grid[16, 3:29] = 0xa42a
    grid[8, 2], grid[8, 29] = 0x2429, 0x6429
    grid[16, 2], grid[16, 29] = 0xa429, 0xe429
    grid[12, 2], grid[12, 29] = 0x242b, 0x642b
    grid[12, 3:29] = 0x207f
    for start, key in ((9, "choices"), (13, "saves")):
        grid[start:start + 3] = np.frombuffer(menu[key], dtype="<u2", count=96).reshape(3, 32)
    options = [(21, 11, "SELECT  DISTRICT", 0x2400)]
    if "scorecards" in menu:
        options = [(20, 12, "UP DOWN  MODE", 0x2400), (22, 12, "SELECT PRACTICE", 0x2400)]
    if gallery:
        options.append((21, 12, "A GALLERY", 0x2400))
    for row, start, text, attr in (
        *options,
        (24, 4, "B JUMP   Y FIRE   X BLAST", 0x2000),
        (25, 3, "DOWN BOARD  L EXIT  R DRIFT", 0x2000),
        (26, 3, "UP DOOR    P2 START CO-OP", 0x2400),
    ):
        for i, c in enumerate(text, start):
            if c != " ":
                grid[row, i] = attr | ord(c)
    return words(grid)


def ending_rows(clear, story, count, total):
    """Three seven-row panels. Retain the frame and the live album below row 11."""
    base = np.frombuffer(clear, dtype="<u2").reshape(32, 32)[5:12]
    pages = []
    for lines in (story, *[
        ("PARIS LIBERE", f"{count} DISTRICTS CLEAR", f"{total} PEOPLE RESCUED", reward)
        for reward in ("FIND EVERY POSTCARD", "ALBUM COMPLETE")
    ]):
        grid = base.copy()
        grid[:, 5:27] = 0x2000 | 127
        for row, line in zip((0, 2, 4, 6), lines):
            start = (32 - len(line)) // 2
            color = 0x2400 if row in (0, 6) else 0x2000
            for col, char in enumerate(line, start):
                grid[row, col] = color | (91 + PANEL_CHARS.index(char))
        pages.append(words(grid))
    return b"".join(pages)


def _bgr555(r, g, b):
    return ((b >> 3) << 10) | ((g >> 3) << 5) | (r >> 3)


PORTRAIT = indexed_art.Layout("hud_portrait", 8, 8, 3, 2, (
    indexed_art.Role("portrait", 0, 0, 16, 16, "hud"),
    indexed_art.Role("badge", 0, 2, 8, 8, "hud"),
), max_index=3, note="2bpp: indices 1-3 take the HUD style's three tones (dark, mid, bright) and 0 is "
                     "transparent; the sheet's own palette is only for previews. A role left out keeps the "
                     "kit's emblem.")
PORTRAIT_PREVIEW = [(40, 44, 60), (136, 140, 160), (236, 236, 244)] + [(0, 0, 0)] * 12


def portrait_indexed(path):
    """High-colour step: greyscale, trim the dark border, stretch contrast and cut 3 tones at 16x16 and 8x8."""
    src_p = Image.open(path).convert("L")
    arr_full = np.asarray(src_p, dtype=np.uint8)
    # Trim outer dark border so the portrait subject fills the 16x16 brass medallion cleanly
    ys, xs = np.where(arr_full > 32)
    if len(xs) > 16 and len(ys) > 16:
        pad = max(4, (max(int(xs.max() - xs.min()), int(ys.max() - ys.min()))) // 14)
        x0, y0 = max(0, int(xs.min()) - pad), max(0, int(ys.min()) - pad)
        x1, y1 = min(src_p.width, int(xs.max()) + pad), min(src_p.height, int(ys.max()) + pad)
        src_p = src_p.crop((x0, y0, x1, y1))
    frames = {}
    for sz, name in ((16, "portrait"), (8, "badge")):
        arr = np.asarray(src_p.resize((sz, sz), Image.Resampling.LANCZOS), dtype=np.float32)
        lo = float(np.percentile(arr, 12))
        hi = float(np.percentile(arr, 94))
        norm = np.clip((arr - lo) / max(1.0, hi - lo) * 255.0, 0, 255)
        frames[name] = np.where(norm < 72, 1, np.where(norm < 168, 2, 3)).astype(np.uint8)
    return indexed_art.Indexed(frames, {"hud": PORTRAIT_PREVIEW})


def _ornate_hud_sheet(is_shmup=False, hud_portrait_path=None, hud_style="classic", emblem=None, portrait=None,
                      ui_frame=None, ui_font=None, cursor=None):
    """Authentic 1993-1994 SNES 2bpp 3-tone beveled brass & Atlantean HUD tileset.

    `emblem` picks the 16x16 portrait fallback (tiles 6-9) and 8x8 badge (tile 16): "submarine" for the
    shmup, "crest" for other kits. `is_shmup` is the older spelling of emblem="submarine". A portrait
    (an Indexed from portrait_indexed or the exact route, or a PNG path) replaces them. `ui_frame` and
    `ui_font` (Indexed sheets, ui_art.FRAME / ui_art.FONT) replace the hud_style's frame tiles and font."""
    if emblem is None and is_shmup:
        emblem = "submarine"
    if portrait is None and hud_portrait_path is not None:
        portrait = portrait_indexed(hud_portrait_path)
    import marquee

    sheet = np.zeros((64, 128), dtype="uint8")

    def glyph(n):
        y, x = divmod(n, 16)
        return sheet[y * 8 : y * 8 + 8, x * 8 : x * 8 + 8]

    def draw_art(n, rows):
        g = glyph(n)
        for y, row in enumerate(rows):
            for x, ch in enumerate(row):
                g[y, x] = int(ch)

    # Bold 7x7 3-tone metallic-shaded SNES font (top bright=3, lower bevel=2, drop-shadow=1)
    for ch, encoded in marquee.FACE.items():
        rows = np.frombuffer(bytes.fromhex(encoded), dtype=np.uint8)
        dots = (rows[:, None] & (64 >> np.arange(7))) != 0
        cell = glyph(ord(ch))
        cell[1:, 1:][dots] = 1
        cell[1:, :7][dots] = 1
        cell[:7, 1:][dots] = 1
        for y in range(7):
            tone = 3 if y < 3 else 2
            cell[y, :7][dots[y]] = tone

    # Opaque slate-backed panel lettering (91..127), space=127 is solid slate fill (1).
    for n, c in enumerate(PANEL_CHARS, 91):
        g = glyph(n)
        g[:] = 1
        if c != " ":
            src = glyph(ord(c))
            g[src == 2] = 2
            g[src == 3] = 3

    # Tile 1: Riveted brass top-left outer corner bracket (flippable H/V for all 4 corners!)
    draw_art(1, [
        "13333333",
        "33222222",
        "32132222",
        "32321211",
        "32211111",
        "32221111",
        "32211111",
        "32111111",
    ])
    # Tile 2: Heavy 3-tone beveled horizontal brass beam with rivet (top molding; V-flip for bottom!)
    draw_art(2, [
        "11111111",
        "33333333",
        "22232222",
        "22321222",
        "22212222",
        "11111111",
        "11111111",
        "11111111",
    ])
    # Tile 3: Heavy 3-tone beveled vertical brass pillar / divider
    draw_art(3, [
        "11322111",
        "11322111",
        "11332111",
        "11321111",
        "11322111",
        "11322111",
        "11322111",
        "11322111",
    ])
    # Tile 4: Brass T-joint divider junction on top molding (V-flip for bottom!)
    draw_art(4, [
        "11111111",
        "33333333",
        "22322222",
        "22332222",
        "22321222",
        "11322111",
        "11322111",
        "11322111",
    ])
    # Tile 5: Chiseled Atlantean stone beveled molding (for dialogue ribbon)
    draw_art(5, [
        "11111111",
        "33331333",
        "22221222",
        "22222222",
        "11111111",
        "11111111",
        "11111111",
        "11111111",
    ])
    # Tiles 6..9: 16x16 Brass Diving Helmet Portrait inside recessed porthole plaque!
    draw_art(6, [
        "11111133",
        "11113332",
        "11133222",
        "11332211",
        "11322133",
        "11321321",
        "11221232",
        "11221321",
    ])
    draw_art(7, [
        "33111111",
        "22311111",
        "22221111",
        "11222111",
        "21122111",
        "12122111",
        "21122111",
        "12122111",
    ])
    draw_art(8, [
        "11221212",
        "11222111",
        "11122222",
        "11332222",
        "13232122",
        "12222222",
        "11111111",
        "11111111",
    ])
    draw_art(9, [
        "21122111",
        "11222111",
        "22221111",
        "22223111",
        "21232211",
        "22222111",
        "11111111",
        "11111111",
    ])
    # Tile 10: Recessed empty heart container socket (renders behind OAM red hearts!)
    draw_art(10, [
        "11221221",
        "12322222",
        "12211122",
        "12211122",
        "11211121",
        "11121211",
        "11112111",
        "11111111",
    ])
    # Tile 11: Mini Flippers icon (GEAR slot 1: speed upgrade)
    draw_art(11, [
        "11111111",
        "11331111",
        "13223111",
        "12222311",
        "11222231",
        "11123221",
        "11113321",
        "11111111",
    ])
    # Tile 12: Mini Harpoon spearhead icon (GEAR slot 2: ranged weapon upgrade)
    draw_art(12, [
        "11111131",
        "11111331",
        "11113231",
        "11132111",
        "11321111",
        "13211111",
        "12111111",
        "11111111",
    ])
    # Tile 13: Mini Winged Jump-Fin icon (GEAR slot 3: high jump upgrade)
    draw_art(13, [
        "11133111",
        "11323111",
        "13223311",
        "12222231",
        "11322221",
        "11133321",
        "11111111",
        "11111111",
    ])
    # Tile 14: Recessed pearl socket (renders behind OAM gold pearl goal pips!)
    draw_art(14, [
        "11222211",
        "12322221",
        "22111122",
        "22111122",
        "22111122",
        "22111122",
        "12222221",
        "11222211",
    ])
    # Tile 15: Embedded glowing Atlantean corner jewel (used with pal 2 cyan!)
    draw_art(15, [
        "11111111",
        "11233211",
        "12333221",
        "13322221",
        "12222221",
        "11222211",
        "11111111",
        "11111111",
    ])
    # Tile 16: Mini 8x8 brass diver helmet badge (for bottom dialogue ribbon)
    draw_art(16, [
        "11333311",
        "13222231",
        "13213221",
        "12232121",
        "12212221",
        "11222211",
        "13233231",
        "11111111",
    ])
    # Tile 17: Crisp bold opaque hyphen '-' for DEPTH 1-3 and CO-OP
    draw_art(17, [
        "11111111",
        "11111111",
        "13333311",
        "12222211",
        "11111111",
        "11111111",
        "11111111",
        "11111111",
    ])
    # Tiles 18..19: Segmented SNES gauge cells (18=empty recessed cell, 19=lit beveled bar segment!)
    draw_art(18, [
        "11111111",
        "12222221",
        "12111121",
        "12111121",
        "12111121",
        "12111121",
        "12222221",
        "11111111",
    ])
    draw_art(19, [
        "11111111",
        "13333331",
        "13333321",
        "13222221",
        "13222221",
        "12222221",
        "12222221",
        "11111111",
    ])
    if emblem == "crest":
        # Neutral 16x16 crest (a faceted diamond with a star) and an 8x8 diamond badge, for any kit
        yy, xx = np.mgrid[0:16, 0:16]
        d = np.abs(xx - 7.5) + np.abs(yy - 7.5)
        crest = np.where(d <= 6.0, 2, 1)
        crest[(d > 6.0) & (d <= 7.0)] = 3
        star = ((np.abs(xx - 7.5) < 1) & (np.abs(yy - 7.5) < 4)) | ((np.abs(yy - 7.5) < 1) & (np.abs(xx - 7.5) < 4))
        crest[star] = 3
        glyph(6)[:] = crest[0:8, 0:8]
        glyph(7)[:] = crest[0:8, 8:16]
        glyph(8)[:] = crest[8:16, 0:8]
        glyph(9)[:] = crest[8:16, 8:16]
        y8, x8 = np.mgrid[0:8, 0:8]
        d8 = np.abs(x8 - 3.5) + np.abs(y8 - 3.5)
        badge = np.where(d8 <= 2.0, 2, 1)
        badge[(d8 > 2.0) & (d8 <= 3.0)] = 3
        glyph(16)[:] = badge
    if emblem == "submarine":
        # 16x16 Brass Mini-Submarine Emblem!
        draw_art(6, [
            "11111111",
            "11111113",
            "11111133",
            "11211332",
            "13223322",
            "32232222",
            "12222232",
            "11322222",
        ])
        draw_art(7, [
            "11111111",
            "31111111",
            "22111111",
            "33211111",
            "23332111",
            "21333211",
            "22223321",
            "22222231",
        ])
        draw_art(8, [
            "11222222",
            "13222222",
            "32223222",
            "12222222",
            "11211222",
            "11111122",
            "11111111",
            "11111111",
        ])
        draw_art(9, [
            "22222321",
            "22222231",
            "23222221",
            "22222211",
            "22222111",
            "22211111",
            "11111111",
            "11111111",
        ])
        draw_art(16, [
            "11113111",
            "11132311",
            "12322321",
            "32232231",
            "12222221",
            "11122211",
            "11111111",
            "11111111",
        ])
    if portrait is not None:
        # 16x16 portrait in tiles 6..9 and 8x8 dialogue badge in tile 16 (1=slate bg, 2=gold, 3=bright)
        if "portrait" in portrait.frames:
            q = portrait.frames["portrait"]
            glyph(6)[:] = q[0:8, 0:8]
            glyph(7)[:] = q[0:8, 8:16]
            glyph(8)[:] = q[8:16, 0:8]
            glyph(9)[:] = q[8:16, 8:16]
        if "badge" in portrait.frames:
            glyph(16)[:] = portrait.frames["badge"]
    # Tiles 41..44: Ornate beveled brass frame pieces for Victory & Title plaques
    draw_art(41, [
        "11111111",
        "13333333",
        "13222222",
        "13213222",
        "13232111",
        "13221111",
        "13221111",
        "13221111",
    ])
    draw_art(42, [
        "11111111",
        "33333333",
        "22232222",
        "22321222",
        "11111111",
        "11111111",
        "11111111",
        "11111111",
    ])
    draw_art(43, [
        "13221111",
        "13221111",
        "13231111",
        "13221111",
        "13221111",
        "13221111",
        "13221111",
        "13221111",
    ])
    draw_art(44, [
        "11111111",
        "11111111",
        "11133111",
        "11322311",
        "11222211",
        "11122111",
        "11111111",
        "11111111",
    ])
    if hud_style and hud_style != "classic":
        import hud_themes
        hud_themes.apply_hud_theme_tiles(draw_art, hud_style, glyph=glyph)
    if ui_frame is not None or ui_font is not None:
        import ui_art
        ui_art.apply(glyph, ui_frame, ui_font)
    if cursor is not None:
        import ui_art
        ui_art.cut_cursor(glyph, cursor)
    return sheet


def overlay(game, proceed=None, root=None):
    import ui_art
    ui_frame, ui_font = ui_art.load(root, game)
    menu_title, menu_clear = ui_art.menu(game)
    choices = ui_art.title_items(game)
    hud_frame = bool(game.get("scene", {}).get("hud_frame"))
    hud_style = game.get("scene", {}).get("hud_style", "classic")
    is_shmup = bool(game.get("scene", {}).get("shmup"))
    is_rungun = bool(game.get("scene", {}).get("rungun"))
    is_topdown = bool(game.get("scene", {}).get("topdown"))
    is_kart = bool(game.get("scene", {}).get("kart"))
    is_fighter = bool(game.get("scene", {}).get("fighter"))
    is_platformer = bool(game.get("scene", {}).get("platformer"))
    is_rpg = bool(game.get("scene", {}).get("rpg"))
    if hud_frame:
        route, portrait_path = kit_input(root, game.get("art", {}), "hud_portrait")
        if route == "exact":
            portrait = indexed_art.load(portrait_path, PORTRAIT)
        else:
            portrait = portrait_indexed(portrait_path) if route == "png" else None
        kit = is_rungun or is_topdown or is_kart or is_fighter or is_platformer or is_rpg
        sheet = _ornate_hud_sheet(
            emblem="submarine" if is_shmup else ("crest" if kit else None),
            portrait=portrait,
            hud_style=hud_style,
            ui_frame=ui_frame,
            ui_font=ui_font,
            cursor=menu_title.get("cursor", "jewel") if choices is not None and not (
                choices["framed"] or choices["tall"] or choices["sprite"]) else None,
        )
        title = game["title"].split()[0][:10]
        panel_chars = PANEL_CHARS
    else:
        sheet = np.zeros((64, 128), dtype="uint8")
        for char, hexrows in FONT.items():
            x, y = ord(char) % 16 * 8 + 1, ord(char) // 16 * 8
            for j, row in enumerate(bytes.fromhex(hexrows)):
                for i in range(5):
                    if row & (16 >> i):
                        sheet[y + j + 1, x + i + 1] = 1
                        sheet[y + j, x + i] = 2
        # Pack a separate double-size masthead into the free glyphs below ASCII 45.
        title = game["title"].split()[0][:10]
        mast = np.zeros((16, 16 * len(title)), dtype="uint8")
        for i, c in enumerate(title):
            glyph = sheet[
                ord(c) // 16 * 8 : ord(c) // 16 * 8 + 8,
                ord(c) % 16 * 8 : ord(c) % 16 * 8 + 8,
            ]
            mast[:, 16 * i : 16 * i + 16] = glyph.repeat(2, 0).repeat(2, 1)
        for n in range(4 * len(title)):
            row, col = divmod(n, 2 * len(title))
            y, x = divmod(n + 1, 16)
            sheet[y * 8 : y * 8 + 8, x * 8 : x * 8 + 8] = mast[
                row * 8 : row * 8 + 8, col * 8 : col * 8 + 8
            ]

        # Reuse free font slots for opaque result lettering and a gold frame.
        panel_chars = PANEL_CHARS

        def glyph(n):
            y, x = divmod(n, 16)
            return sheet[y * 8 : y * 8 + 8, x * 8 : x * 8 + 8]

        for n, c in enumerate(panel_chars, 91):
            glyph(n)[:] = np.where(glyph(ord(c)) == 2, 2, 1) if c != " " else 1
        for n in (41, 42, 43, 44):
            glyph(n)[:] = 1
        glyph(41)[3:5, 3:5] = 2
        glyph(41)[4, 4:] = 2
        glyph(41)[4:, 4] = 2
        glyph(42)[4, :] = 2
        glyph(43)[:, 4] = 2
        glyph(44)[3:5, 3:5] = 2

    def screen(mode):
        grid = np.zeros((32, 32), dtype=np.uint16)

        def line(y, text, x=None, pal=0):
            if x is None:
                x = (32 - len(text)) // 2
            for i, c in enumerate(text):
                if c != " ":
                    grid[y, x + i] = ord(c) | 0x2000 | (pal << 10)

        def float_cell(c, pal=0):
            attr = 0x2000 | (pal << 10)
            if c == " ":
                return 0
            if c == "-":
                return attr | 45
            if c == ".":
                return attr | 46
            if c == "/":
                return attr | 47
            if ("A" <= c <= "Z") or ("0" <= c <= "9"):
                return attr | ord(c)
            return 0

        def float_line(y, text, x=None, pal=0):
            if x is None:
                x = (32 - len(text)) // 2
            for i, c in enumerate(text):
                grid[y, x + i] = float_cell(c, pal)

        def panel_cell(c, pal=0):
            attr = 0x2000 | (pal << 10)
            if c in panel_chars:
                return attr | (91 + panel_chars.index(c))
            if c == "-":
                return attr | (17 if hud_frame else 42)
            if c == ".":
                return attr | 44
            return attr | 127

        def framed_line(y, text, x=None, pal=0):
            if x is None:
                x = (32 - len(text)) // 2
            for i, c in enumerate(text):
                grid[y, x + i] = panel_cell(c, pal)

        hud_frame = bool(game.get("scene", {}).get("hud_frame"))
        has_banner = "title_banner" in game.get("art", {})

        def plaque(x0, y0, w, h, jewels=False):
            """The menu box: fill, plaque corners (41), edges (42) and sides (43)."""
            x1, y1 = x0 + w - 1, y0 + h - 1
            grid[y0 : y1 + 1, x0 : x1 + 1] = 0x2000 | 127
            grid[y0, x0 + 1 : x1] = 0x2400 | 42
            grid[y1, x0 + 1 : x1] = 0xA400 | 42
            grid[y0 + 1 : y1, x0] = 0x2400 | 43
            grid[y0 + 1 : y1, x1] = 0x6400 | 43
            grid[y0, x0], grid[y0, x1], grid[y1, x0], grid[y1, x1] = [
                x | 41 for x in (0x2400, 0x6400, 0xA400, 0xE400)
            ]
            if jewels:
                # Riveted cyan corner jewels inside the brass plaque corners
                grid[y0 + 1, x0 + 1] = grid[y0 + 1, x1 - 1] = 0x2800 | 15
                grid[y1 - 1, x0 + 1] = grid[y1 - 1, x1 - 1] = 0x2800 | 15

        def bottom_bar(text, rows=(25, 26, 27)):
            """The PRESS START bar: ribbons (5), pillar ends (3), corners (1), badge and jewel."""
            top, mid, bot = rows
            grid[top : bot + 1, :] = 0x2000 | 127
            grid[top, 1:31] = 0x2000 | 5
            grid[bot, 1:31] = 0xA000 | 5
            grid[mid, 0] = 0x2400 | 3
            grid[mid, 31] = 0x6400 | 3
            grid[top, 0], grid[top, 31], grid[bot, 0], grid[bot, 31] = [
                x | 1 for x in (0x2400, 0x6400, 0xA400, 0xE400)
            ]
            grid[mid, 1] = 0x2400 | 16
            grid[mid, 30] = 0x2800 | 15
            framed_line(mid, text, pal=1)

        def title_menu_lines():
            """The title menu's lines, [(text, palette)], the last one the PRESS START prompt."""
            if menu_title is not None and "lines" in menu_title:
                own = menu_title["lines"]
                return ([(own[0], 1)] + [(text, 0) for text in own[1:]]
                        + [(menu_title.get("prompt", "PRESS START TO BEGIN"), 1)])
            out = []
            if is_kart:
                out.append(("START  GRAND PRIX CUP", 1))
            elif is_rpg:
                out.append(("START  NEW JOURNEY", 1))
            else:
                out.append(("START  SOLO     P2  CO-OP", 1))
            if game.get("scene", {}).get("saves"):
                out.append(("X START  RESUME SAVED GAME", 2))
            else:
                out.append((game["scene"]["instruction"], 0))
            # A kit game may replace the two descriptive lines (controls, tagline).
            genre_cfg = next((game["scene"][g] for g in ("shmup", "rungun", "topdown", "kart", "fighter", "platformer", "rpg")
                              if isinstance(game.get("scene", {}).get(g), dict)), {})
            title_lines = genre_cfg.get("title_lines", [])
            if len(title_lines) > 0:
                out.append((title_lines[0], 0))
            elif is_shmup:
                out.append(("B FIRE  Y WAVE  L POD", 0))
            elif is_rungun:
                out.append(("B JUMP Y FIRE X BOMB L AIM", 0))
            elif is_kart:
                out.append(("B GAS   L DRIFT   X ITEM", 0))
            elif is_topdown:
                out.append(("Y SWORD  X BOOM  L SHIELD", 0))
            elif is_fighter:
                out.append(("Y PUNCH B KICK X WAVE A UP", 0))
            elif is_platformer:
                out.append(("B JUMP  Y SHOT  L DASH", 0))
            elif is_rpg:
                out.append(("D-PAD EXPLORE  B-Y ACT", 0))
            else:
                out.append(("B JUMP  Y HARPOON  UP USE", 0))
            if len(title_lines) > 1:
                out.append((title_lines[1], 0))
            elif is_kart:
                out.append(("3 CIRCUITS  MODE 7 RACING", 0))
            elif is_rungun:
                out.append(("3 STAGES  3 BOSSES  CO-OP", 0))
            elif is_topdown:
                out.append(("EXPLORE  CLAIM THE RELIC", 0))
            elif is_fighter:
                out.append(("HOLD BACK BLOCK  2P VERSUS", 0))
            elif is_platformer:
                out.append(("WALL-JUMP  SLOPES  3 ZONES", 0))
            elif is_rpg:
                out.append(("TURN-BASED JRPG  ARTS CRIT", 0))
            else:
                out.append((game["scene"]["instruction"], 0))
            out.append((menu_title.get("prompt", "PRESS START TO BEGIN") if menu_title else "PRESS START TO BEGIN", 1))
            return out

        def draw_title_menu(cfg, lines):
            """The title menu over the banner, laid out by scene.menu.title (ui_art.TITLE_DEFAULTS
            is the layout every kit had)."""
            if menu_title is not None:
                ui_art.check_title(cfg, lines)
            x0, y0, w, h = ui_art.title_box(cfg)
            framed = cfg["layout"] == "panel"
            body = lines[:-1] if cfg["start_bar"] else lines
            if framed:
                rows = ui_art.line_rows(y0 + 1, h - 2, len(body))
                left, room = x0 + 1, w - 2
            else:
                rows = ui_art.line_rows(y0, h, len(body))
                left, room = x0, w
            widest = max(len(t) for t, _ in body)
            pad = min(1, room - widest) if cfg["align"] == "left" else 0
            placed = []
            for y, (text, pal) in zip(rows, body):
                x = left + pad if cfg["align"] == "left" else left + (room - len(text)) // 2
                placed.append((y, x, text, pal))
            if framed:
                plaque(x0, y0, w, h)
                if hud_frame:
                    # Riveted corner jewels inside the plaque corners, in pairs, on rows where
                    # no text runs next to them
                    for jy in (y0 + 1, y0 + h - 2):
                        cells = (x0 + 1, x0 + w - 2)
                        if not any(y == jy and x - 1 <= jx <= x + len(text)
                                   for y, x, text, _ in placed for jx in cells):
                            grid[jy, cells[0]] = grid[jy, cells[1]] = 0x2800 | 15
            for y, x, text, pal in placed:
                if framed and menu_title is None:
                    x = None  # the layout every kit had: centred on the screen
                (framed_line if framed else float_line)(y, text, x, pal=pal)
            if cfg["start_bar"]:
                bottom_bar(lines[-1][0])

        def clear_texts(mode):
            """The clear screen's words for the hud_frame kits."""
            kinds = ("shmup", "rungun", "topdown", "kart", "fighter", "platformer", "rpg")
            arc_cfg = game.get("scene", {}).get(
                "shmup" if is_shmup else ("rungun" if is_rungun else ("topdown" if is_topdown else ("kart" if is_kart else ("fighter" if is_fighter else ("platformer" if is_platformer else "rpg"))))), {}
            ) if any(game.get("scene", {}).get(k) for k in kinds) else {}
            box_cfg = next((game.get("scene", {}).get(k) for k in kinds if game.get("scene", {}).get(k)), None) or {}
            # Twelve cells: a longer title is cut after its last whole word
            # when that keeps at least six letters.
            head = game["title"]
            if len(head) > 12:
                cut = head[:13].rsplit(" ", 1)[0]
                head = cut if len(cut) >= 6 else head[:12]
            return dict(
                head=head[:12],
                label=arc_cfg.get("clear_label", "LOOM SAVED" if is_rpg else ("CHAMPION" if is_fighter else ("ALL ZONES" if is_platformer else ("GRAND PRIX" if is_kart else ("ALL ROOMS" if is_topdown else ("ALL STAGES" if is_rungun else "ALL DEPTHS")))))),
                title=arc_cfg.get("clear_title", "ASTRAL DAWN" if is_rpg else ("TOURNEY WON" if is_fighter else ("DASH CLEAR" if is_platformer else ("CUP CHAMPION" if is_kart else ("QUEST CLEAR" if is_topdown else ("MISSION WON" if is_rungun else "VOYAGE CLEAR")))))),
                subtitle=arc_cfg.get("clear_subtitle", "ECLIPSE END" if is_rpg else ("GRAND MASTER" if is_fighter else ("ZONE HERO" if is_platformer else ("1ST PLACE" if is_kart else ("RELIC CLAIMED" if is_topdown else ("FRONT CLEAR" if is_rungun else "CROWN SECURE")))))),
                banner=box_cfg.get("clear_banner", "GRAND PRIX WON" if is_kart else ("QUEST COMPLETE" if is_topdown else ("MISSION COMPLETE" if is_rungun else "VOYAGE COMPLETE"))),
                result=box_cfg.get("clear_perfect", "APEX LEGEND" if is_kart else ("LEGENDARY HERO" if is_topdown else ("ELITE COMMANDO" if is_rungun else "PERFECT DIVE")))
                if mode == "perfect"
                else box_cfg.get("clear_good", "PODIUM FINISH" if is_kart else ("REALM RESTORED" if is_topdown else ("SECTOR LIBERATED" if is_rungun else "CROWN RECLAIMED"))),
                grade="GRADE S" if mode == "perfect" else "GRADE A",
            )

        def draw_clear_layout(cfg, mode):
            """scene.menu.clear layouts other than "panel". Everything that differs between the
            clear and perfect screens stays in rows 7..11, the rows kits swap (resultrows)."""
            t = clear_texts(mode)
            bar = cfg.get("start_bar", cfg["layout"] == "full")
            if cfg["layout"] == "full":
                grid[0:4, :] = 0x2000 | 127
                grid[0, 1:31] = 0x2400 | 2
                grid[3, 1:31] = 0xA400 | 2
                grid[1:3, 0] = 0x2400 | 3
                grid[1:3, 31] = 0x6400 | 3
                grid[0, 0], grid[0, 31], grid[3, 0], grid[3, 31] = [
                    x | 1 for x in (0x2400, 0x6400, 0xA400, 0xE400)
                ]
                framed_line(1, t["title"], pal=1)
                framed_line(2, f"{t['label']} - {t['subtitle']}", pal=2)
                banner = t["banner"]
                if 2 * len(banner) - 1 <= 30:
                    banner = " ".join(banner)  # letter-spaced: the large title line
                float_line(7, banner, pal=1)
                float_line(9, t["result"], pal=0)
                float_line(11, t["grade"], pal=2)
            else:  # minimal: one strip, rows 7..11
                grid[7:12, :] = 0x2000 | 127
                grid[7, :] = 0x2000 | 5
                grid[11, :] = 0xA000 | 5
                framed_line(8, t["banner"], pal=1)
                framed_line(10, f"{t['result']} - {t['grade']}", pal=0)
            if is_topdown or is_rpg:
                # The top-down room and the RPG map are 20 rows (4..23): seal the rows
                # around them, where the play HUD sits.
                if cfg["layout"] == "minimal":
                    grid[0:4, :] = 0x2000 | 127
                grid[24:28, :] = 0x2000 | 127
            if bar:
                bottom_bar("PRESS START TO REPLAY")

        if mode == "title":
            if choices is not None:
                if not has_banner:  # spell the name where the banner would be
                    line(5, game["title"], pal=1)
                if choices["tall"]:  # the kit writes the rows and their letters at boot
                    return words(grid)
                if choices["framed"]:
                    plaque(*choices["box"])
                for i in range(len(choices["items"])):  # as at boot, the cursor on the first
                    y, x = choices["y"] + 2 * i, choices["x"]
                    grid[y, x : x + choices["width"]] = choices["rows"][
                        2 if i == 0 else (0 if choices["items"][i]["action"] == "continue" else 1 + 2 * i)]
                return words(grid)
            if has_banner:
                # Top rows 0..13 stay transparent for the Mode 1 illustrated banner.
                draw_title_menu(menu_title or ui_art.TITLE_DEFAULTS, title_menu_lines())
                return words(grid)
            if menu_title is not None:
                raise ValueError("scene.menu.title lays out the menu over art.title_banner; "
                                 "this game has no title_banner")
            if hud_frame:
                # The ornate HUD sheet has no double-size masthead glyphs
                # (tiles 1.. are frame pieces), so spell the word plainly.
                line(4, title, pal=1)
            else:
                for row in range(2):
                    for x in range(2 * len(title)):
                        grid[3 + row, 16 - len(title) + x] = (
                            row * 2 * len(title) + x + 1
                        ) | 0x2000
            # Kit games may leave out district (contract.KIT_OPTIONAL).
            line(6, game["title"].partition(" ")[2] or game.get("district", ""), pal=1)
            line(25, "PRESS START" if is_rpg else "START   SOLO    P2   CO-OP", pal=1)
            if "vehicle" in game:
                line(9, "DOWN BOARD  L EXIT  R DRIFT")
            if proceed and "convoy" in game.get("patrol", {}):
                line(11, "START STORY   X START RESUME", pal=1)
                line(12, "L RESISTANCE   R VETERAN")
                line(21, "SELECT  PRACTICE")
                line(23, "X BLAST   UP AT A DOOR")
            if "scene" in game:
                line(9, game["scene"]["instruction"])
                kit_lines = next((game["scene"][g].get("title_lines", []) for g in
                                  ("shmup", "rungun", "topdown", "kart", "fighter", "platformer", "rpg")
                                  if isinstance(game["scene"].get(g), dict)), [])
                if kit_lines or not is_rpg:
                    line(11, kit_lines[0] if kit_lines else "B JUMP   Y ACTIVATE", pal=1)
                line(26, "START TO PAUSE")
            elif "circuit" in game:
                line(9, "LIGHT ALL FOUR LAMPS")
                line(11, "DOTS SHOW WHICH LIGHTS FLIP", pal=1)
                line(26, "B JUMP  Y SWITCH  X RESET")
            else:
                line(26, "B JUMP   Y FIRE   SAVE ALL")
            return words(grid)
        if hud_frame:
            if mode in ("clear", "perfect") and menu_clear and menu_clear["layout"] != "panel":
                ui_art.check_clear(menu_clear, clear_texts("clear"), clear_texts("perfect"))
                draw_clear_layout(menu_clear, mode)
                return words(grid)
            if mode in ("clear", "perfect"):
                # Clear / Victory header plaque (consistent celebratory frame across genres)
                grid[0:4, :] = 0x2000 | 127
                grid[0, 1:31] = 0x2400 | 2
                grid[3, 1:31] = 0xA400 | 2
                grid[1:3, 0] = 0x2400 | 3
                grid[1:3, 31] = 0x6400 | 3
                grid[0, 0], grid[0, 31], grid[3, 0], grid[3, 31] = [
                    x | 1 for x in (0x2400, 0x6400, 0xA400, 0xE400)
                ]
                grid[1, 1], grid[1, 2] = 0x2400 | 6, 0x2400 | 7
                grid[2, 1], grid[2, 2] = 0x2400 | 8, 0x2400 | 9
                grid[0, 3], grid[3, 3] = 0x2400 | 4, 0xA400 | 4
                grid[1, 3] = grid[2, 3] = 0x2400 | 3
                t = clear_texts(mode)
                framed_line(1, t["head"].ljust(12), 4, pal=1)
                framed_line(2, t["label"][:12], 4, pal=0)
                grid[0, 16], grid[3, 16] = 0x2400 | 4, 0xA400 | 4
                grid[1, 16] = grid[2, 16] = 0x2400 | 3
                framed_line(1, t["title"][:12], 18, pal=1)
                framed_line(2, t["subtitle"][:12], 18, pal=2)
            elif is_fighter:
                # 1. FIGHTING GAME (Street Fighter II / Super Turbo style):
                #    100% transparent floating symmetrical twin HP bars + giant center KO/99 clock + bottom-left Super meter!
                arc_cfg = game["scene"]["fighter"]
                seq_list = arc_cfg["stages"]
                opp_name = seq_list[0].get("opponent", "FOE")[:8].rjust(8)
                float_line(1, "SOLAR", 2, pal=1)
                float_line(1, "KO", 15, pal=1)
                float_line(1, opp_name, 22, pal=2)
                grid[2, 2:11] = 0x2400 | 28
                float_line(2, "99", 15, pal=1)
                grid[2, 21:30] = 0x2400 | 28
                # Bottom-left Super SF2 Turbo Overclock gauge (no bottom banner!)
                float_line(26, "OC", 2, pal=2)
                grid[26, 5:9] = 0x2C00 | 27
            elif is_platformer:
                # 2. ACTION PLATFORMER (Mega Man X / Super Metroid style):
                #    Open cavern viewport (NO top bar, NO bottom bar!) + vertical left-edge LIFE & Phase-Blink towers!
                arc_cfg = game["scene"]["platformer"]
                seq_list = arc_cfg["stages"]
                float_line(1, seq_list[0]["name"][:11], 1, pal=1)
                grid[1, 26] = 0x2800 | 30
                float_line(1, "000", 28, pal=0)
                # Vertical LIFE energy tower (col 1, rows 3..12)
                grid[3, 1] = 0x2400 | 22
                grid[4:12, 1] = 0x2400 | 21
                grid[12, 1] = 0x2400 | 23
                # Vertical Phase-Blink energy column right beside LIFE (col 2, rows 7..12)
                grid[7, 2] = 0x2800 | 22
                grid[8:12, 2] = 0x2800 | 21
                grid[12, 2] = 0x2800 | 23
            elif is_kart:
                # 3. MODE 7 RACER (Super Mario Kart / F-Zero style):
                #    Open painted Mode 1 sky + floating corner rank/lap & RPM/item telemetry (+ bottom-right OAM minimap)!
                arc_cfg = game["scene"]["kart"]
                seq_list = arc_cfg["tracks"]
                float_line(1, "1ST  LAP 1/2", 1, pal=1)
                float_line(2, seq_list[0]["name"][:11], 1, pal=0)
                float_line(1, "-----", 26, pal=0)
                float_line(2, "SPD", 21, pal=0)
                grid[2, 25:31] = 0x2C00 | 27
            elif is_topdown:
                # 4. TOP-DOWN ACTION-ADVENTURE (Zelda: A Link to the Past style):
                #    Classic top sub-screen with [Y][X][A] framed weapon slots on left, Key/Relic center, - LIFE - hearts right!
                arc_cfg = game["scene"]["topdown"]
                seq_list = arc_cfg["rooms"]
                grid[0:4, :] = 0x2000 | 127
                grid[0, 1:31] = 0x2400 | 2
                grid[3, 1:31] = 0xA400 | 2
                grid[1:3, 0] = 0x2400 | 3
                grid[1:3, 31] = 0x6400 | 3
                grid[0, 0], grid[0, 31], grid[3, 0], grid[3, 31] = [
                    x | 1 for x in (0x2400, 0x6400, 0xA400, 0xE400)
                ]
                # Left: 3 ALttP Equipped Weapon Slots (Y Sword, X Boomerang, A Bomb)
                # A slot only for items the game can give (scene_topdown.gives).
                items = scene_topdown.gives(arc_cfg)
                framed_line(1, "Y   " + ("X" if "boomerang" in items else " ")
                            + "   " + ("A" if "bombs" in items else " "), 2, pal=1)
                grid[2, 2] = 0x2000 | 24
                if "boomerang" in items:
                    grid[2, 6] = 0x2C00 | 25
                if "bombs" in items:
                    grid[2, 10] = 0x2C00 | 26
                grid[0, 12], grid[3, 12] = 0x2400 | 4, 0xA400 | 4
                grid[1, 12] = grid[2, 12] = 0x2400 | 3
                # Center: Room Name + Key/Relic counter
                framed_line(1, seq_list[0]["name"].center(9)[:9], 13, pal=1)
                framed_line(2, "K0 000", 14, pal=0)
                grid[0, 22], grid[3, 22] = 0x2400 | 4, 0xA400 | 4
                grid[1, 22] = grid[2, 22] = 0x2400 | 3
                # Right: Iconic Zelda "- LIFE -" directly over open Heart Containers!
                framed_line(1, "- LIFE -", 23, pal=1)
                grid[2, 25:29] = 0x0C00 | 10
                # Bottom sandstone lore tablet (sealing 20-row dungeon cleanly, no portrait badge!)
                grid[24, :] = 0x2000 | 127
                grid[25:28, :] = 0x2000 | 127
                grid[25, 1:31] = 0x2000 | 5
                grid[27, 1:31] = 0xA000 | 5
                grid[26, 0] = 0x2400 | 3
                grid[26, 31] = 0x6400 | 3
                grid[25, 0], grid[25, 31], grid[27, 0], grid[27, 31] = [
                    x | 1 for x in (0x2400, 0x6400, 0xA400, 0xE400)
                ]
                framed_line(26, game["scene"]["instruction"].center(28)[:28], 2, pal=0)
            elif is_rpg:
                # 5. TURN-BASED JRPG (Chrono Trigger / Final Fantasy VI style):
                #    Clean open single-pane midnight-velvet JRPG window (NO portrait box, NO vertical divider grid!)
                #    Dynamically flips top bar to centered Enemy Nameplate + wide 16-tile HP gauge during Battle!
                arc_cfg = game["scene"]["rpg"]
                seq_list = arc_cfg["rooms"]
                n_lvls = len(seq_list)
                stage_lbl = arc_cfg.get("stage_label", "REALM")
                grid[0:4, :] = 0x2000 | 127
                grid[0, 1:31] = 0x2400 | 2
                grid[3, 1:31] = 0xA400 | 2
                grid[1:3, 0] = 0x2400 | 3
                grid[1:3, 31] = 0x6400 | 3
                grid[0, 0], grid[0, 31], grid[3, 0], grid[3, 31] = [
                    x | 1 for x in (0x2400, 0x6400, 0xA400, 0xE400)
                ]
                framed_line(1, seq_list[0]["name"][:11].ljust(11), 2, pal=1)
                framed_line(2, f"{stage_lbl} 1-{n_lvls}".ljust(11)[:11], 2, pal=0)
                framed_line(1, "LV 1  TONIC 3", 16, pal=1)
                framed_line(2, "HP36 MP10 XP 0", 16, pal=0)
                # Bottom JRPG story narration window (sealing 20-row overworld, replaced by 8-row battle window in combat!)
                grid[24, :] = 0x2000 | 127
                grid[25:28, :] = 0x2000 | 127
                grid[25, 1:31] = 0x2400 | 2
                grid[27, 1:31] = 0xA400 | 2
                grid[26, 0] = 0x2400 | 3
                grid[26, 31] = 0x6400 | 3
                grid[25, 0], grid[25, 31], grid[27, 0], grid[27, 31] = [
                    x | 1 for x in (0x2400, 0x6400, 0xA400, 0xE400)
                ]
                framed_line(26, game["scene"]["instruction"].center(28)[:28], 2, pal=0)
            elif is_shmup:
                # 6. HORIZONTAL SHMUP (R-Type III / Gradius III style):
                #    100% transparent floating arcade score/depth/hull across open ocean top
                #    + iconic bottom-docked WAVE-BEAM Charge & Boss Armor console deck!
                arc_cfg = game["scene"]["shmup"]
                seq_list = arc_cfg["stages"]
                n_lvls = len(seq_list)
                stage_lbl = arc_cfg.get("stage_label", "DEPTH")
                float_line(1, "1UP", 1, pal=1)
                float_line(1, "00000", 5, pal=0)
                float_line(1, f"{stage_lbl} 1-{n_lvls}".center(9)[:9], 12, pal=0)
                float_line(1, "HULL", 22, pal=2)
                # Bottom R-Type / Gradius Power & Wave-Beam Deck (rows 25..27)
                grid[25:28, :] = 0x2000 | 127
                grid[25, 1:31] = 0x2400 | 2
                grid[27, 1:31] = 0xA400 | 2
                grid[26, 0] = 0x2400 | 3
                grid[26, 31] = 0x6400 | 3
                grid[25, 0], grid[25, 31], grid[27, 0], grid[27, 31] = [
                    x | 1 for x in (0x2400, 0x6400, 0xA400, 0xE400)
                ]
                framed_line(26, "WAVE", 1, pal=2)
                grid[26, 6:12] = 0x2C00 | 18
                grid[25, 13], grid[27, 13] = 0x2400 | 4, 0xA400 | 4
                grid[26, 13] = 0x2400 | 3
                framed_line(26, seq_list[0]["name"].center(15)[:15], 15, pal=1)
            elif is_rungun:
                # 7. ARCADE RUN-AND-GUN (Contra III / Metal Slug style):
                #    Zero full-width bars! Floating top-left 1P/Hearts/ORD + floating top-right Stage/Boss over open sky,
                #    and 100% open battlefield floor at the bottom!
                arc_cfg = game["scene"]["rungun"]
                seq_list = arc_cfg["stages"]
                n_lvls = len(seq_list)
                stage_lbl = arc_cfg.get("stage_label", "STAGE")
                float_line(1, "1P", 1, pal=1)
                float_line(2, "ORD", 1, pal=2)
                grid[2, 5:9] = 0x2C00 | 27
                float_line(1, seq_list[0]["name"].rjust(11)[:11], 20, pal=1)
                float_line(2, f"{stage_lbl} 1-{n_lvls}".rjust(11)[:11], 20, pal=0)
            else:
                # Legacy classic world HUD plaque (preserves bit-for-bit compatibility!)
                grid[0:4, :] = 0x2000 | 127
                grid[0, 1:31] = 0x2400 | 2
                grid[3, 1:31] = 0xA400 | 2
                grid[1:3, 0] = 0x2400 | 3
                grid[1:3, 31] = 0x6400 | 3
                grid[0, 0], grid[0, 31], grid[3, 0], grid[3, 31] = [
                    x | 1 for x in (0x2400, 0x6400, 0xA400, 0xE400)
                ]
                grid[1, 1], grid[1, 2] = 0x2400 | 6, 0x2400 | 7
                grid[2, 1], grid[2, 2] = 0x2400 | 8, 0x2400 | 9
                grid[0, 3], grid[3, 3] = 0x2400 | 4, 0xA400 | 4
                grid[1, 3] = grid[2, 3] = 0x2400 | 3
                framed_line(1, game["district"][:11].ljust(11), 4, pal=1)
                n_lvls = len(game.get("scene", {}).get("levels", [1]))
                framed_line(2, f"DEPTH 1-{n_lvls}".ljust(11), 4, pal=0)
                grid[0, 15], grid[3, 15] = 0x2400 | 4, 0xA400 | 4
                grid[1, 15] = grid[2, 15] = 0x2400 | 3
                framed_line(1, "LIFE", 16, pal=1)
                grid[2, 16:20] = 0x0C00 | 10
                grid[0, 20], grid[3, 20] = 0x2400 | 4, 0xA400 | 4
                grid[1, 20] = grid[2, 20] = 0x2400 | 3
                framed_line(1, "GEAR", 21, pal=2)
                grid[2, 21] = 0x2C00 | 11
                grid[2, 22] = 0x2C00 | 12
                grid[2, 23] = 0x2C00 | 13
                grid[2, 24] = 0x2C00 | 15
                grid[0, 25], grid[3, 25] = 0x2400 | 4, 0xA400 | 4
                grid[1, 25] = grid[2, 25] = 0x2400 | 3
                framed_line(1, "GOAL", 26, pal=1)
                grid[2, 27:30] = 0x0C00 | 14
                if mode == "play":
                    grid[25:28, :] = 0x2000 | 127
                    grid[25, 1:31] = 0x2000 | 5
                    grid[27, 1:31] = 0xA000 | 5
                    grid[26, 0] = 0x2400 | 3
                    grid[26, 31] = 0x6400 | 3
                    grid[25, 0], grid[25, 31], grid[27, 0], grid[27, 31] = [
                        x | 1 for x in (0x2400, 0x6400, 0xA400, 0xE400)
                    ]
                    grid[26, 1] = 0x2400 | 16
                    grid[26, 30] = 0x2800 | 15
                    framed_line(26, game["scene"]["instruction"].center(28)[:28], 2, pal=0)
        else:
            line(1, game.get("district", ""), 2)
            if "scene" in game:
                if mode == "play" and not is_kart:
                    line(26, game["scene"]["instruction"], pal=1)
            elif "circuit" in game:
                line(1, "LIGHT 4", 23, 1)
                if mode == "play" and not is_kart:
                    line(26, "B JUMP  Y SWITCH  X RESET", pal=1)
            else:
                line(1, "SAVE", 23, 1)
        if mode in ("clear", "perfect"):
            grid[4:14, 4:28] = 0x2000 | 127
            grid[4, 5:27] = 0x2400 | 42
            grid[13, 5:27] = 0xA400 | 42
            grid[5:13, 4] = 0x2400 | 43
            grid[5:13, 27] = 0x6400 | 43
            grid[4, 4], grid[4, 27], grid[13, 4], grid[13, 27] = [
                x | 41 for x in (0x2400, 0x6400, 0xA400, 0xE400)
            ]

            def panel(y, text, x=None, gold=False):
                if x is None:
                    x = (32 - len(text)) // 2
                for i, c in enumerate(text):
                    grid[y, x + i] = (91 + panel_chars.index(c)) | (
                        0x2400 if gold else 0x2000
                    )

            if "scene" in game:
                if hud_frame:
                    t = clear_texts(mode)
                    grid[5, 5] = grid[5, 26] = grid[12, 5] = grid[12, 26] = 0x2800 | 15
                    panel(6, t["banner"], gold=True)
                    panel(8, t["result"])
                    panel(10, t["grade"], gold=True)
                    if is_topdown:
                        # The top-down room is 20 rows (4..23); its play HUD seals
                        # row 24, so the clear screen must too, or the rows past the
                        # room show through above the bottom bar.
                        grid[24, :] = 0x2000 | 127
                    bottom_bar("PRESS START TO REPLAY")
                    return words(grid)
                panel(5, "MISSION CLEAR", gold=True)
                panel(7, "PERFECT" if mode == "perfect" else "COMPLETE")
                panel(9, "GRADE S" if mode == "perfect" else "GRADE A", gold=True)
                line(25, "START TO REPLAY", pal=1)
                return words(grid)
            if "circuit" in game:
                panel(5, "ALL LAMPS LIT", gold=True)
                panel(7, "PERFECT ROUTE" if mode == "perfect" else "POWER RESTORED")
                count = len(game["circuit"]["boards"])
                panel(9, "1 BOARD CLEAR" if count == 1 else f"{count} BOARDS CLEAR")
                panel(11, "GRADE S" if mode == "perfect" else "GRADE A", gold=True)
                line(25, "START TO REPLAY", pal=1)
                return words(grid)
            panel(5, "PARIS LIBERE" if proceed == "START TO REPLAY" and
                  "convoy" in game.get("patrol", {}) else "DISTRICT CLEAR", gold=True)
            panel(7, "GRADE S" if mode == "perfect" else "GRADE A", gold=True)
            grid[7, 10] = grid[7, 21] = 0x2400 | 44
            panel(9, "RESCUED", 7)
            panel(9, f"{len(game['rescue'])} OF {len(game['rescue'])}", 18)
            panel(11, "POSTCARD", 7)
            panel(
                11, "2000 PTS" if mode == "perfect" else "MISSED", 17, mode == "perfect"
            )
            if proceed:
                panel(12, "ALBUM", 7, True)
            line(25, proceed or "START TO REPLAY", pal=1)
        return words(grid)

    maps = [screen(mode) for mode in ("play", "clear", "title", "perfect")]
    if menu_clear is not None and menu_clear["layout"] != "panel":
        ui_art.check_result_rows(maps[1], maps[3])
    return tiles(sheet, 2), *maps


def chime():
    # BRR filter 0, single plucked note at MIDI 69 (440 Hz), 16 kHz.
    stream = bytearray()
    for start in range(0, 2400, 16):
        block = []
        for n in range(start, start + 16):
            a = n * math.tau * 440 / 16000
            block.append(
                round(
                    (math.sin(a) + 0.24 * math.sin(2 * a))
                    * 6
                    * math.exp(-n / 750)
                    * min(1, n / 45)
                )
            )
        stream.append(0xA0 | int(start == 2384))
        stream.extend((i & 15) * 16 + (j & 15) for i, j in zip(block[::2], block[1::2]))
    return bytes(stream)


def pack_street(blobs, panels, mirror_loop=False):
    """A column occupies one of 33 tile slots and one of 64 map columns."""
    maps = np.zeros((2, 32, 32), dtype="<u2")
    patterns = []
    indices = []
    for i, (pixels, banks) in enumerate(panels):
        packed = bytearray()
        for col in range(32):
            world = i * 32 + col
            base = 1 + (world % SLOTS) * 18
            pattern = tiles(pixels[:, col * 8 : col * 8 + 8])
            packed.extend(pattern)
            values = (banks[:, col].astype(np.uint16) << 10) + np.arange(
                base, base + 18
            )
            indices.append(words(values))
            if world < SLOTS:
                maps[world // 32, 10:28, col] = values
        patterns.append(bytes(packed))
    # Reserve tile zero for transparent sky. The first panel doubles as
    # the ROM source on a return trip. No panel may straddle a LoROM bank.
    blobs["street"] = (
        bytes(32)
        + patterns[0]
        + (patterns[1][:COLUMN_BYTES] if len(patterns) > 1 else bytes(COLUMN_BYTES))
    )
    if mirror_loop:
        # Seamlessly H-mirror screen 0 into screen 1 of the 64x32 BG1 map (continuous at x=256 & x=512!)
        maps[1] = np.where(maps[0, :, ::-1], maps[0, :, ::-1] ^ 0x4000, 0)
    blobs["streetmap"] = maps.tobytes()
    unique = {patterns[0]: 0}
    for i, pattern in enumerate(patterns[1:], 1):
        if pattern not in unique:
            blobs[f"panel{i}"] = pattern
            unique[pattern] = i
    blobs["sources"] = bytes(unique[p] for p in patterns)
    data = b"".join(indices)
    # Split at a page boundary, keeping every map column in one bank.
    blobs["columns"] = data[: 512 * MAP_BYTES]
    if len(indices) > 512:
        blobs["morecolumns"] = data[512 * MAP_BYTES :]


def keyed_prop(im):
    """Compile a keyed candidate without changing the stored source."""
    pixels = np.array(im)
    r, g, b, a = pixels.transpose(2, 0, 1)
    a[(r > 200) & (g < 65) & (b > 200)] = 0
    if not 0.02 <= (a >= 110).mean() <= 0.98:
        raise ValueError("expected a visible prop with transparent or magenta surround")
    return Image.fromarray(pixels)


def compile_room(blobs, room, image, atlas, colors, hero_height=40):
    """Reuse BG2, the two idle UI maps and the panorama map during a visit.
    The street map, its pattern ring and all sprite graphics stay resident.
    """

    def crop(name, size):
        spec = room[name]
        try:
            source = image(spec["atlas"])
            f = atlas(spec["atlas"])[spec["frame"]]
            x, y, w, h = [f[k] for k in ("x", "y", "w", "h")]
            if not (0 <= x < x + w <= source.width and 0 <= y < y + h <= source.height):
                raise ValueError("outside atlas")
            return source.crop((x, y, x + w, y + h)).resize(
                size, Image.Resampling.LANCZOS
            )
        except (KeyError, IndexError, ValueError, TypeError, OSError) as exc:
            raise ValueError(f"$.sections.room.{name}: invalid frame {exc}") from exc

    try:
        backdrop = image(room["background"]).resize(
            (256, 112), Image.Resampling.LANCZOS
        )
    except OSError as exc:
        raise ValueError(f"$.sections.room.background: {exc}") from exc
    backdrop.alpha_composite(crop("exit", (24, 40)), (218, 151 - 96))
    card = crop("card", (80, 48))
    pal = colors[:128]
    pal[0] = palette([(17, 17, 36)])[0]

    def quantize(im, bank):
        (pixels,), ramp = indexed([im])
        pal[16 * bank : 16 * bank + 16] = ramp
        return pixels

    grid = np.zeros((32, 32), dtype=np.uint16)
    patterns = bytearray(32)

    def block(data, x, y, bank):
        h, w = data.shape
        start = len(patterns) // 32
        patterns.extend(tiles(data))
        ids = np.arange(start, len(patterns) // 32).reshape(h // 8, w // 8)
        grid[y : y + h // 8, x : x + w // 8] = ids | (
            np.asarray(bank, dtype=np.uint16) << 10
        )

    for a, b, bank in [(0, 32, 3), (32, 88, 4), (88, 112, 5)]:
        pixels = quantize(backdrop.crop((0, a, 256, b)), bank)
        if bank == 4:
            banks = np.full((7, 32), 4, dtype="uint8")
            canopy(pixels, pal, room["ledge"], "timber", banks)
            bank = banks
        block(pixels, 0, 12 + a // 8, bank)
    blobs["roommap"] = words(grid)
    block(quantize(card, 1), 11, 4, 1)
    blobs["portrait"] = words(grid[4:10])
    if len(patterns) > 2 * (VRAM["hud"] - VRAM["sky"]):
        raise ValueError("$.sections.room: VRAM overlap with font")
    blobs["interior"] = bytes(patterns).ljust(2 * (VRAM["hud"] - VRAM["sky"]), b"\0")
    blobs["roompal"] = words(pal)

    def message(found):
        text = np.zeros((32, 32), dtype=np.uint16)

        def line(y, string, x=None, gold=False):
            if x is None:
                x = (32 - len(string)) // 2
            for i, c in enumerate(string):
                if c != " ":
                    text[y, x + i] = ord(c) | (0x2400 if gold else 0x2000)

        line(1, room["name"], gold=True)
        if found:
            line(5, "POSTCARD", 2, True)
            line(7, "FOUND", 3)
            line(5, "2000", 24, True)
            line(7, "POINTS", 23)
        else:
            line(5, "JUMP FOR THE POSTCARD")
            line(8, "PRESS B", gold=True)
        # At 48 rows the door label crosses Josette's cap even on foot.
        # Keep it over the right exit, in the dark band below the card.
        line(10 if hero_height == 48 else 17, "EXIT", 27, True)
        line(26, "WALK TO EITHER EXIT")
        return words(text)

    blobs["roomhud"] = message(False)
    blobs["foundhud"] = message(True)[4 * 64 : 10 * 64]


def roof_tiles(blobs):
    """Return only occupied columns in screen order for the left-facing car."""
    atlas = blobs["actors"]
    return [
        (i * 8, tile)
        for i, tile in enumerate((191, 190, 189, 188, 175, 174, 173, 172))
        if not ("hoist" in blobs and 172 <= tile <= 174)
        and any(atlas[tile * 32 : (tile + 1) * 32])
    ]


def hoist_path(spec):
    """Bottom dwell, ascent, top dwell and descent at half a pixel per update."""
    lo, hi = spec["low"], spec["high"]
    dwell = spec["dwell"]
    up = [lo - (i // 2) for i in range(2 * (lo - hi))]
    return bytes([lo] * dwell + up + [hi] * dwell + [hi + lo - y for y in up])


def boarding_window(path, movement):
    """For each phase, can a jump started now land over the centre of the deck?"""
    able = bytearray(len(path))
    for start, height in enumerate(path):
        y, v = FLOOR * 20, -movement["jump"]
        phase = start
        while True:
            phase = (phase + 1) % len(path)
            next_height = path[phase]
            v += movement["gravity"]
            if v >= 0 and y <= height * 20 and y + v >= next_height * 20:
                able[start] = 1
                break
            y += v
            if y >= FLOOR * 20:
                break
            height = next_height
    if not any(able):
        raise ValueError("$.sections.hoist: no street jump reaches the moving deck")
    return bytes(able)


def hoist_tiles(obj):
    # These three unused roof tiles live in the permanent cast slot. Mirror
    # the outer cap, striped brace and centre bolt for a six-object deck.
    for i, rows in enumerate((
        ("33333333", "22222222", "14444444", "13411111",
         "13412214", "13412214", "14411111", "11111111"),
        ("33333333", "22222222", "44444444", "11133111",
         "41331141", "43311441", "13114411", "11111111"),
        ("33333333", "22222222", "44444444", "11111111",
         "41412214", "41412214", "11111111", "11111111"),
    )):
        x = 96 + 8 * i
        cell = obj[80:88, x:x+8]
        if cell.any():
            raise ValueError("$.sections.hoist: cast roof occupies deck tiles 172..174")
        cell[:] = [[int(c) for c in row] for row in rows]


def traffic_map(data):
    """Four 64x40 windows into the two OBJ cache banks, facing either way.

    BG2 rows 0..11 carry the panorama. The right screen below it is masked
    by the opaque street except for this high-priority HDMA window.
    """
    offset = (VRAM["actors"] - VRAM["sky"]) // 16
    grid = np.frombuffer(data, dtype="<u2").reshape(2, 32, 32).copy()
    for bank in range(2):
        top = 12 + bank * 32
        ids = [top + (i // 4) * 16 + i % 4 for i in range(8)]
        ids.extend(64 + bank * 8 + r * 16 + i for r in range(4) for i in range(8))
        if offset < 0 or offset + max(ids) >= 1024:
            raise ValueError("BG2 cannot address the traffic pose cache")
        face = (np.array(ids).reshape(5, 8) + offset) | 0x2000
        row = 12 + bank * 10
        grid[1, row:row+5, :8] = face
        grid[1, row+5:row+10, :8] = face[:, ::-1] | 0x4000
    return words(grid)


def traffic_art(images, colors, blobs):
    # BG3 glyphs use 1/2, 5/6 and 9/10. Preserve all of them, including
    # the shadow in each subpalette, during both ordinary and hit frames.
    free = [3, 4, 7, 8, 11, 12, 13, 14, 15]
    cells, ramp = indexed(images, len(free))
    lookup = np.array([0] + free, dtype=np.uint8)
    flash = colors[:16]
    for i, slot in enumerate(free):
        colors[slot] = ramp[i+1]
        flash[slot] = colors[245 + round(i * 10 / (len(free)-1))]
    blobs["trafficflash"] = words(flash)
    blobs["skymap"] = traffic_map(blobs["skymap"])
    return [lookup[cell] for cell in cells]


ICON_KITS = ("shmup", "rungun")  # kits that draw the slot-29 icons


def draws_icons(game):
    """Whether a game draws the engine's slot-29 icon set (and so needs its OBJ palette 4/5 colours)."""
    scene = game.get("scene", {})
    kits = [k for k in ("shmup", "rungun", "topdown", "kart", "fighter", "platformer", "rpg") if k in scene]
    return not kits or kits[0] in ICON_KITS


def compile_art(game, root, proceed=None, *, traffic_layer=None, couriers=False, combat_overhaul=None):
    if "native" in game:
        from project_code import assets
        return assets(root)
    art = game["art"]
    blobs = {}
    colors = [0] * 256
    colors[:8] = [0, 0x2085, 0x7FFF, 0, 0, 0x2085, 0x373F, 0]
    if game.get("scene", {}).get("hud_frame"):
        import hud_themes
        colors[:16] = hud_themes.hud_palette16(game.get("scene", {}).get("hud_style", "classic"))
        import ui_art
        colors[:16] = ui_art.palette16(colors[:16], ui_art.load(root, game)[0])
    if "vehicle" in game:
        colors[9:11] = [0x2085, 0x3BEA]

    @lru_cache(None)
    def image(key):
        source = root / (key + ".pixels.json")
        if source.exists():
            if (root / (key + ".png")).exists():
                if "platformer" in game.get("scene", {}) and key == art.get("sky"):
                    # `art quantize` keeps the PNG beside the platformer sky's sheet. The platformer
                    # branch below replaces this generic sky, so read the PNG here as before.
                    with Image.open(root / (key + ".png")) as im:
                        return im.convert("RGBA")
                raise ValueError(f"{key}: ambiguous indexed and PNG sources")
            return Sheet(source).rgba("base")
        with Image.open(root / (key + ".png")) as im:
            return im.convert("RGBA")

    @lru_cache(None)
    def atlas(key):
        return json.loads((root / (key + ".json")).read_text())["frames"]

    def frame(key, pose, width=32, height=32, zoom=0.5):
        frames = atlas(key)
        f = frames[int(pose) if isinstance(frames, list) else pose]
        x, y, w, h = [f[k] for k in ("x", "y", "w", "h")]
        src = image(key)
        if not (0 <= x < x + w <= src.width and 0 <= y < y + h <= src.height):
            raise ValueError(f"{key}.{pose} lies outside atlas")
        dst = Image.new("RGBA", (width, height))
        cel = src.crop((x, y, x + w, y + h))
        scale = min(zoom, height / h)
        if zoom == 0.5:
            scale = sx = min(scale, width / w)
        else:
            sx = min(width / w, scale * 6 / 7)
        cel = cel.resize((round(w * sx), round(h * scale)), Image.Resampling.LANCZOS)
        left = max(0, min(width - cel.width, width // 2 - round(f["ax"] * sx)))
        dst.paste(cel, (left, height - round(f["ay"] * scale)))
        return dst

    last_rgb = {}

    def group(ims, bank):
        data, rgb = indexed_rgb(ims)
        colors[bank * 16 : bank * 16 + 16] = [0] + palette(rgb)
        last_rgb[bank] = rgb
        return data

    # Shmup and run-and-gun games may give sky, street and ground as exact
    # sheets (street_art); everything else draws them from pictures.
    kit_backdrops = street_art.applies(game)

    def backdrop_route(key, name):
        return street_art.route(root, name, key) if kit_backdrops else ("picture", None, None)

    def picture(name):
        if street_art.png_forced(root, name):  # art quantize --force: the PNG beside a sheet
            with Image.open(root / (name + ".png")) as im:
                return im.convert("RGBA")
        return image(name)

    # Give sunset and rooftops separate palettes. Repeat the last roof row under the street.
    def backdrop(slot):
        source = picture(art[slot])
        crop = slot + "_crop"
        if crop not in art:
            return source
        x, y, w, h = art[crop]
        if not (0 < w <= source.width - x and 0 < h <= source.height - y):
            raise ValueError(f"$.art.{crop}: expected [x,y,w,h] inside {slot} source")
        return source.crop((x, y, x + w, y + h))

    def strip(im, a, b, bank):
        return group([im.crop((0, a, 256, b))], bank)[0]

    sc_cfg = game.get("scene", {})
    open_sky_hud = bool(sc_cfg.get("shmup") or sc_cfg.get("rungun"))
    sky_route, sky_pic, sky_path = backdrop_route("sky", art["sky"])
    if sky_route == "exact":
        street_art.check_fields(art, "sky", sky_path)
        data = sky_pic.frames["base"]
        colors[16:32] = [0] + palette(sky_pic.palettes["sky_top"])
        colors[32:48] = [0] + palette(sky_pic.palettes["sky_low"])
        blobs["sky"], blobs["skymap"] = layer([(data[:56], 0, 1), (data[56:96], 56, 2)])
    elif kit_backdrops:
        sky = backdrop("sky").resize((256, 104), Image.Resampling.LANCZOS)
        top, low = strip(sky, 0, 56, 1), strip(sky, 56, 96, 2)
        street_art.record("sky", art["sky"], np.vstack((top, low)),
                          dict(sky_top=last_rgb[1], sky_low=last_rgb[2]))
        blobs["sky"], blobs["skymap"] = layer([(top, 0, 1), (low, 56, 2)])
    elif sc_cfg.get("hud_frame") and not open_sky_hud:
        sky = backdrop("sky").resize((256, 104), Image.Resampling.LANCZOS)
        blobs["sky"], blobs["skymap"] = layer(
            [(strip(sky, 32, 56, 1), 32, 1), (strip(sky, 56, 96, 2), 56, 2)]
        )
    else:
        sky = backdrop("sky").resize((256, 104), Image.Resampling.LANCZOS)
        blobs["sky"], blobs["skymap"] = layer(
            [(strip(sky, 0, 56, 1), 0, 1), (strip(sky, 56, 96, 2), 56, 2)]
        )
    skygrid = np.frombuffer(blobs["skymap"], dtype="<u2").reshape(32, 32)
    skygrid = skygrid.copy()
    # A fully opaque 32x12 sky can use all 384 patterns. Reclaim the
    # otherwise unused transparent slot by moving the last tile to zero.
    if len(blobs["sky"]) == 385 * 32 and np.all(skygrid[:12] & 1023):
        blobs["sky"] = blobs["sky"][-32:] + blobs["sky"][32:-32]
        skygrid[(skygrid & 1023) == 384] &= 0xfc00
    # Cover open space behind recessed rooflines through the paving.
    skygrid[12:23] = skygrid[11]
    blobs["skymap"] = words(skygrid) + words(skygrid[:, ::-1] ^ 0x4000)
    route = pages(game)
    street_route, street_pic, street_path = backdrop_route("street", art["street"])
    ground_route, ground_pic, ground_path = backdrop_route("ground", art["ground"])
    exact_street, exact_ground = street_route == "exact", ground_route == "exact"
    if exact_street:
        street_art.check_fields(art, "street", street_path)
    if exact_street or exact_ground:
        street_art.check_pages(game, route, exact_street, exact_ground)
    # What the PNG route can hand to `art quantize`: the street as page 0
    # shows it before its shift, and the ground. Props, setbacks, a panorama
    # and platform art are blended in RGB and have no exact equivalent.
    blended = street_art.blended(game, route)
    if kit_backdrops:
        for key, why in blended.items():
            street_art.refuse(key, art[key], f"{why} is blended into the PNG {key}")
    panorama = False
    if not exact_street:
        raw = np.array(backdrop("street"))
        magenta = (raw[:, :, 0] > 200) & (raw[:, :, 1] < 65) & (raw[:, :, 2] > 200)
        raw[magenta, 3] = 0
        full_street = raw
    if not exact_street and "street_bands" in art:
        # Crop whole horizontal courses before quantization. Enforce source
        # order so overlaps cannot silently multiply the working set.
        rows = []
        end = 0
        for i, (a, b) in enumerate(art["street_bands"]):
            if not end <= a < b <= len(raw):
                raise ValueError(f"$.art.street_bands[{i}]: expected ordered [start,end) inside street crop")
            rows.append(raw[a:b])
            end = b
        raw = np.concatenate(rows)
    if not exact_street:
        inset = art.get("street_inset", 0)
        panorama = art.get("street_repeat") == "panorama"
        span = 512 if panorama else 256
        front = Image.new("RGBA", (span, 104))
        front.paste(Image.fromarray(raw).resize(
            (span, 104 - inset), Image.Resampling.LANCZOS
        ), (0, inset))
        back = (front.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
                if art.get("street_repeat") == "mirror" else front)
    if panorama:
        # The parallax sky ends at scanline 95. Hide the repeated last row
        # behind a more distant roofline, even where the near roof dips.
        # Use the full source height so cropped shop bands stay in front.
        distant = Image.fromarray(full_street).resize((256, 64), Image.Resampling.LANCZOS)
        opacity = distant.getchannel("A")
        distant = Image.blend(
            distant, Image.new("RGBA", distant.size, (126, 99, 119, 255)), 0.48
        )
        distant.putalpha(opacity)
    ground = (None if exact_ground else
              picture(art["ground"]).resize((256, 40), Image.Resampling.LANCZOS))
    facades = []
    for i, page in enumerate(route):
        panel = Image.new("RGBA", (256, 144))
        if exact_street:
            pass  # drawn from the sheet below
        # Mirror the repeating surface only. Doorways and other landmarks stay authored.
        elif panorama:
            # World-locked pairs share a continuous skyline. Individual page
            # shifts belong to the single-screen wrap and mirror modes.
            origin = (i % 2) * 256
            street = front.crop((origin, 0, origin + 256, 104))
        else:
            street = back if i % 2 else front
        if not exact_street:
            shift = 0 if panorama else page["shift"]
            panel.paste(street, (-shift, 0))
            panel.paste(street, (256 - shift, 0))
        if not exact_street and page.get("setback"):
            # A lower row of houses reveals a second, hazier block behind it.
            # Keep the pavement and the parallax skyline at their usual height.
            dy = page["setback"]
            near = panel.crop((0, 0, 256, 104)).resize(
                (256, 104 - dy), Image.Resampling.LANCZOS
            )
            far = street.resize((256, 96), Image.Resampling.LANCZOS)
            panel = Image.new("RGBA", (256, 144))
            opacity = far.getchannel("A")
            far = Image.blend(
                far, Image.new("RGBA", far.size, (126, 99, 119, 255)), 0.58
            )
            far.putalpha(opacity)
            panel.paste(far, (0, 8))
            panel.alpha_composite(near, (0, dy))
        if panorama:
            layers = Image.new("RGBA", panel.size)
            layers.paste(distant, (0, 0))
            layers.alpha_composite(panel)
            panel = layers
        if not exact_ground:
            panel.paste(ground, (0, 104))
        for j, prop in enumerate(page["scenery"]):
            key, pose = prop["atlas"], prop["frame"]
            try:
                entries = atlas(key)
                f = entries[int(pose) if isinstance(entries, list) else pose]
                x, y, w, h = [f[k] for k in ("x", "y", "w", "h")]
                sheet = image(key)
                if not (
                    0 <= x < x + w <= sheet.width and 0 <= y < y + h <= sheet.height
                ):
                    raise ValueError("invalid atlas bounds")
                width = prop["width"]
                height = f.get("nativeHeight", round(width * h / w))
                top = prop["bottom"] - 80 - height
                if top < 0 or height < 1:
                    raise ValueError("prop height outside street")
                cel = sheet.crop((x, y, x + w, y + h))
                if f.get("key") == "magenta":
                    cel = keyed_prop(cel)
                cel = cel.resize((width, height), Image.Resampling.LANCZOS)
                panel.alpha_composite(cel, (prop["left"], top))
            except (OSError, KeyError, IndexError, ValueError, TypeError) as exc:
                raise ValueError(
                    f"$.sections.pages[{i}].scenery[{j}]: {key}.{pose} {exc}"
                ) from exc
        facades.append(panel)

    def tint(bank):
        if bank in (3, 4) and "facade_tint" in game:
            # Tint the stone ramp before the platforms receive their own colors.
            tint = game["facade_tint"]
            mix = tint["percent"]
            target = bytes.fromhex(tint["rgb"])
            for i in range(bank * 16 + 1, bank * 16 + 16):
                colors[i] = sum(
                    (
                        (
                            (colors[i] >> shift & 31) * (100 - mix)
                            + (channel >> 3) * mix
                            + 50
                        )
                        // 100
                    )
                    << shift
                    for shift, channel in zip((0, 5, 10), target)
                )

    def band(a, b, bank):
        pixels = group([panel.crop((0, a, 256, b)) for panel in facades], bank)
        tint(bank)
        return pixels

    if exact_street:
        colors[48:64] = [0] + palette(street_pic.palettes["roof"])
        colors[64:80] = [0] + palette(street_pic.palettes["facade"])
        tint(3)
        tint(4)
        rows = street_art.screens(street_pic, route, art.get("street_repeat") == "mirror")
        roofs, fronts = [r[:48] for r in rows], [r[48:] for r in rows]
    else:
        roofs, fronts = band(0, 48, 3), band(48, 104, 4)
        if kit_backdrops and "street" not in blended:
            first = np.roll(np.vstack((roofs[0], fronts[0])), route[0]["shift"], axis=1)
            street_art.record("street", art["street"], first,
                              dict(roof=last_rgb[3], facade=last_rgb[4]))
    if exact_ground:
        colors[80:96] = [0] + palette(ground_pic.palettes["ground"])
        pavings = [ground_pic.frames["base"].copy() for _ in route]
    else:
        pavings = band(104, 144, 5)
        if kit_backdrops and "ground" not in blended:
            street_art.record("ground", art["ground"], pavings[0], dict(ground=last_rgb[5]))

    custom_plat = None
    if "platform" in art:
        plat_src = keyed_prop(image(art["platform"]))
        bbox = plat_src.getbbox()
        if not bbox:
            raise ValueError("$.art.platform: empty platform image")
        custom_plat = plat_src.crop(bbox)

    panels = []
    plat_tiles = []
    plat_slots = []
    for p_idx, (page, roof, facade, paving) in enumerate(zip(route, roofs, fronts, pavings)):
        banks = np.full((18, 32), 4, dtype="uint8")
        banks[:6] = 3
        banks[13:] = 5
        if custom_plat is not None and page["platforms"]:
            comp = facades[p_idx].crop((0, 48, 256, 104)).copy()
            pw, ph = custom_plat.size
            cap = min(14, pw // 4)
            for left, right, top in page["platforms"]:
                w = max(8, right - left + 1)
                h = min(14, 56 - (top - 128))
                if h < 4:
                    continue
                if w > 2 * cap + 4 and pw > 2 * cap + 4:
                    lc = custom_plat.crop((0, 0, cap, ph)).resize((cap, h), Image.Resampling.LANCZOS)
                    rc = custom_plat.crop((pw - cap, 0, pw, ph)).resize((cap, h), Image.Resampling.LANCZOS)
                    mid = custom_plat.crop((cap, 0, pw - cap, ph)).resize((w - 2 * cap, h), Image.Resampling.LANCZOS)
                    slab = Image.new("RGBA", (w, h))
                    slab.paste(lc, (0, 0))
                    slab.paste(mid, (cap, 0))
                    slab.paste(rc, (w - cap, 0))
                else:
                    slab = custom_plat.resize((w, h), Image.Resampling.LANCZOS)
                ty = max(0, top - 128)
                comp.alpha_composite(slab, (left, ty))
                r0 = ty // 8
                r1 = min(7, (ty + h + 7) // 8)
                c0 = max(0, left // 8)
                c1 = min(32, (right // 8) + 1)
                banks[6 + r0 : 6 + r1, c0:c1] = 7
                for rr in range(r0, r1):
                    for cc in range(c0, c1):
                        plat_tiles.append(comp.crop((cc * 8, rr * 8, cc * 8 + 8, rr * 8 + 8)))
                        plat_slots.append((p_idx, rr, cc))
        else:
            for bounds in page["platforms"]:
                canopy(facade, colors, bounds, page.get("material", "awning"), banks[6:13])
        panels.append((np.vstack((roof, facade, paving)), banks))
    if plat_tiles:
        q_tiles, pal7 = indexed(plat_tiles)
        colors[112:128] = pal7
        for (p_idx, rr, cc), q in zip(plat_slots, q_tiles):
            px, _ = panels[p_idx]
            px[48 + rr * 8 : 48 + rr * 8 + 8, cc * 8 : cc * 8 + 8] = q
    pack_street(blobs, panels, mirror_loop=bool("scene" in game and ("shmup" in game["scene"] or "rungun" in game["scene"])))
    if game.get("sections", {}).get("tile_storage") == "shared":
        compact(blobs)
    room = game.get("sections", {}).get("room")
    if room:
        compile_room(blobs, room, image, atlas, colors, game.get("animation", {}).get("height", 32))
    if "awning_tint" in game:
        # Only the four canopy colors. Keep the landing edge and every tile intact.
        tint = game["awning_tint"]
        mix = tint["percent"]
        for i in (98, 101, 103, 108):
            colors[i] = sum(((((colors[i] >> shift) & 31) * (100 - mix) +
                               (v >> 3) * mix + 50) // 100) << shift
                            for shift, v in zip((0, 5, 10), bytes.fromhex(tint["rgb"])))
    prompts = ["RESCUE LEFT", "HOLD UP"]
    if "scene" in game:
        prompts = ["", "", "PAUSED"] if ("shmup" in game["scene"] or "rungun" in game["scene"] or "topdown" in game["scene"] or "kart" in game["scene"] or "fighter" in game["scene"] or "platformer" in game["scene"] or "rpg" in game["scene"]) else ["GO RIGHT", "START RETRY", "PAUSED"]
        prompts.extend(rule["text"] for rule in game["scene"].get("prompts", []))
    if "circuit" in game:
        prompts = ["GO RIGHT", "LIGHT ALL"]
        blobs["wiring"] = bytes(
            m for board in game["circuit"]["boards"] for m in board["switches"]
        )
    if "vehicle" in game:
        prompts += [
            "DOWN BOARD",
            "DOWN JOIN",
            "P1 DRIVES",
            "P2 DRIVES",
            "COUNTERTURN",
            "RELEASE R",
            "BOOST",
            "COOLING",
            "L EXIT",
        ]

        # Two independent 16-cell transfers. Row zero clears a dismounted HUD.
        def meter(name, pal, size=8):
            rows = [0] * 16
            for n in range(size + 1):
                rows += [ord(c) | pal for c in name]
                space = [0] * ((12 - size) // 2)
                rows += space + [42 | pal] * n + [ord(".") | pal] * (size - n) + space
            return words(rows)

        blobs["hullbar"] = meter("HULL", 0x2800, 10 if any(k in game.get("patrol", {}) for k in ("convoy", "ride")) else 8)
        blobs["heatbar"] = meter("HEAT", 0x2400)
    if game.get("sections", {}).get("upper_rescues"):
        prompts += ["B CLIMB", "L EXIT FIRST", "CLIMB LEFT"]
    hoist = game.get("sections", {}).get("hoist")
    if hoist:
        prompts += ["B RIDE LIFT", "B JUMP RIGHT" if hoist["rescue"] > hoist["center"]
                    else "B JUMP LEFT", "L EXIT FIRST", "LIFT LEFT", "RIDE UP", "WAIT AT LIFT"]
        blobs["hoist"] = hoist_path(hoist)
        blobs["boardable"] = boarding_window(blobs["hoist"], game["movement"])
    page_names = ["" for _ in route] if game.get("scene", {}).get("hud_frame") else [page["name"] for page in route]
    blobs["labels"] = words(
        [
            0 if c == " " else ord(c) | 0x2400
            for name in page_names + prompts
            for c in name.ljust(12)
        ]
    )
    blobs["hud"], blobs["hudmap"], blobs["clearmap"], blobs["intro"], perfect = overlay(
        game, proceed, root=root
    )
    import ui_art
    choices = ui_art.title_items(game)
    if choices is not None:
        if choices["tall"]:
            menu_title, _ = ui_art.menu(game)
            letters, rows = ui_art.tall_letters(choices, ui_art.sheet_glyph(blobs["hud"]),
                                                menu_title.get("cursor", "jewel"))
            sheet = np.zeros((ui_art.TALL_TILES, 8, 8), dtype=np.uint8)
            sheet[: len(letters)] = letters
            blobs["titleletters"] = tiles(sheet.reshape(-1, 8), 2)
            blobs["titlerows"] = rows.tobytes()
        else:
            blobs["titlerows"] = choices["rows"].tobytes()
        glow = ui_art.title_glow(choices)
        if glow is not None:
            blobs["titleglow"] = glow.tobytes()
    # Change only the grade and postcard rows when a player finishes.
    blobs["resultrows"] = (
        blobs["clearmap"][7 * 64 : 12 * 64] + perfect[7 * 64 : 12 * 64]
    )

    obj = np.zeros((256, 128), dtype="uint8")

    def put(n, data):
        x, y = n % 4 * 32, n // 4 * 32
        obj[y : y + 32, x : x + data.shape[1]] = data

    cast = game.get("animation", {}).get("cast")
    squad = game.get("patrol", {}).get("animation")
    first_cached = (8 if "patrol" in game else 11) if cast else 12
    specials = game.get("patrol", {}).get("specials")
    if squad:
        first_cached = 1 if specials else 3
    initial_heads = []
    for player, key in enumerate(art.get("players", (None, None))):
        if "animation" in game:
            frames = runtime_frames(game, root, f"p{player + 1}")
            if frames[0].shape[0] == 48:
                # Slot 0 holds both 32x16 head strips. P1's idle body now
                # streams through slot 12 along with other P1 cache misses.
                blobs["tops" + str(player)] = b"".join(tiles(data[:16]) for data in frames)
                initial_heads.append(frames[0][:16])
                frames = [data[16:] for data in frames]
                if not player:
                    blobs["neutral"] = tiles(frames[0])
            elif frames[0].shape[0] == 40:
                # The bottom two rows of icon slot 29 are spare (tiles 484 and 500).
                y = 240 + player * 8
                obj[y : y + 8, 32:64] = frames[0][:8]
                blobs["tops" + str(player)] = b"".join(
                    tiles(data[:8]) for data in frames
                )
                frames = [data[8:] for data in frames]
            # Keep every 512-byte pose inside a single LoROM bank. The
            # second equipment set has its own bank, but shares the top table.
            if "spread" in game["animation"].get("actions", {}):
                blobs["motionext" + str(player)] = b"".join(tiles(data) for data in frames[57:])
                frames = frames[:57]
            blobs["motion" + str(player)] = b"".join(
                tiles(data) for data in frames[first_cached:]
            )
        else:
            poses = [frame(key, "base")] + [
                frame(art["runs"], key + "run" + str(i)) for i in range(0, 16, 2)
            ]
            poses += [frame(key, k) for k in ("jump0", "jump1", "jump2", "win0")]
            frames = group(poses, 8 + player)
        for j, data in enumerate(frames[:13]):
            put(player * 13 + j, data)
        if "palettes" in game:
            ramp = game["palettes"][f"p{player + 1}"]
            offset = (8 + player) * 16
            colors[offset + 1 : offset + 16] = palette([bytes.fromhex(c) for c in ramp])
    if "neutral" in blobs:
        put(0, np.vstack(initial_heads))
    colors[241:256] = palette(
        [
            (255, 245, 204),
            (255, 210, 152),
            (255, 185, 120),
            (255, 162, 112),
            (255, 145, 90),
            (255, 127, 80),
            (255, 116, 77),
            (246, 99, 70),
            (229, 78, 61),
            (206, 64, 53),
            (180, 44, 39),
            (132, 30, 38),
            (95, 30, 40),
            (69, 25, 35),
            (36, 12, 28),
        ]
    )

    def transport(height, zoom):
        pose = art.get("passing_frame", "drive1")
        try:
            rise = art.get("passing_rise", 0)
            if rise:
                # Keep the moving silhouette inside the two 32px cells. The
                # eight pixels above them may be occupied by a moving deck.
                dst = Image.new("RGBA", (64, height))
                dst.paste(frame(art["car"], pose, 64, 32 - rise, 0.5), (0, height - 32))
                return dst
            return frame(art["car"], pose, 64, height, zoom)
        except (KeyError, IndexError, TypeError, OSError, ValueError) as exc:
            raise ValueError(
                f"$.art.passing_frame: invalid transport {pose}: {exc}"
            ) from exc

    if "scene" in game and "shmup" in game["scene"]:
        # Load resident horizontal R-Type sprite pack into OBJ VRAM slots 0..22 and OBJ palettes 0,1,2,3,6,7!
        sp_path = root / (art["shmup_pack"] + ".json")
        sp_data = json.loads(sp_path.read_text())
        def _decode_rows(rows):
            return np.array([[0 if c == "." else int(c, 16) for c in r] for r in rows], dtype=np.uint8)
        def _pick(mapping, *keys):
            for k in keys:
                if k in mapping:
                    return mapping[k]
            raise ValueError(f"$.art.shmup_pack: missing sprite/palette key (expected one of {keys})")
        sp_pals = sp_data["palettes"]
        colors[129:144] = pack_ramp(sp_pals, "shmup_pack", "p1")
        colors[145:160] = pack_ramp(sp_pals, "shmup_pack", "p2")
        colors[161:176] = pack_ramp(sp_pals, "shmup_pack", "weapon")
        colors[177:192] = pack_ramp(sp_pals, "shmup_pack", "enemy0", "bio")
        colors[225:240] = pack_ramp(sp_pals, "shmup_pack", "enemy1", "mech")
        colors[241:256] = pack_ramp(sp_pals, "shmup_pack", "fx")
        sp_spr = sp_data["sprites"]
        for slot, keys in (
            (0, ("hero0", "sub0")), (1, ("hero1", "sub1")), (2, ("wave",)),
            (3, ("exp0",)), (4, ("exp1",)), (5, ("exp2",)),
            (6, ("enemy0", "weaver", "jelly")),
            (7, ("enemy1", "striker", "nautilus")),
            (8, ("powerup", "pod")),
            (9, ("relic", "crown")),
        ):
            put(slot, _decode_rows(_pick(sp_spr, *keys)))
        boss_fallback = _pick(sp_spr, "boss1", "boss_spread")
        for base_slot, keys in (
            (10, ("boss1", "boss_spread")),
            (14, ("boss2", "boss_swoop")),
            (18, ("boss3", "boss_barrage")),
        ):
            raw_boss = next((sp_spr[k] for k in keys if k in sp_spr), boss_fallback)
            b64 = _decode_rows(raw_boss)
            put(base_slot + 0, b64[0:32, 0:32])
            put(base_slot + 1, b64[0:32, 32:64])
            put(base_slot + 2, b64[32:64, 0:32])
            put(base_slot + 3, b64[32:64, 32:64])
        # Slot 22 (y=160..192, x=64..96): custom 8x8 bullet & underwater FX tiles!
        bullets = np.zeros((32, 32), dtype=np.uint8)
        bullets[0:8, 0:16]   = _decode_rows(_pick(sp_spr, "shot16", "torp16"))
        bullets[0:8, 16:32]  = _decode_rows(_pick(sp_spr, "twin16"))
        bullets[8:24, 0:16]  = _decode_rows(_pick(sp_spr, "orb16"))
        bullets[8:16, 16:24] = _decode_rows(_pick(sp_spr, "orb8"))
        bullets[8:16, 24:32] = _decode_rows(_pick(sp_spr, "spread8", "podshot"))
        # 6 dedicated 8x8 tiles in the free lower half of Slot 22 (tiles 362, 363, 376..379):
        # 362 SH_BUBBLE: glossy underwater bubble with specular highlight
        bullets[16:24, 16:24] = np.array([
            [0, 0, 1, 1, 1, 1, 0, 0],
            [0, 1, 11, 12, 12, 11, 1, 0],
            [1, 11, 15, 15, 0, 12, 11, 1],
            [1, 12, 15, 0, 0, 0, 12, 1],
            [1, 12, 0, 0, 0, 0, 11, 1],
            [1, 11, 12, 0, 0, 12, 11, 1],
            [0, 1, 11, 11, 11, 11, 1, 0],
            [0, 0, 1, 1, 1, 1, 0, 0],
        ], dtype=np.uint8)
        # 363 SH_DEPTH: finned brass/crimson arcing Depth-Charge mine
        bullets[16:24, 24:32] = np.array([
            [0, 1, 0, 1, 1, 0, 1, 0],
            [1, 6, 1, 4, 4, 1, 6, 1],
            [0, 1, 6, 14, 15, 6, 1, 0],
            [1, 4, 14, 15, 14, 4, 4, 1],
            [1, 4, 14, 14, 6, 4, 2, 1],
            [0, 1, 4, 6, 4, 2, 1, 0],
            [1, 2, 1, 2, 2, 1, 2, 1],
            [0, 1, 0, 1, 1, 0, 1, 0],
        ], dtype=np.uint8)
        # 376 SH_HOMING: sleek glowing Homing Torpedo dart
        bullets[24:32, 0:8] = np.array([
            [0, 1, 1, 0, 0, 0, 0, 0],
            [1, 11, 12, 1, 1, 0, 0, 0],
            [0, 1, 12, 15, 12, 11, 1, 0],
            [14, 15, 12, 15, 15, 12, 15, 1],
            [14, 15, 12, 15, 15, 12, 15, 1],
            [0, 1, 12, 15, 12, 11, 1, 0],
            [1, 11, 12, 1, 1, 0, 0, 0],
            [0, 1, 1, 0, 0, 0, 0, 0],
        ], dtype=np.uint8)
        # 377 SH_WARN: high-contrast boss telegraph warning badge (!)
        bullets[24:32, 8:16] = np.array([
            [0, 0, 1, 1, 1, 1, 0, 0],
            [0, 1, 14, 15, 15, 14, 1, 0],
            [1, 14, 14, 15, 15, 14, 14, 1],
            [1, 14, 14, 15, 15, 14, 14, 1],
            [1, 14, 14, 14, 14, 14, 14, 1],
            [1, 14, 14, 15, 15, 14, 14, 1],
            [0, 1, 14, 14, 14, 14, 1, 0],
            [0, 0, 1, 1, 1, 1, 0, 0],
        ], dtype=np.uint8)
        # 378 SH_WAKE: submarine propeller bubble wake tuft
        bullets[24:32, 16:24] = np.array([
            [0, 0, 0, 0, 1, 1, 0, 0],
            [0, 0, 1, 12, 15, 12, 1, 0],
            [0, 1, 11, 12, 0, 12, 11, 1],
            [1, 11, 0, 1, 11, 15, 12, 1],
            [1, 12, 15, 12, 11, 12, 11, 1],
            [0, 1, 11, 11, 1, 11, 1, 0],
            [0, 0, 1, 1, 0, 1, 0, 0],
            [0, 0, 0, 0, 0, 0, 0, 0],
        ], dtype=np.uint8)
        # 379 SH_FLASH: directional starburst muzzle flash
        bullets[24:32, 24:32] = np.array([
            [0, 1, 0, 0, 1, 0, 0, 0],
            [1, 12, 1, 1, 15, 1, 0, 0],
            [1, 15, 15, 12, 15, 12, 1, 0],
            [1, 15, 15, 15, 15, 15, 15, 1],
            [1, 15, 15, 15, 15, 15, 15, 1],
            [1, 15, 15, 12, 15, 12, 1, 0],
            [1, 12, 1, 1, 15, 1, 0, 0],
            [0, 1, 0, 0, 1, 0, 0, 0],
        ], dtype=np.uint8)
        put(22, bullets)
        # Optional extended arcade slots 23..25 (turret/mine, diver/dart, destructible terrain block/reef)
        if any(k in sp_spr for k in ("turret", "mine")):
            put(23, _decode_rows(_pick(sp_spr, "turret", "mine")))
        else:
            # Crisp armored spiked sea-mine / turret built from enemy1 palette
            mine = np.zeros((32, 32), dtype=np.uint8)
            for yy in range(32):
                for xx in range(32):
                    dx, dy = xx - 15.5, yy - 15.5
                    r = math.hypot(dx, dy)
                    if r <= 11.0:
                        mine[yy, xx] = 1 if r >= 9.6 else (14 if r <= 3.0 else (11 if r <= 5.5 else (6 if dx + dy < -2 else (4 if dx + dy < 4 else 2))))
                    elif (abs(dx) <= 2.2 or abs(dy) <= 2.2 or abs(abs(dx) - abs(dy)) <= 1.8) and r <= 14.5:
                        mine[yy, xx] = 1 if r >= 13.5 else 5
            put(23, mine)
        if any(k in sp_spr for k in ("diver", "dart")):
            put(24, _decode_rows(_pick(sp_spr, "diver", "dart")))
        else:
            # Sleek fast-swooping dart fighter
            dart = np.zeros((32, 32), dtype=np.uint8)
            for yy in range(4, 28):
                dy = abs(yy - 15.5)
                x0 = int(3 + dy * 1.4)
                x1 = int(28 - dy * 0.3)
                if x0 < x1:
                    dart[yy, x0:x1] = 4 if dy > 6 else 6
                    dart[yy, x0] = 1
                    dart[yy, x1 - 1] = 1
            dart[13:19, 10:18] = 12
            dart[14:18, 11:16] = 15
            put(24, dart)
        if any(k in sp_spr for k in ("block", "reef")):
            put(25, _decode_rows(_pick(sp_spr, "block", "reef")))
        else:
            # Solid beveled ancient ruin / coral barricade block with crack lines
            blk = np.zeros((32, 32), dtype=np.uint8)
            blk[1:31, 1:31] = 3
            blk[2:30, 2:30] = 4
            blk[2:5, 2:30] = 6
            blk[2:30, 2:5] = 5
            blk[27:30, 2:30] = 2
            blk[2:30, 27:30] = 2
            # Brick mortar & glowing fissure seams
            blk[15:17, 2:30] = 1
            blk[2:16, 15:17] = 1
            blk[16:30, 9:11] = 1
            blk[16:30, 22:24] = 1
            blk[1:31, 1] = blk[1:31, 30] = blk[1, 1:31] = blk[30, 1:31] = 1
            blk[7:11, 7:11] = 12
            blk[20:24, 15:19] = 12
            put(25, blk)
        shmup_cfg = game["scene"]["shmup"]
        stages = shmup_cfg["stages"]
        stage_lbl = shmup_cfg.get("stage_label", "DEPTH")
        n_st = len(stages)
        def _sh_word(c, pal=0):
            attr = 0x2000 | (pal << 10)
            if c in PANEL_CHARS:
                return attr | (91 + PANEL_CHARS.index(c))
            if c == "-":
                return attr | 17
            if c == ".":
                return attr | 44
            return attr | 127
        def _sh_float(c, pal=0):
            attr = 0x2000 | (pal << 10)
            if c == " ":
                return 0
            if c == "-":
                return attr | 45
            if c == ".":
                return attr | 46
            if ("A" <= c <= "Z") or ("0" <= c <= "9"):
                return attr | ord(c)
            return 0
        blobs["lvlhud"] = words([
            _sh_float(c, 0)
            for idx, st in enumerate(stages, 1)
            for c in f"{stage_lbl} {idx}-{n_st}".center(9)[:9]
        ])
        dlgs = (
            [st["name"] for st in stages]
            + [f"WARN {st['boss']['name']}" for st in stages]
            + ["GAME OVER"]
        )
        blobs["lvldlg"] = words([
            _sh_word(c, 1 if idx >= n_st else 1)
            for idx, txt in enumerate(dlgs)
            for c in txt.center(15)[:15]
        ])
        pal_bytes = bytearray()
        for st in stages:
            lv_colors = list(colors[:128])
            tint = st.get("tint")
            if tint and tint.get("percent", 0) > 0:
                mix = tint["percent"]
                target = bytes.fromhex(tint["rgb"])
                for ci in range(32, 128):
                    if ci % 16 == 0:
                        continue
                    lv_colors[ci] = sum(
                        ((((lv_colors[ci] >> sh) & 31) * (100 - mix) + (ch >> 3) * mix + 50) // 100) << sh
                        for sh, ch in zip((0, 5, 10), target)
                    )
            pal_bytes.extend(words(lv_colors))
        blobs["lvlpal"] = bytes(pal_bytes)
    elif "scene" in game and "rungun" in game["scene"]:
        # Load resident Contra/Metal Slug run-and-gun sprite pack into OBJ VRAM slots 0..25!
        sp_path = root / (art["rungun_pack"] + ".json")
        sp_data = json.loads(sp_path.read_text())
        def _rg_rows(rows):
            return np.array([[0 if c == "." else int(c, 16) for c in r] for r in rows], dtype=np.uint8)
        sp_pals = sp_data["palettes"]
        colors[129:144] = pack_ramp(sp_pals, "rungun_pack", "p1")
        colors[145:160] = pack_ramp(sp_pals, "rungun_pack", "p2")
        colors[161:176] = pack_ramp(sp_pals, "rungun_pack", "weapon")
        colors[177:192] = pack_ramp(sp_pals, "rungun_pack", "enemy0")
        colors[225:240] = pack_ramp(sp_pals, "rungun_pack", "enemy1")
        colors[241:256] = pack_ramp(sp_pals, "rungun_pack", "fx")
        sp_spr = sp_data["sprites"]
        for slot, name in (
            (0, "hero0"), (1, "hero1"), (2, "hero2"),
            (3, "exp0"), (4, "exp1"), (5, "exp2"),
            (6, "trooper"), (7, "grenadier"), (8, "sniper"), (9, "tankette"),
            (23, "crate"), (24, "pickup"), (25, "slash"),
        ):
            put(slot, _rg_rows(sp_spr[name]))
        b_fb = sp_spr["boss1"]
        for base_slot, bname in ((10, "boss1"), (14, "boss2"), (18, "boss3")):
            b64 = _rg_rows(sp_spr.get(bname, b_fb))
            put(base_slot + 0, b64[0:32, 0:32])
            put(base_slot + 1, b64[0:32, 32:64])
            put(base_slot + 2, b64[32:64, 0:32])
            put(base_slot + 3, b64[32:64, 32:64])
        bullets = np.zeros((32, 32), dtype=np.uint8)
        bullets[0:8, 0:16]   = _rg_rows(sp_spr["shot16"])
        bullets[0:8, 16:32]  = _rg_rows(sp_spr["twin16"])
        bullets[8:24, 0:16]  = _rg_rows(sp_spr["orb16"])
        bullets[8:16, 16:24] = _rg_rows(sp_spr["orb8"])
        bullets[8:16, 24:32] = _rg_rows(sp_spr["spread8"])
        put(22, bullets)
        rg_cfg = game["scene"]["rungun"]
        stages = rg_cfg["stages"]
        stage_lbl = rg_cfg.get("stage_label", "STAGE")
        n_st = len(stages)
        def _rg_word(c, pal=0):
            attr = 0x2000 | (pal << 10)
            if c == " ":
                return 0
            if c == "-":
                return attr | 45
            if c == ".":
                return attr | 46
            if ("A" <= c <= "Z") or ("0" <= c <= "9"):
                return attr | ord(c)
            return 0
        blobs["lvlhud"] = words([
            w
            for idx, st in enumerate(stages, 1)
            for w in (
                [_rg_word(c, 1) for c in st["name"].rjust(11)[:11]]
                + [_rg_word(c, 0) for c in f"{stage_lbl} {idx}-{n_st}".rjust(11)[:11]]
            )
        ])
        dlgs = ["" for _ in stages] + [f"WARNING - {st['boss']['name']}" for st in stages]
        blobs["lvldlg"] = words([
            _rg_word(c, 1 if idx >= n_st else 0)
            for idx, txt in enumerate(dlgs)
            for c in txt.center(28)[:28]
        ])
        # Per-stage dedicated Nano Banana 3 sky/street worlds (full-height sky 0..96 behind floating Contra HUD!)
        has_stage_bg = any("sky" in st or "street" in st for st in stages)
        pal_bytes = bytearray()
        for s_idx, st in enumerate(stages):
            lv_colors = list(colors[:128])
            if has_stage_bg:
                st_sky_name = st.get("sky", art["sky"])
                st_str_name = st.get("street", art["street"])

                def _s_rgb(im, a, b, bank):
                    d, rgb = indexed_rgb([im.crop((0, a, 256, b))])
                    lv_colors[bank * 16 : bank * 16 + 16] = [0] + palette(rgb)
                    return d[0], rgb

                def _s_exact(pic, bank_rows):
                    for group, bank in bank_rows:
                        lv_colors[bank * 16 : bank * 16 + 16] = [0] + palette(pic.palettes[group])
                    return pic.frames["base"]

                sky_kind, sky_pic, sky_path = street_art.route(root, st_sky_name, "sky")
                if sky_kind == "exact":
                    sky_px = _s_exact(sky_pic, (("sky_top", 1), ("sky_low", 2)))
                    s_top, s_low = sky_px[:56], sky_px[56:96]
                else:
                    st_sky_im = picture(st_sky_name)
                    st_sky_arr = np.asarray(st_sky_im.convert("RGB"), dtype=np.float32)
                    # Auto-trim any flat top margin so fiery clouds reach all the way to y=0 behind floating Contra HUD!
                    row_stds = st_sky_arr.std(axis=(1, 2))
                    non_flat = np.where(row_stds > 6.0)[0]
                    if len(non_flat) > 0 and int(non_flat[0]) > 0 and int(non_flat[0]) < st_sky_im.height // 2:
                        st_sky_im = st_sky_im.crop((0, int(non_flat[0]), st_sky_im.width, st_sky_im.height))
                    s_sky = st_sky_im.resize((256, 104), Image.Resampling.LANCZOS)
                    (s_top, rgb1), (s_low, rgb2) = _s_rgb(s_sky, 0, 56, 1), _s_rgb(s_sky, 56, 96, 2)
                    street_art.record("sky", st_sky_name, np.vstack((s_top, s_low)), dict(sky_top=rgb1, sky_low=rgb2))
                sk_b, sm_b = layer([(s_top, 0, 1), (s_low, 56, 2)])
                sg = np.frombuffer(sm_b, dtype="<u2").reshape(32, 32).copy()
                if len(sk_b) == 385 * 32 and np.all(sg[:12] & 1023):
                    sk_b = sk_b[-32:] + sk_b[32:-32]
                    sg[(sg & 1023) == 384] &= 0xFC00
                sg[12:23] = sg[11]
                blobs[f"rgsky{s_idx}"] = sk_b
                blobs[f"rgskymap{s_idx}"] = words(sg) + words(sg[:, ::-1] ^ 0x4000)

                # A stage street is one screen, mirrored for the loop: no crop, key, bands or pages.
                str_kind, str_pic, str_path = street_art.route(root, st_str_name, "street")
                s_panel = Image.new("RGBA", (256, 144))
                if str_kind != "exact":
                    s_panel.paste(picture(st_str_name).resize((256, 104), Image.Resampling.LANCZOS), (0, 0))
                if not exact_ground:
                    s_panel.paste(ground, (0, 104))
                if str_kind == "exact":
                    s_street = _s_exact(str_pic, (("roof", 3), ("facade", 4)))
                else:
                    (s_roof, rgb3), (s_front, rgb4) = _s_rgb(s_panel, 0, 48, 3), _s_rgb(s_panel, 48, 104, 4)
                    s_street = np.vstack((s_roof, s_front))
                    street_art.record("street", st_str_name, s_street, dict(roof=rgb3, facade=rgb4))
                if exact_ground:
                    s_ground = _s_exact(ground_pic, (("ground", 5),))
                else:
                    s_ground, rgb5 = _s_rgb(s_panel, 104, 144, 5)
                    street_art.record("ground", art["ground"], s_ground, dict(ground=rgb5))
                s_px = np.vstack((s_street, s_ground))
                s_banks = np.full((18, 32), 4, dtype="uint8")
                s_banks[:6] = 3
                s_banks[13:] = 5
                tmp_b = {}
                pack_street(tmp_b, [(s_px, s_banks)], mirror_loop=True)
                blobs[f"rgstr{s_idx}"] = tmp_b["street"]
                if s_idx == 0:
                    blobs["sky"] = blobs["rgsky0"]
                    blobs["skymap"] = blobs["rgskymap0"]
                    blobs["street"] = blobs["rgstr0"]
                    blobs["streetmap"] = tmp_b["streetmap"]
            tint = st.get("tint", {"rgb": "182238", "percent": 28})
            mix = tint.get("percent", 28)
            target = bytes.fromhex(tint["rgb"])
            for ci in range(32, 128):
                if ci % 16 == 0:
                    continue
                lv_colors[ci] = sum(
                    ((((lv_colors[ci] >> sh) & 31) * (100 - mix) + (ch >> 3) * mix + 50) // 100) << sh
                    for sh, ch in zip((0, 5, 10), target)
                )
            pal_bytes.extend(words(lv_colors))
        blobs["lvlpal"] = bytes(pal_bytes)
    elif "scene" in game and "topdown" in game["scene"]:
        import topdown_art
        td_cfg = game["scene"]["topdown"]
        rooms = td_cfg["rooms"]
        stage_lbl = td_cfg.get("stage_label", "ROOM")
        n_rm = len(rooms)
        # Replace BG1 tileset with 48 crisp 8x8 4bpp metatiles (12 16x16 tiles)
        route, ts_p = kit_input(root, art, "topdown_tiles")
        if route == "exact":
            bg_strip, theme_pals = topdown_art.pack_topdown_tiles(indexed_art.load(ts_p, topdown_art.TILES))
        elif route == "png":
            bg_strip, theme_pals = topdown_art.build_bg_tiles_nb3(ts_p)
        else:
            bg_strip = topdown_art.build_bg_tiles()
            theme_pals = topdown_art.build_bg_palettes()
        blobs["street"] = tiles(bg_strip)
        blobs["streetmap"] = words(np.zeros((32, 32), dtype="<u2"))
        # Dark calm backdrop on BG2 so BG1 room tiles pop cleanly
        blobs["sky"] = tiles(np.zeros((8, 8), dtype=np.uint8))
        blobs["skymap"] = words(np.zeros((32, 32), dtype="<u2"))
        # Replace OBJ sheet & palettes with original 16x16 topdown hero/enemies/boss/items
        route, sp_p = kit_input(root, art, "topdown_sprites")
        if route == "exact":
            td_obj, td_obj_pals = topdown_art.pack_topdown_sprites(indexed_art.load(sp_p, topdown_art.SPRITES))
        elif route == "png":
            td_obj, td_obj_pals = topdown_art.build_obj_sheet_and_palettes_nb3(sp_p)
        else:
            td_obj, td_obj_pals = topdown_art.build_obj_sheet_and_palettes()
        obj[:] = td_obj
        colors[128:256] = td_obj_pals
        # Build 3 themed BG palettes (CGRAM 0..127, placing room palette at BG pal 2 = 32..47)
        colors[32:48] = theme_pals[0]
        pal_bytes = bytearray()
        for tp in theme_pals:
            lv_colors = list(colors[:128])
            lv_colors[32:48] = tp
            pal_bytes.extend(words(lv_colors))
        blobs["lvlpal"] = bytes(pal_bytes)
        def _td_word(c, pal=0):
            attr = 0x2000 | (pal << 10)
            if c in PANEL_CHARS:
                return attr | (91 + PANEL_CHARS.index(c))
            if c == "-":
                return attr | 17
            if c == ".":
                return attr | 44
            return attr | 127
        blobs["lvlhud"] = words([
            _td_word(c, 1)
            for rm in rooms
            for c in rm["name"].center(9)[:9]
        ])
        dlgs = [rm["dialogue"] for rm in rooms] + [
            "SANCTUM GUARDIAN AWAKENS",
            "GAME OVER - START TO RETRY",
        ]
        blobs["lvldlg"] = words([
            _td_word(c, 1 if idx >= n_rm else 0)
            for idx, txt in enumerate(dlgs)
            for c in txt.center(28)[:28]
        ])
    elif "scene" in game and "kart" in game["scene"]:
        import kart_art
        import scene_kart
        kt_cfg = game["scene"]["kart"]
        tracks = kt_cfg["tracks"]
        stage_lbl = kt_cfg.get("stage_label", "CUP")
        n_tr = len(tracks)
        kt_blobs, nb3_sky_pals = scene_kart.compile_kart_assets(game, colors[:16], root=root)
        blobs.update(kt_blobs)
        # Keep placeholder street/streetmap tiny since Mode 7 owns 0x0000..0x3FFF
        blobs["street"] = bytes(32)
        blobs["streetmap"] = words(np.zeros((32, 32), dtype="<u2"))
        # Replace OBJ sheet & palettes with original 3-scale Mode 7 karts, items & props
        route, sp_p = kit_input(root, art, "kart_sprites")
        p_route, pyl_p = kit_input(root, art, "kart_pylons")
        if route == "exact" or p_route == "exact":
            # Exact sheets apply on their own; a PNG beside one still goes through its quantizer.
            sprites = (indexed_art.load(sp_p, kart_art.SPRITES) if route == "exact" else
                       kart_art.kart_sprites_indexed(sp_p, tracks=tracks) if route == "png" else None)
            pylons = (indexed_art.load(pyl_p, kart_art.PYLONS) if p_route == "exact" else
                      kart_art.kart_pylons_indexed(pyl_p) if (p_route == "png" and route is not None) else None)
            kt_obj, kt_obj_pals = kart_art.pack_kart_actors(sprites, pylons, tracks=tracks)
        elif route == "png":
            kt_obj, kt_obj_pals = kart_art.build_kart_actors_nb3(sp_p, tracks=tracks, pylons_path=pyl_p)
        else:
            kt_obj, kt_obj_pals = kart_art.build_kart_actors(tracks=tracks)
        obj[:] = kt_obj
        colors[128:256] = kt_obj_pals
        # Set initial title/track-0 BG palette (0..127)
        colors[:128] = kart_art.build_theme_cgram(tracks[0]["theme"], colors[:16], nb3_sky_pals)
        def _kt_word(c, pal=0):
            attr = 0x2000 | (pal << 10)
            if c == " ":
                return 0
            if c == "-":
                return attr | 45
            if c == ".":
                return attr | 46
            if ("A" <= c <= "Z") or ("0" <= c <= "9"):
                return attr | ord(c)
            return 0
        blobs["lvlhud"] = words([
            _kt_word(c, 0)
            for tr in tracks
            for c in tr["name"].ljust(11)[:11]
        ])
    elif "scene" in game and "fighter" in game["scene"]:
        import fighter_art
        ft_cfg = game["scene"]["fighter"]
        stages = ft_cfg["stages"]
        stage_lbl = ft_cfg.get("stage_label", "MATCH")
        n_st = len(stages)
        pal_bytes = bytearray()
        for idx, st in enumerate(stages):
            # NAME.pixels.json is packed exactly; NAME.png goes through the high-colour step.
            bg_p = indexed_art.backdrop_input(root, st.get("bg"))[1]
            fbg, fmap, fpal = fighter_art.compile_stage_bg(bg_p, colors[:16])
            blobs[f"fbg{idx}"] = fbg
            blobs[f"fmap{idx}"] = fmap
            pal_bytes.extend(words(fpal))
            if idx == 0:
                blobs["street"] = fbg
                blobs["streetmap"] = fmap + fmap
                colors[:128] = fpal
        blobs["lvlpal"] = bytes(pal_bytes)
        blobs["sky"] = tiles(np.zeros((8, 8), dtype=np.uint8))
        blobs["skymap"] = words(np.zeros((32, 32), dtype="<u2"))
        route, sp_p = kit_input(root, art, "fighter_sprites")
        if route == "exact":
            ft_obj, ft_obj_pals = fighter_art.pack_fighter_sprites(indexed_art.load(sp_p, fighter_art.SPRITES))
        else:
            ft_obj, ft_obj_pals = fighter_art.build_fighter_sheet_and_palettes(sp_p)
        obj[:] = ft_obj
        colors[128:256] = ft_obj_pals
        def _ft_word(c, pal=0):
            attr = 0x2000 | (pal << 10)
            if c == " ":
                return 0
            if c == "-":
                return attr | 45
            if c == ".":
                return attr | 46
            if ("A" <= c <= "Z") or ("0" <= c <= "9"):
                return attr | ord(c)
            return 0
        blobs["lvlhud"] = words([
            _ft_word(c, 2)
            for st in stages
            for c in st["opponent"][:8].rjust(8)
        ])
        dlgs = ["" for _ in stages] + [
            "K.O. - P1 WINS THE ROUND",
            "K.O. - RIVAL WINS ROUND",
            "DEFEATED - START TO RETRY",
        ]
        blobs["lvldlg"] = words([
            _ft_word(c, 1 if idx >= n_st else 0)
            for idx, txt in enumerate(dlgs)
            for c in txt.center(28)[:28]
        ])
    elif "scene" in game and "rpg" in game["scene"]:
        import scene_rpg
        rpg_blobs, rpg_bg_cgram, rpg_obj, rpg_obj_pals = scene_rpg.compile_rpg_assets(game, colors[:16], root)
        blobs.update(rpg_blobs)
        colors[:128] = rpg_bg_cgram
        obj[:] = rpg_obj
        colors[128:256] = rpg_obj_pals
    elif "scene" in game and "platformer" in game["scene"]:
        import platformer_art
        import scene_platformer
        pl_cfg = game["scene"]["platformer"]
        stages = pl_cfg["stages"]
        stage_lbl = pl_cfg.get("stage_label", "ZONE")
        n_st = len(stages)
        route, sky_p = kit_input(root, art, "sky")
        exact_sky = platformer_art.load_platformer_sky(sky_p) if route == "exact" else None
        if exact_sky is not None:
            sky_b, skymap_b, sky_pal = platformer_art.pack_platformer_sky(exact_sky)
        else:
            # A sky sheet sized for other kits keeps the old behaviour: the PNG if any, else the gradient.
            sky_png = root / (art["sky"] + ".png")
            sky_b, skymap_b, sky_pal = platformer_art.build_platformer_sky(
                sky_png if sky_png.is_file() else None, colors[:16])
        blobs["sky"] = sky_b
        blobs["skymap"] = skymap_b
        route, ts_p = kit_input(root, art, "platformer_tiles")
        if route == "exact":
            tile_b, tile_pal = platformer_art.pack_platformer_tiles(indexed_art.load(ts_p, platformer_art.TILES))
        else:
            tile_b, tile_pal = platformer_art.build_platformer_tiles(ts_p)
        blobs["street"] = tile_b
        base_colors = list(colors[:128])
        base_colors[16:32] = sky_pal
        base_colors[32:48] = tile_pal
        colors[:128] = base_colors
        pal_bytes = bytearray()
        for idx, st in enumerate(stages):
            _, pmap = scene_platformer.compile_stage_tilemap_32(st["grid"])
            blobs[f"pmap{idx}"] = pmap
            if idx == 0:
                blobs["streetmap"] = pmap
            lv_c = list(base_colors)
            if "tint" in st:
                mix = st["tint"]["percent"]
                target = bytes.fromhex(st["tint"]["rgb"])
                for ci in range(16, 48):
                    if ci % 16 == 0:
                        continue
                    lv_c[ci] = sum(
                        ((((lv_c[ci] >> sh) & 31) * (100 - mix) + (ch >> 3) * mix + 50) // 100) << sh
                        for sh, ch in zip((0, 5, 10), target)
                    )
            pal_bytes.extend(words(lv_c))
        blobs["lvlpal"] = bytes(pal_bytes)
        route, sp_p = kit_input(root, art, "platformer_sprites")
        if route == "exact":
            pl_obj, pl_obj_pals = platformer_art.pack_platformer_sprites(indexed_art.load(sp_p, platformer_art.SPRITES))
        else:
            pl_obj, pl_obj_pals = platformer_art.build_platformer_sprites(sp_p)
        obj[:] = pl_obj
        colors[128:256] = pl_obj_pals
        def _pl_word(c, pal=0):
            attr = 0x2000 | (pal << 10)
            if c == " ":
                return 0
            if c == "-":
                return attr | 45
            if c == ".":
                return attr | 46
            if ("A" <= c <= "Z") or ("0" <= c <= "9"):
                return attr | ord(c)
            return 0
        blobs["lvlhud"] = words([
            _pl_word(c, 1)
            for st in stages
            for c in st["name"].ljust(11)[:11]
        ])
        dlgs = [st["dialogue"] for st in stages]
        blobs["lvldlg"] = words([
            _pl_word(c, 0)
            for txt in dlgs
            for c in txt.center(28)[:28]
        ])
    elif "scene" in game:
        import scene_world
        objects = Sheet(root / (art["objects"] + ".pixels.json"))
        frames_map = (
            scene_world.describe(game)["frames"]
            if scene_world.has_world(game)
            else scene.describe(game)["frames"]
        )
        for name, slot in frames_map.items():
            data = objects.frames.get(name)
            if data is None or data.shape != (32, 32) or not data.any():
                raise ValueError(f"$.art.objects: expected visible 32x32 frame {name}")
            put(slot, data)
        colors[161:176] = palette([bytes.fromhex(c) for c in objects.palette])
        if "enemy" in game.get("palettes", {}):
            colors[177:192] = palette([bytes.fromhex(c) for c in game["palettes"]["enemy"]])
        if scene_world.has_world(game):
            levels = scene_world.resolve_levels(game)
            hud_framed = bool(game.get("scene", {}).get("hud_frame"))
            def _hud_word(c, pal=0):
                attr = 0x2000 | (pal << 10)
                if hud_framed:
                    if c in PANEL_CHARS:
                        return attr | (91 + PANEL_CHARS.index(c))
                    if c == "-":
                        return attr | 17
                    if c == ".":
                        return attr | 44
                    return attr | 127
                return 0 if c == " " else ord(c) | attr
            if hud_framed:
                # 22 words (44 bytes) per level: 11 for Row 1 stage name (gold) + 11 for Row 2 DEPTH X-N (silver)
                n_lvls = len(levels)
                blobs["lvlhud"] = words([
                    w
                    for idx, lv in enumerate(levels, 1)
                    for w in (
                        [_hud_word(c, 1) for c in lv["name"].ljust(11)[:11]]
                        + [_hud_word(c, 0) for c in f"DEPTH {idx}-{n_lvls}".ljust(11)[:11]]
                    )
                ])
                blobs["lvldlg"] = words([
                    _hud_word(c, 0)
                    for lv in levels
                    for c in lv["dialogue"].center(28)[:28]
                ])
            else:
                blobs["lvlhud"] = words([
                    _hud_word(c, 0)
                    for lv in levels
                    for c in lv["name"].ljust(12)[:12]
                ])
                blobs["lvldlg"] = words([
                    _hud_word(c, 1)
                    for lv in levels
                    for c in lv["dialogue"].ljust(28)[:28]
                ])
            pal_bytes = bytearray()
            for lv in levels:
                lv_colors = list(colors[:128])
                tint = lv.get("tint")
                if tint and tint.get("percent", 0) > 0:
                    mix = tint["percent"]
                    target = bytes.fromhex(tint["rgb"])
                    # Keep HUD palettes (0..31) crisp; tint sky/reef/seabed (32..127).
                    for ci in range(32, 128):
                        if ci % 16 == 0:
                            continue
                        lv_colors[ci] = sum(
                            ((((lv_colors[ci] >> sh) & 31) * (100 - mix) + (ch >> 3) * mix + 50) // 100) << sh
                            for sh, ch in zip((0, 5, 10), target)
                        )
                pal_bytes.extend(words(lv_colors))
            blobs["lvlpal"] = bytes(pal_bytes)
    elif "circuit" in game:
        lamp = Sheet(root / (art["lamps"] + ".pixels.json"))
        for i, name in enumerate(("off", "on")):
            data = lamp.frames.get(name)
            if data is None or data.shape != (32, 32):
                raise ValueError(f"$.art.lamps: expected 32x32 frame {name}")
            put(26 + i, data)
        colors[161:176] = palette([bytes.fromhex(c) for c in lamp.palette])
        # Transparency must stay distinct from opaque SNES black.
        native = np.array([-1, *colors[161:176]], dtype=np.int32)
        if np.array_equal(native[lamp.frames["off"]], native[lamp.frames["on"]]):
            raise ValueError("$.art.lamps: on and off must look different in BGR555")
        colors[177:192] = palette([
            [min(255, v + 52) for v in bytes.fromhex(c)] for c in lamp.palette
        ])
    elif cast:
        # The descent now uses the shared pose cache. Slot 11 holds two
        # guard head rows and two vehicle roof rows. Slot 24 holds the cheer.
        convoy = game.get("patrol", {}).get("convoy")
        if convoy:
            rides = convoy["rides"]
            def ride_image(model):
                if model == "traction":
                    return transport(40, 0.625)
                return frame("pageant", model + "1", 64, 40, 0.625)
            cars = group([ride_image(r["model"]) for r in rides], 10)
            car = cars[0]
        else:
            cars = [group([transport(40, 0.625)], 10)[0]]
            car = cars[0]
        if "vehicle" in game and (not convoy or rides[0]["model"] == "traction"):
            # Open cab. Replace the original roof, luggage and baked driver
            # with a windscreen, seat backs and a continuous chrome sill.
            car[:19] = 0
            car[19:21, :44] = 0
            car[14:21, 10:13] = car[15:21, 26:29] = 14
            car[14:21, 10] = car[15:21, 26] = 6
            for row in range(11, 21):
                x = 39 + (row - 11) // 2
                car[row, x : x + 2] = (3, 14)
            car[21, 9:44] = 4
            car[22, 9:44] = 14
        if convoy:
            blobs["rides"] = b"".join(tiles(c[8:, x:x + 32]) for c in cars for x in (0, 32))
        poses = ["base", "aim0"]
        if "patrol" in game:
            poses.extend(("eat0", "nap0", "alert", "eat1", "nap1"))
        soldiers = [frame(art["guard"], k, 32, 40, 0.65) for k in poses]
        if squad:
            soldiers.extend(frame(squad["idle"], f"gags{i}", 32, 40, 0.65) for i in range(4, 8))
            soldiers.extend(frame(squad["march"], f"march{i}", 32, 40, 0.68) for i in (0, 4, 8, 12))
        if specials:
            soldiers.extend(frame(specials["officer"], i, 32, 40, 0.65) for i in (0, 1))
            soldiers.append(frame(specials["thrower"], 0, 32, 40, 0.65))
            soldiers.extend(frame(specials["items"], i, 8, 8, 0.5) for i in (2, 0))
        guards = group(soldiers, 14)
        if specials:
            # Slots 1, 2 and 14 hold bodies. The fourth strip of slot 15
            # holds the two 8x8 item cels at tile numbers 252 and 253.
            extra = guards[-5:]
            if any(not cel.any() for cel in extra):
                raise ValueError("$.patrol.specials: empty cel in native palette")
            for slot, cel in zip((1, 2, 14), extra):
                put(slot, cel[8:])
            icons = np.hstack((extra[3], extra[4], np.zeros((8, 16), dtype=np.uint8)))
            put(15, np.vstack([cel[:8] for cel in extra[:3]] + [icons]))
        if squad:
            # Two rows of four poses. Reserve one slot per set for head strips.
            for slot, offset in ((3, 7), (16, 11)):
                cells = guards[offset:offset + 4]
                put(slot, np.vstack([g[:8] for g in cells]))
                for index, g in enumerate(cells):
                    put(slot + index + 1, g[8:])
        if "patrol" in game:
            # Cache the last stride and jumps. Slot 8 starts at tile 128.
            # The open cab also leaves two unused rows at the end of slot 11.
            put(8, np.vstack([g[:8] for g in guards[2:6]]))
            for slot, g in zip((10, 22, 23, 9, 21), guards[2:]):
                put(slot, g[8:])
            put(11, np.vstack((guards[0][:8], guards[1][:8], guards[6][:8], car[:8, 32:])))
        else:
            put(11, np.vstack((guards[0][:8], guards[1][:8], car[:8, :32], car[:8, 32:])))
        if hoist:
            hoist_tiles(obj)
        put(26, car[8:])
        for j, g in enumerate(guards[:2]):
            put(30 + j, g[8:])
        try:
            kneel, cheer = group(
                [
                    frame(art["civilian"], i, 32, 32, 0.65)
                    for i in (0, cast["cheer_frame"])
                ],
                11,
            )
        except (KeyError, IndexError, ValueError) as exc:
            raise ValueError(
                "$.animation.cast.cheer_frame: invalid civilian pose"
            ) from exc
        if np.array_equal(kneel, cheer):
            raise ValueError(
                "$.animation.cast.cheer_frame: expected a different civilian pose"
            )
        if couriers:
            # Cell zero restores the street. Keep the same OBJ palette
            # throughout the encounter, including both walking directions.
            ramp = [bytes((v >> s & 31) * 255 // 31 for s in (0, 5, 10)).hex()
                    for v in colors[177:192]]
            poses = [kneel]
            for name in ["salute0"] + [f"civilian{i}" for i in range(0, 16, 2)]:
                cel = frame(squad["march"], name, 32, 32, 0.61)
                poses.append(map_pose(cel, ramp))
            blobs["runner"] = b"".join(tiles(v) for v in poses)
        put(28, kneel)
        put(24, cheer)
    else:
        put(26, group([transport(32, 0.5)], 10)[0])
        for j, data in enumerate(group([frame(art["civilian"], 0)], 11)):
            put(28 + j, data)
        for j, data in enumerate(
            group([frame(art["guard"], k) for k in ("base", "aim0")], 14)
        ):
            put(30 + j, data)
    # Slot 29 holds the engine's 8x8 icon set (tiles 452..455 and 468..471),
    # drawn in OBJ palettes 4 and 5, colours 1..4. Only games that draw those
    # icons get them: the scene runtime, and the shmup and rungun kits (HUD
    # hearts, rungun sparks), whose packs leave OBJ palettes 4 and 5 free.
    # Every other kit writes all 15 colours of its own OBJ palettes 4 and 5
    # and has no use for the icons, so they would only clobber its art.
    icons = draws_icons(game)
    if icons:
        colors[208:213] = [0, 0x1042, 0x4A52, 0x2D69, 0x2D69]
        colors[192:197] = [0, 0x1842, 0x7FFF, 0x137F, 0x10BF]
    road = game.get("patrol", {})
    convoy = road.get("convoy")
    if "barriers" in road or convoy:
        # Precompose the occlusion in the existing guard palette. Two 64x32
        # bases share one 32x32 cell containing the two 32x16 top sections.
        # This saves four sprite strips on every line through the bags.
        ramp = [bytes(((v >> s & 31) * 255 // 31 for s in (0, 5, 10))).hex()
                for v in colors[225:240]]
        bags = map_pose(frame(road.get("barriers", {"atlas": "props"})["atlas"], 7, 64, 32, 0.625), ramp)
        bases, tops = [], []
        for pose in ("aim0", "aim1"):
            guard = map_pose(frame(art["guard"], pose, 32, 40, 0.65), ramp)
            base = bags.copy()
            base[:24, 32:] = np.where(bags[:24, 32:], bags[:24, 32:], guard[16:])
            bases.append(tiles(base))
            tops.append(tiles(guard[:16]))
        if bases[0] == bases[1] and tops[0] == tops[1]:
            raise ValueError("$.patrol.barriers: expected distinct poses")
        blobs["wall"] = b"".join(bases + tops)
        if any(p["idle"] == "argue" for p in road["posts"]):
            # Keep the guard palette stable. Left and right halves share
            # a 64-pixel row in each body bank. Head strips are separate.
            poses = [map_pose(frame(squad["idle"], f"gags{i}", 32, 40, 0.65), ramp)
                     for i in range(4)]
            if any(not p.any() for p in poses) or len({p.tobytes() for p in poses}) != 4:
                raise ValueError("$.patrol.animation.idle: need four distinct argument poses")
            blobs["debate"] = (tiles(np.hstack(poses[:2])[8:]) + tiles(np.hstack(poses[2:])[8:])
                               + b"".join(tiles(p[:8]) for p in poses))
    if "sidecar" in road or "spread" in road or convoy:
        images = []
        if "sidecar" in road or convoy:
            images.extend(frame(road.get("sidecar", {"atlas":"sidecar"})["atlas"], key, 64, 40, 0.625)
                          for key in ("base", "drive1", "fire", "wreck"))
        if convoy:
            images.extend(frame(convoy["atlas"], key, 64, 40, 0.5)
                          for key in ("base", "drive1", "base", "wreck"))
        if "spread" in road:
            images.append(frame(road["spread"]["items"], 0, 8, 8, 0.5))
        # Palette 5 retains the first four HUD colors. Store the new
        # entries at 5..15 and preserve transparency at index zero.
        cells, pal = indexed(images, 11)
        colors[213:224] = pal[1:12]
        for cell in cells:
            if not cell.any():
                raise ValueError("$.patrol: empty sidecar or reward cel")
            cell[cell > 0] += 4
        if "spread" in road:
            obj[120:128, 112:120] = cells.pop()
        if "sidecar" in road or convoy:
            if traffic_layer == "bg2":
                cells = traffic_art(images[:len(cells)], colors, blobs)
            if len({cell.tobytes() for cell in cells[:4]}) != 4:
                raise ValueError("$.patrol.sidecar: expected four distinct frames")
            # Each pose has four 256-byte body rows and two 128-byte
            # head strips. The street restores the smoke cels from ct_actors.
            blobs["bike"] = b"".join(tiles(cell[8:]) + tiles(cell[:8]) for cell in cells)
    kit_slot29 = obj[224:240, 32:64].copy()
    for i, rows in enumerate(
        (
            [
                "11111111",
                "12222221",
                "13222231",
                "12322321",
                "12233221",
                "12222221",
                "11111111",
            ],
            [
                "00111100",
                "01333310",
                "13333331",
                "13333331",
                "13333331",
                "13333331",
                "01333310",
                "00111100",
            ],
            [
                "00011000",
                "00133100",
                "01133110",
                "13333331",
                "13333331",
                "01133110",
                "00133100",
                "00011000",
            ],
            [
                "00111000",
                "00133100",
                "00133310",
                "00133331",
                "00133310",
                "00133100",
                "00111000",
            ],
        )
    ):
        for y, row in enumerate(rows):
            obj[224 + y, 32 + i * 8 : 40 + i * 8] = list(map(int, row))
    for i, rows in enumerate(
        (
            [
                "01100110",
                "14411441",
                "14444441",
                "14444441",
                "01444410",
                "00144100",
                "00011000",
            ],
            ["00000000", "00000000", "01111110", "13333331", "01111110"],
            [
                "00111100",
                "01422410",
                "14233241",
                "12333321",
                "14233241",
                "01422410",
                "00111100",
            ],
            [
                "00011000",
                "00133100",
                "10133101",
                "01333310",
                "13333331",
                "00133100",
                "01011010",
            ],
        )
    ):
        for y, row in enumerate(rows):
            obj[232 + y, 32 + i * 8 : 40 + i * 8] = list(map(int, row))
    if not icons:
        obj[224:240, 32:64] = kit_slot29  # a kit without the icons keeps its own pixels there
    if "scene" in game and "weapon" in art:
        wpn = keyed_prop(image(art["weapon"]))
        wb = wpn.getbbox()
        if not wb:
            raise ValueError("$.art.weapon: empty weapon image")
        wpn = wpn.crop(wb).resize((24, 8), Image.Resampling.LANCZOS)
        ramp2 = [
            bytes(((v >> s & 31) * 255 // 31 for s in (0, 5, 10))).hex()
            for v in colors[161:176]
        ]
        obj[232:240, 40:64] = map_pose(wpn, ramp2)
    if "spread" in road:
        # At unit spacing the last five copies overlap. Flatten in reverse
        # sprite order so lower OAM indices retain priority. Tile 255 is
        # adjacent to the reward, outside the sidecar and barrier swaps.
        icon = obj[232:240, 40:48]
        if icon[:2].any() or icon[6:].any():
            raise ValueError("$.patrol.spread: packed row exceeds one tile")
        combined = obj[120:128, 120:128]
        for y in reversed(range(5)):
            np.copyto(combined[y:y + 4], icon[2:6], where=icon[2:6] != 0)
    if combat_overhaul:
        # Dedicated 8x8 OAM icons in spare bottom rows of Slot 29 (tiles 484..487, 500):
        # 484=Bayonet slash arc, 485=Muzzle flash, 486=Aim-Lock crosshair,
        # 487=Armor-break/Shield badge, 500=Arcing Mortar/Artillery shell.
        for idx, (row_y, col_x, rows) in enumerate((
            (240, 32, [
                "00000120",
                "00001232",
                "00012332",
                "00123210",
                "01232100",
                "12321000",
                "12210000",
                "01100000",
            ]),
            (240, 40, [
                "00100100",
                "01311210",
                "13222321",
                "01222221",
                "01222221",
                "13222321",
                "01311210",
                "00100100",
            ]),
            (240, 48, [
                "00011000",
                "01122110",
                "01200210",
                "12033021",
                "12033021",
                "01200210",
                "01122110",
                "00011000",
            ]),
            (240, 56, [
                "01111110",
                "13322331",
                "13211231",
                "13331331",
                "13313331",
                "01333310",
                "00133100",
                "00011000",
            ]),
            (248, 32, [
                "00111100",
                "01433410",
                "14322341",
                "14333441",
                "14434441",
                "01444410",
                "00144100",
                "00011000",
            ]),
        )):
            for yy, rstr in enumerate(rows):
                obj[row_y + yy, col_x : col_x + 8] = list(map(int, rstr))
    if "circuit" in game:
        # A gold pad on a dark plinth marks the foot position.
        for y, row in enumerate(("11111111", "13333331", "01111110", "00111100",
                                 "00011000", "00000000", "00000000", "00000000")):
            obj[232 + y, 32:40] = list(map(int, row))
        # A dim line or bright lozenge under a lamp indicates each linked pad.
        for i, rows in enumerate((
            ["00000000", "00000000", "00000000", "00111100",
             "00111100", "00000000", "00000000", "00000000"],
            ["00000000", "00011000", "00133100", "01322310",
             "01322310", "00133100", "00011000", "00000000"],
        )):
            for y, row in enumerate(rows):
                obj[224 + y, 32 + i * 8 : 40 + i * 8] = list(map(int, row))
    if "finale" in game:
        f = game["finale"]
        ims = []
        for i, name in enumerate(f["poses"]):
            try:
                im = frame(f["atlas"], name, 96, 64, 0.5)
                if im.getchannel("A").getextrema()[1] < 110:
                    raise ValueError("empty pose")
                ims.append(im)
            except (OSError, KeyError, TypeError, ValueError, IndexError) as exc:
                raise ValueError(
                    f"$.finale.poses[{i}]: invalid {f['atlas']}.{name}"
                ) from exc
        component = f.get("component")
        if component:
            # Same upper-left 32px cell, with or without the attachment.
            # Keep the exposed band between 32 and 52 pixels above the base.
            try:
                plate = frame(component["atlas"], component["frame"], 32, 20)
            except (OSError, KeyError, TypeError, ValueError, IndexError) as exc:
                raise ValueError("$.finale.component: invalid attachment frame") from exc
            if plate.getchannel("A").getextrema()[1] < 110:
                raise ValueError("$.finale.component: empty attachment")
            ims.append(plate)
        poses, pal = indexed(ims)
        attached = []
        if component:
            part_pixels = poses.pop()
            for pose in poses[:3]:
                cell = pose[:32, :32].copy()
                np.copyto(cell[12:], part_pixels, where=part_pixels != 0)
                if np.array_equal(cell, pose[:32, :32]):
                    raise ValueError("$.finale.component: attachment is indistinguishable")
                attached.append(cell)
        # Restore the exact street cells before the results permit a restart.
        slots = (24, 26, 27, 28, 30, 31)
        original = [
            obj[n // 4 * 32 : n // 4 * 32 + 32, n % 4 * 32 : n % 4 * 32 + 32]
            for n in slots
        ]
        cells = [
            p[y : y + 32, x : x + 32]
            for p in poses
            for y in (0, 32)
            for x in (0, 32, 64)
        ]
        blobs["machine"] = b"".join(tiles(cell) for cell in cells + original + attached)
        blobs["machinepal"] = words(pal)
        # Two HUD rows replace the street prompts and vehicle gauges.
        lines = [
            f["name"],
            ("STAY LOW" if convoy["finale"] == "dirigible" else "GET READY") if convoy else "JUMP BRUSH",
            "STAY LOW" if convoy and convoy["finale"] == "dirigible" else "JUMP NOW",
            "STALL X2",
            "REVERSE",
            "WATCH DROP",
            "ALL CLEAR",
            "START RETRY",
        ]
        if component:
            lines.extend(["UP Y ARMOR", "ARMOR HIT", "STUN X2"])
        if f.get("attack") == "surge":
            lines[4] = "PUMP RESET"
        if f.get("attack") == "sequence":
            # Vulnerable damage depends on the hull, phase and ammunition.
            # Each sequence action supplies its own windup, freeing GET READY.
            lines[1], lines[3], lines[10] = "VENTING", "OPEN FIRE", "STUNNED"
            lines.extend(["DUCK BURST", "JUMP WAVE", "BACK UP", "JUMP RAM", "MARKED DROP", "DROP TROOPER"])
        elif f.get("attack") == "charge":
            lines.extend(["HOLD DOWN", "JUMP LOW", "2ND CHARGE", "BRAKE X2", "MARKED DROP", "JUMP BRUSH"])
            if convoy["finale"] == "engine":
                lines[16] = "JUMP TRAIN"
        elif "attack" in f:
            lines.extend(["DUCK BURST", "JUMP JETS", "VENT X2", "RISING TIDE", "DROP TROOPER", "CLIMBING"])
        blobs["warnings"] = words(
            [
                0 if c == " " else ord(c) | 0x2400
                for line in lines
                for c in line.ljust(12)
            ]
        )
        blobs["life"] = words(
            [
                v
                for n in range(f["hp"] + 1)
                for v in [
                    42 | 0x2400 if i * f["hp"] < n * 14 else ord(".") | 0x2000
                    for i in range(14)
                ]
                + [0, 0]
            ]
        )
    if "title_banner" in art:
        import marquee
        route, banner_path = indexed_art.backdrop_input(root, art["title_banner"])
        if route is None:
            raise ValueError(f"$.art.title_banner: no {art['title_banner']}.pixels.json "
                             f"or {art['title_banner']}.png in {root}")
        b = marquee.banner(banner_path)
        if game.get("scene", {}).get("hud_frame"):
            # Preserve our 3-tone metallic BG3 HUD palettes (0..15) on the title menu plaque!
            bpal = np.frombuffer(b["bannerpal"], dtype="<u2").copy()
            bpal[:16] = colors[:16]
            choices = ui_art.title_items(game)
            if choices is not None:
                bpal[:16] = ui_art.title_palette(choices, bpal[:16])
            b["bannerpal"] = words(bpal)
        blobs.update(b)
    blobs["actors"] = tiles(obj)
    blobs["colors"] = words(colors)
    blobs["tone"] = chime()
    if "score" in game:
        blobs.update(music_bank(game["score"]))
    if "scene" in game and ("shmup" in game["scene"] or "rungun" in game["scene"] or "topdown" in game["scene"] or "kart" in game["scene"] or "fighter" in game["scene"] or "platformer" in game["scene"] or "rpg" in game["scene"]):
        blobs.update(arcade_sfx_bank())
    bounds = sorted(VRAM.values()) + [0x8000]
    for label, start in VRAM.items():
        end = bounds[bounds.index(start) + 1]
        if len(blobs[label]) > 2 * (end - start):
            raise ValueError(f"VRAM overflow in {label}")
    return blobs
