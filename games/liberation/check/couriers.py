"""Audit the extended Montmartre recording against the linked courier art and OAM."""
import argparse
import json
from pathlib import Path
import sys

from PIL import Image

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools"))
from art import VRAM
from cartridge import file_offset, require, sha
from play import replay


# Unoccluded wall above the road in the reviewed NTSC recording. If BG2
# loses its cutoff the right map leaks the motorcycle cache into this area.
EDGE = {3244: "cbb0c7a124f7341479d5253d8989c1df15da52fd906c023a5ebab7e0064ec9c6",
        4398: "02852eafb4685e7910fd85ad24c0486de7236f7f2a7e5af5675fa64a003d6fd7"}


def edge_hashes(output, shift=0):
    hashes = {}
    for original, expected in EDGE.items():
        n = original + (shift if original < 4000 else 2*shift)
        with Image.open(output / f"frame_{n:06d}.png") as frame:
            hashes[n] = sha(frame.convert("RGB").crop((216, 96, 256, 144)).tobytes())
        require(hashes[n] == expected, f"BG2 edge mismatch at {n}")
    return hashes


class Runner:
    def __init__(self, output, selected):
        self.output = output
        self.selected = selected
        self.samples = {}

    def options(self, folder):
        opts = ["--peek", "OAM:0:220", "--screenshot-dir", self.output]
        for row in range(4):
            word = VRAM["actors"] + (448 + 16 * row) * 16
            opts.extend(["--peek", f"VRAM:{word:x}:80"])
        for n in sorted(self.selected):
            opts.extend(["--screenshot-frames", f"{n}..{n}"])
        return opts

    def collect(self, folder, state):
        for hit in state["peek_hits"]:
            raw = [bytes.fromhex(p["bytes_hex"]) for p in hit["peeks"][1:6]]
            self.samples[hit["frame"]] = raw[0], b"".join(raw[1:])


def verify(rom, report, case, output):
    require(sha(rom.read_bytes()) == report["sha256"], "ROM hash mismatch")
    samples = {250, 330, 506, 910, 1188, 1625, 1968, 3000, 3244, 3774, 4398, 4562,
               4650, 5150, 5350, 7000, 7500, 8621, 9650, 9875, 10665}
    shift = 16 if any(c["state"].get("hud_prompt") == "REGROUP" for c in case["checks"]) else 0
    if shift:
        samples = {n + shift*sum(n >= t for t in (1983, 4025, 5397, 9489)) for n in samples}
    output.mkdir(parents=True, exist_ok=False)
    probe = Runner(output, samples)
    result = replay(rom, case, trace=True, sprite_gate=True, review=probe, campaign=report["campaign"])
    require(not result["failures"], str(result["failures"][:2]))
    data = rom.read_bytes()
    asset = report["rom_assets"]["runner"]
    offset = file_offset(asset["bank"], asset["address"])
    cells = [data[offset+i*512:offset+(i+1)*512] for i in range(10)]
    require(len(set(cells)) == 10 and asset["bytes"] == 5120, "missing courier poses")
    trace = result["trace"]
    edges = edge_hashes(output, shift)
    poses = set()
    visible = 0
    crossings = []
    frames = {}
    for n, row in trace.items():
        prev = trace.get(n-1)
        if not prev or not prev["front_no"]:
            continue
        oam, pixels = probe.samples[n]
        require(pixels in cells, f"partial courier at {n}")
        if prev["front_partner"]:
            visible += 1
            poses.add(cells.index(pixels))
            if prev["front_kind"] == 3 and prev["players"] == 2:
                center = prev["front_partner"] + prev["camera"]
                for player in (1, 2):
                    if prev[f"y{player}"] > 165:
                        # Stance reach can offset the rendered muzzle by five pixels.
                        require(abs(prev[f"draw{player}"] - center) >= 11,
                                f"escort hidden by P{player} at {n}")
            require(oam[41] == 159 and oam[40] == prev["front_partner"] - 16, f"courier position at {n}")
        if not row["front_no"]:
            require(pixels == cells[0], f"civilian not restored at {n}")
            crossings.append(n)
        if n in samples:
            png = (output / f"frame_{n:06d}.png").read_bytes()
            frames[n] = dict(prompt=row["hud_prompt"], cell=cells.index(pixels), sha256=sha(png))
    require(poses.issuperset(range(1, 10)) and len(crossings) == 4, "incomplete crossings")
    evidence = dict(rom=report["sha256"], physical_console_tested=False, samples=visible,
                    poses=sorted(poses), restored=crossings, frames=frames, edge_rgb=edges)
    (output / "evidence.json").write_text(json.dumps(evidence, indent=2)+"\n")
    return dict(ok=True, samples=visible, restored=crossings, output=str(output))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("package", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        report = json.loads((args.package/"report.json").read_text())
        source = json.loads((args.package/"manifest.json").read_text())
        print(json.dumps(verify(args.package/report["rom"], report,
                                source["replays"]["part_first"], args.output)))
    except (ValueError, OSError, KeyError, IndexError, TypeError) as exc:
        print(json.dumps(dict(ok=False, error=str(exc))))
        sys.exit(1)
