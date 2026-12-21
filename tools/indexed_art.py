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
    short_rows: int = 0  # a whole-grid sheet may leave out this many last rows (roles added later)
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
        short = height - layout.short_rows * layout.cell_h
        if len(sheet.frames) == 1 and layout.short_rows and grid.shape == (short, width):
            grid = np.vstack([grid, np.zeros((height - short, width), dtype=grid.dtype)])
        if len(sheet.frames) != 1 or grid.shape != (height, width):
            sizes = f"{width}x{height}" + (f" or {width}x{short}" if layout.short_rows else "")
            raise ValueError(
                f"{path.name}: frame {whole[0]!r} is neither a {layout.key} role "
                f"({', '.join(roles)}) nor the only frame, sized {sizes} (the whole grid)")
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


def _sheet_spec(key, frames, palettes):
    """A pixels.json spec for `frames` [(name, index grid)] and `palettes` [(name, 15 colours)]."""
    parts, out_frames = [], []
    for name, data in frames:
        if data is None or not data.any():
            continue
        h, w = data.shape
        stamps = []
        for by in range(0, h, 64):
            for bx in range(0, w, 64):
                block = data[by : by + 64, bx : bx + 64]
                if not block.any():
                    continue
                part = f"{name}_{by // 64}_{bx // 64}"
                parts.append(dict(name=part, rows=["".join("." if v == 0 else "%x" % v for v in row)
                                                   for row in block]))
                stamps.append(dict(part=part, x=bx, y=by))
        out_frames.append(dict(name=name, width=w, height=h, stamps=stamps))
    if not out_frames:
        raise ValueError(f"{key}: nothing visible to write")
    out = dict(version=1, palette=rgb_hex(palettes[0][1]), parts=parts, frames=out_frames,
               palettes=[dict(name=g, colors=rgb_hex(c)) for g, c in palettes])
    pixels.validate(out, pixels.PIXELS, key)
    return out


def spec(ind, layout):
    """A pixels.json spec holding `ind` as one named frame per visible role."""
    names = [g for g in layout.groups() + list(layout.extra_palettes) if g in ind.palettes]
    return _sheet_spec(layout.key, [(r.name, ind.frames.get(r.name)) for r in layout.roles],
                       [(g, ind.palettes[g]) for g in names])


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


def _write(out_json, spec_json, image, force):
    out_json = Path(out_json)
    if out_json.exists() and not force:
        raise ValueError(f"{out_json}: already exists (pass --force to replace hand fixes)")
    out_json.write_text(json.dumps(spec_json, indent=1) + "\n")
    png = out_json.with_name(out_json.name[: -len(".pixels.json")] + ".preview.png")
    image.save(png)
    return png


def write(ind, layout, out_json, force=False):
    return _write(out_json, spec(ind, layout), preview(ind, layout), force)


# ---------------------------------------------------------------------------
# Full-screen backgrounds: the title banner, kart horizon, fighter stage and
# RPG battle backdrop. Each is one picture whose 8x8 tiles take their palette
# from a fixed row band, or (banner) from the layer frame they are drawn in.


@dataclass(frozen=True)
class Backdrop:
    key: str
    sizes: tuple  # accepted (width, height) of the picture
    bands: tuple = ()  # (palette group, first row, end row) in the full-size picture
    layers: tuple = ()  # frame names that each carry their own palette group (banner)
    extra_palettes: tuple = ()
    max_index: int = 15
    note: str = ""

    def groups(self):
        return list(self.layers) or [b[0] for b in self.bands]


@dataclass
class Picture:
    """A backdrop as drawn: one index grid (or one per layer) and its palettes."""
    frames: dict
    palettes: dict
    named: set = field(default_factory=set)


def load_backdrop(path, bd):
    """Read `path` (.pixels.json) as backdrop `bd`, exactly."""
    path = Path(path)
    sheet = pixels.Sheet(path)
    sizes = " or ".join(f"{w}x{h}" for w, h in bd.sizes)
    names = list(sheet.frames)
    if bd.layers and all(n in bd.layers for n in names):
        frames = dict(sheet.frames)
    elif len(names) == 1:
        frames = {(bd.layers[0] if bd.layers else "base"): sheet.frames[names[0]]}
    else:
        want = f"frames named {', '.join(bd.layers)}" if bd.layers else "one frame"
        raise ValueError(f"{path.name}: {bd.key} needs {want}; got {', '.join(names)}")
    for name, data in frames.items():
        if (data.shape[1], data.shape[0]) not in bd.sizes:
            raise ValueError(f"{path.name}: frame {name} is {data.shape[1]}x{data.shape[0]}; "
                             f"{bd.key} needs {sizes}")
        if int(data.max()) > bd.max_index:
            raise ValueError(f"{path.name}: {name} uses index {int(data.max())}; "
                             f"{bd.key} allows 0..{bd.max_index}")
    if len({d.shape for d in frames.values()}) > 1:
        raise ValueError(f"{path.name}: {bd.key} layers must all be the same size")
    allowed = set(bd.groups()) | set(bd.extra_palettes)
    unknown = sorted(set(sheet.palettes) - allowed)
    if unknown:
        raise ValueError(f"{path.name}: unknown palette {', '.join(unknown)}; "
                         f"{bd.key} palettes are {', '.join(sorted(allowed))}")
    palettes = {g: hex_rgb(sheet.palettes.get(g, sheet.palette)) for g in bd.groups()}
    for g in bd.extra_palettes:
        if g in sheet.palettes:
            palettes[g] = hex_rgb(sheet.palettes[g])
    return Picture(frames, palettes, set(sheet.palettes))


def backdrop_input(root, name):
    """("exact", NAME.pixels.json), ("png", NAME.png) or (None, None) for a backdrop art name."""
    if root is None or not name:
        return None, None
    exact = find(root, name)
    if exact is not None:
        return "exact", exact
    png = Path(root) / (name + ".png")
    return ("png", png) if png.is_file() else (None, None)


def tile_overflow(path, key, count, limit, rule):
    """The error for a backdrop with more unique tiles than its kit can hold."""
    return ValueError(f"{Path(path).name if path else key}: {key} has {count} unique 8x8 tiles "
                      f"({rule}); the kit holds {limit}. Repeat more tiles or simplify the picture")


def backdrop_preview(pic, bd, scale=2):
    """The picture in its palettes (RGBA), `scale`x."""
    first = next(iter(pic.frames.values()))
    h, w = first.shape
    out = np.zeros((h, w, 4), dtype=np.uint8)

    def ramp(group):
        return np.array([[0, 0, 0, 0]] + [list(c) + [255] for c in pic.palettes[group]], dtype=np.uint8)

    if bd.layers:
        for name, data in pic.frames.items():
            out[data > 0] = ramp(name)[data][data > 0]
    else:
        data = first
        full_h = max(sh for _, sh in bd.sizes)
        for group, y0, y1 in bd.bands:
            y0, y1 = y0 * h // full_h, y1 * h // full_h
            part = data[y0:y1]
            out[y0:y1][part > 0] = ramp(group)[part][part > 0]
    im = Image.fromarray(out)
    return im.resize((w * scale, h * scale), Image.Resampling.NEAREST)


def write_backdrop(pic, bd, out_json, force=False):
    order = [g for g in bd.groups() + list(bd.extra_palettes) if g in pic.palettes]
    frames = sorted(pic.frames.items(), key=lambda kv: bd.layers.index(kv[0]) if bd.layers else 0)
    return _write(out_json, _sheet_spec(bd.key, frames, [(g, pic.palettes[g]) for g in order]),
                  backdrop_preview(pic, bd), force)
