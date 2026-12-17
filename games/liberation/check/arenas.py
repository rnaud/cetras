"""Propose controller recordings for the three scripted Paris machines.
Host prediction only. Use CETRAS replay for the actual native verification.
"""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile

GAME = Path(__file__).resolve().parents[1]
ROOT = GAME.parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import campaign
from contract import digest
from native import sequence_table
from play import inputs


def read(path):
    return json.loads(path.read_text())


def host(folder):
    """Reuse the game's actual movement and arena tick. Exclude PPU transfers."""
    engine = ROOT / "engine"
    text = (engine/"main.c").read_text()
    move = text[text.index("static void move_actor(Actor *p, u16 pad) {"):]
    (folder/"movement.h").write_text(move[:move.index('\n#ifdef HAS_SCENE\n#include "scene.h"')])
    combat = (engine/"finale.h").read_text()
    (folder/"combat.h").write_text(combat[:combat.index("/* One 512-byte cell")])
    binary = folder/"arena"
    subprocess.run(["cc", "-std=c99", "-O1", "-I", folder, "-I", engine, "-o", binary,
                    GAME/"check/arena_host.c"], check=True)
    return binary


def moves(binary, district, team, rush, game):
    # Street inventory, elapsed clock and entry positions from the recorded routes.
    ticks, heavy = {2: ((1923, 2013), (3, 9)), 3: ((2288, 2363), (0, 9)),
                    7: ((1522, 1612), (0, 0))}[district]
    state = (180, 180, 54, 54, 90) if rush else (heavy[team], 0, ticks[team], 80, 80)
    f = game["finale"]
    if f["component"]["hp"] != 8 or f["component"]["stun"] != 55 or f["attack"] != "sequence":
        raise ValueError("host profile requires the Paris sequence and 8 HP / 55 tick attachment")
    args = [district-1, f["hp"], 1+team, *state, *sequence_table(f)]
    data = subprocess.check_output([binary, *map(str, args)], text=True)
    return [list(map(int, row.split())) for row in data.splitlines()]


def button(frame, *buttons):
    return dict(frame=frame, buttons=list(buttons))


def route(binary, stages, team, rush):
    mode = "team" if team else "solo"
    old = (GAME/f"campaign/tour/replays/rush_{mode}.json" if rush else
           ROOT/f"docs/replays/charges-{mode}.json")
    case = read(old)
    clears = [c["frame"] for c in case["checks"] if c["state"].get("clear")]
    # Work backward so all unedited controller events retain their exact offsets.
    for d in (7, 3, 2):
        last = clears[d-1]
        start = clears[d-2]+187 if rush else next(
            c["frame"] for c in case["checks"]
            if c["state"].get("district_no") == d and c["state"].get("boss") == 1)
        bell = start + (53 if rush or not team else 58)
        rows = moves(binary, d, team, rush, stages[d-1]["game"])
        finish = bell + rows[-1][0] + 116
        checks, pad, previous = [], [], None
        if not rush:
            # Move back from the right limit and face the boss from x=80.
            pad = [button(start, "right"), button(start+20, "left"),
                   button(start+46, "right"), button(start+47)]
        for n, bits, phase, tick, hp, stun, part, shots, hits, troops, contacts, who in rows:
            if bits != previous:
                keys = ("up", "y", "b", "down")
                pad.append(button(bell+n-1, *(key for i, key in enumerate(keys) if bits & (1 << i))))
                previous = bits
            if not n or stun in (1, 55) or tick == 1 or hp == 0:
                state = dict(district_no=d, attack_phase=phase, attack_clock=tick, arena_hits=hits,
                             boss_hp=hp, part_hp=part, part_stun=stun, volley_count=shots,
                             trooper_hits=troops)
                if stun or hp == 0:
                    state.update(part_bonus=500, part_player=who)
                if not hp:
                    state.update(boss=6, boss_hits=contacts)
                checks.append(dict(frame=bell+n, state=state))
        if rush:
            pad.append(button(finish-8, "y", "up"))
        for key in ("p1", "p2", "checks"):
            if key == "p2" and not team:
                continue
            prefix = [e for e in case[key] if e["frame"] < start + int(key == "checks")]
            tail = [dict(e, frame=e["frame"]+finish-last) for e in case[key] if e["frame"] >= last]
            case[key] = prefix + (checks if key == "checks" else pad) + tail
        case["frames"] += finish-last
    if rush:
        extra = 0
        for check in case["checks"]:
            state = check["state"]
            if state.get("clear") and state["district_no"] in (2, 3, 7):
                extra += (3-state["hearts"])*20
                state["hearts"] = 3
            for field in ("run_points", "rush_best"):
                if state.get(field):
                    state[field] += extra
    inputs(case)
    return case


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="new directory for proposed inputs")
    out = parser.parse_args().output
    spec = campaign.config(GAME, read(GAME/"patches/paris-arenas.json"))
    stages = campaign.snapshot(GAME, spec)["stages"]
    cases = {}
    with tempfile.TemporaryDirectory() as tmp:
        binary = host(Path(tmp))
        for team in (False, True):
            for rush in (False, True):
                mode = "team" if team else "solo"
                name = f"rush_{mode}" if rush else f"arenas-{mode}"
                cases[name] = route(binary, stages, team, rush)
    out.mkdir(parents=True, exist_ok=False)
    for key, case in cases.items():
        (out/(key+".json")).write_text(json.dumps(case, indent=2)+"\n")
    return dict(ok=True, native_verified=False, proposed={k:digest(c) for k,c in cases.items()})


if __name__ == "__main__":
    try:
        print(json.dumps(main()))
    except (OSError, ValueError, KeyError, StopIteration, subprocess.CalledProcessError) as exc:
        print(json.dumps(dict(ok=False, error=str(exc))))
        sys.exit(1)
