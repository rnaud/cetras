"""Compare 0.10 and 0.11 --trace runs with the four street objectives removed."""
import argparse
from collections import Counter
import json
from pathlib import Path
import sys


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read(folder, mode):
    report = json.loads((folder / f"story-{mode}.json").read_text())
    require(report["ok"] and not report["skipped"], f"{mode} replay failed")
    require(len(report["actor_checks"]) == 115 and
            all(c["oam_updates"] for c in report["actor_checks"].values()), "unseen scripted soldier")
    return report, list(report.pop("trace").values())


def compare(before, after, mode):
    old, base = read(before, mode)
    new, full = read(after, mode)
    aligned = []
    bonus = 0
    fronts = []
    pickups = []
    for j, row in enumerate(full):
        n = row["front_no"]
        prev = full[j-1] if j else row
        if n:
            if not prev["front_no"]:
                require(n == len(fronts)+1 and row["district_no"] == 1, "wrong crossing order")
                fronts.append(dict(begin=new["first_frame"]+j, kind=row["front_kind"],
                                   camera=row["street_camera"], waves=row["front_goal"]))
                entering = prev
            for field in ("street_camera", "street_x1", "street_x2", "rescued", "card", "ticks",
                          "driver", "passenger", "vehicle_x", "hearts", "removed_rows", "bonus"):
                require(row[field] == entering[field], f"{mode} front {n} advanced {field}")
            if row["front_carry"] and not prev["front_carry"]:
                player = row["front_carry"]
                height = row[f"y{player}"]
                require(height < 167 if row["front_wave"] % 2 == 0 else height >= 174, "dispatch height")
                pickups.append(dict(frame=j+new["first_frame"], player=player, y=height))
        elif prev["front_no"]:
            bonus += 500
            require(row["front_done"] == len(fronts) and row["bonus"] == entering["bonus"]+500,
                    "missing completion credit")
            timing = new["timing"][f"district_1_front_{len(fronts)}"]
            fronts[-1].update(return_frame=new["first_frame"]+j, updates=timing["updates"],
                              worst_wait=timing["max_wait_scanline"], **{
                                  key: row["front_"+key] - entering["front_"+key]
                                  for key in ("kills", "shots", "hits", "faults")})
        else:
            if row["loading"] >= 3:
                bonus = 0
            aligned.append((row, bonus))
    require(len(aligned) == len(base), "mismatched run lengths")
    require(len(pickups) == 7 and len(fronts) == 4, "incomplete objectives")
    require(len(new["journey"]["clears"]) == 7, "incomplete campaign")
    changes = Counter()
    for j, (a, (b, bonus)) in enumerate(zip(base, aligned)):
        for field, old_value in a.items():
            if b[field] == old_value:
                continue
            changes[field] += 1
            if field == "bonus" and b[field] == old_value + bonus:
                continue
            if field in ("score_mask", "score_phase", "score_events", "score_step"):
                continue
            if field == "hud_prompt" and b[field] == "GO TO ARROW" and any(
                    v[0]["front_done"] != b["front_done"] for v in aligned[max(0, j-2):j]):
                continue
            if field == "civilian_tile" and a["civilian_y"] == 224:
                continue
            if field.startswith(("patrol_left_", "patrol_tile_", "patrol_flip_")):
                if a["patrol_y_"+field[-1]] == 224:
                    continue
            raise ValueError(f"{mode} baseline frame {j+old['first_frame']} changed {field}")
    summary = {k: new[k] for k in ("checks", "updates", "skipped", "max_wait_scanline", "peak_pcm")}
    summary.update(before_sha256=old["sha256"], after_sha256=new["sha256"],
                   trace_sha256=new["journey"]["trace_sha256"], actors=len(new["actor_checks"]),
                   clears=new["journey"]["clears"], pickups=pickups, fronts=fronts,
                   sprites={k: v["peak"] for k, v in new["sprites"].items()},
                   matched_updates=len(base), fields=len(base[0]), differences=changes)
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    args = parser.parse_args()
    try:
        routes = {m: compare(args.before, args.after, m) for m in ("solo", "team")}
        for key in ("before_sha256", "after_sha256"):
            require(routes["solo"][key] == routes["team"][key], "mixed ROMs")
        print(json.dumps(dict(ok=True, version=1, physical_console_tested=False, routes=routes), indent=2))
    except (KeyError, TypeError, ValueError, OSError) as exc:
        print(json.dumps(dict(ok=False, error=str(exc))))
        sys.exit(1)
