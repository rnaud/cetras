"""Compose district proposals and measure a single cartridge's asset banks."""
import hashlib
import json

import convoy
import gallery
import crew
import marquee
import fronts
from art import album_rows, checkpoint_intro, checkpoint_menu, compile_art, ending_rows, VRAM
from score import arcade_sfx_bank
from contract import ART, array, check_game, digest, merge, number, obj, string, validate
from play import inputs
from streampack import asset_items, bank_plan, BANK

STAGE = obj(id=ART)
STAGE["properties"].update(
    fronts=fronts.FRONTS, countdowns=array(obj(camera=number(0, 7936), sources=array(number(1, 65535), 1, 32)), 1, 32),
    district=ART, patches=array(string("^[a-z][a-z0-9_-]{0,47}$"), 0, 16)
)
SCHEMA = obj(
    version={"const": 1},
    capacity_kib={"enum": [256, 512, 1024, 2048, 4096]},
    reserve_banks=number(1, 127),
    target_stages=number(1, 32),
    tile_storage={"enum": ["pages", "shared"]},
    stages=array(STAGE, 1, 32),
)
# Optional alternate recordings let longer proposals coexist with captured campaigns.
SCHEMA["properties"]["suite"] = ART
SCHEMA["properties"]["extra_suites"] = array(ART, 1, 9)
SCHEMA["properties"]["epilogue"] = array(string("^[A-Z0-9][A-Z0-9 ]{0,19}$"), 4, 4)
SCHEMA["properties"]["effects"] = {"enum": ["sparks"]}
SCHEMA["properties"]["edge_hits"] = {"enum": ["recoil"]}
SCHEMA["properties"]["traffic_layer"] = {"enum": ["bg2"]}
SCHEMA["properties"]["rally"] = {"enum": ["regroup"]}
SCHEMA["properties"]["title_menu"] = {"enum": ["checkpoint", "tour"]}
SCHEMA["properties"]["gallery"] = gallery.SCHEMA
SCHEMA["properties"]["marquee"] = ART
SCHEMA["properties"]["rescue_index"] = {"enum": ["pages"]}
SCHEMA["properties"]["sprite_writer"] = {"enum": ["packed"]}
SCHEMA["properties"]["combat_overhaul"] = {"enum": ["arcade"]}
SCHEMA["properties"]["meter"] = {"enum": ["vblank"]}


def config(project, patch=None):
    value = json.loads((project / "campaign.json").read_text())
    if patch is not None:
        value = merge(value, patch)
    return check_spec(value)


def check_spec(value):
    validate(value, SCHEMA)
    stages = value["stages"]
    if "marquee" in value and "gallery" not in value:
        raise ValueError("$.marquee: requires the gallery title menu")
    if "gallery" in value:
        if value.get("title_menu") != "tour" or len(stages) != 7:
            raise ValueError("$.gallery: requires the seven-district tour menu")
        gallery.check(value["gallery"])
        if "roster" in value["gallery"]:
            if value["gallery"].get("postcards") != "lifetime" or "marquee" not in value:
                raise ValueError("$.gallery.roster: requires lifetime postcards and a marquee")
            crew.labels(value["gallery"])
    if "epilogue" in value and not 2 <= len(stages) <= 7:
        raise ValueError("$.epilogue: requires 2..7 districts")
    if "title_menu" in value and not 2 <= len(stages) <= 7:
        raise ValueError("$.title_menu: requires 2..7 districts")
    if len(stages) > value["target_stages"]:
        raise ValueError("$.target_stages: fewer than declared stages")
    if len({s["id"] for s in stages}) != len(stages):
        raise ValueError("$.stages: expected distinct stage IDs")
    return value


def read_patch(project, relative, label):
    path = project.resolve() / relative
    if path.resolve() != path:
        raise ValueError(f"{label}: patch must stay in this project")
    value = json.loads(path.read_text())
    if not isinstance(value, dict):
        raise ValueError(f"{label} patch must be an object")
    return value


def district(project, key):
    validate(key, ART, "--district")
    relative = f"districts/{key}/patch.json"
    overlay = read_patch(project, relative, "--district")
    validate(overlay.get("format"), {"const": 1}, "$.format")
    return overlay, project / "districts" / key


def resolve(project, base, spec, name):
    for index, stage in enumerate(spec["stages"]):
        if stage["id"] == name:
            break
    else:
        raise ValueError(f"--stage: unknown stage {name}")
    game, suite = base, project
    if "district" in stage:
        overlay, suite = district(project, stage["district"])
        game = merge(game, overlay)
    for key in stage.get("patches", []):
        game = merge(game, read_patch(project, f"patches/{key}.json", key))
    game = merge(game, {"sections": {"tile_storage": spec["tile_storage"]}})
    info = dict(stage_id=name, stage_index=index, campaign_revision=digest(spec),
                base_revision=digest(base))
    if "district" in stage:
        info["district_id"] = stage["district"]
    return game, suite, info


def recordings(suite):
    return {p.stem: json.loads(p.read_text()) for p in sorted((suite / "replays").glob("*.json"))}


