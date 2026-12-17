"""Play different Stories on one battery and check collection, endings and migration."""
import argparse
import json
from pathlib import Path
import sys
import tempfile

import journal
from collection import browse
from contract import BUTTONS, digest
from play import inputs
from savecheck import BLANK, garage_image, move_address, record
from tour import (Battery, LUNA, REPLAYS, audit, read, replace_slot, replay, require,
                  run, sample, score_record, sha)


def previous():
    """Reconstitute the exact battery earned in the 0.17 continuity run."""
    data = (record(7, 6, 6, 63, 34, 0) + record(7, 7, 7, 127, 39, 0) +
            score_record(2, 7179, 2734) + score_record(1, 0, 2734) + BLANK[64:])
    image = garage_image(data, enumerate(range(6)))
    require(sha(image) == "6aa565d162290a0fbbf0f3df6eb50f2fcbfdb354ad1d50f9312842335f83adf7",
            "wrong 0.17 battery")
    return image


def mixed():
    # Fabricated v1 rollover fixture. The stale slot must NOT contribute cards.
    return (record(7, 254, 7, 127, 39, 0) + record(7, 255, 7, 84, 39, 0) + previous()[32:])


def play(rom, plan, case, initial, final, out, frames):
    battery = Battery(initial, out, frames)
    result = replay(rom, case, trace=True, review=battery, campaign=plan, sprite_gate=True)
    require(not result["failures"] and not result["skipped"], f"{out.name}: {result['failures'][:3]}")
    require(battery.image == final, f"{out.name}: unexpected battery {battery.image[:76].hex()}")
    result.pop("trace")
    return dict(sram_in=sha(initial), sram_out=sha(final), input_sha256=digest(case),
                pictures={f:sha((out/f"frame_{f:06d}.png").read_bytes()) for f in frames},
                **{k:result[k] for k in ("checks","updates","skipped","max_wait_scanline","sprites","journey")})


def inspect(rom, image, cards, district):
    state, after, _ = sample(rom, image, f"70:{BUTTONS['a']:x},71:0", 95)
    require(after == image and state["gallery_ready"] and state["gallery_cards"] == cards and
            state["saved_clear"] == (1 << district)-1 and state["garage_mask"] == 63 and
            state["arcade_best"] == 7179 and state["rush_best"] == 2734, "wrong gallery after reset")
    return dict(sha256=sha(image), cards=cards, district=district)


def migration(rom, case, initial, final):
    """Stop before each individual store, boot with the entire captured SRAM prefix."""
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        (folder/"in.srm").write_bytes(initial)
        run([LUNA, "state", rom, "--until-frame", str(case["frames"]), "--no-render",
             "--srm-in", folder/"in.srm", "--srm-out", folder/"out.srm",
             "--peek-at", move_address(rom.read_bytes()), "--peek", "70:0000:4c",
             "--peek-at-out", folder/"writes.csv", "--out", folder/"state.json",
             *inputs(case)], timeout=120+case["frames"]//30)
        hits = read(folder/"state.json")["peek_hits"]
        require(len(hits) == 17 and (folder/"out.srm").read_bytes() == final, "bad migration stores")
    expected, boots = initial, []
    for hit, (offset, value) in zip(hits, [(0,0), *enumerate(final[1:16],1), (0,67)]):
        captured = bytes.fromhex(hit["peeks"][0]["bytes_hex"]) + initial[76:]
        require(captured == expected, f"unexpected bytes before store {offset}")
        boots.append(inspect(rom, captured, 84, 7))
        expected = replace_slot(expected, offset, bytes([value]))
    require(expected == final, "incorrect commit")
    boots.append(inspect(rom, final, 85, 1))
    # A single damaged byte, a bad shifted copy, an impossible set and a
    # nonzero reserved field. Repair the XOR for the semantic checks.
    invalid = {}
    for label, changes in (("checksum",{10:84}), ("shift",{11:0}), ("missing",{10:84,11:168}),
                           ("range",{10:213}), ("reserved",{13:1}), ("unknown",{2:3})):
        data = bytearray(final)
        for offset, value in changes.items():
            data[offset] = value
        if label != "checksum":
            data[14] = 0
            for value in data[:14]:
                data[14] ^= value
            data[15] = data[14] ^ 255
        invalid[label] = inspect(rom, bytes(data), 84, 7)
    return dict(boots=boots, damaged=invalid)


def verify(package, out, baseline=False):
    _, rom, _, report = audit(package)
    plan = report["campaign"]
    lifetime = plan["gallery"].get("postcards") == "lifetime"
    require(lifetime != baseline, "use --baseline only for the previous release")
    out.mkdir(parents=True)
    old = mixed()
    route = read(REPLAYS/"arenas-team.json")
    clears = [c["frame"] for c in route["checks"] if c["state"].get("clear")]
    first = journal.leg(route, 1, clears)
    result = dict(version=1, ok=True, physical_console_tested=False, emulator=run([LUNA,"--version"]).strip(),
                  sha256=report["sha256"], lifetime=lifetime)
    result["before"] = browse(rom, plan, out, "before", old, 63, 84, (146,326))
    migrated = replace_slot(old, 0, record(7, 0, 1, 1, 7, 0, collection=85 if lifetime else None))
    result["first"] = play(rom, plan, first, old, migrated, out/"first", (clears[0]+6,))
    result["title"] = journal.title(rom, out, "current", migrated, 1, 1)
    result["after"] = browse(rom, plan, out, "after", migrated, 63, 85 if lifetime else 1, (146,286,326))
    if baseline:
        return result
    result["migration"] = migration(rom, first, old, migrated)
    # Reboot and actually resume into district two. Only card 1 belongs to this run.
    keys = BUTTONS["x"] | BUTTONS["start"]
    state, after, _ = sample(rom, migrated, f"70:{keys:x},71:0", 152)
    require(after == migrated and state["district_no"] == 2 and state["album"] == 1 and
            state["rescued_total"] == 7 and state["ticks"], "lifetime album leaked into resume")
    result["resume"] = {k:state[k] for k in ("district_no","album","rescued_total")}
    print("Mixed Story, migration and rollover passed", file=sys.stderr, flush=True)

    # Real previous complete save, then a fresh Story without visiting a secret room.
    # The regular ending must still play even with the entire gallery available.
    prior = previous()
    solo = read(REPLAYS/"arenas-solo.json")
    regular = next(c["frame"] for c in solo["checks"] if c["state"].get("ending_page") == 2)
    final = (record(7, 14, 7, 0, 39, 0, collection=127) +
             record(7, 13, 6, 0, 34, 0, collection=127) + prior[32:])
    result["solo"] = play(rom, plan, solo, prior, final, out/"solo", (regular+4,))
    result["ending_page"] = 2
    result["finished"] = journal.title(rom, out, "finished", final, 7, 0)
    result["all"] = browse(rom, plan, out, "all", final, 63, 127, (126,146,406))
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("package", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--baseline", action="store_true")
    args = parser.parse_args()
    try:
        print(json.dumps(verify(args.package, args.output, args.baseline)))
    except (OSError, KeyError, TypeError, IndexError, ValueError) as exc:
        print(json.dumps(dict(ok=False, error=str(exc))))
        sys.exit(1)
