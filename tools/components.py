"""Extract or import scene definitions without modifying the project."""
from copy import deepcopy

from contract import COMPONENTS, check_game, digest, merge, validate
import scene


def combine(local, incoming):
    result = deepcopy(local)
    validate(result, COMPONENTS)
    tables = scene.catalog(result)
    if incoming is not None:
        validate(incoming, COMPONENTS)
        for kind, definitions in scene.catalog(incoming).items():
            for name, data in definitions.items():
                if name not in tables[kind]:
                    result[kind].append(dict(id=name, **data))
                    tables[kind][name] = data
                elif tables[kind][name] != data:
                    raise ValueError(f"$.scene.components.{kind}: conflicting definition {name}, rename before import")
    validate(result, COMPONENTS)
    return result, tables


def intern(tables, library, kind, preferred, data):
    entries = tables[kind]
    name = preferred
    suffix = 1
    while name in entries:
        suffix += 1
        tail = "_" + str(suffix)
        name = preferred[:48-len(tail)] + tail
    entries[name] = data
    library[kind].append(dict(id=name, **data))
    return name


def behavior(tables, library, name, phases):
    # Prefer an exact match even when a reflected match was declared earlier.
    for axes in ("", "x", "y", "xy"):
        for key, data in tables["behaviors"].items():
            if phases == scene.reflect(data["phases"], axes):
                return dict(ref=key, mirror=axes) if axes else dict(ref=key)
    return dict(ref=intern(tables, library, "behaviors", name, dict(phases=phases)))


def propose(base, changes, incoming=None, expected=None):
    if not isinstance(changes, dict) or not isinstance(changes.get("scene", {}), dict):
        raise ValueError("components needs a scene merge patch")
    if expected is not None and (incoming is None or digest(incoming) != expected):
        raise ValueError("imported component library SHA-256 differs from --expect-library")
    game = merge(base, changes)
    spec = game.get("scene")
    if not isinstance(spec, dict):
        raise ValueError("components requires a scene project")
    empty = dict(version=1, colliders=[], behaviors=[])
    library, tables = combine(spec.get("components", empty), incoming)
    check_game(merge(game, {"scene": {"components": library}}))
    original = scene.resolve(dict(spec, components=library))
    entities = []
    for source in spec["entities"]:
        item = dict(source)
        box = item["collider"]
        if isinstance(box, dict):
            match = next((k for k, v in tables["colliders"].items() if v == box), None)
            item["collider"] = match or intern(tables, library, "colliders", item["id"], box)
        if isinstance(item["phases"], list):
            item["phases"] = behavior(tables, library, item["id"], item["phases"])
        entities.append(item)
    # Preserve deletions in the proposed merge patch.
    patch = dict(changes, scene=dict(changes.get("scene", {}), components=library, entities=entities))
    linked = merge(base, patch)
    check_game(linked)
    if scene.resolve(linked["scene"]) != original:
        raise ValueError("component extraction changed entity definitions")
    return dict(revision=digest(base), proposed_revision=digest(linked),
                library_sha256=digest(library), patch=patch, scene=scene.describe(linked))
