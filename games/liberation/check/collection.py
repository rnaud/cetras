"""Inspect the native album on blank, legacy, damaged and complete batteries."""
import argparse
import json
from pathlib import Path
import tempfile
import struct

from tour import (Battery, BLANK, GAME, LUNA, PANEL_CHARS, REPLAYS, VRAM, audit,
                  digest, read, record, replace_slot, replay, require, run, score_record, sha, story)

from savecheck import capture, separate_garage, move_address


class Screen(Battery):
    def options(self, folder):
        args = super().options(folder)
        for row in (21, 5, 20, 12):
            args.extend(["--peek", f"VRAM:{VRAM['intro']+row*32+5:x}:2c"])
        return args

    def collect(self, folder, state):
        super().collect(folder, state)
        self.rows, self.album = {}, {}
        for hit in state["peek_hits"]:
            self.album[hit["frame"]] = struct.unpack("<22H", bytes.fromhex(hit["peeks"][-4]["bytes_hex"]))
            lines = []
            for sample in hit["peeks"][-3:]:
                cells = struct.unpack("<22H", bytes.fromhex(sample["bytes_hex"]))
                lines.append("".join(PANEL_CHARS[x-91] if 91 <= x <= 127 else " "
                                     for x in (v & 1023 for v in cells)).strip())
            self.rows[hit["frame"]] = lines


def browse(rom, plan, out, name, image, mask, cards, pictures=()):
    case = read(GAME/"campaign/gallery/replays/gallery.json")
    spec = read(GAME/"patches/paris-gallery.json")["gallery"]
    items = spec["crew"] + spec["vehicles"] + spec["cards"]
    count = bin(cards).count("1")
    unlocked = [True, True, count >= 2, count >= 4]
    unlocked.extend(bool(mask & bit) for bit in (1, 4, 32, 2, 16, 8))
    unlocked.extend(bool(cards & (1 << n)) for n in range(7))
    for c in case["checks"]:
        state = c["state"]
        state["garage_mask"] = mask
        if state["gallery_entry"]:
            state.update(gallery_cards=cards, gallery_open=int(unlocked[state["gallery_entry"]-1]))
    battery = Screen(image, out/name, pictures)
    result = replay(rom, case, trace=True, campaign=plan, review=battery, sprite_gate=True)
    require(not result["failures"] and not result["skipped"], f"{name}: {result['failures'][:4]}")
    require(image == battery.image, f"{name}: browsing changed the battery")
    rows = []
    if plan["gallery"].get("postcards") == "lifetime":
        for i in range(17):
            line = battery.album[86 + 20*i]
            require(list(line[4:9]) == [0x2000 | (91 + PANEL_CHARS.index(c)) for c in "ALBUM"],
                    f"{name}: missing album label")
            for n in range(7):
                want = (0x2400 | (91 + PANEL_CHARS.index(str(n+1)))) if cards & (1 << n) else 0x202c
                require(line[10+n] == want, f"{name}: wrong album tile {n+1} for entry {i+1}")
    for i, item in enumerate(items):
        title, detail, lock = battery.rows[86 + 20*i]
        hint = ("FIND 2 CARDS" if i == 2 else "FIND 4 CARDS") if i < 4 else (
            "DRIVE IN STORY" if i < 10 else "FIND THE BLUE DOOR")
        require(title == item["name"] and lock == ("" if unlocked[i] else "LOCKED") and
                detail == (item["detail"] if unlocked[i] else hint),
                f"{name}, entry {i+1}: {title}/{detail}/{lock}")
        rows.append([title, detail, lock])
    peak = max(t["gallery_dma"] for t in result["trace"].values())
    require(peak == 3072, f"bad transfer size {peak}")
    return dict(name=name, battery=sha(image), input_sha256=digest(case), rows=rows,
                pictures={str(f): sha((out/name/f"frame_{f:06d}.png").read_bytes()) for f in pictures},
                peak_transfer_bytes=peak, **{k: result[k] for k in
                ("checks", "updates", "max_wait_scanline", "skipped", "peak_pcm")})