def snapshot(project, spec):
    """Read all authored inputs exactly once, including inherited properties."""
    base = json.loads((project / "game.json").read_text())
    stages = []
    for i, entry in enumerate(spec["stages"]):
        try:
            game, suite, _ = resolve(project, base, spec, entry["id"])
            stages.append(dict(game=game, replays=recordings(suite)))
        except (ValueError, OSError, KeyError) as exc:
            raise ValueError(f"$.stages[{i}] ({entry['id']}): {exc}") from exc
    folder = project / "campaign"
    if "suite" in spec:
        folder = folder / spec["suite"]
    cases = recordings(folder)
    if "suite" in spec and not cases:
        raise ValueError(f"$.suite: no campaign/{spec['suite']}/replays/*.json")
    for index, key in enumerate(spec.get("extra_suites", [])):
        more = recordings(project / "campaign" / key)
        overlap = sorted(cases.keys() & more.keys())
        if overlap:
            raise ValueError(f"$.extra_suites[{index}]: duplicate replay {overlap[0]}")
        if not more:
            raise ValueError(f"$.extra_suites[{index}]: no campaign/{key}/replays/*.json")
        cases.update(more)
    return dict(spec=spec, stages=stages, replays=cases)


def replay_hashes(cases):
    if not isinstance(cases, dict):
        raise ValueError("expected named controller scripts")
    for case in cases.values():
        inputs(case)
    return {name: digest(case) for name, case in cases.items()}


