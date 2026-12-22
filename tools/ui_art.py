"""A kit game's own menu chrome: frame tiles, font and title/clear layouts.

Every kit game with `scene.hud_frame` draws its HUD, title menu and clear
screen on BG3 from one 2bpp sheet of 128 tiles (art._ornate_hud_sheet). The
sheet's built-in tiles come from `scene.hud_style`. Two optional inputs
replace them:

* `art.ui_frame`: the frame pieces (FRAME below), 8x8 tiles at fixed tile
  numbers, plus the four BG3 palettes the whole HUD uses.
* `art.ui_font`: the letters, digits, '-' and '.' (FONT below), stored at
  their ASCII codes, because kits and the art tool write ASCII codes into BG3.
  The opaque panel letters (tiles 91..126) are rebuilt from this font on the
  `fill` tile.

Both are exact `.pixels.json` sheets (index 0 transparent, 1..3 the three
colours of the palette the map cell picks), or PNGs: a PNG's brightness picks
the tone (dark 1, mid 2, bright 3; transparent or magenta 0) and the colours
stay the hud_style's. `./cetras art quantize` writes the sheet a PNG gives.

`scene.menu` lays out the title menu and the clear screen (see `title_layout`
and `clear_layout`). Leaving it out keeps the layout every kit had.
"""
import numpy as np
from PIL import Image

import indexed_art
from indexed_art import Indexed, Layout, Role

# BG3 2bpp palettes 0..3 (CGRAM 0..15). Colour 0 of each is transparent; colour
# 0 of palette 0 is also the screen's backdrop (`backdrop` palette, optional).
PALETTES = ("text", "accent", "highlight", "recess")

# Frame role -> (tile number in the BG3 sheet, palette it is usually drawn in).
FRAME_TILES = {
    "corner": (1, "accent"),         # HUD bar corner, drawn as top-left; flipped for the others
    "beam": (2, "accent"),           # HUD bar top edge; V-flipped for the bottom edge
    "pillar": (3, "accent"),         # HUD bar side and cell divider; H-flipped on the right
    "joint": (4, "accent"),          # where a divider meets the top edge; V-flipped at the bottom
    "ribbon": (5, "text"),           # top and bottom edge of the prompt bar; V-flipped at the bottom
    "socket": (10, "recess"),        # empty heart socket behind the sprite hearts
    "pip_socket": (14, "recess"),    # goal pip socket
    "jewel": (15, "highlight"),      # corner jewel inside menu boxes and bars
    "dash": (17, "text"),            # '-' on a panel line
    "cell_empty": (18, "recess"),    # gauge cell, empty
    "cell_lit": (19, "highlight"),   # gauge cell, lit
    "plaque_corner": (41, "accent"), # menu box corner, drawn as top-left
    "plaque_edge": (42, "accent"),   # menu box top edge; V-flipped for the bottom
    "plaque_side": (43, "accent"),   # menu box left side; H-flipped for the right
    "bullet": (44, "accent"),        # '.' on a panel line, and ornaments
    "fill": (127, "text"),           # the panel background (a space on a panel line)
}
_FRAME_GRID = (
    ("corner", "beam", "pillar", "joint", "ribbon", "jewel", "dash", "bullet"),
    ("plaque_corner", "plaque_edge", "plaque_side", "fill", "cell_empty", "cell_lit", "socket", "pip_socket"),
)
FRAME = Layout("ui_frame", 8, 8, 8, 2, tuple(
    Role(name, r, c, 8, 8, FRAME_TILES[name][1]) for r, row in enumerate(_FRAME_GRID)
    for c, name in enumerate(row)), max_index=3, extra_palettes=("backdrop",),
    note="2bpp: index 0 is transparent, 1..3 are the three colours of the palette the map "
         "cell uses. The palettes text, accent, highlight and recess are BG3 palettes 0..3 for "
         "the whole HUD; only their first three colours are used. `backdrop` (optional) sets "
         "the screen's backdrop colour from its first colour.")

FONT_CHARS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-."


def _font_role(ch):
    return ch.lower() if ch.isalpha() else ("d" + ch if ch.isdigit() else {"-": "dash", ".": "dot"}[ch])


