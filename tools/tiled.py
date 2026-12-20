"""Edit grid levels in Tiled (https://www.mapeditor.org) and bring them back.

Platformer stages, top-down rooms and RPG rooms are ASCII grids plus lists
of placed things in game.json. `export_project` writes one Tiled map
(.tmj) per room, sharing one tileset (tiles.tsj + tiles.png) with a tile
for every grid character the genre understands, each tile carrying a
`char` property. `import_project` reads the maps back into
game.json:

- the tile layer `grid` becomes the room's grid, one character per tile;
- each object layer becomes the room list of the same name (`enemies`,
  `encounters`), or a single placed thing when the layer holds one object
  named after it (`npc`); an object's class is its `kind`, its other custom
  properties become fields;
- scalar map properties (`id`, `name`, `dialogue`) become room fields, and
  `json:<field>` string properties carry structured fields (`exits`,
  `movers`, `chest`).

game.json stays the source of truth; the Tiled files are an editing copy.
The export records the project revision, and the CLI refuses an import
over a game.json that changed since (unless --force).
"""

import json
from pathlib import Path

TILE = 16
GENRES = {"platformer": "stages", "topdown": "rooms", "rpg": "rooms"}


def legend(genre):
    """Every grid character the genre's compiler understands."""
    if genre == "platformer":
        import scene_platformer
        return set(scene_platformer.TILE_CHARS)
    if genre == "topdown":
        import scene_topdown
        return set(scene_topdown.TILE_CHARS)
    import scene_rpg
    return set(scene_rpg.TILE_CHAR)


def rooms(game):
    """(genre, list key, rooms) for a game with grid levels, else None."""
    scene = game.get("scene", {})
    for genre, key in GENRES.items():
        if genre in scene and scene[genre].get(key):
            return genre, key, scene[genre][key]
    return None


def _is_thing(v):
    return isinstance(v, dict) and "x" in v and "y" in v


def _is_things(v):
    return isinstance(v, list) and v and all(_is_thing(o) for o in v)


def _prop(name, value):
    kind = {bool: "bool", int: "int", float: "float", str: "string"}[type(value)]
    return {"name": name, "type": kind, "value": value}


def _colour(ch):
    if ch in ".,":
        return (24, 24, 40)
    h = sum(ord(c) * 97 for c in ch) * 2654435761 % 2**24
    return (64 + (h & 0x7F), 64 + ((h >> 8) & 0x7F), 64 + ((h >> 16) & 0x7F))


def write_tileset(chars, out):
    from PIL import Image, ImageDraw
    img = Image.new("RGB", (TILE * len(chars), TILE), (0, 0, 0))
    draw = ImageDraw.Draw(img)
    for i, ch in enumerate(chars):
        draw.rectangle([i * TILE, 0, i * TILE + TILE - 1, TILE - 1], fill=_colour(ch))
        draw.text((i * TILE + 5, 2), ch, fill=(255, 255, 255))
    img.save(out / "tiles.png")
    tileset = {
        "type": "tileset", "version": "1.10", "name": "cetras-grid",
        "tilewidth": TILE, "tileheight": TILE, "tilecount": len(chars),
        "columns": len(chars), "margin": 0, "spacing": 0,
        "image": "tiles.png", "imagewidth": TILE * len(chars), "imageheight": TILE,
        "tiles": [{"id": i, "properties": [_prop("char", ch)]} for i, ch in enumerate(chars)],
    }
    (out / "tiles.tsj").write_text(json.dumps(tileset, indent=1) + "\n")


def _object(oid, thing, name=""):
    props = [_prop(k, v) for k, v in thing.items() if k not in ("x", "y", "kind")]
    return {"id": oid, "name": name, "type": thing.get("kind", ""), "point": True,
            "x": thing["x"], "y": thing["y"], "width": 0, "height": 0,
            "rotation": 0, "visible": True, "properties": props}


def export_room(room, chars, out):
    grid = room["grid"]
    width, height = len(grid[0]), len(grid)
    data = [chars.index(ch) + 1 for row in grid for ch in row]
    layers = [{"id": 1, "name": "grid", "type": "tilelayer", "x": 0, "y": 0,
               "width": width, "height": height, "opacity": 1, "visible": True,
               "data": data}]
    props, oid = [], 1
    for field, value in room.items():
        if field == "grid":
            continue
        if _is_things(value) or _is_thing(value):
            things = value if isinstance(value, list) else [value]
            objects = []
            for thing in things:
                objects.append(_object(oid, thing, field if _is_thing(value) else ""))
                oid += 1
            layers.append({"id": len(layers) + 1, "name": field, "type": "objectgroup",
                           "x": 0, "y": 0, "opacity": 1, "visible": True,
                           "draworder": "index", "objects": objects})
        elif isinstance(value, (bool, int, float, str)):
            props.append(_prop(field, value))
        else:
            props.append(_prop("json:" + field, json.dumps(value)))
    tmj = {"type": "map", "version": "1.10", "orientation": "orthogonal",
           "renderorder": "right-down", "infinite": False,
           "width": width, "height": height, "tilewidth": TILE, "tileheight": TILE,
           "nextlayerid": len(layers) + 1, "nextobjectid": oid,
           "tilesets": [{"firstgid": 1, "source": "tiles.tsj"}],
           "layers": layers, "properties": props}
    name = room.get("id") or "room"
    (out / f"{name}.tmj").write_text(json.dumps(tmj, indent=1) + "\n")
    return name


