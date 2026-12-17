"""Summarise actual CETRAS --trace JSON for the two Paris 0.10 attack patterns."""
import argparse
import json
from pathlib import Path
import sys


def require(ok, message):
    if not ok:
        raise ValueError(message)


def battle(trace, district, practice):
    rows = {int(i): state for i, state in trace.items()
            if state["district_no"] == district and 2 <= state["boss"] <= 5}
    require(rows, f"missing battle in district {district}")
    cue = "DUCK BURST" if district == 4 else "JUMP JETS"

    def first(key, value):
        return next(n for n, row in rows.items() if row[key] == value)

    def peak(key):
        return max(row[key] for row in rows.values())

    prompt = first("hud_prompt", cue)
    launch = first("volley_count", 1)
    require(launch - prompt >= 22, f"short warning for {cue}")
    stats = dict(first_warning=prompt, launch=launch, shots=peak("volley_count"),
                 hits=peak("arena_hits"), depth=peak("water_depth"))
    if practice:
        impact = first("arena_hits", 1)
        require(peak("arena_hits") == 1 and rows[impact]["hearts"] == rows[launch]["hearts"] - 1
                and rows[impact-1]["volley_x"] and not rows[impact]["volley_x"],
                f"{cue} contact failed")
        stats.update(impact=impact, reaction_updates=impact-prompt)
        if district == 6:
            drift = rows[launch]["x1"] - rows[max(rows)]["x1"]
            require(drift > 0 and stats["depth"] == 18, "no current")
            stats.update(drift=drift)
        return stats
    require(peak("arena_hits") == 0, f"{cue} should be avoidable")
    phases = [first("attack_phase", p) for p in range(3)]
    require([rows[n]["attack_wind"] for n in phases] == [54, 48, 42], "incorrect windup")
    require(any(row["volley_next"] and row["volley_x"] for row in rows.values()), "missing burst")
    stats["phases"] = phases
    if district == 4:
        intercepts = [first("trooper_hits", hit) for hit in (1, 2)]
        require(all(0 < rows[n-1]["trooper_y"] < 191 and not rows[n]["trooper_y"]
                    for n in intercepts), "both targets must be intercepted in flight")
        stats.update(intercepts=intercepts, height_above_floor=[191-rows[n-1]["trooper_y"] for n in intercepts])
    else:
        require(peak("water_depth") == 18 and rows[phases[1]]["surge_ticks"] == 130,
                "incomplete tide")
    return stats


def summary(folder):
    result = dict(version=1, physical_console_tested=False, story={}, practice={})
    for name, district in (("story-solo", 0), ("story-team", 0), ("dive", 4), ("surge", 6)):
        report = json.loads((folder / (name + ".json")).read_text())
        require(report["ok"] and not report["skipped"], f"{name} replay failed or skipped")
        require(result.setdefault("rom_sha256", report["sha256"]) == report["sha256"], "mixed ROMs")
        trace = report.pop("trace")
        data = {k: report[k] for k in ("checks", "updates", "skipped", "max_wait_scanline", "peak_pcm")}
        data["trace_sha256"] = report["journey"]["trace_sha256"]
        data["sprites"] = {k: v["peak"] for k, v in report["sprites"].items()}
        require(data["sprites"]["objects"] <= 32 and data["sprites"]["slivers"] <= 34, "sprite budget")
        if district:
            result["practice"][name] = dict(data, **battle(trace, district, True))
        else:
            clears = report["journey"]["clears"]
            require(len(clears) == 7 and clears[-1]["total"] == 39, "incomplete rescue")
            require(all(not area["unseen_ids"] for area in report["foot_patrol"].values()),
                    "missing patrol actor")
            data["actors"] = sum(len(area["scripted_ids"]) for area in report["foot_patrol"].values())
            data["clears"] = clears
            for key, district_no in (("dive", 4), ("surge", 6)):
                stats = battle(trace, district_no, False)
                stats["latest_wait"] = max(v["max_wait_scanline"] for k, v in report["timing"].items()
                                           if k.startswith(f"district_{district_no}_boss_"))
                data[key] = stats
            result["story"][name.split("-")[1]] = data
        del trace
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    try:
        print(json.dumps(dict(ok=True, **summary(parser.parse_args().folder)), indent=2))
    except (ValueError, OSError, KeyError, StopIteration, TypeError) as exc:
        print(json.dumps(dict(ok=False, error=str(exc) or "missing attack checkpoint")))
        sys.exit(1)
