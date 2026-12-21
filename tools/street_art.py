"""Exact sheets for the shmup and run-and-gun backdrops: art.sky, art.street
and art.ground (and a run-and-gun stage's own sky and street).

`NAME.pixels.json` is read exactly when it names the backdrop's palettes:

  * sky: 256x96, palettes `sky_top` (rows 0-55, BG palette 1) and `sky_low`
    (rows 56-95, BG palette 2). The kit repeats the last 8 rows down to the
    street and mirrors the picture for the second screen of the loop.
  * street: 256x104, palettes `roof` (rows 0-47, BG palette 3) and `facade`
    (rows 48-103, BG palette 4). Index 0 shows the sky behind it.
  * ground: 256x40, palette `ground` (BG palette 5), drawn below the street.

Index 0 is transparent and 1..15 index the band's palette. Neither picture can
run out of tiles: the sky has 384 cells and the street is stored column by
column (18 tiles each), so every picture of the right size fits.

A sheet that names none of these palettes (such as the circuit template's
`grid`, `hall` and `deck`, which the shmup and run-and-gun starters use) is
still a picture: the build draws it and quantizes it like a PNG, as before.

`NAME.png` is the high-colour route (crop, resize, magenta key, 15 colours
per band). `./cetras art quantize` runs a build that records what that route
produced and writes it as an exact sheet (see `captured`).
"""
import json
from pathlib import Path

import numpy as np

import pixels
from indexed_art import Backdrop, Picture, find, load_backdrop

KITS = ("shmup", "rungun")

SKY = Backdrop(
    "sky", ((256, 96),), bands=(("sky_top", 0, 56), ("sky_low", 56, 96)),
    note="One frame (`base` or the only frame), 256x96. Rows 0-55 use palette `sky_top` (BG palette 1), "
         "rows 56-95 `sky_low` (BG palette 2). The kit repeats rows 88-95 down to the street and mirrors "
         "the picture for the second screen. Index 0 shows the backdrop colour.")
STREET = Backdrop(
    "street", ((256, 104),), bands=(("roof", 0, 48), ("facade", 48, 104)),
    note="One frame, 256x104. Rows 0-47 use palette `roof` (BG palette 3), rows 48-103 `facade` "
         "(BG palette 4). Index 0 shows the sky. `art.street_repeat: mirror` flips every second "
         "screen and a page's `shift` scrolls it, as for a PNG.")
GROUND = Backdrop(
    "ground", ((256, 40),), bands=(("ground", 0, 40),),
    note="One frame, 256x40, palette `ground` (BG palette 5), drawn below the street on every screen.")
BACKDROPS = {"sky": SKY, "street": STREET, "ground": GROUND}
BANKS = {"sky_top": 1, "sky_low": 2, "roof": 3, "facade": 4, "ground": 5}

# Fields that shape a PNG before it is quantized. An exact sheet is already
# the picture the kit shows, so naming one beside it is an error.
PNG_ONLY = {"sky": ("sky_crop",), "street": ("street_crop", "street_bands", "street_inset")}

_capture = None  # set by captured() while `art quantize` runs a build


def applies(game):
    """True when `game` is a shmup or run-and-gun kit game."""
    scene = game.get("scene") if isinstance(game, dict) else None
    return isinstance(scene, dict) and any(k in scene for k in KITS)


def png_forced(root, name):
    """True while `art quantize --force` re-reads NAME.png over an existing sheet."""
    return bool(_capture and _capture["force"] and root is not None and name
                and (Path(root) / (name + ".png")).is_file())


def route(root, name, key):
    """("exact", Picture, path) for an exact sheet; ("picture", None, None) for a PNG or a picture sheet."""
    if png_forced(root, name):
        return "picture", None, None
    path = find(root, name) if name else None
    if path is None:
        return "picture", None, None
    bd = BACKDROPS[key]
    named = set(pixels.Sheet(path).palettes)
    groups = set(bd.groups())
    if not named & groups:
        return "picture", None, None
    if not groups <= named:
        raise ValueError(f"{path.name}: an exact {key} sheet names every palette "
                         f"({', '.join(bd.groups())}); it names only {', '.join(sorted(named & groups))}")
    return "exact", load_backdrop(path, bd), path


