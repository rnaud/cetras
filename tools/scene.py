"""Link named scene components into bounded 16-bit ROM tables."""

CAPACITY = 6
# Slot 29 is reserved for streamed player heads and HUD icons.
SLOTS = (26, 27, 28, 30, 31)
EFFECTS = ("none", "hurt", "take", "use")


def catalog(library):
    tables = {}
    for group in ("colliders", "behaviors"):
        table = tables[group] = {}
        for i, entry in enumerate(library.get(group, [])):
            path = f"$.scene.components.{group}[{i}]"
            name = entry["id"]
            if name in table:
                raise ValueError(f"{path}.id: duplicate {group} entry {name}")
            table[name] = {k: v for k, v in entry.items() if k != "id"}
            if group == "behaviors":
                for axis in ("dx", "dy"):
                    if sum(p["ticks"] * p[axis] for p in entry["phases"]):
                        raise ValueError(f"{path}.phases: {name} loop must return to its origin")
    return tables


def reflect(phases, axes):
    return [dict(p, dx=-p["dx"] if "x" in axes else p["dx"],
                 dy=-p["dy"] if "y" in axes else p["dy"]) for p in phases]


def resolve(spec):
    tables = catalog(spec.get("components", {}))
    entities = []
    for i, entity in enumerate(spec["entities"]):
        path = f"$.scene.entities[{i}]"
        collider, phases = entity["collider"], entity["phases"]
        if isinstance(collider, str):
            if collider not in tables["colliders"]:
                raise ValueError(f"{path}.collider: unknown collider {collider}")
            collider = tables["colliders"][collider]
        if isinstance(phases, dict):
            name = phases["ref"]
            if name not in tables["behaviors"]:
                raise ValueError(f"{path}.phases.ref: unknown behavior {name}")
            phases = reflect(tables["behaviors"][name]["phases"], phases.get("mirror", ""))
        entities.append(dict(entity, collider=collider, phases=phases))
    return entities


def programs(entities, share):
    # Only intern complete, identical loops. Counters and positions stay per entity.
    loops = []
    phases, first, following = [], [], []
    for e in entities:
        loop = e["phases"]
        if share and loop in loops:
            first.append(first[loops.index(loop)])
        else:
            first.append(len(phases))
            for p in loop:
                phases.append(p)
                following.append(len(phases))
            following[-1] = first[-1]
        loops.append(loop)
    return phases, first, following