def assemble(source, art, compiled, layout=False, restored=None):
    """Use original art for compilation, or extracted ROM blobs for offline auditing."""
    spec = check_spec(source["spec"])
    if len(source["stages"]) != len(spec["stages"]):
        raise ValueError("$.stages: input count differs from manifest")
    unique, links, stages = {}, {}, []
    total = 0
    routes = replay_hashes(source["replays"])
    extended = any("fronts" in row for row in spec["stages"])
    if "rally" in spec and not extended:
        raise ValueError("$.rally: requires street fronts")
    if extended and "effects" not in spec:
        raise ValueError("$.effects: street fronts require sparks for the extended sprite list")
    if "title_menu" in spec:
        # The first stage owns the menu, including later district names and totals.
        for stage in source["stages"]:
            check_game(stage["game"])
        menu = checkpoint_menu(source["stages"], spec["title_menu"] == "tour")
        if "marquee" in spec:
            menu = marquee.strips(menu)
    for i, entry in enumerate(spec["stages"]):
        name = entry["id"]
        try:
            stage = source["stages"][i]
            game = stage["game"]
            if "title_menu" not in spec:
                check_game(game)
            convoy.countdowns(game, entry)
            fronts.check(entry, game)
            if spec.keys() & {"epilogue", "effects", "meter", "sprite_writer", "rescue_index",
                              "traffic_layer", "edge_hits", "title_menu", "combat_overhaul"} and "convoy" not in game.get("patrol", {}):
                raise ValueError("campaign presentation requires linked patrol stages")
            if game["sections"]["tile_storage"] != spec["tile_storage"]:
                raise ValueError("tile storage differs from manifest")
            cases = replay_hashes(stage["replays"])
            if not cases:
                raise ValueError("no replays/*.json")
            if restored is None:
                proceed = "START TO REPLAY" if len(spec["stages"]) <= 7 else None
                if i + 1 < len(spec["stages"]):
                    following = spec["stages"][i + 1]["id"].upper().replace("_", " ")
                    proceed = "START  " + following if len(following) <= 21 else "START  NEXT DISTRICT"
                blobs = compile_art(game, art, proceed, traffic_layer=spec.get("traffic_layer"),
                                    couriers=extended and (not i or "fronts" in entry),
                                    combat_overhaul=spec.get("combat_overhaul"))
                if not i and len(spec["stages"]) <= 7:
                    blobs["albumrow"] = album_rows(len(spec["stages"]))
                    if "combat_overhaul" in spec:
                        blobs.update(arcade_sfx_bank())
                    if "epilogue" in spec:
                        rescue_total = sum(len(s["game"]["rescue"]) for s in source["stages"])
                        blobs["endcards"] = ending_rows(blobs["clearmap"], spec["epilogue"],
                                                        len(spec["stages"]), rescue_total)
            else:
                blobs = restored[i]
                if ("traffic_layer" in spec) != ("trafficflash" in blobs):
                    raise ValueError("traffic layer disagrees with campaign")
                if not i and ("epilogue" in spec) != ("endcards" in blobs):
                    raise ValueError("ending asset disagrees with campaign")
            if spec.get("title_menu") == "tour":
                if game["distance"] != 256 * len(blobs["sources"]):
                    raise ValueError("tour requires a page-aligned arena")
            elif "scorecards" in blobs:
                raise ValueError("unexpected challenge cards")
            if "title_menu" in spec:
                if not i:
                    if restored is None:
                        blobs.update(menu)
                    if any(blobs.get(k) != data for k, data in menu.items()):
                        raise ValueError("checkpoint strips disagree with the campaign")
                if not i and "gallery" in spec:
                    if restored is None:
                        blobs.update(gallery.compile_gallery(art, spec["gallery"]))
                    gallery.verify(blobs, spec["gallery"])
                    if "roster" in spec["gallery"]:
                        if restored is None:
                            blobs.update(crew.compile_crew(art, game, spec["gallery"], blobs))
                        crew.verify(game, spec["gallery"], blobs)
                    elif "crewpal" in blobs:
                        raise ValueError("unexpected playable crew")
                elif "gpanel" in blobs:
                    raise ValueError("unexpected gallery assets")
                if "marquee" in spec:
                    if restored is None:
                        marquee.status(game, blobs)
                        if not i:
                            blobs.update(marquee.banner(art/(spec["marquee"]+".png")))
                    if blobs["hud"] != marquee.font():
                        raise ValueError("unexpected arcade font")
                    if not i and any(len(blobs.get(k,b"")) != n for k,n in
                                     (("banner",14368),("bannermap",2048),("bannerpal",256))):
                        raise ValueError("invalid title artwork size")
                    intro = marquee.title(menu)
                else:
                    if "banner" in blobs:
                        raise ValueError("unexpected title art")
                    intro = checkpoint_intro(blobs["intro"], menu, "gallery" in spec)
                if restored is None:
                    blobs["intro"] = intro
                if blobs["intro"] != intro:
                    raise ValueError("checkpoint title disagrees with the campaign")
            elif "choices" in blobs or "saves" in blobs:
                raise ValueError("unexpected checkpoint menu")
            if not i:
                signals = fronts.signals("rally" in spec) if extended else None
                if extended and restored is None:
                    blobs["signals"] = signals
                if blobs.get("signals") != signals:
                    raise ValueError("street prompts disagree with the campaign")
            if extended and (not i or "fronts" in entry) and len(blobs.get("runner", b"")) != 5120:
                raise ValueError("expected ten courier cells")
            compiled.append((game, blobs))
        except (ValueError, OSError, KeyError) as exc:
            raise ValueError(f"$.stages[{i}] ({name}): {exc}") from exc
        size = added = 0
        for key, data in asset_items(blobs):
            label = f"{name}.{key}"
            size += len(data)
            if data not in unique:
                unique[data] = label
                added += len(data)
            links[label] = unique[data]
        total += size
        vram = sum(len(blobs[key]) for key in VRAM)
        if "interior" in blobs:
            shared = sum(len(blobs[k]) for k in ("sky", "hudmap", "intro", "skymap"))
            room = sum(len(blobs[k]) for k in ("interior", "roommap", "roomhud"))
            vram += max(0, room - shared)
        stages.append(dict(
            id=name, district=game["district"], revision=digest(game),
            pages=len(blobs["sources"]), asset_bytes=size, added_bytes=added,
            peak_vram_bytes=vram, cases=len(cases), replay_revision=digest(cases),
        ))
    free, placed = bank_plan((key, data) for data, key in unique.items())
    available = spec["capacity_kib"] * 1024 // BANK
    reserved = spec["reserve_banks"]
    remaining = available - reserved - len(free)
    if remaining < 0:
        raise ValueError(f"$.capacity_kib: need {len(free)} asset banks and {reserved} reserved, "
                         f"have {available} banks")
    for data, key in unique.items():
        loc = placed[key]
        loc["bank"] = 0x80 + reserved + loc["bank"]
        loc["address"] = 0x8000 + loc.pop("offset")
        loc["sha256"] = hashlib.sha256(data).hexdigest()
    size = sum(map(len, unique))
    result = dict(
        campaign_revision=digest(spec), plan_sha256=digest([spec, stages, links, placed, routes]),
        campaign_replays=routes,
        linked=False, stages=stages, remaining_stages=spec["target_stages"] - len(stages),
        capacity_kib=spec["capacity_kib"], reserved_banks=reserved,
        asset_banks=len(free), remaining_banks=remaining, unused_bytes_in_asset_banks=sum(free),
        assets=len(links), unique_assets=len(unique), asset_bytes=size,
        duplicate_bytes=total - size, peak_vram_bytes=max(s["peak_vram_bytes"] for s in stages),
    )
    if spec.get("title_menu") == "tour":
        result["tour"] = dict(rush_load_frames=8, columns_per_frame=4, score_sram=[32, 64],
                              arenas=[s["game"]["distance"] - 256 for s in source["stages"]])
    if "gallery" in spec:
        result["gallery"] = dict(entries=17, frame_bytes=gallery.FRAME, max_transfer_bytes=3072,
                                 frame_vram_words=[0, 4096], paper_vram_word=12288,
                                 fleet_sram=[64, 76], shared_vram=True)
        if spec["gallery"].get("postcards") == "lifetime":
            result["gallery"].update(postcards="lifetime", journal_version=2)
        if "roster" in spec["gallery"]:
            result["gallery"]["roster"] = spec["gallery"]["roster"]
    if layout:
        result.update(placements=placed, references=links)
    return result


def plan(project, spec, layout=False):
    return assemble(snapshot(project, spec), project / "art", [], layout)
