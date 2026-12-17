"""Compare source-authored events to a proposed campaign without building it."""
from collections import Counter
import json

import arrivals
import campaign
import convoy
from contract import check_game, digest, rescue_heights

ROLES = ("soldier", "officer", "mg", "sidecar", "truck")


def observed_patrol(bundle, trace):
    """Correlate the five live foot slots with one-based rows in the linked ROM."""
    names = [s["id"] for s in bundle.source["spec"]["stages"]]
    rows = [convoy.actors(game["patrol"]) for game, _ in bundle.stages]
    stats = {}
    for tick in trace.values():
        if tick.get("front_kind") or any(tick[k] for k in ("title", "loading", "room", "boss", "clear", "paused")):
            continue
        i = tick["district_no"] - 1
        if not 0 <= i < len(rows):
            raise ValueError("invalid patrol district")
        if names[i] not in stats:
            stats[names[i]] = dict(peak=0, street_updates=0, occupied_updates=0,
                                   scripted_ids=set(), extra_rows=set(),
                                   expected={p["source"] for p in rows[i] if p["source"]})
        district = stats[names[i]]
        slots = [tick["patrol_" + k] for k in "abcde" if tick["patrol_" + k]]
        if (len(set(slots)) != len(slots) or len(slots) != tick["patrol_count"] or
                any(n < 1 or n > len(rows[i]) for n in slots)):
            raise ValueError(f"inconsistent patrol slots in {names[i]}")
        district["street_updates"] += 1
        district["occupied_updates"] += int(bool(slots))
        district["peak"] = max(district["peak"], len(slots))
        for n in slots:
            source = rows[i][n - 1]["source"]
            if source:
                district["scripted_ids"].add(source)
            else:
                district["extra_rows"].add(n)
    for district in stats.values():
        district["unseen_ids"] = sorted(district.pop("expected") - district["scripted_ids"])
        for key in ("scripted_ids", "extra_rows"):
            district[key] = sorted(district[key])
    return stats


def compare(source, game):
    events = source["events"]
    counts = Counter(e["type"] for e in events)
    unknown = set(counts) - set(ROLES) - {"traction", "hostage", source["boss"]}
    if unknown or counts[source["boss"]] != 1:
        raise ValueError(f"unexpected events in {source['title']}")
    enemies = {e["id"]: e for e in events if e["type"] in ROLES}
    if len(enemies) != sum(counts[k] for k in ROLES):
        raise ValueError("repeated enemy event ID")
    result = dict(
        title=source["title"], scripted_enemies=len(enemies),
        roles={k: counts[k] for k in ROLES}, boss=source["boss"],
        rescues=counts["hostage"], rides=counts["traction"], route_present=game is not None,
    )
    mapped = []
    if game is not None:
        check_game(game)
        posts = game.get("patrol", {}).get("posts", [])
        for p in posts:
            if not p["source"]:
                continue
            e = enemies.get(p["source"])
            role = p.get("role", "soldier")
            if (not e or e["type"] != ("officer" if role == "officer" else "soldier")
                    or bool(e.get("nade")) != (role == "thrower") or e["x"] != p["x"]
                    or e.get("gag", "watch") != p["idle"]
                    or e.get("partner") != p.get("partner")
                    or bool(e.get("onTop")) != ("perch" in p)
                    or bool(e.get("enter")) != ("entry" in p)
                    or bool(e.get("parachute")) != ("descent" in p)
                    or e.get("drift", 0) != p.get("descent", {}).get("drift", 0)
                    or e.get("delay", 0) != p.get("entry", p.get("descent", {})).get("delay", 0)):
                raise ValueError(f"{source['title']} patrol event {p['source']} disagrees with reference")
            mapped.append(p["source"])
        # The two perches of a scaffold share a cue. A low-tier actor
        # standing on the upper landing is a different encounter.
        levels = {p["source"]: p["perch"] for p in posts if "perch" in p and p["source"]}
        for key, y in levels.items():
            event = enemies[key]
            if event.get("top") == "low" and any(
                other["at"] == event["at"] and other.get("top") != "low"
                and abs(other["x"] - event["x"]) <= 32 and levels[peer] >= y
                for peer, other in enemies.items() if peer in levels
            ):
                raise ValueError(f"{source['title']} lower scaffold event {key} disagrees with reference")
        patrol = game.get("patrol", {})
        bike = patrol.get("sidecar")
        gift = patrol.get("spread")
        ride = patrol.get("ride")
        if ride:
            ride = dict(ride, x=game["vehicle"]["start"])
        bikes = [bike, *bike.get("followups", [])] if bike else []
        for event, kind in [(b, "sidecar") for b in bikes] + [(gift, "hostage"), (ride, "traction")]:
            if not event:
                continue
            match = next((e for e in events if e["id"] == event["source"]), None)
            if (not match or match["type"] != kind or match["at"] != event["at"]
                    or match["x"] != event["x"]
                    or (kind == "traction" and match.get("model"))
                    or (kind == "hostage" and match.get("drop") != "shotgun")):
                raise ValueError(f"{source['title']} {kind} event disagrees with reference")
        linked_posts = len(mapped)
        for t in patrol.get("convoy", {}).get("trucks", []):
            e = enemies.get(t["source"])
            if not e or e["type"] != "truck" or e["at"] != t["at"] or e["troops"] != t["troops"]:
                raise ValueError(f"{source['title']} truck event disagrees with reference")
            mapped.append(t["source"])
        for wall in patrol.get("barriers", {}).get("posts", []):
            e = enemies.get(wall["source"])
            if not e or e["type"] != "mg" or e["x"] != wall["x"] or e["at"] != wall["at"]:
                raise ValueError(f"{source['title']} barrier event disagrees with reference")
            mapped.append(wall["source"])
        mapped.extend(b["source"] for b in bikes)
        result["native"] = dict(
            revision=digest(game), fallback_posts=len(game["guards"]) + len(posts) - linked_posts,
            rescues=len(game["rescue"]), finale=game.get("finale", {}).get("kind"),
            placement_matches=sorted(mapped),
        )
        if ride:
            result["native"]["ride_matches"] = [ride["source"]]
        if "convoy" in patrol:
            convoy = patrol["convoy"]
            expected = [dict(source=e["id"], x=e["x"], at=e["at"], model=e.get("model", "traction"))
                        for e in events if e["type"] == "traction"]
            if convoy["rides"] != expected:
                raise ValueError(f"{source['title']} vehicles disagree with reference")
            result["native"]["ride_matches"] = [r["source"] for r in expected]
            rewards = [e for e in events if e["type"] == "hostage"]
            if [e["drop"] for e in rewards] != convoy["rewards"] or [e["x"] for e in rewards] != game["rescue"]:
                raise ValueError(f"{source['title']} rescue drops disagree with reference")
            result["native"]["reward_matches"] = [e["id"] for e in rewards]
        if patrol:
            result["native"]["rescue_positions"] = [
                e["id"] for e in events if e["type"] == "hostage" and e["x"] in game["rescue"]
            ]
        if gift and "convoy" not in patrol:
            result["native"]["reward_matches"] = [gift["source"]]
    result["unmapped_enemy_ids"] = [key for key in enemies if key not in mapped]
    return result


