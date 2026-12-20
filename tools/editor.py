"""Browser level editor for grid games (platformer stages, top-down and RPG rooms).

`./cetras editor --project P --out DIR` writes DIR/index.html (a copy of
tools/editor/index.html, one static page, no network) and DIR/data.js, which
holds every genre's tile legend and object kinds, taken from the generator
dicts, plus the project's game.json and revision. Open DIR/index.html in any
browser, edit, then save either a whole game.json or a merge patch for
`./cetras apply --patch FILE --expect REVISION`.

The page and `merge_patch` here build the same patch: the edited room list
replaces the old one (a JSON merge patch replaces arrays whole).
"""

import json
import re
import shutil
from pathlib import Path

import tiled

PAGE = Path(__file__).resolve().parent / "editor" / "index.html"
TILE = tiled.TILE


def _labels(module):
    """The comment after each `"c": n,  # comment` line of a TILE dict, or each
    `#   'c' = n label` line of a comment block."""
    found = {}
    for line in Path(module.__file__).read_text().splitlines():
        m = re.match(r'\s*"((?:\\\\|[^"])+)":\s*\d+,\s*#\s*(.+)', line)
        if m:
            found[m.group(1).encode().decode("unicode_escape")] = m.group(2).strip()
            continue
        m = re.match(r"\s*#\s*'(.)'\s*=\s*\d+\s+(.+)", line)
        if m:
            found.setdefault(m.group(1), m.group(2).strip())
    return found


def legends():
    """Per genre: the room list key, every grid character with its tile id and
    label, and the choices for object kinds."""
    import scene_platformer
    import scene_rpg
    import scene_topdown
    out = {}
    for genre, key in tiled.GENRES.items():
        module = {"platformer": scene_platformer, "topdown": scene_topdown, "rpg": scene_rpg}[genre]
        table = getattr(module, "TILE_CHARS", None) or module.TILE_CHAR
        labels = _labels(module)
        tiles = [dict(char=c, id=n, label=labels.get(c, f"tile {n}"))
                 for c, n in sorted(table.items(), key=lambda kv: kv[1])]
        enemies = getattr(module, "ENEMY_KINDS", {})
        kinds = list(getattr(module, "SPAWN_KINDS", ())) or sorted(enemies, key=enemies.get)
        out[genre] = dict(key=key, tiles=tiles, kinds=kinds, tile_px=TILE,
                          themes=sorted(getattr(module, "THEME_KINDS", {})),
                          chest_items=sorted(getattr(module, "CHEST_ITEMS", {})))
    return out


def export(game, out, revision):
    """Write the page and its data. Returns the genre found in the game, or
    None (the page can still open another game.json)."""
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(PAGE, out / "index.html")
    found = tiled.rooms(game)
    data = dict(legends=legends(), game=game, revision=revision,
                genre=found[0] if found else None)
    # A script, not a .json fetch: browsers refuse fetch() on file:// pages.
    (out / "data.js").write_text("window.CETRAS_EDITOR = " + json.dumps(data, indent=1) + ";\n")
    return data["genre"]


def read_data(out):
    """Parse data.js back (for tests and tools)."""
    text = (Path(out) / "data.js").read_text()
    return json.loads(text[text.index("=") + 1:].rstrip().rstrip(";"))


def merge_patch(game, edited):
    """The merge patch the page saves: the edited genre's room list."""
    found = tiled.rooms(edited)
    if not found:
        raise ValueError("game has no grid levels")
    genre, key, rooms = found
    if tiled.rooms(game) and tiled.rooms(game)[2] == rooms:
        return {}
    return {"scene": {genre: {key: rooms}}}
