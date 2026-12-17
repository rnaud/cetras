"""Prove title selection, distinct movement and co-op combat with native controller inputs."""
import argparse
import json
from pathlib import Path
import struct
import sys

from tour import (Battery, BLANK, GAME, LUNA, REPLAYS, VRAM, audit, digest, read, replace_slot,
                  replay, require, run, score_record, sha)
import album
import continuity
from motion import pixel_checks

POSES = (60, 94, 115, 130, 146, 165, 173, 183, 207)
FIGHTS = (84, 173, 280, 710, 1054, 1232, 1348, 2092, 2208, 2362, 3315, 4075,
          5345, 6207, 6233, 6436, 6830, 6920)


class Screen(Battery):
    """Read the actual BG3 names and arrows independently of the actor IDs."""
    def options(self, folder):
        return super().options(folder) + ["--peek", f"VRAM:{VRAM['intro']+25*32:x}:40"]

    def collect(self, folder, state):
        super().collect(folder, state)
        self.names = {}
        for hit in state["peek_hits"]:
            if hit["frame"] not in (60, 94, 6918):
                continue
            cells = struct.unpack("<32H", bytes.fromhex(hit["peeks"][-1]["bytes_hex"]))
            names = []
            for i in (0, 16):
                require(cells[i+5] == 0x640f and cells[i+14] == 0x240f, "missing crew arrows")
                names.append("".join(chr(c & 1023) for c in cells[i+6:i+14] if c))
            self.names[hit["frame"]] = names


def select(turns, count, heroes):
    case = read(GAME/"campaign/crew/replays/swap.json")
    for pad, steps in zip(("p1", "p2"), turns):
        direction = "left" if steps < 0 else "right"
        case[pad][:2] = [event for at in (70, 86)[:abs(steps)]
                         for event in (dict(frame=at, buttons=[direction]),
                                       dict(frame=82 if at == 70 else 87, buttons=[]))]
    a, b = heroes
    initial = dict(title=1, hero1=1, hero2=2, crew_count=count)
    selected = dict(hero1=a, hero2=b, crew_count=count)
    playing = dict(selected, title=0, players=2)
    case["checks"] = [
        dict(frame=60, state=initial),
        dict(frame=92, state=dict(selected, title=1)),
        dict(frame=122, state=dict(playing, x1=42, x2=60)),
        dict(frame=139, state=dict(playing, x1=76+7*(a == 4), x2=94+7*(b == 4))),
        dict(frame=144, state=dict(playing, y1=146 if a == 3 else 156, y2=146 if b == 3 else 156)),
        dict(frame=165, state=dict(playing, y1=171 if a == 3 else 191, y2=171 if b == 3 else 191)),
        dict(frame=171, state=dict(playing, y1=191, y2=191)),
        dict(frame=221, state=playing)]
    return case


def resume():
    case = select((-1,1),4,(4,3))
    case["p1"][2]["buttons"] = ["x", "start"]
    case["checks"][2:] = [dict(frame=218, state=dict(
        players=2, hero1=4, hero2=3, crew_count=4, album=15, saved_clear=15,
        district_no=5, rescued_total=24, practice=0, title=0))]
    return case


def rush():
    case = read(GAME/"campaign/arenas/replays/rush_team.json")
    for pad in ("p1", "p2"):
        case[pad][:0] = [dict(frame=f, buttons=["right"] if f % 2 == 0 else []) for f in range(54,58)]
        # Delay the fourth fight's first blast and subsequent inputs by 25 ticks.
        for event in case[pad]:
            if event["frame"] >= 3104:
                event["frame"] += 25
    case["frames"] += 25
    team = dict(hero1=3, hero2=4, crew_count=4, saved_clear=127)
    clears = (669, 1711, 2778, 3496, 4688, 5845, 6816)
    points = (315, 715, 1225, 1543, 1943, 2269, 2714)
    case["checks"] = [
        dict(frame=f, state=dict(team, players=2, district_no=i, clear=1, run_mode=2, run_points=p))
        for i, (f, p) in enumerate(zip(clears, points), 1)]
    case["checks"] += [
        dict(frame=6817, state=dict(team, run_end=2, score_saved=1, rush_best=2714)),
        dict(frame=6918, state=dict(team, title=1, rush_best=2714))]
    return case


def verify(package, saves, out):
    _, rom, archive, report = audit(package)
    plan = report["campaign"]
    game = archive["campaign"]["stages"][0]["game"]
    batteries = continuity.restore(report, read(saves), read(REPLAYS/"arenas-team.json"))
    out.mkdir(parents=True)
    cases = {}

    def play(name, case, initial, final=None, frames=POSES):
        battery = Screen(initial, out/name, frames)
        result = replay(rom, case, trace=True, review=battery, campaign=plan, sprite_gate=True)
        require(not result["failures"] and not result["skipped"], f"{name}: {result['failures'][:3]}")
        require(battery.image == (initial if final is None else final), f"{name}: unexpected battery")
        trace = result.pop("trace")
        names = ["LUCIEN", "JOSETTE", "MARCEL", "CAMILLE"]
        latest = case["checks"][-1]["state"]
        selected = [names[latest[key]-1] for key in ("hero1","hero2")]
        expected = {60:names[:2], 94:selected}
        if name == "rush":
            expected = {60:selected, 94:selected, 6918:selected}
        require(battery.names == expected, f"{name}: wrong title {battery.names}")
        px = pixel_checks(game, GAME/"art", trace, out/name, frames, plan["gallery"]["roster"])
        require(px["mismatch"] == 0 and {p["player"] for p in px["samples"]} == {1,2},
                f"{name}: incomplete sprite match {px}")
        cases[name] = dict(input_sha256=digest(case), sram_in=sha(initial), sram_out=sha(battery.image),
                           pictures={f:sha((out/name/f"frame_{f:06d}.png").read_bytes()) for f in frames},
                           pixels=px, labels=battery.names, states=case["checks"],
                           **{k:result[k] for k in ("checks","updates","skipped","max_wait_scanline",
                                                    "peak_pcm","sprites","journey")})
        print(f"{name}: {px['pixels']} pixels matched", file=sys.stderr, flush=True)

    play("swap", select((1,-1),2,(2,1)), BLANK)
    play("one", select((-1,1),2,(2,1)), batteries[1])
    play("two", select((-1,1),3,(3,3)), batteries[2])
    play("three", select((-1,1),3,(3,3)), batteries[3])
    play("four", select((-1,1),4,(4,3)), batteries[4])
    play("resume", resume(), batteries[4])
    play("twins", select((-1,2),4,(4,4)), batteries[7])
    play("pair", select((2,-2),4,(3,4)), album.previous())
    # The stale slot has seven cards. Only the three in the latest slot should count.
    play("rollover", select((-1,1),3,(3,3)), album.mixed())
    play("rush", rush(), batteries[7], replace_slot(batteries[7],48,score_record(1,0,2714)), FIGHTS)
    require(len(cases["rush"]["journey"]["clears"]) == 7 and cases["rush"]["peak_pcm"] > 0,
            "incomplete challenge or silent audio")
    return dict(version=1, ok=True, physical_console_tested=False, rom_sha256=report["sha256"],
                emulator=run([LUNA,"--version"]).strip(), cases=cases)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("package", type=Path)
    parser.add_argument("saves", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        print(json.dumps(verify(args.package, args.saves, args.output)))
    except (OSError, KeyError, TypeError, IndexError, ValueError) as exc:
        print(json.dumps(dict(ok=False, error=str(exc))))
        sys.exit(1)