def drive(rom, plan, out):
    route = read(REPLAYS/"arenas-team.json")
    first = next(c["frame"] for c in route["checks"] if c["state"].get("driver"))
    case = dict(frames=first+15)
    for key in ("p1", "p2", "checks"):
        case[key] = [c for c in route[key] if c["frame"] < case["frames"]]
    battery = Battery(BLANK, out/"drive", ())
    result = replay(rom, case, trace=True, campaign=plan, review=battery, sprite_gate=True)
    require(not result["failures"] and not result["skipped"], f"drive: {result['failures'][:4]}")
    require(battery.image == replace_slot(BLANK, 64, bytes([81,174])), "first ride marker")
    with tempfile.TemporaryDirectory() as tmp:
        hits, final = capture(rom, case, move_address(rom.read_bytes()), Path(tmp), gallery=True)
    journal, image, writes = separate_garage(hits, final, result["trace"])
    require(not journal and image == BLANK and final == battery.image and len(writes) == 1,
            "expected only two garage stores")
    check = browse(rom, plan, out, "driven", final, 1, 0, (166, 186))
    return dict(input_sha256=digest(case), writes=writes, boot=check,
                **{k:result[k] for k in ("updates", "checks", "max_wait_scanline", "skipped")})


def animate(rom, plan, image):
    case = dict(p1=[], p2=[], checks=[])
    frame = 70
    for i in range(10):
        case["p1"].extend([dict(frame=frame, buttons=["right" if i else "a"]),
                           dict(frame=frame+1, buttons=[])])
        case["checks"].append(dict(frame=frame+15, state=dict(gallery_entry=i+1, gallery_ready=1)))
        frame += 80 if i < 5 else 130
    case["frames"] = frame
    battery = Battery(image, None, ())
    result = replay(rom, case, trace=True, campaign=plan, review=battery, sprite_gate=True)
    require(not result["skipped"] and not result["failures"] and battery.image == image,
            f"animation: {result['failures'][:4]}")
    counts = []
    for i in range(10):
        poses = [s["gallery_pose"] for s in result["trace"].values()
                 if s["gallery_entry"] == i+1 and s["gallery_ready"]]
        count = 16 if i < 4 else 1 if i == 4 else 4
        changes = [x for j,x in enumerate(poses) if not j or poses[j-1] != x]
        require(changes[:count] == list(range(count)) and
                (changes == [0] if count == 1 else changes[count:count+1] == [0]),
                f"entry {i+1} failed to loop: {changes}")
        counts.append(count)
    return dict(poses=counts, input_sha256=digest(case), updates=result["updates"], skipped=result["skipped"])


def verify(rom, report, out):
    require(sha(rom.read_bytes()) == report["sha256"], "wrong image")
    plan = report["campaign"]
    out.mkdir(parents=True)
    all_rides = bytes(b for n in range(6) for b in (81+n, 174-n))
    old = replace_slot(story(), 48, score_record(1, 7179, 2734))
    complete = replace_slot(replace_slot(old, 16, record(7, 7, 7, 127, 39, 0)), 64, all_rides)
    four = replace_slot(old, 16, record(7, 7, 7, 85, 39, 0))
    torn = replace_slot(replace_slot(complete, 16, record(7, 7, 7, 21, 39, 0)), 67, b"\xff")
    pictures = tuple(86+20*i for i in range(17))
    runs = [browse(rom, plan, out, "blank", BLANK, 0, 0, (60, 86, 92, 106, 126, 166, 286, 416, 476)),
            browse(rom, plan, out, "legacy", old, 0, 3),
            browse(rom, plan, out, "four", four, 0, 85),
            browse(rom, plan, out, "torn", torn, 61, 21),
            browse(rom, plan, out, "complete", complete, 63, 127, pictures)]
    return dict(ok=True, sha256=report["sha256"], physical_console_tested=False,
                emulator=run([LUNA, "--version"]).strip(), gallery=runs,
                animation=animate(rom, plan, complete), drive=drive(rom, plan, out))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.source.is_dir():
        _, rom, _, report = audit(args.source)
    else:
        report = read(args.source)
        rom = Path(report["rom"])
    print(json.dumps(verify(rom, report, args.output)))
