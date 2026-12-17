"""Measure the two displayed bodies across each return, including pause and late join."""
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools"))
from art import VRAM
from cartridge import audit, require, sha
from contract import digest
from native import run, LUNA
from play import replay


class Display:
    def __init__(self, path, frames):
        self.path = path
        self.frames = frames
        self.positions = {}
        self.meters = {}

    def options(self, folder):
        self.path.mkdir(parents=True, exist_ok=False)
        opts = ["--peek", "OAM:0:220", "--screenshot-dir", self.path]
        for bg, row in (("hudmap", 24), ("clearmap", 2), ("clearmap", 23)):
            opts.extend(["--peek", f"VRAM:{VRAM[bg]+row*32+11:x}:14"])
        for n in self.frames:
            opts.extend(["--screenshot-frames", f"{n}..{n}"])
        return opts

    def collect(self, folder, state):
        for hit in state["peek_hits"]:
            n = hit["frame"]
            raw, pause, clear, old = (bytes.fromhex(p["bytes_hex"]) for p in hit["peeks"][1:5])
            # 40px profile, four 8px head objects and a 32px body per hero.
            pair = []
            for slot in (4, 5):
                high = (raw[513] >> (2*(slot-4))) & 3
                x = raw[4*slot] - 256 * (high & 1)
                pair.append((x + 16, raw[4*slot+1] + 32, high >> 1))
            self.positions[n] = pair
            self.meters[n] = (pause, clear, old)


def run_case(rom, report, case, out, frames, windows, baseline=False):
    probe = Display(out, frames)
    result = replay(rom, case, trace=True, sprite_gate=True, review=probe, campaign=report["campaign"])
    require(not result["failures"], str(result["failures"][:3]))
    trace = result["trace"]
    evidence = dict(replay=digest(case), updates=result["updates"], skipped=result["skipped"],
                    screenshots={n:sha((out/f"frame_{n:06d}.png").read_bytes()) for n in frames},
                    returns=[])
    for start, stop in windows:
        entry = trace[start-1]
        require(entry["front_no"] and trace[stop]["front_no"] == 0, "wrong exit frame")
        require(trace[stop]["bonus"] == entry["bonus"] + 500, "completion credit")
        peak = [0, 0]
        for t in range(start-1, stop+1):
            row = trace[t]
            if t < stop:
                for key in ("street_camera", "ticks", "bonus", "rescued", "hearts", "street_x1"):
                    require(row[key] == entry[key], f"{key} advanced before {stop}")
            for i in range(row["players"]):
                # OAM contents lag the CPU probe by one tick.
                x, y, big = probe.positions[t+1][i]
                expected = (row[f"draw{i+1}"]-row["camera"], row[f"y{i+1}"], 1)
                require((x, y, big) == expected, f"P{i+1} OAM at {t+1}")
                if t >= start and trace[t-1]["players"] > i:
                    a, b, _ = probe.positions[t][i]
                    peak[i] = max(peak[i], abs(x-a), abs(y-b))
        if baseline:
            require(max(peak) > 60, "lost the original snap regression")
        else:
            require(max(peak) <= 3, f"visible snap at {stop}: {peak}")
            require(trace[stop]["hud_prompt"] not in ("REGROUP", "GO TO ARROW", "PAUSED"),
                    f"stale prompt at {stop}")
        evidence["returns"].append(dict(begin=start, resume=stop, max_step_px=peak,
                                        street_prompt=trace[stop].get("hud_prompt")))
    meter = b"".join(bytes((ord(c) if c != " " else 0, 0x24)) for c in "MISS 00000")
    if out.name == "rally_pause":
        require(all(probe.meters[t][0] == meter for t in range(2010, 2028)), "pause meter")
        # meter_commit clears tile numbers but keeps BG3 palette and priority bits.
        blank = bytes((0, 0x24)) * 10
        require(all(probe.meters[t][0] == blank for t in range(2030, 2049)), "meter left behind")
        evidence["pause_meter_row"] = 24
    if out.name == "part_first":
        _, top, boots = probe.meters[10729]
        require(top == meter and boots == bytes(20), "results meter still overlaps actors")
        evidence["clear_meter_row"] = 2
    return evidence


def verify(previous, package, out):
    _, old, src, before = audit(previous)
    _, rom, archive, report = audit(package)
    data = dict(version=1, previous=before["sha256"], rom=report["sha256"],
                emulator=run([LUNA, "--version"]).strip(), physical_console_tested=False)
    data["original"] = run_case(old, before, src["replays"]["front_join"], out/"old",
                                [2002, 2003], [(2001, 2001)], baseline=True)
    for name, frames, windows in (
        ("front_join", [2002, 2003, 2015, 2029, 2030], [(2001, 2028)]),
        ("rally_pause", [2015, 2033], [(2001, 2049)]),
        ("rally_join", [2037, 2050], [(2016, 2048)]),
        ("part_first", [1990, 2001, 4059, 5447, 9555, 10729],
         [(n-16, n) for n in (1999, 4057, 5445, 9553)]),
    ):
        data[name] = run_case(rom, report, archive["replays"][name], out/name, frames, windows)
    (out/"handoffs.json").write_text(json.dumps(data, indent=2)+"\n")
    return dict(ok=True, rom=report["sha256"], output=str(out))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("previous", type=Path)
    parser.add_argument("package", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    try:
        print(json.dumps(verify(args.previous, args.package, args.out)))
    except (KeyError, OSError, TypeError, ValueError, IndexError) as exc:
        print(json.dumps(dict(ok=False, error=str(exc))))
        sys.exit(1)
