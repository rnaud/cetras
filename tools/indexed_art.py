"""Exact indexed kit art: the main route into every kit's sprites, tiles and portrait.

A kit input named `art.<key>: NAME` is read from `NAME.pixels.json` when that
file exists. Its pixels are packed exactly: no crop, resize, colour keying,
hue sorting or contrast change. Index 0 is transparent and 1..15 index the
palette of the role's palette group. A sheet gives its palettes explicitly:
`palette` is the default for every group, and `palettes` may name one palette
per group (see docs/kit-art.md for every kit's roles, cell sizes and groups).

A sheet may give the roles in either of two ways:
  * one frame per role, named after the role and exactly the role's size;
  * one frame (any name) the size of the kit's whole grid, which is cut into
    roles. This is what `./cetras import-pixels sheet.png` writes for a
    sheet drawn on the kit's grid. Pixels outside every role must be 0.

`NAME.png` is the high-colour route: it is cut, scaled and quantized as
before. `./cetras art quantize` runs that conversion and writes the indexed
sheet it produced, so it can be inspected, fixed by hand and then built
exactly.
"""
from dataclasses import dataclass, field
import errno
import json
from pathlib import Path

import numpy as np
from PIL import Image

import pixels


@dataclass(frozen=True)
class Role:
    name: str
    row: int
    col: int
    w: int
    h: int
    group: str
    x: int = 0
    y: int = 0


@dataclass(frozen=True)
class Layout:
    key: str
    cell_w: int
    cell_h: int
    cols: int
    rows: int
    roles: tuple
    required: bool = False  # every role must be given (tile sets) ...
    optional: tuple = ()  # ... except these
    max_index: int = 15
    extra_palettes: tuple = ()  # optional palettes that are not role groups
    note: str = ""

    @property
    def size(self):
        return self.cols * self.cell_w, self.rows * self.cell_h

    def groups(self):
        out = []
        for r in self.roles:
            if r.group not in out:
                out.append(r.group)
        return out

    def where(self, role):
        return role.col * self.cell_w + role.x, role.row * self.cell_h + role.y


@dataclass
class Indexed:
    """Index grids by role name and 15-colour palettes by group name."""
    frames: dict
    palettes: dict
    named: set = field(default_factory=set)  # palettes the sheet named explicitly

    def present(self, layout, group):
        return [r.name for r in layout.roles if r.group == group and r.name in self.frames]


def hex_rgb(colours):
    return [tuple(bytes.fromhex(c)) for c in colours]


def rgb_hex(colours):
    return ["%02x%02x%02x" % tuple(int(v) for v in c) for c in colours]


def load(path, layout):
    """Read `path` (.pixels.json) as `layout`, exactly."""
    path = Path(path)
    sheet = pixels.Sheet(path)
    roles = {r.name: r for r in layout.roles}
    frames = {}
    width, height = layout.size
    whole = [name for name in sheet.frames if name not in roles]
    if whole:
        grid = sheet.frames[whole[0]]
        if len(sheet.frames) != 1 or grid.shape != (height, width):
            raise ValueError(
                f"{path.name}: frame {whole[0]!r} is neither a {layout.key} role "
                f"({', '.join(roles)}) nor the only frame, sized {width}x{height} (the whole grid)")
        covered = np.zeros(grid.shape, dtype=bool)
        for r in layout.roles:
            x, y = layout.where(r)
            cell = grid[y : y + r.h, x : x + r.w]
            covered[y : y + r.h, x : x + r.w] = True
            if cell.any() or (layout.required and r.name not in layout.optional):
                frames[r.name] = cell.copy()
        if grid[~covered].any():
            y, x = (int(v[0]) for v in np.nonzero(np.where(covered, 0, grid)))
            raise ValueError(f"{path.name}: pixel at x={x} y={y} lies outside every {layout.key} role")
    else:
        for name, data in sheet.frames.items():
            r = roles[name]
            if data.shape != (r.h, r.w):
                raise ValueError(f"{path.name}: frame {name} is {data.shape[1]}x{data.shape[0]}; "
                                 f"{layout.key} needs {r.w}x{r.h}")
            frames[name] = data.copy()
    if layout.required:
        missing = [n for n in roles if n not in frames and n not in layout.optional]
        if missing:
            raise ValueError(f"{path.name}: {layout.key} needs every role; missing {', '.join(missing)}")
    for name, data in frames.items():
        if int(data.max()) > layout.max_index:
            raise ValueError(f"{path.name}: {name} uses index {int(data.max())}; "
                             f"{layout.key} allows 0..{layout.max_index}")
    allowed = set(layout.groups()) | set(layout.extra_palettes)
    unknown = sorted(set(sheet.palettes) - allowed)
    if unknown:
        raise ValueError(f"{path.name}: unknown palette {', '.join(unknown)}; "
                         f"{layout.key} groups are {', '.join(sorted(allowed))}")
    palettes = {g: hex_rgb(sheet.palettes.get(g, sheet.palette)) for g in layout.groups()}
    for g in layout.extra_palettes:
        if g in sheet.palettes:
            palettes[g] = hex_rgb(sheet.palettes[g])
    return Indexed(frames, palettes, set(sheet.palettes))