FONT_ROLE_CHAR = {_font_role(ch): ch for ch in FONT_CHARS}
FONT = Layout("ui_font", 8, 8, 13, 3, tuple(
    Role(_font_role(ch), i // 13, i % 13, 8, 8, "text") for i, ch in enumerate(FONT_CHARS)),
    max_index=3,
    note="One 8x8 glyph per character, A-Z, 0-9, '-' and '.', in that order, 13 to a row. "
         "Index 1 is the shadow or outline, 2 and 3 the letter's tones. The map picks the "
         "palette, so the sheet's own palette is used only for previews.")


def _png_tones(path, layout):
    """A PNG drawn on `layout`'s grid (or an integer multiple of it) as tones 0..3."""
    with Image.open(path) as im:
        rgba = np.asarray(im.convert("RGBA")).astype(int)
    w, h = layout.size
    ph, pw = rgba.shape[:2]
    if pw % w or ph % h or pw // w != ph // h:
        raise ValueError(f"{path.name}: {layout.key} is {w}x{h} (or a whole multiple of it); "
                         f"this image is {pw}x{ph}")
    scale = pw // w
    rgba = rgba[::scale, ::scale]
    r, g, b, a = rgba[..., 0], rgba[..., 1], rgba[..., 2], rgba[..., 3]
    clear = (a < 128) | ((r > 200) & (g < 60) & (b > 200))
    lum = (r * 3 + g * 6 + b) // 10
    tones = np.where(lum < 85, 1, np.where(lum < 170, 2, 3)).astype(np.uint8)
    tones[clear] = 0
    return tones


def _style_palettes(style):
    """The hud_style's four BG3 palettes as 15-colour RGB lists (colours 1..3, then black)."""
    import hud_themes
    words = hud_themes.hud_palette16(style)
    rgb = lambda wd: tuple(((wd >> sh) & 31) * 255 // 31 for sh in (0, 5, 10))
    return {name: [rgb(w) for w in words[i * 4 + 1 : i * 4 + 4]] + [(0, 0, 0)] * 12
            for i, name in enumerate(PALETTES)}


def indexed_from_png(path, layout, style="classic"):
    """The PNG route: cut the grid into roles; colours stay the hud_style's."""
    from pathlib import Path
    grid = _png_tones(Path(path), layout)
    frames = {}
    for role in layout.roles:
        x, y = layout.where(role)
        cell = grid[y : y + role.h, x : x + role.w]
        if cell.any():
            frames[role.name] = cell.copy()
    pals = _style_palettes(style)
    return Indexed(frames, {g: pals[g] for g in layout.groups()})


def load(root, game):
    """(frame, font) Indexed sheets for `art.ui_frame` / `art.ui_font`, each None when absent."""
    art = game.get("art", {})
    scene = game.get("scene", {})
    style = scene.get("hud_style", "classic")
    out = []
    for key, layout in (("ui_frame", FRAME), ("ui_font", FONT)):
        route, path = indexed_art.kit_input(root, art, key)
        if route is not None and not scene.get("hud_frame"):
            raise ValueError(f"art.{key} styles the framed HUD; it needs scene.hud_frame: true")
        if route == "exact":
            out.append(indexed_art.load(path, layout))
        elif route == "png":
            out.append(indexed_from_png(path, layout, style))
        else:
            out.append(None)
    return tuple(out)


def apply(glyph, frame=None, font=None):
    """Draw the sheets into the BG3 tile sheet (`glyph(n)` is tile n's 8x8 view)."""
    if font is not None:
        for role, data in font.frames.items():
            glyph(ord(FONT_ROLE_CHAR[role]))[:] = data
    if frame is not None:
        for role, data in frame.frames.items():
            glyph(FRAME_TILES[role][0])[:] = data
    if font is not None or (frame is not None and "fill" in frame.frames):
        # Opaque panel letters: the font's tones 2 and 3 over the fill tile.
        fill = glyph(127).copy()
        for n, ch in enumerate("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789", 91):
            src = glyph(ord(ch))
            dst = glyph(n)
            dst[:] = fill
            dst[src >= 2] = src[src >= 2]
        if frame is None or "dash" not in frame.frames:
            src = glyph(ord("-"))
            dst = glyph(17)
            dst[:] = fill
            dst[src >= 2] = src[src >= 2]


def palette16(base, frame):
    """BG3 palettes 0..3 (16 BGR555 words): `base` (the hud_style's) with the frame sheet's
    named palettes put in. Only palettes the sheet names change."""
    if frame is None:
        return list(base)
    word = lambda c: ((c[2] >> 3) << 10) | ((c[1] >> 3) << 5) | (c[0] >> 3)
    out = list(base)
    for i, name in enumerate(PALETTES):
        if name in frame.named:
            out[i * 4 + 1 : i * 4 + 4] = [word(c) for c in frame.palettes[name][:3]]
    if "backdrop" in frame.named:
        out[0] = word(frame.palettes["backdrop"][0])
    return out


# ---------------------------------------------------------------------------
# Layouts (scene.menu)
# ---------------------------------------------------------------------------

TITLE_DEFAULTS = dict(layout="panel", position="bottom", width=28, height=12, align="centre",
                      start_bar=False)
CLEAR_LAYOUTS = ("panel", "full", "minimal")
SCREEN_ROWS = 28
RESULT_ROWS = range(7, 12)  # kits swap these clear-screen rows between grade A and S


def menu(game):
    """scene.menu with defaults filled in; None for a part left out."""
    scene = game.get("scene", {})
    m = scene.get("menu") or {}
    if m and not scene.get("hud_frame"):
        raise ValueError("scene.menu lays out the framed menus; it needs scene.hud_frame: true")
    title = dict(TITLE_DEFAULTS, **m["title"]) if "title" in m else None
    if title and "items" in title:
        title = _item_box(title, m["title"], scene)
    clear = dict(dict(layout="panel"), **m["clear"]) if "clear" in m else None
    return title, clear


ITEM_ACTIONS = {"start": 1, "coop": 2, "continue": 3}  # CT_TITLE_* in core/include/cetras/title.h
ITEM_LABELS = {"start": "1 PLAYER", "coop": "2 PLAYERS", "continue": "CONTINUE"}
CURSORS = {"jewel": (15, 2), "bullet": (44, 1)}  # frame piece -> (tile, palette)
CURSOR_TILE = 31  # the cursor piece with its panel fill cut away, for a frameless menu
BANNER_ROWS = 14


def _item_box(cfg, given, scene):
    """Defaults for a menu of choices: no box, sized to its words, in the middle of the
    rows below the banner."""
    where = "scene.menu.title"
    for key in ("lines", "prompt", "start_bar", "align"):
        if key in given:
            raise ValueError(f"{where}: items replaces {key}; give one or the other")
    for kit, spec in scene.items():
        if isinstance(spec, dict) and "title_lines" in spec:
            raise ValueError(f"{where}: items replaces scene.{kit}.title_lines; give one or the other")
    items = [dict(i, label=i.get("label", ITEM_LABELS[i["action"]])) for i in cfg["items"]]
    actions = [i["action"] for i in items]
    if len(set(actions)) != len(actions):
        raise ValueError(f"{where}.items: each action may appear once")
    if "start" not in actions:
        raise ValueError(f"{where}.items: one item must have the action start")
    if "continue" in actions and not scene.get("saves"):
        raise ValueError(f"{where}.items: continue needs scene.saves: true")
    cfg = dict(cfg, items=items, layout=given.get("layout", "frameless"))
    framed = cfg["layout"] == "panel"
    tall = cfg.get("letters", "small") != "small"
    if tall and framed:
        raise ValueError(f"{where}: tall letters need the frameless layout")
    # The cursor and a space; a sprite cursor stands outside the words.
    w = max(len(i["label"]) for i in items) + cursor_columns(cfg) + (cfg.get("letters") == "italic")
    h = 2 * len(items) - (0 if tall else 1)
    cfg["width"] = given.get("width", w + (4 if framed else 0))
    cfg["height"] = given.get("height", h + (4 if framed else 0))
    room, rows = (cfg["width"] - 2, cfg["height"] - 2) if framed else (cfg["width"], cfg["height"])
    if w > room or h > rows:
        raise ValueError(f"{where}: {len(items)} items need a box at least {w + 2 * framed}x{h + 2 * framed}; "
                         f"it is {cfg['width']}x{cfg['height']}")
    if "y" not in given and cfg["position"] == "bottom":
        cfg["y"] = BANNER_ROWS + max(0, SCREEN_ROWS - BANNER_ROWS - cfg["height"]) // 2
    return cfg


def cursor_columns(cfg):
    """Map columns kept left of the words for the cursor."""
    if isinstance(cfg.get("cursor"), dict):
        return 0
    return 3 if cfg.get("letters", "small") != "small" else 2


SPRITE_SIZES = {"fighter": (16, 32), "kart": (16, 32), "platformer": (16, 32), "rpg": (16, 32),
                "rungun": (8, 32), "shmup": (8, 32), "topdown": (8, 16)}  # oamInit() in each kit


def title_items(game):
    """A menu of choices as the kits draw it, or None: dict(x, y, width, items, framed) and
    `rows`, BG3 map words: CONTINUE without a save, then each item idle and under the cursor."""
    cfg, _ = menu(game)
    if not cfg or "items" not in cfg:
        return None
    x0, y0, w, h = title_box(cfg)
    if x0 < 0 or y0 < 0 or x0 + w > 32 or y0 + h > SCREEN_ROWS:
        raise ValueError(f"scene.menu.title: the {w}x{h} box at x={x0}, y={y0} leaves the 32x28 screen")
    framed = cfg["layout"] == "panel"
    items = cfg["items"]
    lead = cursor_columns(cfg)
    width = max(len(i["label"]) for i in items) + lead + (cfg.get("letters") == "italic")
    out = dict(x=x0 + (w - width) // 2, width=width, items=items, framed=framed, box=(x0, y0, w, h),
               letters=cfg.get("letters", "small"), tall=cfg.get("letters", "small") != "small", colors=cfg.get("colors"), lit=PALETTES.index(
                   cfg.get("selected", "accent")), sprite=None)
    out["y"] = y0 + (h - (2 * len(items) - (0 if out["tall"] else 1))) // 2
    if out["colors"] and "title_banner" not in game.get("art", {}):
        raise ValueError("scene.menu.title.colors needs art.title_banner: without one the title keeps "
                         "the HUD's palettes")
    piece = cfg.get("cursor", "jewel")
    if isinstance(piece, dict):
        kit = next(k for k in SPRITE_SIZES if k in game["scene"])
        if piece["size"] not in SPRITE_SIZES[kit]:
            raise ValueError(f"scene.menu.title.cursor.size: the {kit} kit's sprites are "
                             f"{' or '.join(map(str, SPRITE_SIZES[kit]))} pixels")
        size = piece["size"]
        mid = 8 if out["tall"] else 4  # the middle of a choice
        out["sprite"] = dict(tiles=piece["tiles"], large=int(size == SPRITE_SIZES[kit][1]),
                             attr=0x30 | piece.get("palette", 0) << 1 | (0x40 if piece.get("flip") else 0),
                             x=8 * out["x"] - size - 2 + piece.get("dx", 0),
                             y=8 * out["y"] + mid - size // 2 - 1 + piece.get("dy", 0))
    if out["tall"]:
        return out  # its rows come with the letters (tall_letters)
    blank = 0x2000 | 127 if framed else 0
    tile, pal = CURSORS[piece] if out["sprite"] is None else (0, 0)
    cursor = 0x2000 | (pal << 10) | (tile if framed else CURSOR_TILE)
    panel = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"

    def cell(c, pal):
        if c == " ":
            return blank
        if framed:
            c = 91 + panel.index(c) if c in panel else {"-": 17, ".": 44}[c]
        else:
            c = ord(c)
        return 0x2000 | (pal << 10) | c

    # Without a save, CONTINUE is left out; in a box, which keeps its size, it is greyed.
    saved = next((i["label"] for i in items if i["action"] == "continue"), "")
    rows = [[blank] * lead + [cell(c, 3) if framed else blank for c in saved.ljust(width - lead)]]
    lit = out["lit"]
    for item in items:
        text = item["label"].ljust(width - lead)
        rows.append([blank] * lead + [cell(c, 1 - lit) for c in text])
        rows.append([cursor, blank][:lead] + [cell(c, lit) for c in text])
    return dict(out, rows=np.array(rows, dtype="<u2"))


def sheet_glyph(hud):
    """glyph(n): tile n of a compiled 2bpp sheet as an 8x8 index grid."""
    raw = np.frombuffer(hud, dtype=np.uint8).reshape(-1, 8, 2)
    return lambda n: np.unpackbits(raw[n, :, :1], axis=1) | np.unpackbits(raw[n, :, 1:], axis=1) << 1


def tall_glyph(ch, style):
    """A 14x8 mask of `ch`: the bold 7x7 face doubled in height, one blank column to its right."""
    import marquee
    out = np.zeros((14, 8), bool)
    if ch == " ":
        return out
    face = np.frombuffer(bytes.fromhex(marquee.FACE[ch]), dtype=np.uint8)
    out[:, :7] = ((face[:, None] & (64 >> np.arange(7))) != 0).repeat(2, axis=0)
    if style == "stencil":  # bridges through the bars at the top and bottom
        for y in (0, 1, 12, 13):
            if out[y, 1:6].all():
                out[y, 3] = False
    elif style == "serif":  # feet on every stroke that ends at the top or bottom, and thin bars
        for y, inner in ((0, 1), (13, 12)):
            row = out[y].copy()
            if not row[1:6].all():
                out[y, :7] |= np.pad(row, 1)[2:9] | np.pad(row, 1)[:7]
            else:
                out[inner, 2:5] = False
    elif style == "round":  # the corners of each stroke, taken off
        solid = out.copy()
        for y, dy in ((0, 1), (13, -1)):
            for x in range(7):
                if solid[y, x] and (x == 0 or not solid[y, x - 1] or x == 6 or not solid[y, x + 1]):
                    if solid[y, max(0, x - 1) : x + 2].sum() > 1:
                        out[y, x] = False
    return out


TALL_FIRST, TALL_TILES = 128, 128  # BG3 tiles lent by the clear screen's map


def tall_letters(info, glyph, cursor):
    """(tiles, rows) of a menu in tall letters: 14 high, upper tone 3, lower tone 2, outline 1.
    `glyph(n)` is a tile of the finished BG3 sheet, for a ui_frame cursor (drawn double size).
    `rows` is as in title_items, each item two map rows high."""
    lead = 0 if info["sprite"] else 3

    def draw(mask):
        """A 16-high strip from a 14-high mask: shaded, then outlined."""
        solid = np.zeros((16, mask.shape[1]), bool)
        solid[1:15] = mask
        out = np.where(solid, np.where(np.arange(16)[:, None] < 8, 3, 2), 0).astype(np.uint8)
        near = np.zeros_like(solid)
        padded = np.pad(solid, 1)
        for dy in range(3):
            for dx in range(3):
                near |= padded[dy : dy + 16, dx : dx + mask.shape[1]]
        out[near & ~solid] = 1
        return out

    tiles, index = [np.zeros((8, 8), np.uint8)], {bytes(64): 0}

    def cells(strip, pal):
        """The strip's tiles as two rows of map words."""
        words = np.zeros((2, strip.shape[1] // 8), dtype="<u2")
        for r in range(2):
            for c in range(words.shape[1]):
                tile = strip[8 * r : 8 * r + 8, 8 * c : 8 * c + 8]
                n = index.setdefault(tile.tobytes(), len(tiles))
                if n == len(tiles):
                    tiles.append(tile)
                words[r, c] = 0x2000 | pal << 10 | TALL_FIRST + n if n else 0
        return words

    lit = info["lit"]
    empty = np.zeros((2, info["width"]), dtype="<u2")
    rows = [empty]
    for item in info["items"]:
        text = item["label"].ljust(info["width"] - lead)
        mask = np.concatenate([tall_glyph(c, info["letters"]) for c in text], axis=1)
        if info["letters"] == "italic":  # slant the whole line, so no letter is cut at its cell
            mask = np.stack([np.pad(row, (3, 0))[3 - (13 - y) // 4 :][: len(row)]
                             for y, row in enumerate(mask)])
        strip = draw(mask)
        idle, on = empty.copy(), empty.copy()
        idle[:, lead:] = cells(strip, 1 - lit)
        on[:, lead:] = cells(strip, lit)
        if lead:
            big = glyph(CURSORS[cursor][0]).repeat(2, axis=0).repeat(2, axis=1)
            on[:, :2] = cells(np.where(big >= 2, big, 0), CURSORS[cursor][1])
        rows += [idle, on]
    if len(tiles) > TALL_TILES:
        raise ValueError(f"scene.menu.title: tall letters need {len(tiles)} tiles; {TALL_TILES} are free. "
                         "Use shorter labels")
    return tiles, np.array(rows, dtype="<u2")


def bgr(color):
    r, g, b = (int(color[i : i + 2], 16) >> 3 for i in (0, 2, 4))
    return r | g << 5 | b << 10


def title_palette(info, base):
    """BG3 colours 0..15 on the title: `base` with scene.menu.title.colors over the text and
    accent palettes."""
    out = list(base)
    colors = info["colors"] or {}
    for name, pal in (("idle", 1 - info["lit"]), ("lit", info["lit"])):
        if name in colors:
            out[4 * pal + 1 : 4 * pal + 4] = [bgr(c) for c in colors[name]]
    return out


def title_glow(info):
    """Four steps of the lit palette, lit to glow and back, or None."""
    colors = info["colors"] or {}
    if "glow" not in colors:
        return None
    if "lit" not in colors or info["lit"] != 1:
        raise ValueError("scene.menu.title.colors.glow needs lit, and selected left at accent")
    mix = lambda a, b, t: "".join(f"{(int(a[i:i+2], 16) * (2 - t) + int(b[i:i+2], 16) * t) // 2:02x}"
                                  for i in (0, 2, 4))
    return np.array([[bgr(mix(a, b, t)) for a, b in zip(colors["lit"], colors["glow"])]
                     for t in (0, 1, 2, 1)], dtype="<u2")


def title_declarations(game):
    """What the kits pass to ct_title_setup() (core/include/cetras/title.h)."""
    info = title_items(game)
    if info is None:
        return
    actions = sum(ITEM_ACTIONS[i["action"]] << 4 * n for n, i in enumerate(info["items"]))
    yield f"#define TITLE_ITEMS {len(info['items'])}"
    yield f"#define TITLE_ACTIONS {actions}"
    yield f"#define TITLE_ROW_BYTES {2 * info['width']}"
    yield f"#define TITLE_OFFSET {32 * info['y'] + info['x']}"
    if info["tall"]:
        yield "#define TITLE_LETTERS 1"
    if title_glow(info) is not None:
        yield "#define TITLE_GLOW 1"
    s = info["sprite"]
    if s:
        yield f"#define TITLE_SPRITE_FRAMES {len(s['tiles'])}"
        yield f"#define TITLE_SPRITE_TILES {', '.join(map(str, s['tiles']))}"
        yield f"#define TITLE_SPRITE_ATTR {s['attr']}"
        yield f"#define TITLE_SPRITE_LARGE {s['large']}"
        yield f"#define TITLE_SPRITE_X ({s['x']})"
        yield f"#define TITLE_SPRITE_Y ({s['y']})"


def cut_cursor(glyph, piece):
    """Tile CURSOR_TILE: the cursor piece without the fill (colour 1) that reaches its edge."""
    data = glyph(CURSORS[piece][0]).copy()
    todo = [(y, x) for y in range(8) for x in range(8) if y in (0, 7) or x in (0, 7)]
    while todo:
        y, x = todo.pop()
        if data[y, x] == 1:
            data[y, x] = 0
            todo += [(v, u) for v, u in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1))
                     if 0 <= v < 8 and 0 <= u < 8]
    glyph(CURSOR_TILE)[:] = data


def title_box(cfg):
    """(x0, y0, w, h) of the title menu box."""
    w, h = cfg["width"], cfg["height"]
    bottom = 25 if cfg["start_bar"] else SCREEN_ROWS - 1
    pos = cfg["position"]
    x0 = (32 - w) // 2
    if pos == "bottom":
        y0 = bottom - h
    elif pos == "top":
        y0 = 1
    else:
        y0 = (SCREEN_ROWS - h) // 2
        if pos == "left":
            x0 = 1
        elif pos == "right":
            x0 = 31 - w
    x0 = cfg.get("x", x0)
    y0 = cfg.get("y", y0)
    return x0, y0, w, h


def check_title(cfg, lines):
    """Raise ValueError when the title layout can't hold `lines` [(text, pal)]."""
    x0, y0, w, h = title_box(cfg)
    where = "scene.menu.title"
    if x0 < 0 or y0 < 0 or x0 + w > 32 or y0 + h > SCREEN_ROWS:
        raise ValueError(f"{where}: the {w}x{h} box at x={x0}, y={y0} leaves the 32x28 screen")
    if cfg["start_bar"] and y0 + h > 25:
        raise ValueError(f"{where}: with start_bar the box must end above row 25 (the bar); "
                         f"it ends at row {y0 + h - 1}")
    body = lines[:-1] if cfg["start_bar"] else lines
    inner = h - 2 if cfg["layout"] == "panel" else h
    if len(body) > inner:
        raise ValueError(f"{where}: {len(body)} lines need a box at least "
                         f"{len(body) + (2 if cfg['layout'] == 'panel' else 0)} rows high; height is {h}")
    room = w - 2 if cfg["layout"] == "panel" else w
    for text, _ in body:
        if len(text) > room:
            raise ValueError(f"{where}: {text!r} is {len(text)} characters; a {w}-wide box "
                             f"holds {room} per line")
    if cfg["start_bar"] and len(lines[-1][0]) > 28:
        raise ValueError(f"{where}: {lines[-1][0]!r} is too long for the start bar (28)")


def line_rows(top, inner, n):
    """Rows for n lines in `inner` rows from `top`: a blank row between lines when they fit."""
    if 2 * n - 1 <= inner:
        start = top + (inner - (2 * n - 1) + 1) // 2
        return [start + 2 * i for i in range(n)]
    start = top + (inner - n + 1) // 2
    return [start + i for i in range(n)]


def check_clear(cfg, clear, perfect):
    """Raise ValueError when scene.menu.clear's lines don't fit their rows."""
    where = f"scene.menu.clear ({cfg['layout']})"
    rows = []
    for t in (clear, perfect):
        if cfg["layout"] == "full":
            rows += [("clear_title", t["title"], 30), ("clear_label - clear_subtitle",
                     f"{t['label']} - {t['subtitle']}", 30), ("clear_banner", t["banner"], 32),
                     ("clear_good/clear_perfect", t["result"], 32)]
        else:
            rows += [("clear_banner", t["banner"], 32),
                     ("clear_good/clear_perfect - grade", f"{t['result']} - {t['grade']}", 32)]
    for name, text, room in rows:
        if len(text) > room:
            raise ValueError(f"{where}: {name} {text!r} is {len(text)} characters; the line holds {room}")


def check_result_rows(clear_map, perfect_map):
    """Kits show the perfect screen by copying rows 7..11 of it over the clear map
    (blobs["resultrows"]), so the two maps may differ only there."""
    a = np.frombuffer(bytes(clear_map), dtype="<u2").reshape(-1, 32)
    b = np.frombuffer(bytes(perfect_map), dtype="<u2").reshape(-1, 32)
    outside = [y for y in range(len(a)) if y not in RESULT_ROWS and (a[y] != b[y]).any()]
    if outside:
        raise ValueError(f"scene.menu.clear: the clear and perfect screens differ on row {outside[0]}; "
                         "kits swap only rows 7..11 between them")
