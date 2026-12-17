"""Produce the seven-stage Libération proposal from pinned source scripts, offline."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "games/liberation"
PATCHES = ROOT / "patches"
# Each entry chooses original backdrop, ground, room, postcard entrance, finale art and pacing.
DISTRICTS = {
    "montmartre": ("MONTMARTRE", None, None, "LA CUISINE", 676, "MOULIN FOU",
                    "pageant", "mill0 mill1 mill2 mill3", 105, 52, 49, 76),
    "metro": ("METRO - LIGNE 4", None, None, "POSTE CENTRAL", 2190, "DRAISINE",
              "draisine", "base fire hurt wreck", 190, 64, 61, 86),
    "seine": ("LA SEINE", None, None, "LA TIMONERIE", 2450, "CHAR LOURD",
              "tank", "0 1 2 2", 320, 72, 81, 106),
    "roofs": ("LES TOITS", "roofs", "ground2", "LE GRENIER", 1152, "DIRIGEABLE",
              "setpieces", "machines0 machines0 machines1 machines4", 108, 46, 52, 79),
    "rail": ("GARE DE LYON", "yard", "metro_ground", "LA CONSIGNE", 1436, "LOCOMOTIVE",
             "encore", "engine0 engine1 engine2 engine3", 230, 56, 60, 80),
    "sewers": ("SOUS PARIS", "vault", "wharf", "LA CITERNE", 1152, "POMPE NOIRE",
               "setpieces", "machines2 machines2 machines3 machines5", 156, 62, 68, 110),
    "champ": ("CHAMP DE MARS", "tour", "ground2", "LA RADIO", 1912, "LE LEVIATHAN",
              "city", "leviathan0 leviathan1 leviathan2 leviathan3", 235, 47, 53, 74),
}
STREETS = {
    "roofs": "GRENIERS|OUVERTURE|TUILES|LE VIDE|VERRIERE|PIERRE|CORNICHE|PASSERELLE|CLOCHERS|LUCARNES|CHEMINEES|LE FAITE|LE CIEL|NACELLE",
    "rail": "ARRIVEE|FRET|BAGAGES|LES VOIES|SIGNAUX|VERROU|LE DEPOT|TRIAGE|HANGAR|LA HALLE|QUAI EST|VAPEUR|AIGUILLAGE|LES RAILS|EXPRESS",
    "sewers": "EGOUTS|CANAL|LA FUITE|LAMPES|SIPHON|ECLUSE|TUYAUX|BASSIN|BRUME|GALERIE|LE PUITS|LES VANNES|LA CUVE|POMPERIE",
    "champ": "LE PARC|ALLEE|GRILLES|MARRONNIERS|TOUR EIFFEL|PARVIS|PELOUSE|LE POSTE|PILIERS|ESPLANADE|LES ARCS|LES FERS|LE PIED|SOMMET|LIBERATION",
}
PROPS = {
    "lamp": ("props", "2", 22), "drum": ("destr", "1", 19),
    "crates": ("destr", "4", 36), "cratesOld": ("destr", "4", 48),
    "car": ("destr", "0", 106), "cart": ("setpieces", "traffic6", 80),
    "barricade": ("props", "6", 90), "scaffold": ("destr", "3", 74),
    "pier": ("decks", "post", 9), "awning": ("props", "3", 39),
    "walk": ("decks", "bridge", 100), "column": ("props", "3", 30),
}


def read(name):
    return json.loads((ROOT / name).read_text())


def save(name, data):
    (PATCHES / (name + ".json")).write_text(json.dumps(data, indent=2) + "\n")


def place(page, local, y):
    """Separate stacked actors onto adjacent edges of two walkable platforms."""
    ledges = page["platforms"]
    a, b = max(0, local - 35), min(255, local + 35)
    for ledge in ledges:
        if ledge[1] < a or b < ledge[0]:
            continue
        if y == ledge[2]:
            ledge[0], ledge[1] = min(a, ledge[0]), max(b, ledge[1])
            return
        center = (ledge[0] + ledge[1]) // 2
        mid = (center + local) // 2
        if local > center:
            ledge[1], a = mid, mid + 1
        else:
            b, ledge[0] = mid, mid + 1
    ledges.append([a, b, y])
    ledges.sort()


def district(index, key, data):
    title, sky, ground, room, door, boss, atlas, poses, hp, bell, stall, reverse = DISTRICTS[key]
    events = data["events"]
    by = lambda kind: [e for e in events if e["type"] == kind]
    stops = by("hostage")
    pickups = {e["drop"]: e for e in reversed(stops)}
    trucks = [dict(source=e["id"], at=e["at"], troops=e["troops"]) for e in by("truck")]
    post = read("reference/reinforcements.json")["districts"][key]["outpost"]
    patrol = dict(convoy=dict(version=1, atlas="truck", trucks=trucks,
                               outpost=dict(x=post["x"], top=post["top"]),
                               finale="engine" if key == "rail" else data["boss"],
                               rides=[dict(source=e["id"], at=e["at"], x=e["x"], model=e.get("model","traction"))
                                      for e in by("traction")],
                               rewards=[e["drop"] for e in stops]))
    def outpost(pages):
        x = post["x"]
        pages[x // 256]["scenery"].append(dict(atlas="outposts", frame=str(index),
            left=min(200, max(0, x % 256 - 28)), width=56, bottom=190))
    if not index:
        pages = read("districts/patrol/patch.json")["sections"]["pages"]
        outpost(pages)
        return dict(patrol=patrol, sections=dict(pages=pages))
    count = (events[-1]["x"] + 255) // 256
    if key in ("metro", "seine"):
        old = read("districts/" + key + "/patch.json")
        pages = old["sections"]["pages"]
        for page in pages:
            page.update(platforms=[], exit="open")
        while len(pages) < count:
            pages.append(dict(name=boss, material="timber", shift=0, platforms=[], scenery=[], exit="open"))
        art = old["art"]
        tint = old["facade_tint"]
    else:
        pages = [dict(name=name, material="timber", shift=0, platforms=[], scenery=[], exit="open")
                 for name in STREETS[key].split("|")[:count]]
        assert len(pages) == count, key
        art = dict(sky=sky, sky_crop=[0, 0, 624, 120], street=sky,
                   street_crop=[0, 109, 624, 121], street_repeat="panorama", ground=ground)
        tint = dict(rgb={"roofs": "66485a", "rail": "433449", "sewers": "13353e",
                         "champ": "684334"}[key], percent=24)
        for kind, x in data["props"]:
            if kind not in PROPS:
                continue
            sheet, cel, width = PROPS[kind]
            page = pages[x // 256]
            page["scenery"].append(dict(atlas=sheet, frame=cel, width=width, bottom=190,
                                        left=min(256 - width, max(0, x % 256 - width // 2))))
    outpost(pages)
    art.update(street_bands=None, passing_frame=None, passing_rise=None, car="traction")
    pages[-1]["exit"] = pages[-2]["exit"] = "rescue"
    place(pages[door // 256], door % 256, 161)
    posts = []
    for e in events:
        if e["type"] not in ("soldier", "officer"):
            continue
        x = e["x"]
        p = dict(source=e["id"], x=x, idle=e.get("gag", "watch"))
        if "partner" in e:
            p["partner"] = e["partner"]
        if e.get("nade"):
            p["role"] = "thrower"
        elif e["type"] == "officer":
            p["role"] = "officer"
        if e.get("onTop"):
            paired = any(o["id"] != e["id"] and o.get("onTop") and abs(x - o["x"]) < 32 for o in events)
            p["perch"] = (159 if e.get("top") == "low" else 128) if paired else 161
            place(pages[x // 256], x % 256, p["perch"])
        if e.get("parachute"):
            p["descent"] = dict(camera=e["at"] + 96, delay=e["delay"], drift=e["drift"])
        if e.get("enter"):
            cue = min(x, max(x - 271, e["at"] + 224))
            p["entry"] = dict(camera=cue, start=max(x + 36, cue + 260), delay=e.get("delay", 0))
        posts.append(p)
    riders = [dict(source=e["id"], at=e["at"], x=e["x"], camera=e["at"] + 224) for e in by("sidecar")]
    walls = [dict(source=e["id"], at=e["at"], x=e["x"]) for e in by("mg")]
    spread = pickups.get("shotgun")
    patrol.update(posts=sorted(posts, key=lambda p: p["x"]), ride=None, lookahead=None,
                  barriers=dict(atlas="props", posts=walls) if walls else None,
                  sidecar=dict(riders[0], atlas="sidecar", followups=riders[1:] or None) if riders else None,
                  spread=dict(source=spread["id"], at=spread["at"], x=spread["x"], items="items2") if spread else None,
                  specials=dict(heavy_at=pickups["heavy"]["x"]))
    interior = dict(name=room, background="room" + str(index), card=dict(frame="postcards" + str(index)))
    return dict(district=title, distance=count * 256, rescue=[e["x"] for e in stops], postcard=door,
                art=art, facade_tint=tint, vehicle=dict(start=by("traction")[0]["x"]), patrol=patrol,
                sections=dict(room=interior, pages=pages, upper_rescues=[]),
                finale=dict(name=boss, atlas=atlas, poses=poses.split(), hp=hp,
                            bell=bell, stall=stall, reverse=reverse))


def arrivals(effects):
    """Keep authored delays. The last group member sets the camera lead."""
    clocks = {
        "montmartre": [dict(camera=844, sources=[10])],
        "seine": [dict(camera=2750, sources=[27])],
        "roofs": [dict(camera=2353, sources=[22, 23, 24])],
    }
    return dict(effects, stages=[dict(stage, countdowns=clocks[stage["id"]])
                if stage["id"] in clocks else stage for stage in effects["stages"]])


def high_route(key, data, pages):
    """Keep the source route objective and restore two Montmartre climbs.

    Heights are screen-space SNES feet. Every raised rescue has an exit
    check on the same page so a missed jump never costs a long backtrack.
    """
    stops = [e["x"] for e in data["events"] if e["type"] == "hostage" and e.get("route")]
    if len(stops) != 1:
        raise ValueError(f"{key}: expected one source route rescue")
    center = stops[0]
    if not any(x == center and prop in ("awning", "walk", "pier") for prop, x in data["props"]):
        raise ValueError(f"{key}: missing rescue support at {center}")
    # Page, then a list of [left, right, top] one-way landings.
    landings = {
        "montmartre": {8: [[70, 177, 163]], 16: [[6, 58, 162], [68, 148, 136]]},
        "metro": {6: [[28, 142, 159]]},
        "seine": {6: [[119, 159, 159], [160, 199, 128]],
                  7: [[0, 79, 135], [139, 255, 161]]},
        "roofs": {3: [[154, 236, 162]], 4: [[0, 69, 134], [93, 163, 161]]},
        "rail": {4: [[98, 218, 159]]},
        "sewers": {3: [[34, 112, 161], [139, 246, 132]]},
        "champ": {4: [[46, 153, 160]]},
    }
    if key == "montmartre":
        stops.extend([2150, 4180])
    for index, ledges in landings[key].items():
        pages[index]["platforms"] = ledges
    for x in stops:
        pages[x // 256]["exit"] = "rescue"
    return dict(sections=dict(pages=pages, upper_rescues=stops))


def gallery():
    def item(name, detail, atlas, key, length=1):
        return dict(name=name, detail=detail, atlas=atlas,
                    frames=[key] if length == 1 else [key+str(n) for n in range(length)])

    crew = [
        item("LUCIEN", "ALL ROUNDER", "cast", "lucienrun", 16),
        item("JOSETTE", "ALL ROUNDER", "cast", "josetterun", 16),
        item("MARCEL", "HIGH JUMP", "stride", "lucienextra", 16),
        item("CAMILLE", "FAST RUN", "stride", "josetteextra", 16),
    ]
    rides = [item("TRACTION", "MONTMARTRE", "traction", "base")]
    for label, key, district in (("SIDECAR", "moto", "LE METRO"), ("BLINDE", "blind", "LA GARE"),
                                 ("TRAMWAY", "tram", "MONTMARTRE"), ("CANOT", "launch", "LA SEINE"),
                                 ("AVION", "wing", "LES TOITS")):
        rides.append(item(label, district, "pageant", key, 4))
    names = ["MONTMARTRE", "LE METRO", "LA SEINE", "LES TOITS", "LA GARE", "LES VOUTES", "TOUR EIFFEL"]
    cards = [item(names[i], data[3], "encore", f"postcards{i}") for i,data in enumerate(DISTRICTS.values())]
    return dict(map="plan",crew=crew,vehicles=rides,cards=cards)


def selectable(album):
    roster = dict(atlas="stride", pin="08a5e35ef51a20b6492d9e7d4ac161425c598e91eebf97ba5d19a10338b54981",
                  extras=[
                      dict(actor="marcel", strides="lucienextra", jump=75, bonus=0,
                           colors="ffe7ad ffb667 e57839 70e8b0 bd4528 995537 1ab087 116f66 b2321c 622b22 434057 441827 144340 102839 100818".split()),
                      dict(actor="camille", strides="josetteextra", jump=66, bonus=7,
                           colors="fff0ac ffb954 f18a28 ffda27 bd5830 8e4231 6b68c9 413880 802e22 642736 532341 461329 24194d 251329 100818".split())
                  ])
    return dict(album, gallery=dict(album["gallery"], roster=roster),
                extra_suites=[*album["extra_suites"], "crew"])


def main():
    source = read("reference/missions.json")
    stages = []
    for index, key in enumerate(DISTRICTS):
        name = "paris-" + key
        save(name, district(index, key, source["districts"][key]))
        stages.append(dict(id=key, district="patrol", patches=["montmartre-score", name]))
    save("paris-seven", dict(suite="seven", stages=stages))
    ending = dict(suite="seven", stages=stages, epilogue=[
        "25 AOUT 1944", "THE BELLS OF PARIS", "RING OUT AGAIN", "THE CITY IS FREE",
    ])
    save("paris-ending", ending)
    effects = dict(ending, effects="sparks", meter="vblank")
    save("paris-effects", effects)
    save("paris-arrivals", arrivals(effects))
    traffic = dict(arrivals(effects), traffic_layer="bg2", edge_hits="recoil")
    save("paris-traffic", traffic)
    scored = [dict(s, patches=[s["id"] + "-score", *s["patches"][1:]]) for s in traffic["stages"]]
    music = dict(traffic, stages=scored, extra_suites=["music"])
    save("paris-music", music)
    climbs = []
    for s in scored:
        key = s["id"]
        name = "height-" + key
        pages = read(f"patches/paris-{key}.json")["sections"]["pages"]
        save(name, high_route(key, source["districts"][key], pages))
        climbs.append(dict(s, patches=[*s["patches"], name]))
    # Start the approach before the second gun so the first guard clears
    # the firing lane before the next guard and the sidecar volley coincide.
    climbs[0]["countdowns"] = [*climbs[0]["countdowns"], dict(camera=2752, sources=[30])]
    heights = dict(music, suite="heights", stages=climbs)
    save("paris-height", heights)
    for kind, frame in (("fan", "machines6"), ("gauge", "machines7")):
        save("part-" + kind, dict(finale=dict(component=dict(
            atlas="setpieces", frame=frame, hp=8, stun=55))))
    machines = []
    for stage in climbs:
        boss = source["districts"][stage["id"]]["boss"]
        attachment = "part-fan" if boss in ("mill", "dirigible") else "part-gauge"
        machines.append(dict(stage, patches=[*stage["patches"], attachment]))
    parts = dict(heights, stages=machines, suite="parts")
    save("paris-parts", parts)
    attacks = []
    for stage in machines:
        style = {"roofs": "dive", "sewers": "surge"}.get(stage["id"])
        if style:
            save(style, dict(finale=dict(attack=style)))
            stage = dict(stage, patches=[*stage["patches"], style])
        attacks.append(stage)
    assault = dict(parts, stages=attacks, extra_suites=["music", "assault"])
    save("paris-assault", assault)

    def front(camera, objective, orders):
        return dict(camera=camera, objective=objective, waves=len(orders.split()), attacks=orders.split())

    streets = [dict(attacks[0], fronts=[
        front(256, "escort", "east west drop pincer"),
        front(1090, "defend", "east west drop pincer west pincer drop pincer"),
        dict(front(1490, "relay", "west east pincer drop east drop pincer"), ledge=1680),
        front(4250, "escort", "drop pincer west pincer drop pincer"),
    ]), *attacks[1:]]
    save("paris-couriers", dict(assault, suite="couriers", stages=streets))
    save("paris-regroup", dict(assault, suite="regroup", stages=streets, rally="regroup"))
    charges = list(streets)
    for i, key, phases in (
        (0, "windmill", [(52, 49, 76, "shell"), (44, 44, 108, "high"), (38, 36, 84, "low")]),
        (4, "express", [(56, 60, 80, "shell"), (48, 48, 76, "double"), (38, 38, 74, "double_drop")]),
    ):
        pattern = [dict(bell=b, stall=s, reverse=r, counter=c) for b, s, r, c in phases]
        save(key, dict(finale=dict(attack="charge", pattern=pattern)))
        charges[i] = dict(streets[i], patches=[*streets[i]["patches"], key])
    duels = dict(assault, suite="charges", stages=charges, rally="regroup")
    save("paris-charges", duels)
    journal = dict(duels, title_menu="checkpoint", extra_suites=[*duels["extra_suites"], "journal"])
    save("paris-journal", journal)
    tour = dict(journal, title_menu="tour", extra_suites=[*journal["extra_suites"], "tour"])
    save("paris-tour", tour)

    def phase(percent, *moves):
        return dict(percent=percent, moves=[dict(action=key, period=n) for key, n in moves])

    battles = list(charges)
    for i, key, cycles in (
        (1, "railcar", [
            phase(100, ("ram", 185), ("burst", 135), ("shell", 135)),
            phase(40, ("troops", 324), ("burst", 120), ("ram", 185), ("shell", 100), ("ram", 185))]),
        (2, "siege", [
            phase(100, ("burst", 140), ("shell", 140)),
            phase(68, ("push", 110), ("burst", 140), ("shell", 140)),
            phase(33, ("push", 110), ("shell", 95), ("burst", 120), ("shell", 95), ("shell", 95))]),
        (6, "leviathan", [
            phase(100, ("stomp", 196), ("pulse", 196), ("vent", 196)),
            phase(67, ("pulse", 182), ("stomp", 182), ("vent", 182), ("stomp", 182)),
            phase(32, ("vent", 168), ("pulse", 168), ("stomp", 168))]),
    ):
        save(key, dict(finale=dict(attack="sequence", cycles=cycles)))
        battles[i] = dict(charges[i], patches=[*charges[i]["patches"], key])
    arenas = dict(tour, stages=battles, suite="arenas", extra_suites=["charges", "music", "assault", "journal"])
    save("paris-arenas", arenas)
    collection = dict(arenas, gallery=gallery(), extra_suites=[*arenas["extra_suites"], "gallery"])
    save("paris-gallery", collection)
    save("paris-arcade", dict(collection, marquee="masthead", suite="marquee",
                              extra_suites=["journal", "gallery"]))
    archived = dict(collection, marquee="masthead",
                    extra_suites=[*collection["extra_suites"], "marquee", "collection"])
    save("paris-collection", archived)
    album = dict(archived, gallery=dict(archived["gallery"], postcards="lifetime"),
                 extra_suites=[*archived["extra_suites"], "album"])
    save("paris-album", album)
    crew = selectable(album)
    save("paris-crew", crew)
    save("paris-timing", dict(crew, sprite_writer="packed", rescue_index="pages"))


if __name__ == "__main__":
    main()