def archived(project, manifest):
    """Count archived inputs independently of later edits to the working game."""
    if manifest.get("version") != 2 or "campaign" not in manifest:
        raise ValueError("expected a version 2 campaign manifest")
    archive = manifest["campaign"]
    spec = campaign.check_spec(archive["spec"])
    if len(spec["stages"]) != len(archive["stages"]):
        raise ValueError("campaign stage count disagrees with manifest")
    games = {s["id"]: row["game"] for s, row in zip(spec["stages"], archive["stages"])}
    return report(project, spec, games)


def rescue_routes(reference, stages):
    """Compare authored route flags to actual collision objectives, not scenery."""
    checks, missing = [], []
    for name, mission in reference.items():
        game = stages.get(name)
        heights = dict(zip(game["rescue"], rescue_heights(game))) if game and "rescue" in game else {}
        for event in mission["events"]:
            if event["type"] != "hostage" or not event.get("route"):
                continue
            x = event["x"]
            top = heights.get(x)
            support = next((kind for kind, px in mission["props"] if px == x), None)
            status = "missing" if top is None else "street" if top == 191 else "raised"
            if status != "raised":
                missing.append(f"{name}:{event['id']}")
            checks.append(dict(district=name, event=event["id"], x=x, support=support,
                               native_y=top, status=status))
    return dict(required=len(checks), raised=len(checks)-len(missing), missing=missing, checks=checks)


