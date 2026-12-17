"""Reproduce the fixed-input playability survey on the packaged showcase ROMs."""
import argparse
import json
from pathlib import Path
import struct
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import lab
import native
from play import inputs

PACKAGE = ROOT / "releases/showcase-0.2"
START, PERIOD, LENGTH = 40, 12, 960


def measure(scene, folder):
    # Match symbol addresses to the exact archived cartridge before probing.
    name = scene["id"]
    rom = PACKAGE / scene["rom"]
    info = native.inspect_rom(rom)
    if info != scene["cartridge"]:
        raise ValueError(f"{name}: package hash mismatch")
    cached = native.CACHE / "lab" / name / info["sha256"][:16] / rom.name
    if not cached.with_suffix(".sym").is_file():
        spec = next(i for i,s in enumerate(lab.SCENES) if s["id"] == name)
        lab.build(spec, False)
    if not cached.exists() or native.inspect_rom(cached) != info:
        raise ValueError(f"{name}: rebuild {PACKAGE.name} at its release revision to recover symbol addresses")
    sym = cached.with_suffix(".sym")
    events = [dict(frame=f+i, buttons=[] if i else ["b"])
              for f in range(START, START+LENGTH, PERIOD) for i in (0,1)]
    case = dict(frames=START+LENGTH+2, p1=events, p2=[], checks=[])
    native.run([native.LUNA, "state", rom, "--until-frame", str(case["frames"]),
                "--no-render", "--peek-at", lab.symbol(sym, "WaitForVBlank"),
                "--peek", lab.symbol(sym, "probe")+":24", "--peek-at-out", folder/"hits.csv",
                "--out", folder/"state.json", *inputs(case)])
    rows = json.loads((folder/"state.json").read_text())["peek_hits"]
    scores = []
    for row in rows:
        data = struct.unpack("<18H", bytes.fromhex(row["peeks"][0]["bytes_hex"]))
        points, state, age, wins, rounds, losses = data[12:]
        if not rounds:
            continue
        if data[4] or rounds != 1 or age != row["frame"]-START:
            raise ValueError(f"{name}: unexpected frame timing or round")
        if points > len(scores):
            scores.append(age)
        if state in (2,3):
            if (wins, losses) != (int(state==2),int(state==3)):
                raise ValueError(f"{name}: inconsistent terminal state")
            return dict(id=name, sha256=info["sha256"], score_updates=scores,
                        cleared=bool(wins), updates=age)
    raise ValueError(f"{name}: no terminal state")


def survey():
    report = json.loads((PACKAGE/"report.json").read_text())
    with tempfile.TemporaryDirectory() as tmp:
        rows = [measure(s,Path(tmp)) for s in report["scenes"]]
    return dict(ok=True, version=1, package=PACKAGE.name,
                emulator=native.run([native.LUNA,"--version"]).strip(),
                start_frame=START, button="b", press_frames=1, period=PERIOD,
                round_updates=LENGTH, clears=sum(r["cleared"] for r in rows), results=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--package", type=Path, default=PACKAGE)
    PACKAGE = parser.parse_args().package
    try:
        print(json.dumps(survey(), indent=2))
    except (OSError, ValueError, KeyError) as err:
        print(json.dumps(dict(ok=False, error=str(err))))
        sys.exit(1)