def export_project(game, out, revision=None):
    found = rooms(game)
    if not found:
        raise ValueError("this game has no grid levels (scene.platformer, scene.topdown or scene.rpg)")
    genre, key, levels = found
    out.mkdir(parents=True, exist_ok=True)
    chars = sorted(legend(genre) | {ch for room in levels for row in room["grid"] for ch in row})
    write_tileset(chars, out)
    names = [export_room(room, chars, out) for room in levels]
    if len(set(names)) != len(names):
        raise ValueError(f"scene.{genre}.{key}: every room needs a unique id to export")
    (out / "order.json").write_text(json.dumps(dict(rooms=names, revision=revision)) + "\n")
    return genre, names


def _value(prop):
    return prop["value"]


def _read_tileset(path):
    ts = json.loads(path.read_text())
    chars = {}
    for tile in ts.get("tiles", []):
        for prop in tile.get("properties", []):
            if prop["name"] == "char":
                chars[tile["id"]] = prop["value"]
    return chars


def _grid(tmj, base):
    gids = {}
    for ref in tmj["tilesets"]:
        chars = _read_tileset(base / ref["source"]) if "source" in ref else {
            t["id"]: p["value"] for t in ref.get("tiles", []) for p in t.get("properties", [])
            if p["name"] == "char"}
        for tid, ch in chars.items():
            gids[ref["firstgid"] + tid] = ch
    layer = next((l for l in tmj["layers"] if l["type"] == "tilelayer" and l["name"] == "grid"), None)
    if layer is None:
        raise ValueError("map has no tile layer named 'grid'")
    w = layer["width"]
    rows = []
    for y in range(layer["height"]):
        row = ""
        for gid in layer["data"][y * w:(y + 1) * w]:
            gid &= 0x0FFFFFFF  # drop Tiled's flip bits
            if gid not in gids:
                raise ValueError(f"tile {gid} at row {y} has no 'char' property")
            row += gids[gid]
        rows.append(row)
    return rows


def _thing(obj, template):
    fields = {"x": round(obj["x"]), "y": round(obj["y"])}
    if obj.get("type") or obj.get("class"):
        fields["kind"] = obj.get("type") or obj.get("class")
    for prop in obj.get("properties", []):
        fields[prop["name"]] = _value(prop)
    if template and set(template) == set(fields):
        return {k: fields[k] for k in template}
    return fields


def import_room(path, room):
    """Return `room` updated from the Tiled map at `path`, keeping field order."""
    tmj = json.loads(path.read_text())
    new = dict(room)
    new["grid"] = _grid(tmj, path.parent)
    for prop in tmj.get("properties", []):
        if prop["name"].startswith("json:"):
            new[prop["name"][5:]] = json.loads(prop["value"])
        else:
            new[prop["name"]] = _value(prop)
    for layer in tmj["layers"]:
        if layer["type"] != "objectgroup":
            continue
        field, objects = layer["name"], layer["objects"]
        old = room.get(field)
        if len(objects) == 1 and objects[0].get("name") == field and not isinstance(old, list):
            new[field] = _thing(objects[0], old if _is_thing(old) else None)
        else:
            olds = old if isinstance(old, list) else []
            new[field] = [_thing(o, olds[i] if i < len(olds) else (olds[0] if olds else None))
                          for i, o in enumerate(objects)]
    return new


def import_project(game, src, revision=None):
    """Write the maps in `src` into `game`. When the export recorded the
    project revision and `revision` is given, refuse if game.json changed
    since the export."""
    found = rooms(game)
    if not found:
        raise ValueError("this game has no grid levels (scene.platformer, scene.topdown or scene.rpg)")
    genre, key, levels = found
    meta = json.loads((src / "order.json").read_text()) if (src / "order.json").exists() else {}
    if isinstance(meta, list):
        meta = dict(rooms=meta)
    if revision and meta.get("revision") and meta["revision"] != revision:
        raise ValueError("game.json changed since this export (revision "
                         f"{meta['revision'][:12]} -> {revision[:12]}); export again, or pass --force")
    order = meta.get("rooms") or [r.get("id") for r in levels]
    by_id = {r.get("id"): r for r in levels}
    updated = []
    for name in order:
        path = src / f"{name}.tmj"
        if not path.exists():
            raise ValueError(f"{path}: missing")
        updated.append(import_room(path, by_id.get(name, {"id": name})))
    game["scene"][genre][key] = updated
    return genre, order