def report(project, spec, stages=None):
    reference = json.loads((project / "reference/missions.json").read_text())
    if reference["version"] != 1:
        raise ValueError("unknown mission reference version")
    origin = "manifest" if stages is not None else "project"
    if stages is None:
        base = json.loads((project / "game.json").read_text())
        stages = {s["id"]: campaign.resolve(project, base, spec, s["id"])[0] for s in spec["stages"]}
    if not stages.keys() <= reference["districts"].keys():
        raise ValueError("campaign contains a district without a source script")
    districts = {key: compare(source, stages.get(key))
                 for key, source in reference["districts"].items()}
    for stage in spec["stages"]:
        name = stage["id"]
        game = stages[name]
        if "convoy" in game.get("patrol", {}):
            districts[name]["entrance_projection"] = arrivals.forecast(game, stage)
        elif "countdowns" in stage:
            raise ValueError(f"{name}: countdowns require a convoy patrol")
    path = project / "reference/reinforcements.json"
    if path.exists():
        probes = json.loads(path.read_text())
        if (probes["version"] != 1 or probes["revision"] != reference["revision"] or
                probes["districts"].keys() != districts.keys()):
            raise ValueError("reinforcements and mission references disagree")
        for key, row in probes["districts"].items():
            events = reference["districts"][key]["events"]
            expected = [(e["id"], e["at"], e["troops"]) for e in events if e["type"] == "truck"]
            trucks = row["trucks"]
            if [(t["event"], t["at"], len(t["arrivals"])) for t in trucks] != expected:
                raise ValueError(f"{key} truck reinforcements disagree with mission")
            post = row["outpost"]
            districts[key]["source_reinforcements"] = dict(
                truck_arrivals=[dict(event=t["event"], updates=[a["update"] for a in t["arrivals"]])
                                for t in trucks],
                outpost_x=post["x"],
                outpost_ages={mode: [a["age"] for a in group]
                              for mode, group in post["triggers"].items()},
            )
    return dict(
        version=1, origin=origin, source_revision=reference["revision"], campaign_revision=digest(spec),
        scope="Static matches only. Source reinforcement probes are conditional examples. "
              "Behavior, native reinforcements and playthroughs require separate verification.",
        districts=districts, rescue_routes=rescue_routes(reference["districts"], stages),
    )


def gestures(game, blobs, path):
    """Inspect the saved emulator output independently of tile and flip telemetry."""
    import hashlib
    import numpy as np
    from PIL import Image

    if "debate" not in blobs:
        raise ValueError("select a patrol with an arguing pair")
    report = json.loads(path.read_text())
    if report["revision"] != digest(game):
        raise ValueError("preview and game revisions differ")
    if not report["summary"]["ok"] or not report["summary"]["strict"]:
        raise ValueError("need a passing strict preview")

    # Unpack the two 64x32 body banks and four loose 32x8 strips. Reconstruct
    # the expected pose directly from the compiled bitplanes and BGR555 ramp.
    packed = blobs["debate"]
    poses = []
    for i in range(4):
        start = (i // 2) * 1024 + (i % 2) * 128
        head = packed[2048 + i * 128:2176 + i * 128]
        body = b"".join(packed[j:j + 128] for j in range(start, start + 1024, 256))
        raw = np.frombuffer(head + body, dtype=np.uint8).reshape(20, 2, 8, 2)
        planes = raw.transpose(0, 2, 1, 3).reshape(20, 8, 4, 1)
        cells = np.unpackbits(planes, axis=3).transpose(0, 1, 3, 2) @ [1, 2, 4, 8]
        poses.append(cells.reshape(5, 4, 8, 8).transpose(0, 2, 1, 3).reshape(40, 32))
    colors = np.frombuffer(blobs["colors"], dtype="<u2")[224:240, None]
    palette = (colors >> np.array([0, 5, 10])) & 31
    samples, complete = [], set()
    for n in report["selected"]:
        if type(n) is not int or not 1 <= n <= len(report["frame_hashes"]):
            raise ValueError("invalid selected frame")
        tick = report["trace"].get(str(n - 2))
        if not tick:
            continue
        with Image.open(path.parent / f"frame_{n:06d}.png") as im:
            out = np.asarray(im.convert("RGB"))
        if out.shape != (224, 256, 3) or hashlib.sha256(out.tobytes()).hexdigest() != report["frame_hashes"][n - 1]:
            raise ValueError(f"still differs from preview at frame {n}")
        for suffix in "abcde":
            index = tick.get("patrol_" + suffix, 0)
            if not index:
                continue
            post = game["patrol"]["posts"][index - 1]
            if post["idle"] != "argue" or not 12 <= tick["state_" + suffix] <= 15:
                continue
            phase = ((tick["ticks"] >> 3) + (2 if post["partner"] == 1 else 0)) & 3
            ids = poses[phase]
            if post["partner"] == 1:
                ids = ids[:, ::-1]
            yy, xx = np.nonzero(ids)
            x = xx + post["x"] - tick["camera"] - 16
            visible = (x >= 0) & (x < 256)
            if not visible.any():
                continue
            if visible.all():
                complete.add((post["partner"], phase))
            actual = out[yy[visible] + 151, x[visible]] >> 3
            expected = palette[ids[yy[visible], xx[visible]]]
            samples.append(dict(frame=n, post=index, pose=phase, partner=post["partner"],
                                pixels=len(actual), clipped=not visible.all(),
                                mismatch=int((actual != expected).any(axis=1).sum())))
    missing = [(p, i) for p in (1, -1) for i in range(4) if (p, i) not in complete]
    errors = sum(s["mismatch"] for s in samples)
    return dict(ok=not missing and not errors, revision=report["revision"],
                sha256=report["summary"]["sha256"], samples=samples, missing=missing,
                pixels=sum(s["pixels"] for s in samples), mismatches=errors)
