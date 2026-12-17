"""Multi-level progression, upgrades, combat and SRAM saves compiler for scene projects."""
import scene

UPGRADES = ("speed", "jump", "heart", "shot")


def has_world(game):
    spec = game.get("scene", {})
    return bool(spec.get("levels") or spec.get("saves") or spec.get("combat") or
                any(e.get("grants") for e in spec.get("entities", [])))


def resolve_levels(game):
    spec = game["scene"]
    raw_levels = spec.get("levels")
    if not raw_levels:
        return [
            dict(
                id="level_1",
                name=game.get("district", "STAGE 1")[:11],
                dialogue=spec.get("instruction", ""),
                distance=game["distance"],
                water_line=spec.get("graphics", {}).get("water", {}).get("line", 0),
                objective=spec["objective"],
                entities=spec["entities"],
            )
        ]
    levels = []
    seen = set()
    for idx, lv in enumerate(raw_levels):
        lid = lv["id"]
        if lid in seen:
            raise ValueError(f"$.scene.levels[{idx}].id: duplicate level {lid}")
        seen.add(lid)
        dist = lv.get("distance", game["distance"])
        if dist > game["distance"] or dist < 256:
            raise ValueError(f"$.scene.levels[{idx}].distance: {dist} must be in [256, {game['distance']}]")
        levels.append(
            dict(
                id=lid,
                name=lv["name"],
                dialogue=lv.get("dialogue", spec.get("instruction", "")),
                distance=dist,
                water_line=lv.get("water_line", spec.get("graphics", {}).get("water", {}).get("line", 0)),
                tint=lv.get("tint"),
                objective=lv["objective"],
                entities=lv["entities"],
            )
        )
    return levels


def describe(game):
    if not has_world(game):
        return None
    spec = game["scene"]
    levels = resolve_levels(game)
    base_frames = {}
    level_reports = []
    for idx, lv in enumerate(levels):
        sub_scene = dict(
            spec,
            objective=lv["objective"],
            entities=lv["entities"],
        )
        sub_scene.pop("levels", None)
        sub_scene.pop("prompts", None)
        sub_game = dict(game, distance=lv["distance"], scene=sub_scene)
        info = scene.describe(sub_game)
        for frame in info["frames"]:
            if frame not in base_frames:
                if len(base_frames) == len(scene.SLOTS):
                    raise ValueError(f"$.scene.levels[{idx}]: total unique object frames exceed {len(scene.SLOTS)}")
                base_frames[frame] = scene.SLOTS[len(base_frames)]
        level_reports.append(dict(
            id=lv["id"],
            name=lv["name"],
            dialogue=lv["dialogue"],
            distance=lv["distance"],
            water_line=lv["water_line"],
            entities=len(lv["entities"]),
            objective=info["objective"],
            upgrades=[e["grants"] for e in lv["entities"] if e.get("grants")],
        ))
    return dict(
        version=1,
        levels=level_reports,
        saves=bool(spec.get("saves", False)),
        combat=bool(spec.get("combat", {}).get("enabled", False)),
        frames=base_frames,
    )


def declarations(game):
    info = describe(game)
    if not info:
        return
    spec = game["scene"]
    levels = resolve_levels(game)
    frames = info["frames"]
    yield "#define HAS_SCENE_WORLD 1"
    yield f"#define SCENE_LEVELS {len(levels)}"
    if info["saves"]:
        yield "#define HAS_SCENE_SAVES 1"
    if info["combat"]:
        yield "#define SCENE_COMBAT_ALWAYS 1"
    yield "#define SCENE_HAS_COMBAT 1"
    if "weapon" in game.get("art", {}):
        yield "#define HAS_SCENE_WEAPON 1"
    if spec.get("hud_frame"):
        yield "#define HAS_HUD_FRAME 1"

    all_entities = []
    lvl_base = []
    lvl_count = []
    lvl_goal = []
    lvl_exit = []
    lvl_req = []
    lvl_dist = []
    lvl_water = []
    all_requires = []
    all_until = []
    all_counts = []
    all_grants = []

    for lv in levels:
        sub_scene = dict(spec, objective=lv["objective"], entities=lv["entities"])
        sub_scene.pop("levels", None)
        sub_scene.pop("prompts", None)
        sub_game = dict(game, distance=lv["distance"], scene=sub_scene)
        lv_info = scene.describe(sub_game)
        resolved = scene.resolve(sub_scene)
        lvl_base.append(len(all_entities))
        lvl_count.append(len(resolved))
        lvl_goal.append(lv["objective"]["collect"])
        lvl_exit.append(int(lv["objective"]["finish"] == "exit"))
        lvl_req.append(lv_info["objective"]["require_mask"])
        lvl_dist.append(lv["distance"])
        lvl_water.append(lv["water_line"])
        for e, row in zip(resolved, lv_info["entities"]):
            all_entities.append(e)
            all_requires.append(row["requires"])
            all_until.append(row["until"])
            all_counts.append(int(bool(e.get("counts"))))
            g = e.get("grants")
            all_grants.append((1 << UPGRADES.index(g)) if g else 0)

    phases, first, following = scene.programs(all_entities, "components" in spec)
    yield f"#define SCENE_TOTAL_ENTITIES {len(all_entities)}"
    for key, data in (
        ("lvl_base", lvl_base),
        ("lvl_count", lvl_count),
        ("lvl_goal", lvl_goal),
        ("lvl_exit", lvl_exit),
        ("lvl_req", lvl_req),
        ("lvl_dist", lvl_dist),
        ("lvl_water", lvl_water),
        ("w_origin_x", [e["x"] for e in all_entities]),
        ("w_origin_y", [e["y"] for e in all_entities]),
        ("w_start", first),
        ("w_next", following),
        ("w_requires", all_requires),
        ("w_until", all_until),
        ("w_counts", all_counts),
        ("w_grants", all_grants),
        ("w_layer", [{"p1": 1, "p2": 2, "team": 3}[e["collider"]["layer"]] for e in all_entities]),
        ("w_width", [e["collider"]["half_width"] + 7 for e in all_entities]),
        ("w_height", [e["collider"]["half_height"] + 14 for e in all_entities]),
        ("w_effect", [scene.EFFECTS.index(p["effect"]) for p in phases]),
        ("w_slot", [frames[p["frame"]] for p in phases]),
        ("w_pal", [p.get("palette", 2) for p in phases]),
        *((f"w_{k}", [p[k] for p in phases]) for k in ("dx", "dy", "ticks")),
    ):
        yield "const s16 sc_" + key + "[]={" + ",".join(map(str, data)) + "};"
