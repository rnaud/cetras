"""Compile a district's road vehicles and contingent actors into patrol tables."""


def traffic(patrol):
    first = patrol.get("sidecar")
    riders = [first, *first.get("followups", [])] if first else []
    trucks = [dict(t, camera=t["at"] + 224, truck=True)
              for t in patrol["convoy"]["trucks"]]
    return sorted(riders + trucks, key=lambda e: e["camera"])


def actors(patrol):
    """Rows remain stable for the district. A missing arrival never takes a live slot."""
    rows = list(patrol["posts"])
    for index, vehicle in enumerate(traffic(patrol)):
        if not vehicle.get("truck"):
            continue
        stop = vehicle["at"] + 370
        for wave, offset in enumerate((138, 164, 190)):
            rows.append(dict(x=stop - offset, idle="watch", source=0,
                             role="thrower" if wave == 1 else "soldier",
                             entry=dict(camera=0, start=stop + 80, delay=0),
                             arrival=index * 4 + wave + 1))
    post = patrol["convoy"]["outpost"]
    x = post["x"]
    rows.append(dict(x=x, idle="watch", source=0, arrival=17, perch=post["top"]))
    for wave in (18, 19):
        rows.append(dict(x=x - 58, idle="watch", source=0, arrival=wave, role="thrower",
                         entry=dict(camera=0, start=x, delay=0)))
    return sorted(rows, key=lambda p: p["x"])


def countdowns(game, stage):
    """Return early camera cues by source event. Keep the district immutable."""
    groups = stage.get("countdowns", [])
    if not groups:
        return {}
    patrol = game.get("patrol", {})
    if "convoy" not in patrol:
        raise ValueError("countdowns require a convoy patrol")
    by_id = {p["source"]: p for p in patrol["posts"]}
    clocks = {}
    for i, group in enumerate(groups):
        # For a formation, do not start a later fall before the preceding
        # actor has entered. Allow one full cruise update between centers.
        edge = group["camera"]
        prior_delay = -1
        step = max(game["movement"]["speed"], (game["vehicle"]["speed16"]+15)//16)
        for j, key in enumerate(group["sources"]):
            path = f"countdowns[{i}].sources[{j}]"
            post = by_id.get(key, {})
            motion = post.get("entry", post.get("descent"))
            if not motion:
                raise ValueError(f"{path}: event {key} has no entrance")
            if key in clocks:
                raise ValueError(f"{path}: duplicate event {key}")
            if group["camera"] >= motion["camera"]:
                raise ValueError(f"countdowns[{i}].camera: must precede event {key}'s normal cue")
            if motion["delay"] < prior_delay:
                raise ValueError(f"{path}: order a wave by increasing delay")
            prior_delay = motion["delay"]
            if "descent" in post:
                first_x = post["x"] + ((142 * motion["drift"]) >> 4)
                edge = max(edge, first_x - 255)
                if edge > game["distance"] - 256 or edge > first_x:
                    raise ValueError(f"{path}: fall would start outside the street")
                clocks[key] = (group["camera"], edge)
                edge += step
            else:
                clocks[key] = (group["camera"], group["camera"])
    return clocks


def routing(rows, clocks):
    """A suffix minimum lets spot_patrol break early, even with offscreen timers."""
    opens, starts, cues, drops = [], [], [], []
    for row in rows:
        x = row["x"]
        motion = row.get("entry", row.get("descent", {}))
        start = motion.get("start", x)
        cue = motion.get("camera", 0)
        early = clocks.get(row["source"])
        opening = min(x-271, cue if motion.get("direction") else x)
        if early is not None:
            opening = min(opening, early[0])
            cue = early[0]
        opens.append(opening)
        starts.append(start)
        drops.append(cue if "descent" in row else -1)
        # The separate approach cue is unused until a drop is ready.
        cues.append(early[1] if early is not None else cue)
    for i in range(len(opens)-2, -1, -1):
        opens[i] = min(opens[i], opens[i+1])
    return dict(post_open=opens, patrol_start=starts, patrol_cue=cues, drop_cue=drops)


def tables(game, rows, params, arrays, routing_data):
    patrol = game["patrol"]
    vehicles = traffic(patrol)
    barriers = patrol.get("barriers", {}).get("posts", [])
    cues = [e["camera"] for e in vehicles]
    partners = [p["x"] for p in rows if p.get("partner") == 1]
    # A sentinel beyond every possible camera position disables absent features.
    mode = patrol["convoy"]
    fights = ["mill", "draisine", "tank", "dirigible", "engine", "pump", "walker"]
    gifts = ["heavy", "shotgun", "bombs", "rocket", "medal"]
    arrays.append(("rescue_gift", [gifts.index(r) for r in mode["rewards"]]))
    rides = mode["rides"]
    models = ["traction", "tram", "moto", "wing", "launch", "blind"]
    params.update(second_ride=rides[1]["x"] if len(rides) == 2 else 12000,
                  second_cue=rides[1]["at"] if len(rides) == 2 else 12000,
                  ride_kind=models.index(rides[0]["model"]), next_kind=models.index(rides[-1]["model"]))
    params.update(fight=fights.index(mode["finale"]), outpost_x=mode["outpost"]["x"],
                  has_convoy=1, has_sidecar=1, bike_cue=cues[0] if cues else 12000,
                  bike_more=max(0, len(cues) - 1), has_left_entry=1, has_walls=1,
                  wall_count=len(barriers), wall_swap=0, has_spread=1,
                  ride_cue=rides[0]["at"],
                  debate_end=0, debate_count=len(partners))
    params.setdefault("spread_at", 12000)
    params.setdefault("spread_y", 191)
    if "lookahead" not in patrol:
        params.update(focus_in=12000, focus_start=12001, focus_end=12002,
                      focus_out=12003, focus_lead=params["lead_x"])
    arrays.extend([
        ("drop_drift", [p.get("descent", {}).get("drift", 0) for p in rows]),
        ("drop_cue", routing_data["drop_cue"]),
        ("bike_cues", cues[1:] or [12000]),
        ("truck_stop", [v["at"] + 370 if v.get("truck") else 0 for v in vehicles] or [0]),
        ("troop_wave", [p.get("arrival", 0) for p in rows]),
        ("wall_posts", [b["x"] for b in barriers] or [12000]),
        ("debate_start", partners or [12000]),
    ])
