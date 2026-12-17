"""Compare Paris 0.12 and 0.13, allowing only the two authored fights to change."""
import argparse
from collections import Counter
import json
from pathlib import Path
import sys

from compare_couriers import read, require
from compare_regroup import bosses


def surrounding(rows):
    return [r for r in rows if r["district_no"] not in (1, 5) or r["boss"] not in range(1, 7)]


def unchanged(before, after):
    old, new = surrounding(before), surrounding(after)
    require(len(old) == len(new), "outside-fight length mismatch")
    changes = Counter()
    results = {"ticks", "pose", "boss_x", "boss_target", "boss_hits", "attack_phase",
               "attack_clock", "attack_wind", "boss_tick", "volley_count"}
    for i, (a, b) in enumerate(zip(old, new)):
        require(a.keys() == b.keys(), "different telemetry contracts")
        for k, v in a.items():
            if b[k] == v:
                continue
            changes[k] += 1
            if k in results and a["boss"] == b["boss"] == 8:
                # Stage binding advances the district number one update
                # before clearing the previous fight's results registers.
                district = a["district_no"] - int(a["loading"] == 2)
                if district in (1, 5):
                    continue
            if k.startswith("patrol_left_") and a["patrol_y_"+k[-1]] == b["patrol_y_"+k[-1]] == 224:
                continue
            raise ValueError(f"aligned update {i}: unexpected change to {k}")
    return dict(updates=len(old), fields=len(old[0]), differences=changes)


def measure(rows, first, fight):
    district = fight["district"]
    mill = district == 1
    rush = "JUMP BRUSH" if mill else "JUMP TRAIN"
    hits = []
    cues = []
    second = []
    shots = []
    seen = set()
    for n in range(fight["first_bell"], fight["wreck"]):
        i = n-first
        r = rows[i]
        if r["hearts"] < rows[i-1]["hearts"]:
            hits.append(n)
        if n in fight["rush_frames"]:
            start = i
            while start > 0 and rows[start-1]["hud_prompt"] == rush:
                start -= 1
            cues.append(i-start)
            if r["attack_wind"] == 32:
                second.append(n)
                require(any(x["hud_prompt"] == "2ND CHARGE" for x in rows[i-60:i-20]),
                        f"missing second pass cue before {n}")
        if not mill or r["boss"] != 5:
            continue
        high = r["attack_phase"] == 1
        for k in ("volley_x", "volley_next"):
            if not r[k] or abs(r["x1"] - r["camera"] - r[k]) > 2:
                continue
            key = (r["attack_clock"]-r["boss_tick"], r["volley_count"], k)
            if key in seen:
                continue
            seen.add(key)
            cue = "HOLD DOWN" if high else "JUMP LOW"
            require(r["hud_prompt"] == cue, f"wrong counter cue at {n}")
            start = i
            while start > 0 and rows[start-1]["hud_prompt"] == cue:
                start -= 1
            for p in range(1, r["players"]+1):
                require(abs(r[f"x{p}"]-r["camera"]-r[k]) <= 7, f"missed P{p} at {n}")
                if high:
                    require(r[f"frame{p}"] >= 83 and r[f"y{p}"] == 191, f"P{p} not ducking")
                else:
                    require(r[f"y{p}"] <= 179, f"P{p} not above low shot")
            shots.append(dict(frame=n, lane="high" if high else "low", cue_updates=n-first-start,
                              x=r[k], p1_feet=r["y1"], p1_pose=r["frame1"]))
    require(not hits and fight["stun_updates"] == 55, "hit or changed stun")
    require(min(cues) >= 17, f"short HUD warning in district {district}: {cues}")
    require(fight["phases"] == [0, 1, 2], "missing phase")
    if mill:
        require([s["lane"] for s in shots] == ["high", "high", "low", "low"], "incomplete mill")
    else:
        require(len(second) >= 4 and len(fight["drop_frames"]) >= 2, "missing locomotive pressure")
    return dict(**fight, rush_cue_updates=cues, second_passes=second, counters=shots, damage_frames=hits)


def compare(previous, current, mode):
    before, old = read(previous, mode)
    after, rows = read(current, mode)
    clears = after["journey"]["clears"]
    require(len(clears) == 7 and clears[-1]["total"] == 39, "incomplete campaign")
    require(clears[-1]["album"] == (127 if mode == "team" else 0), "postcards")
    original = bosses(old, before["first_frame"], before["journey"]["clears"])
    fights = bosses(rows, after["first_frame"], clears)
    for a, b in zip(original, fights):
        if a["district"] not in (1, 5):
            for k in ("hp", "active_updates", "start_hearts", "end_hearts", "stun_updates", "rush_intervals"):
                require(a[k] == b[k], f"district {a['district']} changed {k}")
    return dict(before_sha256=before["sha256"], after_sha256=after["sha256"],
                aligned=unchanged(old, rows), actors=len(after["actor_checks"]),
                previous=[original[0], original[4]],
                current=[measure(rows, after["first_frame"], fights[i]) for i in (0, 4)],
                clears=clears, trace_sha256=after["journey"]["trace_sha256"],
                sprites={k:v["peak"] for k, v in after["sprites"].items()},
                **{k:after[k] for k in ("checks", "updates", "skipped", "max_wait_scanline", "peak_pcm")})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("previous", type=Path)
    parser.add_argument("current", type=Path)
    args = parser.parse_args()
    try:
        routes = {m:compare(args.previous, args.current, m) for m in ("team", "solo")}
        for key in ("before_sha256", "after_sha256"):
            require(routes["solo"][key] == routes["team"][key], "mixed ROMs")
        print(json.dumps(dict(ok=True, version=1, physical_console_tested=False, routes=routes), indent=2))
    except (KeyError, IndexError, TypeError, ValueError, OSError) as exc:
        print(json.dumps(dict(ok=False, error=str(exc))))
        sys.exit(1)
