"""Small text-authored, palette-indexed tiles and reusable pose parts."""
import hashlib
import json

import numpy as np
from PIL import Image

from contract import ART, RAMP, array, number, obj, string, validate

STAMP = obj(part=ART, x=number(0, 255), y=number(0, 223))
STAMP["properties"].update(nx=number(1, 256), ny=number(1, 224))
PIXELS = obj(
    version={"const": 1},
    palette=RAMP,
    parts=array(obj(name=ART, rows=array(string(r"^[.0-9a-f]{1,64}$"), 1, 64)), 1, 256),
    frames=array(obj(name=ART, width=number(1, 256), height=number(1, 224),
                     stamps=array(STAMP, 1, 1024)), 1, 128),
)
# Optional named palettes. Kit sheets that need several CGRAM palettes name one
# per palette group (see docs/kit-art.md); any group not named uses `palette`.
PIXELS["properties"]["palettes"] = array(obj(name=ART, colors=RAMP), 1, 16)


class Sheet:
    def __init__(self, path):
        raw = path.read_bytes()
        self.pin = hashlib.sha256(raw).hexdigest()
        spec = json.loads(raw)
        validate(spec, PIXELS, path.name)
        self.palette = spec["palette"]
        self.palettes = {}
        for i, item in enumerate(spec.get("palettes", [])):
            if item["name"] in self.palettes:
                raise ValueError(f"{path.name}.palettes[{i}].name: duplicate palette")
            self.palettes[item["name"]] = item["colors"]
        self.frames = {}
        parts = {}
        for i, part in enumerate(spec["parts"]):
            rows = part["rows"]
            if part["name"] in parts or len(set(map(len, rows))) != 1:
                raise ValueError(f"{path.name}.parts[{i}]: duplicate name or uneven rows")
            parts[part["name"]] = np.array(
                [[-1 if c == "." else int(c, 16) for c in row] for row in rows],
                dtype=np.int8,
            )
        for i, item in enumerate(spec["frames"]):
            label = f"{path.name}.frames[{i}]"
            name = item["name"]
            if name in self.frames:
                raise ValueError(f"{label}.name: duplicate frame")
            data = np.zeros((item["height"], item["width"]), dtype=np.uint8)
            for j, stamp in enumerate(item["stamps"]):
                where = f"{label}.stamps[{j}]"
                if stamp["part"] not in parts:
                    raise ValueError(f"{where}.part: unknown part")
                block = parts[stamp["part"]]
                y, x = stamp["y"], stamp["x"]
                ny, nx = stamp.get("ny", 1), stamp.get("nx", 1)
                h, w = block.shape[0] * ny, block.shape[1] * nx
                if y + h > data.shape[0] or x + w > data.shape[1]:
                    raise ValueError(f"{where}: stamp crosses frame edge")
                tile = np.tile(block, (ny, nx))
                region = data[y : y + h, x : x + w]
                region[tile >= 0] = tile[tile >= 0]
            if not data.any():
                raise ValueError(f"{label}: empty frame")
            self.frames[name] = data

    def rgba(self, frame):
        ramp = np.array([[0] * 4] + [list(bytes.fromhex(c)) + [255]
                                    for c in self.palette], dtype=np.uint8)
        return Image.fromarray(ramp[self.frames[frame]])


def from_png(path, frame_width=None, frame_height=None, names=None):
    """Convert an indexed PNG (Aseprite, GIMP, Pyxel Edit ...) to a pixels spec.

    The palette and every pixel are kept exactly: palette index 0 is
    transparent and indices 1..15 become the sheet's 15-colour ramp. An
    RGBA PNG with at most 15 opaque colours also works; its colours are
    numbered in order of first appearance. A sheet is cut into frames of
    frame_width x frame_height, row by row; empty cells are skipped."""
    with Image.open(path) as im:
        if im.mode == "P":
            idx = np.asarray(im, dtype=np.int16)
            raw = im.getpalette() or []
            if idx.max() > 15:
                raise ValueError(f"{path.name}: uses palette index {int(idx.max())}; SNES sprites allow 1..15")
            ramp = [bytes(raw[3 * i : 3 * i + 3]).hex() if 3 * i + 3 <= len(raw) else "000000"
                    for i in range(1, 16)]
            transparency = im.info.get("transparency")
            if isinstance(transparency, int) and transparency not in (0,):
                raise ValueError(f"{path.name}: transparent colour must be palette index 0")
        else:
            rgba = np.asarray(im.convert("RGBA"))
            opaque = rgba[:, :, 3] >= 128
            colours = []
            idx = np.zeros(rgba.shape[:2], dtype=np.int16)
            for y, x in zip(*np.nonzero(opaque)):
                c = bytes(rgba[y, x, :3]).hex()
                if c not in colours:
                    colours.append(c)
                    if len(colours) > 15:
                        raise ValueError(f"{path.name}: more than 15 opaque colours; export an indexed PNG")
                idx[y, x] = colours.index(c) + 1
            ramp = colours + ["000000"] * (15 - len(colours))
    height, width = idx.shape
    fw, fh = frame_width or width, frame_height or height
    if fw > 256 or fh > 224 or width % fw or height % fh:
        raise ValueError(f"{path.name}: {width}x{height} does not divide into {fw}x{fh} frames (max 256x224)")
    parts, frames = [], []
    given = list(names or [])
    names = list(given)
    empty = []
    for cy in range(height // fh):
        for cx in range(width // fw):
            cell = idx[cy * fh : (cy + 1) * fh, cx * fw : (cx + 1) * fw]
            if not cell.any():
                if names:
                    empty.append(f"column {cx}, row {cy}")
                continue
            if given and empty:
                # Each drawn cell takes the next name, so an empty cell before
                # it would give it (and every later cell) the wrong name.
                raise ValueError(f"{path.name}: the {fw}x{fh} cell at {empty[0]} is empty, so --names "
                                 f"would shift from {names[0]!r} on; draw something in it or move the "
                                 "frames so the drawn cells come first")
            name = names.pop(0) if names else f"frame{len(frames)}"
            stamps = []
            for by in range(0, fh, 64):
                for bx in range(0, fw, 64):
                    block = cell[by : by + 64, bx : bx + 64]
                    if not block.any():
                        continue
                    part = f"{name}_{by // 64}_{bx // 64}"
                    rows = ["".join("." if v == 0 else "%x" % v for v in row) for row in block]
                    parts.append(dict(name=part, rows=rows))
                    stamps.append(dict(part=part, x=bx, y=by))
            frames.append(dict(name=name, width=fw, height=fh, stamps=stamps))
    if not frames:
        raise ValueError(f"{path.name}: no visible pixels")
    if names:
        raise ValueError(f"{path.name}: {len(given)} names for {len(frames)} drawn frames; "
                         f"{', '.join(names)} name nothing")
    spec = dict(version=1, palette=ramp, parts=parts, frames=frames)
    validate(spec, PIXELS, path.name)
    return spec