def describe(game):
    spec = game["scene"]
    entities = resolve(spec)
    ids = {}
    frames = {}
    rows = []
    for i, entity in enumerate(entities):
        path = f"$.scene.entities[{i}]"
        name = entity["id"]
        if name in ids:
            raise ValueError(f"{path}.id: duplicate entity {name}")
        ids[name] = i
        x, y = entity["x"], entity["y"]
        period = 0
        once = False
        for j, phase in enumerate(entity["phases"]):
            at = f"{path}.phases[{j}]"
            frame = phase["frame"]
            if frame not in frames:
                if len(frames) == len(SLOTS):
                    raise ValueError(f"{at}.frame: only five resident object frames fit")
                frames[frame] = SLOTS[len(frames)]
            # Linear segments attain their extrema at the endpoints.
            x += phase["ticks"] * phase["dx"]
            y += phase["ticks"] * phase["dy"]
            if not (16 <= x <= game["distance"] - 16 and 48 <= y <= 180):
                raise ValueError(f"{at}: {name} leaves playfield at ({x},{y})")
            period += phase["ticks"]
            once |= phase["effect"] in ("take", "use")
        if (x, y) != (entity["x"], entity["y"]):
            raise ValueError(f"{path}.phases: loop must return to its origin")
        rows.append(dict(id=name, slot=i + 1, bit=1 << i, period=period, collectible=once))

    def event_mask(needs, at):
        mask = 0
        for j, name in enumerate([needs] if isinstance(needs, str) else needs):
            path = at if isinstance(needs, str) else f"{at}[{j}]"
            parent = ids.get(name)
            if parent is None or not rows[parent]["collectible"]:
                raise ValueError(f"{path}: expected a collectible event, got {name}")
            if mask & (1 << parent):
                raise ValueError(f"{path}: duplicate dependency {name}")
            mask |= 1 << parent
        return mask

    for i, entity in enumerate(entities):
        rows[i]["requires"] = event_mask(entity.get("after", []), f"$.scene.entities[{i}].after")

    def dependencies(i, visiting):
        if i in visiting:
            raise ValueError(f"$.scene.entities[{i}].after: circular activation")
        for parent, row in enumerate(rows):
            if rows[i]["requires"] & row["bit"]:
                dependencies(parent, visiting | {i})

    for i in range(len(rows)):
        dependencies(i, set())
    if spec["objective"]["collect"] > sum(r["collectible"] for r in rows):
        raise ValueError("$.scene.objective.collect: more events required than available")
    result = dict(entities=rows, frames=frames, objective=spec["objective"],
                  max_actor_tiles_per_line=8 + 4 * len(rows))
    if "prompts" in spec:
        # Later matching rules win. Zero selects the current page name.
        masks = []
        for j, rule in enumerate(spec["prompts"]):
            at = f"$.scene.prompts[{j}].after"
            mask = event_mask(rule["after"], at)
            if any(earlier & mask == mask for earlier in masks):
                raise ValueError(f"{at}: would hide an earlier rule, put general rules first")
            masks.append(mask)
        result["prompts"] = dict(masks=masks, lookup_bytes=2 * (1 << len(rows)),
                                 labels_bytes=24 * len(masks))
    if "components" in spec:
        phases, first, _ = programs(entities, True)
        count = sum(len(e["phases"]) for e in entities)
        for i, source in enumerate(spec["entities"]):
            rows[i]["phase_start"] = first[i]
            if isinstance(source["collider"], str):
                rows[i]["collider"] = source["collider"]
            if isinstance(source["phases"], dict):
                rows[i]["behavior"] = source["phases"]
        result["programs"] = dict(phase_rows=len(phases), unshared_rows=count,
                                  # next, effect, slot, dx, dy and ticks are each s16.
                                  table_bytes_saved=(count - len(phases)) * 12)
    return result


def declarations(game):
    info = describe(game)
    spec = game["scene"]
    entities = resolve(spec)
    phases, first, following = programs(entities, "components" in spec)
    yield "#define HAS_SCENE 1"
    if "prompts" in info:
        lookup = [0] * (1 << len(entities))
        for index, mask in enumerate(info["prompts"]["masks"], 1):
            for events in range(len(lookup)):
                if events & mask == mask:
                    lookup[events] = index
        yield "#define SCENE_PROMPTS 1"
        yield "const u16 sc_prompt[]={" + ",".join(map(str, lookup)) + "};"
    yield f"#define SCENE_COUNT {len(entities)}"
    yield f"#define SCENE_LEAD {spec['camera_lead']}"
    yield f"#define SCENE_HEARTS {spec['hearts']}"
    yield f"#define SCENE_GOAL {spec['objective']['collect']}"
    yield f"#define SCENE_EXIT {int(spec['objective']['finish'] == 'exit')}"
    for key, data in (
        ("origin_x", [e["x"] for e in entities]),
        ("origin_y", [e["y"] for e in entities]),
        ("start", first), ("next", following),
        ("requires", [r["requires"] for r in info["entities"]]),
        ("layer", [{"p1": 1, "p2": 2, "team": 3}[e["collider"]["layer"]] for e in entities]),
        ("width", [e["collider"]["half_width"] + 7 for e in entities]),
        ("height", [e["collider"]["half_height"] + 14 for e in entities]),
        ("effect", [EFFECTS.index(p["effect"]) for p in phases]),
        ("slot", [info["frames"][p["frame"]] for p in phases]),
        *((key, [p[key] for p in phases]) for key in ("dx", "dy", "ticks")),
    ):
        yield "const s16 sc_" + key + "[]={" + ",".join(map(str, data)) + "};"
