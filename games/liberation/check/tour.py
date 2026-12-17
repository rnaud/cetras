"""Check a linked Paris cartridge with real controller inputs and 8 KiB SRAM images."""
import argparse
import json
from pathlib import Path
import struct
import sys
import tempfile

GAME = Path(__file__).resolve().parents[1]
ROOT = GAME.parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from art import PANEL_CHARS, VRAM
from cartridge import audit, require, sha
from contract import BUTTONS, FIELDS, digest
from native import LUNA, run
from play import inputs, replay, symbols
from savecheck import BLANK, garage_image, garage_writes, move_address, record

REPLAYS = ROOT / "docs/replays"


def release_routes(plan):
    """Select by recorded input hashes so an old ROM keeps its original routes."""
    hashes = plan["campaign_replays"]
    for suite in ("tour", "arenas"):
        folder = GAME / "campaign" / suite / "replays"
        if all(hashes.get(name) == digest(read(folder/(name+".json")))
               for name in ("rush_team", "rush_solo", "rush_loss")):
            return suite, folder
    raise ValueError("no matching Boss Rush recordings for this cartridge")


def read(path):
    return json.loads(path.read_text())


def story(plan=None):
    # Two actual clears on the previous cartridge. Both Story slots are occupied.
    data = read(ROOT / "docs/paris-journal/saves.json")
    journal = bytes.fromhex(data["checkpoints"][1]["snapshots"][-1])
    require(journal == record(7, 2, 2, 3, 13, 0) + record(7, 1, 1, 1, 7, 0), "old save")
    if plan and plan.get("gallery", {}).get("postcards") == "lifetime":
        from journal import full_slot
        journal = full_slot(plan, 2) + full_slot(plan, 1)
    return journal + BLANK[32:]


def score_record(seq, arcade, rush):
    scores = struct.pack("<HH", arcade, rush)
    data = bytes([82, 1, 7, seq]) + scores + bytes(x ^ 255 for x in scores) + bytes([seq ^ 255, 0])
    checksum = 0
    for byte in data:
        checksum ^= byte
    return data + bytes([checksum, checksum ^ 255])


def replace_slot(image, offset, payload):
    return image[:offset] + payload + image[offset+len(payload):]


def sample(rom, image, pad, frames, dest=None, row=9):
    """Cold boot with one controller and inspect the CPU and displayed BG3 text."""
    _, table, _, count = symbols(rom)
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        (folder / "in.srm").write_bytes(image)
        from journal import menu_start
        address = VRAM["intro"] + menu_start(rom)*32 if row == 9 else VRAM["clearmap"] + row*32
        run([LUNA, "state", rom, "--until-frame", str(frames),
             "--srm-in", folder / "in.srm", "--srm-out", folder / "out.srm",
             "--peek", table + f":{2*count:x}", "--peek", f"VRAM:{address:x}:1c0",
             "--out", folder / "state.json", "--input", pad,
             *(["--screenshot", dest] if dest else ["--no-render"])])
        after = (folder / "out.srm").read_bytes()
        state, hud = [bytes.fromhex(p["bytes_hex"]) for p in read(folder/"state.json")["peeks"]]
    cells = [x & 1023 for x in struct.unpack("<224H", hud)]
    text = []
    for n in range(7):
        start = 3 if row == 9 else 5
        line = "".join(PANEL_CHARS[x-91] if 91 <= x <= 127 else "." if x == 44 else " "
                       for x in cells[n*32+start:n*32+32-start])
        text.append(" ".join(line.split()))
    return dict(zip(FIELDS, struct.unpack(f"<{count}H", state))), after, text


def boot(rom, image, scores, mode, dest=None):
    pad = "down" if mode == 1 else "up"
    state, after, lines = sample(rom, image, f"70:{BUTTONS[pad]:x},71:0", 90, dest)
    require(image == after and state["title"] and state["tour_choice"] == mode and
            (state["arcade_best"], state["rush_best"]) == scores and state["saved_clear"] == 3,
            f"boot mismatch {scores}, {lines}")
    require(lines[0] == ("START ARCADE" if mode == 1 else "START BOSS RUSH") and
            lines[2] == f"BEST {scores[mode-1]*10:06d}" and
            lines[5:] == ["NEXT 3 LA SEINE", "13 SAFE CARDS 12....."], f"menu: {lines}")
    return lines


