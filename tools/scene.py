"""Link named scene components into bounded 16-bit ROM tables."""

CAPACITY = 10
# Slot 29 is reserved for streamed player heads and HUD icons.
# Keep the first five slots unchanged for byte-compatibility with single-level scenes.
SLOTS = (26, 27, 28, 30, 31, 24, 25)
EFFECTS = ("none", "hurt", "take", "use", "trigger", "use_trigger", "stomp", "heal")
EVENT_EFFECTS = frozenset(("take", "use", "trigger", "use_trigger", "stomp", "heal"))
COLLECT_EFFECTS = frozenset(("take", "use"))
CAMERAS = ("follow", "midpoint", "locked", "deadzone")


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
        fires = False
        collectible = False
        has_stomp = False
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
            eff = phase["effect"]
            fires |= eff in EVENT_EFFECTS
            collectible |= eff in COLLECT_EFFECTS
            has_stomp |= eff == "stomp"
        if (x, y) != (entity["x"], entity["y"]):
            raise ValueError(f"{path}.phases: loop must return to its origin")
        if entity.get("counts"):
            if not has_stomp and not collectible:
                raise ValueError(f"{path}.counts: only collectible or stomp entities can count toward goal")
            collectible = True
        rows.append(dict(id=name, slot=i + 1, bit=1 << i, period=period,
                         event=fires, collectible=collectible))

    def event_mask(needs, at, self_index=None):
        mask = 0
        for j, name in enumerate([needs] if isinstance(needs, str) else needs):
            path = at if isinstance(needs, str) else f"{at}[{j}]"
            parent = ids.get(name)
            if parent is None or not rows[parent]["event"]:
                raise ValueError(f"{path}: expected an event-producing entity, got {name}")
            if self_index is not None and parent == self_index:
                raise ValueError(f"{path}: entity cannot depend on itself ({name})")
            if mask & (1 << parent):
                raise ValueError(f"{path}: duplicate dependency {name}")
            mask |= 1 << parent
        return mask

    for i, entity in enumerate(entities):
        rows[i]["requires"] = event_mask(entity.get("after", []), f"$.scene.entities[{i}].after", i)
        rows[i]["until"] = event_mask(entity.get("until", []), f"$.scene.entities[{i}].until", i)

    def dependencies(i, visiting):
        if i in visiting:
            raise ValueError(f"$.scene.entities[{i}].after: circular activation")
        for parent, row in enumerate(rows):
            if rows[i]["requires"] & row["bit"]:
                dependencies(parent, visiting | {i})

    for i in range(len(rows)):
        dependencies(i, set())

    obj = spec["objective"]
    require_mask = event_mask(obj.get("require", []), "$.scene.objective.require")
    if obj["collect"] == 0 and not require_mask:
        raise ValueError("$.scene.objective: require at least one collectible or required event")
    available = sum(r["collectible"] for r in rows)
    if obj["collect"] > available:
        raise ValueError(f"$.scene.objective.collect: {obj['collect']} needed but only {available} of "
                         f"scene.entities are collectible (an entity is collectible when a phase has "
                         f"effect take or use); lower collect or add entities")

    cam = spec.get("camera")
    if cam is not None:
        limit = max(0, game["distance"] - 256)
        min_x = cam.get("min_x", 0)
        max_x = cam.get("max_x", limit)
        if min_x > max_x or max_x > limit:
            raise ValueError(f"$.scene.camera: bounds [{min_x},{max_x}] exceed playfield [0,{limit}]")
        if cam.get("mode") == "locked":
            lock_x = cam.get("lock_x", 0)
            if not (min_x <= lock_x <= max_x):
                raise ValueError(f"$.scene.camera.lock_x: {lock_x} outside [{min_x},{max_x}]")
        if cam.get("mode") == "deadzone":
            left_m = cam.get("left_margin", 64)
            right_m = cam.get("right_margin", 160)
            if left_m >= right_m:
                raise ValueError("$.scene.camera: left_margin must be less than right_margin")

    rules = spec.get("rules", {})
    result = dict(entities=rows, frames=frames, objective=dict(obj, require_mask=require_mask),
                  rules=dict(immunity_ticks=rules.get("immunity_ticks", 75),
                             hazard_damage=rules.get("hazard_damage", 1),
                             stomp_bounce=rules.get("stomp_bounce", 48)),
                  max_actor_tiles_per_line=8 + 4 * len(rows))
    if cam is not None:
        result["camera"] = dict(cam)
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
    import ui_art  # ui_art reads the schema, which reads this module
    yield from ui_art.title_declarations(game)
    if "prompts" in info:
        lookup = [0] * (1 << len(entities))
        for index, mask in enumerate(info["prompts"]["masks"], 1):
            for events in range(len(lookup)):
                if events & mask == mask:
                    lookup[events] = index
        yield "#define SCENE_PROMPTS 1"
        yield "const u16 sc_prompt[]={" + ",".join(map(str, lookup)) + "};"
    yield f"#define SCENE_COUNT {len(entities)}"
    # Genre kits run their own camera and lives, so kit games omit these.
    if "camera_lead" in spec:
        yield f"#define SCENE_LEAD {spec['camera_lead']}"
    if "hearts" in spec:
        yield f"#define SCENE_HEARTS {spec['hearts']}"
    yield f"#define SCENE_GOAL {spec['objective']['collect']}"
    yield f"#define SCENE_EXIT {int(spec['objective']['finish'] == 'exit')}"
    yield f"#define SCENE_REQUIRE {info['objective']['require_mask']}"
    yield f"#define SCENE_IMMUNITY {info['rules']['immunity_ticks']}"
    yield f"#define SCENE_DAMAGE {info['rules']['hazard_damage']}"
    yield f"#define SCENE_BOUNCE {info['rules']['stomp_bounce']}"
    cam = spec.get("camera")
    if cam is not None:
        yield f"#define SCENE_CAM_MODE {CAMERAS.index(cam.get('mode', 'follow'))}"
        if "lock_x" in cam:
            yield f"#define SCENE_CAM_LOCK {cam['lock_x']}"
        if "left_margin" in cam:
            yield f"#define SCENE_CAM_LEFT {cam['left_margin']}"
        if "right_margin" in cam:
            yield f"#define SCENE_CAM_RIGHT {cam['right_margin']}"
        if "min_x" in cam:
            yield f"#define SCENE_CAM_MIN {cam['min_x']}"
        if "max_x" in cam:
            yield f"#define SCENE_CAM_MAX {cam['max_x']}"
        if "max_speed" in cam:
            yield f"#define SCENE_CAM_SPEED {cam['max_speed']}"
    if any(r["until"] for r in info["entities"]):
        yield "#define SCENE_UNTIL 1"
        yield "const s16 sc_until[]={" + ",".join(str(r["until"]) for r in info["entities"]) + "};"
    if any(e.get("counts") for e in entities):
        yield "#define SCENE_COUNTS 1"
        yield "const s16 sc_counts[]={" + ",".join(str(int(bool(e.get("counts")))) for e in entities) + "};"
    if any(p.get("palette", 2) != 2 for p in phases):
        yield "#define SCENE_PALETTES 1"
        yield "const s16 sc_pal[]={" + ",".join(str(p.get("palette", 2)) for p in phases) + "};"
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