def find(root, name):
    """The exact sheet for art name `name`, or None."""
    if root is None:
        return None
    path = Path(root) / (name + ".pixels.json")
    return path if path.is_file() else None


def kit_input(root, art, key):
    """How a kit reads `art.<key>`: ("exact", NAME.pixels.json) when that file exists,
    ("png", NAME.png) for the high-colour route, or (None, None) for built-in art
    when the key is left out. A key that names no file is an error, so a typo
    can't fall back to built-in art unnoticed."""
    if root is None or key not in art:
        return None, None
    exact = find(root, art[key])
    if exact is not None:
        return "exact", exact
    png = Path(root) / (art[key] + ".png")
    if not png.is_file():
        raise FileNotFoundError(
            errno.ENOENT, f"art.{key} names {art[key]!r}, but neither {art[key]}.pixels.json "
            f"nor {art[key]}.png is in {root}; fix the name, or leave the key out for "
            "the kit's built-in art", str(png))
    return "png", png


def spec(ind, layout):
    """A pixels.json spec holding `ind` as one named frame per visible role."""
    parts, frames = [], []
    for r in layout.roles:
        data = ind.frames.get(r.name)
        if data is None or not data.any():
            continue
        stamps = []
        for by in range(0, r.h, 64):
            for bx in range(0, r.w, 64):
                block = data[by : by + 64, bx : bx + 64]
                if not block.any():
                    continue
                part = f"{r.name}_{by // 64}_{bx // 64}"
                parts.append(dict(name=part, rows=["".join("." if v == 0 else "%x" % v for v in row)
                                                   for row in block]))
                stamps.append(dict(part=part, x=bx, y=by))
        frames.append(dict(name=r.name, width=r.w, height=r.h, stamps=stamps))
    if not frames:
        raise ValueError(f"{layout.key}: nothing visible to write")
    names = [g for g in layout.groups() + list(layout.extra_palettes) if g in ind.palettes]
    out = dict(version=1, palette=rgb_hex(ind.palettes[names[0]]), parts=parts, frames=frames,
               palettes=[dict(name=g, colors=rgb_hex(ind.palettes[g])) for g in names])
    pixels.validate(out, pixels.PIXELS, layout.key)
    return out


def preview(ind, layout, scale=4):
    """The kit grid with every role drawn in its group palette (RGBA)."""
    width, height = layout.size
    out = np.zeros((height, width, 4), dtype=np.uint8)
    for r in layout.roles:
        data = ind.frames.get(r.name)
        if data is None:
            continue
        ramp = np.array([[0, 0, 0, 0]] + [list(c) + [255] for c in ind.palettes[r.group]], dtype=np.uint8)
        x, y = layout.where(r)
        region = out[y : y + r.h, x : x + r.w]
        region[data > 0] = ramp[data][data > 0]
    im = Image.fromarray(out, "RGBA")
    return im.resize((width * scale, height * scale), Image.Resampling.NEAREST)


def write(ind, layout, out_json, force=False):
    out_json = Path(out_json)
    if out_json.exists() and not force:
        raise ValueError(f"{out_json}: already exists (pass --force to replace hand fixes)")
    out_json.write_text(json.dumps(spec(ind, layout), indent=1) + "\n")
    png = out_json.with_name(out_json.name[: -len(".pixels.json")] + ".preview.png")
    preview(ind, layout).save(png)
    return png