def input_route(root, name, key):
    """How `art quantize` sees a backdrop name: exact, picture-sheet, png or None."""
    kind, _, path = route(root, name, key)
    if kind == "exact":
        return "exact", path
    png = Path(root) / (name + ".png")
    if png.is_file():
        return "png", png
    sheet = find(root, name)
    return ("picture-sheet", sheet) if sheet is not None else (None, None)


def check_fields(art, key, path):
    """Errors for PNG-only fields beside an exact `key` sheet."""
    for field in PNG_ONLY.get(key, ()):
        if field in art:
            raise ValueError(f"$.art.{field}: shapes a PNG {key}, but {Path(path).name} is drawn exactly; "
                             f"remove {field} and crop or edit the sheet instead")
    if key == "street" and art.get("street_repeat") == "panorama":
        raise ValueError(f"$.art.street_repeat: panorama blends a PNG street into a 512-pixel skyline; "
                         f"{Path(path).name} is drawn exactly, so use wrap or mirror")


def blended(game, route_pages):
    """{key: reason} for the street and ground when page features blend RGB images into them:
    props (street and ground), setbacks, a panorama and platform art (street only)."""
    out = {}
    art = game.get("art", {})
    props = next((f"$.sections.pages[{i}].scenery" for i, pg in enumerate(route_pages) if pg.get("scenery")), None)
    street = ("$.art.platform" if "platform" in art else
              "$.art.street_repeat: panorama" if art.get("street_repeat") == "panorama" else
              next((f"$.sections.pages[{i}].setback" for i, pg in enumerate(route_pages) if pg.get("setback")),
                   None) or props)
    if street:
        out["street"] = street
    if props:
        out["ground"] = props
    return out


def check_pages(game, route_pages, exact_street, exact_ground):
    """Errors for page features that blend RGB images into an exact street or ground."""
    why = blended(game, route_pages)
    for key, exact in (("street", exact_street), ("ground", exact_ground)):
        if exact and key in why:
            field = why[key].split(":")[0]
            raise ValueError(f"{field}: blends a picture into the {key}, which is an exact sheet here; "
                             f"draw it into the {key} sheet instead")


def screens(pic, route_pages, mirror):
    """The street's index rows on every page: flipped on odd pages when mirrored, then scrolled by shift."""
    base = pic.frames["base"]
    out = []
    for i, page in enumerate(route_pages):
        rows = base[:, ::-1] if mirror and i % 2 else base
        out.append(np.roll(rows, -page["shift"], axis=1).copy())
    return out


def record(key, name, frame, palettes):
    """While `art quantize` runs a build: keep what the PNG route produced for `name`."""
    if _capture is not None and name:
        _capture["pics"].setdefault(key, {})[name] = Picture(dict(base=np.array(frame, dtype=np.uint8)),
                                                              dict(palettes))


def refuse(key, name, why):
    if _capture is not None and name:
        _capture["refused"].setdefault(key, {})[name] = why


def captured(project, force=False):
    """Build `project`'s art with recording on: {"pics": {key: {name: Picture}}, "refused": {...}}."""
    global _capture
    import art
    project = Path(project)
    game = json.loads((project / "game.json").read_text())
    _capture = dict(force=force, pics={}, refused={})
    try:
        art.compile_art(game, project / "art")
        return _capture
    finally:
        _capture = None


def names(game):
    """{key: [art names]} for every backdrop a shmup or run-and-gun game reads."""
    art_map = game.get("art", {})
    out = {k: [art_map[k]] if art_map.get(k) else [] for k in BACKDROPS}
    for st in game.get("scene", {}).get("rungun", {}).get("stages", []):
        for k in ("sky", "street"):
            if st.get(k) and st[k] not in out[k]:
                out[k].append(st[k])
    return out