class Battery:
    def __init__(self, image, out, frames):
        self.image, self.out, self.frames = image, out, frames

    def options(self, folder):
        (folder/"in.srm").write_bytes(self.image)
        opts = ["--srm-in", folder/"in.srm", "--srm-out", folder/"out.srm", "--peek", "OAM:0:220"]
        if not self.frames:
            return opts + ["--no-render"]
        self.out.mkdir()
        opts += ["--screenshot-dir", self.out]
        for f in self.frames:
            opts.extend(["--screenshot-frames", f"{f}..{f}"])
        return opts

    def collect(self, folder, state):
        self.image = (folder/"out.srm").read_bytes()


def playthrough(rom, plan, path, out, mode, team, pictures=()):
    # A prior score in the other mode must survive a victory in this one.
    prior = (0, 129) if mode == 1 else (1630, 0)
    image = replace_slot(story(), 48, score_record(1, *prior))
    return challenge(rom, plan, path, out, mode, team, pictures, image, prior)[0]


def challenge(rom, plan, path, out, mode, team, pictures, image, prior, checkpoint=None):
    name, case = path.stem, read(path)
    input_digest = digest(case)
    # Standalone replay cases assume a blank battery. Keep every assertion,
    # substituting only the known values of the pre-existing records.
    records = {"saved_clear": 3}
    if mode == 1:
        records["rush_best"] = prior[1]
    else:
        records["arcade_best"] = prior[0]
    for check in case["checks"]:
        state = check["state"]
        for field, expected in records.items():
            if field in state:
                require(state[field] == 0, f"unexpected blank battery assumption: {field}")
                state[field] = expected
    # This test starts either with a blank score area or with one committed record.
    first = prior == (0, 0)
    base = story() if checkpoint is None else checkpoint
    require(base[:64] in (story()[:64], story(plan)[:64]) and len(base) == len(BLANK),
            "wrong Story or score area")
    require(image == (base if first else replace_slot(base, 48, score_record(1, *prior))),
            "unexpected incoming score records")
    battery = Battery(image, out/name, pictures)
    r = replay(rom, case, trace=True, campaign=plan, review=battery, sprite_gate=True)
    trace = r.pop("trace")
    require(not r["failures"], f"{name}: {r['failures'][:3]}")
    events = r["journey"]["clears"]
    require(len(events) == 7 and r["peak_pcm"] > 0, f"{name}: incomplete")
    total, breakdown = 0, []
    for i, event in enumerate(events, 1):
        row = trace[event["frame"]]
        hp = max(s["boss_hp"] for s in trace.values() if s["district_no"] == i and not s["loading"])
        earned = row["bonus"] + row["rescued"]*500 + row["defeated"]*50 + hp*10 + 1000 + row["hearts"]*200
        total = min(655350, total+earned)
        require(row["run_points"] * 10 == total and event["players"] == team and
                event["district"] == i and row["run_mode"] == mode and row["boss"] == 8 and
                not row["boss_hp"] and not row["audio_faults"], f"{name}: tally {i}")
        breakdown.append(dict(district=i, hp=hp, hearts=row["hearts"], earned=earned,
                              cumulative=total, guards=row["blast_count"]))
    require(events[-1]["total"] == (0 if mode == 2 else 39) and
            events[-1]["album"] == (127 if mode == 1 and team == 2 else 0), "campaign totals")
    committed = trace[events[-1]["frame"]+1]
    scores = (total//10, prior[1]) if mode == 1 else (prior[0], total//10)
    require(committed["run_end"] == 2 and committed["score_saved"] == 1 and
            (committed["arcade_best"], committed["rush_best"]) == scores, "missing record")
    seq, offset = (1, 48) if first else (2, 32)
    require(battery.image == replace_slot(image, offset, score_record(seq, *scores)), "unexpected battery")
    require(not r["skipped"], f"{name}: missed refresh")
    menu = boot(rom, battery.image, scores, mode, out/(name+"-record.png"))
    result = dict(name=name, input_sha256=input_digest, points=breakdown, menu=menu,
                  sram_in=sha(image), sram_out=sha(battery.image), peak=timing_peak(r, trace),
                  frames={str(f): sha((out/name/f"frame_{f:06d}.png").read_bytes()) for f in pictures},
                  **{k: r[k] for k in ("checks", "updates", "skipped", "max_wait_scanline", "sprites",
                                       "cpu_active_pct", "dma_pct", "peak_pcm", "journey")})

    if input_digest != digest(case):
        result["seeded_case_sha256"] = digest(case)
    return result, battery.image, scores


def timing_peak(result, trace):
    area, data = max(result["timing"].items(), key=lambda item: item[1]["max_wait_scanline"])
    frame = data["worst_frame"]
    sample = trace[frame]
    fields = ("district_no", "players", "camera", "x1", "y1", "x2", "y2", "boss",
              "run_mode", "ticks", "front_kind", "front_wave", "driver", "passenger",
              "patrol_count", "section", "hearts", "rescued", "defeated", "blast_count")
    return dict(area=area, frame=frame, scanline=data["max_wait_scanline"],
                state={field: sample[field] for field in fields})


def chain(rom, plan, out, suite, folder, batteries=None):
    """Play both challenges on a previous Story battery, then finish that same Story."""
    import journal

    initial_image = story() if batteries is None else batteries[2]
    image = initial_image
    before = sha(image)
    challenges = []
    scores = (0, 0)
    for mode, source in ((2, folder/"rush_team.json"), (1, REPLAYS/f"{suite}-arcade-team.json")):
        result, image, scores = challenge(rom, plan, source, out, mode, 2, (), image, scores, initial_image)
        challenges.append(result)
        print(f"{source.stem} record verified", file=sys.stderr, flush=True)
    expected = {"tour": (7179, 2654), "arenas": (7179, 2734)}
    require(scores == expected[suite], f"unexpected pair of co-op records {scores}")
    route = read(REPLAYS/("arenas-team.json" if suite == "arenas" else "charges-team.json"))
    clears = [c["frame"] for c in route["checks"] if c["state"].get("clear") == 1]
    require(len(clears) == 7, "expected seven Story clears")
    battery = journal.Battery(image)
    checkpoints = []
    for n in range(3, 8):
        case = journal.leg(route, n, clears)
        direction, mode = ("down", 1) if n % 2 else ("up", 2)
        case["p1"][:0] = [dict(frame=70, buttons=[direction]), dict(frame=71, buttons=[])]
        case["checks"].insert(0, dict(frame=82, state=dict(
            title=1, tour_choice=mode, saved_clear=(1 << (n-1))-1,
            arcade_best=scores[0], rush_best=scores[1])))
        prior = battery.image
        r = replay(rom, case, trace=True, campaign=plan, review=battery, sprite_gate=True)
        require(not r["failures"] and not r["skipped"], f"Story {n}: {r['failures'][:3]}")
        state = r["last"]
        mask = (1 << n) - 1
        goal = journal.full_slot(plan, n)
        expected = prior
        if "gallery" in plan:
            initial = next(iter(r["trace"].values()))["garage_mask"]
            expected = garage_image(prior, garage_writes(r["trace"], initial))
        require(state["saved_clear"] == mask and state["clear"] and not state["run_mode"] and
                (state["arcade_best"], state["rush_best"]) == scores and
                battery.image == replace_slot(expected, 16 * (n % 2), goal), f"bad checkpoint {n}")
        if batteries is not None:
            require(battery.image == replace_slot(batteries[n], 32, image[32:64]),
                    f"Story and garage diverged from uninterrupted co-op after district {n}")
        if n == 7:
            require(state["ending_page"] == 3, "missing album ending")
        checkpoints.append(dict(district=n, input_sha256=digest(case), sram_in=sha(prior),
                                sram_out=sha(battery.image), ending_page=state["ending_page"],
                                peak=timing_peak(r, r["trace"]),
                                **{k: r[k] for k in ("checks", "updates", "skipped", "sprites", "journey")}))
        print(f"Story {n} verified", file=sys.stderr, flush=True)
    menu = journal.title(rom, out, "finished", battery.image, 7, 127)
    for direction, high in zip(("down", "up"), scores):
        state, after, lines = sample(rom, battery.image, f"70:{BUTTONS[direction]:x},71:0", 90,
                                     out/("finished-"+direction+".png"))
        require(after == battery.image and state["saved_clear"] == 127 and
                lines[2] == f"BEST {high*10:06d}" and lines[5:] == menu["screen"][-2:],
                f"lost record after completing Story: {lines}")
    result = dict(sram_in=before, sram_out=sha(battery.image), challenges=challenges,
                  checkpoints=checkpoints, menu=menu)
    if batteries is not None:
        from collection import browse
        result["gallery"] = browse(rom, plan, out, "earned", battery.image, 63, 127,
                                   (126, 146, 166, 186, 206, 226, 246, 266, 406))
    return result


def cuts(rom, out, routes):
    """Sample real WRAM to SRAM stores at each byte, then reset from each image."""
    prior = (12345, 17)
    goal = (12345, 129)
    image = replace_slot(story(), 32, score_record(254, 12345, 11) + score_record(255, *prior))
    case = read(routes/"rush_loss.json")
    address = move_address(rom.read_bytes())
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        (folder/"in.srm").write_bytes(image)
        run([LUNA, "state", rom, "--until-frame", str(case["frames"]), "--no-render",
             "--srm-in", folder/"in.srm", "--srm-out", folder/"out.srm",
             "--peek-at", address, "--peek", "70:0000:40", "--peek-at-out", folder/"cuts.csv",
             "--out", folder/"state.json", *inputs(case)])
        hits = read(folder/"state.json")["peek_hits"]
        final = (folder/"out.srm").read_bytes()
    require(len(hits) == 17 and len(final) == len(BLANK), "expected 17 byte writes")
    expected, payload = image, score_record(1, *goal)
    snapshots = []
    for index, (offset, value) in enumerate([(0,0), *enumerate(payload[1:],1), (0,82)]):
        captured = bytes.fromhex(hits[index]["peeks"][0]["bytes_hex"])
        require(captured == expected[:64], f"unexpected data before write {index}")
        snapshots.append(captured)
        boot(rom, captured + image[64:], prior, 2)
        expected = replace_slot(expected, 32+offset, bytes([value]))
    require(final == expected, "challenge commit touched other battery bytes")
    snapshots.append(final[:64])
    boot(rom, final, goal, 2, out/"rollover.png")
    boot(rom, final, goal, 1)
    for offset in (0, 3, 5, 6, 9, 12, 14, 15):
        bad = replace_slot(final, 32+offset, bytes([final[32+offset] ^ 1]))
        boot(rom, bad, prior, 2)
    state, after, _ = sample(rom, final, f"70:{BUTTONS['x'] | BUTTONS['start']:x},71:0", 150)
    require(after == final and state["district_no"] == 3 and state["album"] == 3
            and state["rescued_total"] == 13 and state["ticks"] and not state["run_mode"],
            "Story no longer resumes")
    # Equal and lower scores must leave both records and all of Story untouched.
    results = []
    for previous in (129, 2654):
        data = replace_slot(story(), 32, score_record(2, 12345, previous))
        label = "tie" if previous == 129 else "lower"
        pad = ",".join(f"{e['frame']}:{sum(BUTTONS[b] for b in e['buttons']):x}" for e in case["p1"])
        state, after, lines = sample(rom, data, pad, 540, out/(label+".png"), 5)
        require(after == data and not state["score_saved"] and state["run_end"] == 1 and
                state["run_points"] == 129 and lines[1] == "RUN OVER" and
                lines[3:5] == ["SCORE 001290", f"BEST {previous*10:06d}"], f"{label}: {lines}")
        results.append(dict(test=label, rows=lines, battery=sha(after)))
    return dict(writes=len(hits), boots=len(snapshots), probe=address, damaged_records=8,
                old_scores=prior, new_scores=goal, sram_in=sha(image), sram_out=sha(final),
                snapshots=[s.hex() for s in snapshots], resume_district=3, comparisons=results)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("package", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("test", choices=["cuts", "chain", "rush_solo", "rush_team", "arcade_solo", "arcade_team"])
    args = parser.parse_args()
    _, rom, _, report = audit(args.package)
    return verify(rom, report, args.output, args.test)


def verify(rom, report, out, test):
    require(sha(rom.read_bytes()) == report["sha256"], "wrong build")
    suite, routes = release_routes(report["campaign"])
    out.mkdir(exist_ok=False, parents=True)
    if test == "cuts":
        data = cuts(rom, out, routes)
    elif test == "chain":
        data = chain(rom, report["campaign"], out, suite, routes)
    else:
        mode = 2 if test.startswith("rush") else 1
        players = 2 if test.endswith("team") else 1
        source = (routes / (test+".json") if mode == 2 else
                  REPLAYS / (suite+"-"+test.replace("_","-")+".json"))
        pictures = []
        if test == "rush_team":
            pictures = ([280, 949, 1054, 1232, 1348, 2092, 2208, 2362, 3290, 4050,
                         5320, 6182, 6208, 6411, 6850] if suite == "arenas" else
                        [280, 710, 1050, 2090, 3290, 4050, 5320, 6400, 7090])
        data = playthrough(rom, report["campaign"], source, out, mode, players, pictures)
    result = dict(ok=True, version=1, test=test, physical_console_tested=False, sha256=report["sha256"],
                  emulator=run([LUNA, "--version"]).strip(), **data)
    (out/"report.json").write_text(json.dumps(result, indent=2)+"\n")
    return result


if __name__ == "__main__":
    try:
        print(json.dumps(main()))
    except (OSError, ValueError, KeyError, IndexError, TypeError) as e:
        print(json.dumps(dict(ok=False, error=str(e))))
        sys.exit(1)
