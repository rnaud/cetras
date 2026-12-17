"""Carry real Story saves, vehicle unlocks and both challenge records through cold boots."""
import argparse
import json
from pathlib import Path
import sys

import journal
import tour
from cartridge import audit, require, sha
from contract import digest
from native import LUNA, run
from play import replay
from savecheck import BLANK, garage_image, garage_writes, record, move_address
from contract import BUTTONS
from play import inputs


def restore(report, saves, route):
    """Reassemble complete images from the journal and the separately verified ride stores."""
    require(saves["ok"] and saves["rom_sha256"] == report["sha256"] and
            saves["input_sha256"] == digest(route) and len(saves["checkpoints"]) == 7
            and not saves["failures"] and not saves["replay"]["skipped"], "wrong Story evidence")
    batteries = {}
    previous = BLANK
    for i, point in enumerate(saves["checkpoints"], 1):
        cards = (1 << i) - 1
        slot = record(7, i, i, cards, journal.TOTALS[i], 0)
        image = tour.replace_slot(previous, 16*(i%2), slot)
        require(point["district"] == i and point["players"] == 2 and point["album"] == cards
                and point["snapshots"][-1] == image[:32].hex(), f"unexpected Story slot {i}")
        writes = [(f, model) for f,model in saves["garage_writes"] if f <= point["frame"]]
        previous = batteries[i] = garage_image(image, writes)
    require(sha(previous) == saves["sram_sha256"], "restored battery does not match native SRAM")
    return batteries


def pad(n, *keys):
    return dict(frame=n, buttons=list(keys))


def sidetrip(route, district):
    """Leave the first car behind to allow the second one to spawn in the same street."""
    clears = [c["frame"] for c in route["checks"] if c["state"].get("clear")]
    case = journal.leg(route, district, clears)
    if district == 1:
        start = 5830
        # Both players have regrouped beside the fourth civilian.
        turns = [pad(start,"l"),pad(start+1,"right","y"),pad(start+218,"down")]
    else:
        start = 15961 - (clears[1]+20-100)
        # Jump to the third civilian on the pier before boarding the launch.
        turns = [pad(start,"l"),pad(start+1,"right","y"),pad(start+174,"right","y","b"),
                 pad(start+175,"right","y"),pad(start+263,"down")]
    for key in ("p1","p2"):
        case[key] = [e for e in case[key] if e["frame"] < start] + turns
    case["frames"] = turns[-1]["frame"] + 15
    case["checks"] = [c for c in case["checks"] if c["frame"] < start]
    return case


def mask(image):
    return sum(1 << i for i in range(6) if image[64+i*2:66+i*2] == bytes([81+i,174-i]))


def cuts(rom, case, before, after, model, out):
    """Observe native writes, then restart the cartridge before and after each byte."""
    first = out/"before.srm"
    first.write_bytes(before)
    state = out/"writes.json"
    actual = out/"after.srm"
    run([LUNA, "state", rom, "--until-frame", str(case["frames"]), "--no-render",
         "--srm-in", first, "--srm-out", actual, "--out", state,
         "--peek-at", move_address(rom.read_bytes()), "--peek", "70:0000:4c",
         "--peek-at-out", out/"writes.csv", *inputs(case)], timeout=120+case["frames"]//30)
    hits = tour.read(state)["peek_hits"]
    require(len(hits) == 2 and actual.read_bytes() == after, "expected exactly two vehicle stores")
    partial = tour.replace_slot(before,64+model*2,bytes([81+model]))
    require([bytes.fromhex(h["peeks"][0]["bytes_hex"]) for h in hits] ==
            [before[:76], partial[:76]], "unexpected intermediate vehicle marker")
    snapshots = []
    for image in (before,partial,after):
        tick, preserved, _ = tour.sample(rom,image,f"70:{BUTTONS['a']:x},71:0",94)
        expected = mask(after if image == after else before)
        require(tick["garage_mask"] == expected and preserved == image and tick["gallery_cards"] == 3
                and tick["gallery_ready"] and tick["saved_clear"] == 3, "torn ride or damaged Story")
        snapshots.append(dict(sha256=sha(image), garage=expected, prefix=image[:76].hex()))
    return snapshots


def collect(rom, plan, route, batteries, out):
    reports = []
    for district, model, name in ((1,1,"tram"),(3,4,"launch")):
        initial = batteries[2]
        require(not mask(initial) & (1 << model), f"{name} already unlocked")
        case = sidetrip(route, district)
        expected = mask(initial) | (1 << model)
        final = case["frames"]-1
        case["checks"].append(dict(frame=final, state=dict(
            district_no=district, garage_mask=expected, players=2, practice=0, run_mode=0)))
        frames = [final-65, final-2]
        battery = tour.Battery(initial, out/name, frames)
        result = replay(rom, case, trace=True, campaign=plan, review=battery, sprite_gate=True)
        trace = result.pop("trace")
        if result["failures"]:
            fields = "x1 y1 x2 y2 hearts rescued vehicle_x driver passenger garage_mask camera wall_x wall_hp blocked".split()
            diagnostic = {n:{key:state[key] for key in fields} for n,state in trace.items()
                          if n >= final-300 and (n == final or n%10 == 0)}
            (out/(name+"-debug.json")).write_text(json.dumps(diagnostic, indent=2)+"\n")
        require(not result["failures"] and not result["skipped"], f"{name}: {result['failures'][:3]}")
        changes = list(garage_writes(trace, mask(initial)))
        require(len(changes) == 1 and changes[0][1] == model and
                battery.image == garage_image(initial, changes), f"unexpected {name} battery write")
        for i in range(2,8):
            batteries[i] = garage_image(batteries[i], changes)
        boots = cuts(rom, case, initial, battery.image, model, out/name)
        reports.append(dict(name=name, input_sha256=digest(case), writes=changes, boots=boots,
                            sram_in=sha(initial), sram_out=sha(battery.image),
                            frames={n:sha((out/name/f"frame_{n:06d}.png").read_bytes()) for n in frames},
                            **{k:result[k] for k in ("updates","checks","skipped","max_wait_scanline","sprites")}))
        print(f"{name} unlocked on frame {changes[0][0]}", file=sys.stderr, flush=True)
    return reports


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("package", type=Path)
    parser.add_argument("saves", type=Path, help="cetras saves output from the complete co-op replay")
    parser.add_argument("output", type=Path)
    parser.add_argument("--rides-only", action="store_true")
    args = parser.parse_args()
    _, rom, _, report = audit(args.package)
    out = args.output
    out.mkdir(parents=True)
    route = tour.read(tour.REPLAYS/"arenas-team.json")
    batteries = restore(report, tour.read(args.saves), route)
    base = sha(batteries[2])
    rides = collect(rom, report["campaign"], route, batteries, out)
    result = dict(ok=True, version=1, physical_console_tested=False, emulator=run([LUNA,"--version"]).strip(),
                  sha256=report["sha256"], checkpoint=base, rides=rides)
    if not args.rides_only:
        suite, folder = tour.release_routes(report["campaign"])
        require(mask(batteries[7]) == 63, "missing vehicle type")
        result["chain"] = tour.chain(rom, report["campaign"], out, suite, folder, batteries)
    return result


if __name__ == "__main__":
    try:
        print(json.dumps(main()))
    except (OSError, KeyError, ValueError, IndexError, TypeError) as exc:
        print(json.dumps(dict(ok=False,error=str(exc))))
        sys.exit(1)
