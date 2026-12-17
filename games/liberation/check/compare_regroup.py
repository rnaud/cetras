"""Compare 0.11 and 0.12 Story recordings at the same street and attack ticks."""
import argparse
from collections import Counter
import json
from pathlib import Path
import sys

from compare_couriers import read, require


def bosses(run, first, clears):
    """Time the first complete fight per district, excluding entry and wreck from active play."""
    fights = []
    for mark in clears:
        end = mark["frame"] - first
        begin = end
        while begin and run[begin-1]["district_no"] == mark["district"] and run[begin-1]["boss"]:
            begin -= 1
        rows = run[begin:end+1]
        require(rows[0]["boss"] == 1 and rows[-1]["boss"] == 8, "missing arrival or results")
        require(all(r["boss"] != 7 for r in rows), "unexpected retry in Story recording")
        wreck = next(i for i, r in enumerate(rows) if r["boss"] == 6)
        bell = next(i for i, r in enumerate(rows) if r["boss"] == 2)
        rushes = []
        drops = []
        for i in range(bell, wreck):
            r, prev = rows[i], rows[i-1]
            if r["boss"] == 3 and prev["boss"] != 3:
                rushes.append(begin + first + i)
            if r["boss_hazard"] and not prev["boss_hazard"]:
                drops.append(begin + first + i)
        fights.append(dict(district=mark["district"], enter=begin+first, first_bell=begin+first+bell,
                           wreck=begin+first+wreck, clear=mark["frame"], active_updates=wreck-bell,
                           hp=rows[0]["boss_hp"], start_hearts=rows[0]["hearts"],
                           end_hearts=rows[-1]["hearts"], rush_frames=rushes, drop_frames=drops,
                           rush_intervals=[b-a for a, b in zip(rushes, rushes[1:])],
                           stun_updates=sum(bool(row["part_stun"]) for row in rows),
                           phases=sorted({row["attack_phase"] for row in rows})))
    return fights


def compare(before, after, mode):
    old, baseline = read(before, mode)
    new, run = read(after, mode)
    require(len(run) == len(baseline) + 64, "expected four 16-update rallies")
    require(old["first_frame"] == new["first_frame"], "boot changed")
    original = old["first_frame"]
    j = 0
    returns = []
    changes = Counter()
    for i, row in enumerate(baseline):
        prev = baseline[i-1] if i else row
        if prev["front_no"] and not row["front_no"]:
            require(prev["front_no"] == len(returns)+1, "crossing order")
            start = j
            for j in range(start, start+16):
                a, b = run[j-1], run[j]
                for field in ("ticks", "camera", "street_x1", "street_x2", "card", "hearts",
                              "rescued", "bonus", "front_no", "front_hits", "front_kills"):
                    require(a[field] == b[field], f"{mode} advanced {field} at {original+j}")
                for p in range(1, b["players"]+1):
                    for key in (f"draw{p}", f"y{p}"):
                        require(abs(a[key]-b[key]) <= 3, f"jump in {key} at {original+j}")
                if j > start:
                    require(b["hud_prompt"] == "REGROUP", "missing rally cue")
            j += 1
            returns.append(dict(start=start+original, resume=j+original, prompt=run[j]["hud_prompt"]))
        actual = run[j]
        require(row.keys() == actual.keys(), "different telemetry contract")
        for key, value in row.items():
            if actual[key] == value:
                continue
            changes[key] += 1
            if key in ("trooper_y", "patrol_y_c") and row["district_no"] == 4:
                height = row["trooper_y"] if key == "trooper_y" else prev["trooper_y"]
                if 48 <= height < 120 and actual[key]-value == (120-height)//2:
                    continue
            if returns:
                age = original+j-returns[-1]["resume"]
                if age == 0 and key in ("obj_tile1", "obj_tile2", "obj_flip1", "obj_flip2"):
                    continue
                if (age <= 2 and key == "hud_prompt" and value == "GO TO ARROW" and
                        actual[key] == ("MARCHE", "RUE LEPIC", "BALCON", "ECHAFAUDAGE")[len(returns)-1]):
                    continue
            raise ValueError(f"{mode} frame {j+original}: unexpected change to {key}")
        j += 1
    require(len(returns) == 4 and j == len(run) and len(new["journey"]["clears"]) == 7, "incomplete route")
    return dict(before_sha256=old["sha256"], after_sha256=new["sha256"], aligned_updates=len(baseline),
                fields=len(baseline[0]), differences=changes, returns=returns, actors=len(new["actor_checks"]),
                fights=bosses(run, original, new["journey"]["clears"]),
                clears=new["journey"]["clears"], trace_sha256=new["journey"]["trace_sha256"],
                sprites={k:v["peak"] for k, v in new["sprites"].items()},
                **{key:new[key] for key in ("updates", "checks", "max_wait_scanline", "skipped", "peak_pcm")})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    args = parser.parse_args()
    try:
        routes = {m:compare(args.before, args.after, m) for m in ("solo", "team")}
        for k in ("before_sha256", "after_sha256"):
            require(routes["solo"][k] == routes["team"][k], "mixed ROMs")
        print(json.dumps(dict(ok=True, version=1, physical_console_tested=False, routes=routes), indent=2))
    except (KeyError, IndexError, TypeError, ValueError, OSError) as exc:
        print(json.dumps(dict(ok=False, error=str(exc))))
        sys.exit(1)
