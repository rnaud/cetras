"""Verify boss attachments against the tiles actually uploaded by the cartridge."""
import argparse
import hashlib
import shutil
import wave
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools"))
from art import VRAM
from cartridge import audit, file_offset, require, sha
from contract import digest
from native import run, LUNA
from play import replay
from review import RATE, DISPLAY, video, require_encoder


class Cells:
    """Probe the four 128-byte rows of slot 24 in the 16-tile-wide OBJ sheet."""
    def __init__(self, output, selected, clips, duration):
        self.clips = clips
        self.duration = duration
        self.movie = None
        self.output = output
        self.selected = selected
        self.tiles = {}
        self.oam = {}
        self.roof = {}

    def options(self, folder):
        opts = ["--peek", "OAM:0:220", "--screenshot-dir", folder if self.clips else self.output]
        for row in range(4):
            word = VRAM["actors"] + (384 + 16 * row) * 16
            opts.extend(["--peek", f"VRAM:{word:x}:80"])
        for _, start, end in self.clips:
            opts.extend(["--screenshot-frames", f"{start}..{end}"])
        for n in sorted(self.selected):
            if not any(start <= n <= end for _, start, end in self.clips):
                opts.extend(["--screenshot-frames", f"{n}..{n}"])
        return opts

    def montage(self, folder):
        """Use the same execution for the OAM, screenshots, audio and movie."""
        for n in self.selected:
            shutil.copyfile(folder/f"frame_{n:06d}.png", self.output/f"frame_{n:06d}.png")
        selected, count = [], 0
        with wave.open(str(folder/"sound.wav"), "rb") as sound:
            sample_count, rate = sound.getnframes(), sound.getframerate()
            require(sound.getsampwidth() == 2 and sound.getnchannels() == 2, "expected stereo PCM")
            require(abs(sample_count * float(RATE)/rate - self.duration) <= 4, "audio duration")
            with wave.open(str(folder/"duels.wav"), "wb") as target:
                target.setparams(sound.getparams())
                for district, start, end in self.clips:
                    first = (start-1) * sample_count // self.duration
                    samples = end * sample_count // self.duration - first
                    sound.setpos(first)
                    block = sound.readframes(samples)
                    require(len(block) == samples*4 and any(block), "incomplete or silent fight")
                    target.writeframes(block)
                    frames = hashlib.sha256()
                    offset = count
                    for n in range(start, end+1):
                        count += 1
                        frame = folder/f"frame_{n:06d}.png"
                        frames.update(frame.read_bytes())
                        frame.rename(folder/f"clip_{count:06d}.png")
                    selected.append(dict(district=district, first_frame=start, last_frame=end,
                                         offset_frames=offset, samples=samples, pcm_sha256=sha(block),
                                         png_sequence_sha256=frames.hexdigest()))
        dest = self.output/"fights.mp4"
        video(["-framerate", RATE, "-start_number", "1", "-i", folder/"clip_%06d.png",
               "-i", folder/"duels.wav", "-vf", "scale=1024:896:flags=neighbor,"+DISPLAY,
               "-af", "volume=4,alimiter=limit=0.95:latency=1", "-c:a", "aac", "-ar", "48000",
               "-b:a", "160k"], dest)
        self.movie = dict(clips=selected, frames=count, native_audio_hz=rate, fps=float(RATE),
                          sha256=sha(dest.read_bytes()), display=[4,3])

    def collect(self, folder, state):
        if self.clips:
            self.montage(folder)
        for hit in state["peek_hits"]:
            n = hit["frame"]
            raw = bytes.fromhex(hit["peeks"][1]["bytes_hex"])
            self.roof[n] = tuple(raw[i*4+1] for i in range(47, 52))
            if n in self.selected:
                self.oam[n] = raw
                self.tiles[n] = b"".join(bytes.fromhex(p["bytes_hex"]) for p in hit["peeks"][2:6])


def patterns(case, charges=False):
    """Use controller checkpoints as anchors, independent of ROM addresses."""
    rows = case["checks"]

    def find(district, **fields):
        return next(row["frame"] for row in rows if row["state"].get("district_no") == district and
                    all(row["state"].get(k) == v for k, v in fields.items()))

    descent = find(4, attack_phase=1, attack_clock=0)
    dry = find(6, volley_count=1, hud_prompt="JUMP JETS")
    marks = {
        "reinforcement": descent + 14,
        "intercept": find(4, trooper_hits=1, trooper_y=0) - 3,
        "duck": find(4, volley_count=3, hud_prompt="DUCK BURST") + 5,
        "dry": dry + 6,
        "flood": find(6, water_depth=18, hud_prompt="VENT X2") + 1,
        "receded": find(6, volley_count=2, hud_prompt="JUMP JETS") + 6,
        "jump": find(6, attack_phase=1, hud_prompt="JUMP JETS") + 7,
    }
    if charges:
        marks.update(
            high_pair=find(1, attack_phase=1, volley_count=2) + 4,
            low_shot=find(1, attack_phase=2, volley_count=3) + 6,
            rail_bell=find(5, attack_phase=1, hud_prompt="2ND CHARGE"),
            rail_rush=find(5, attack_phase=1, attack_wind=32, boss=3, boss_tick=0) + 9,
            rail_drop=find(5, attack_phase=2, boss_hazard=1) + 16,
        )
    return marks


def check_patterns(capture, trace, marks):
    from PIL import Image
    import numpy as np

    samples = {}
    for key, n in marks.items():
        frame = capture.output / f"frame_{n:06d}.png"
        state = trace[n-1]  # the OAM upload trails the simulation by one update
        raw = capture.oam[n]
        if key in ("duck", "jump"):
            lane = 151 if key == "duck" else 175
            slot = 44 if key == "duck" else 43
            x = state["volley_next" if slot == 44 else "volley_x"]
            require(x > 4 and tuple(raw[4*slot:4*slot+2]) == (x-4, lane), f"{key} shot at {n}")
        if key in ("high_pair", "low_shot"):
            high = key == "high_pair"
            for i, field in enumerate(("volley_x", "volley_next")):
                offset = 4*(43+i)
                if i and not high:
                    require(raw[offset+1] == 224, "leftover projectile in the low lane")
                    continue
                x = state[field]
                require(x > 4 and tuple(raw[offset:offset+2]) == (x-4, 151 if high else 175),
                        f"{field} disagrees with OAM at {n}")
            require(trace[n]["hud_prompt"] == ("HOLD DOWN" if high else "JUMP LOW"), key)
        if key == "rail_bell":
            require(state["attack_wind"] == 32 and trace[n]["hud_prompt"] == "2ND CHARGE", key)
        if key == "rail_rush":
            require(state["boss"] == 3 and state["attack_wind"] == 32 and
                    trace[n]["hud_prompt"] == "JUMP TRAIN" and state["y1"] != state["y2"], key)
        if key == "rail_drop":
            require(raw[35*4] == state["boss_target"]-4 and raw[35*4+1] == 185 and
                    raw[36*4] == raw[35*4] and raw[36*4+1] < 110, key)
        if key in ("reinforcement", "intercept"):
            require(48 < state["trooper_y"] < 191 and raw[47*4+1] == state["trooper_y"] - 32,
                    f"airborne target at {n}")
        samples[key] = dict(frame=n, png_sha256=sha(frame.read_bytes()), depth=state["water_depth"],
                            prompt=trace[n]["hud_prompt"])
    # Compare static background columns away from both heroes and the pump.
    def pixels(key):
        with Image.open(capture.output / f"frame_{marks[key]:06d}.png") as image:
            return np.array(image.convert("RGB"), dtype=int)[145:210, 4:48]
    dry = pixels("dry")
    delta = pixels("flood") - dry
    require(np.array_equal(dry, pixels("receded")), "sewer colours failed to return")
    require(not delta[:25].any() and (delta[32:, :, 1:] > 0).mean() > 0.95,
            "expected a cyan tide below the waterline")
    return samples


def check(package, out, fights=()):
    _, rom, archive, report = audit(package)
    source = archive["campaign"]
    assault = any("attack" in stage["game"]["finale"] for stage in source["stages"])
    route = "assault-team.json" if assault else "parts-team.json"
    if any("fronts" in stage for stage in source["spec"]["stages"]):
        route = "regroup-team.json" if "rally" in source["spec"] else "couriers-team.json"
    if source["spec"].get("suite") == "charges":
        route = "charges-team.json"
    case = json.loads((ROOT / "docs/replays" / route).read_text())
    marks = patterns(case, route == "charges-team.json") if assault else {}

    def frames(field, value):
        result = [row["frame"] for row in case["checks"]
                  if row["state"].get(field) == value and
                  (field != "part_hits" or "remaining1" in row["state"])]
        require(len(result) == len(source["stages"]) == 7, f"expected seven {field} checkpoints")
        return result

    first = frames("part_hits", 1)
    breaks = frames("part_stun", 55)
    clears = frames("clear", 1)
    selected = [(a-2, b+20, c+1) for a, b, c in zip(first, breaks, clears)]
    clips = []
    if fights:
        require_encoder()
        require(list(fights) == sorted(set(fights)), "list districts once in Story order")
        for district in fights:
            entries = [c["frame"] for c in case["checks"] if c["state"].get("district_no") == district
                       and c["state"].get("boss") == 1]
            require(entries, f"missing district {district} entrance")
            clips.append((district, min(entries)-32, clears[district-1]+18))
    capture = Cells(out, {n for group in selected for n in group} | set(marks.values()), clips, case["frames"])
    out.mkdir(parents=True, exist_ok=False)
    result = replay(rom, case, review=capture, trace=True, sprite_gate=True, campaign=report["campaign"])
    require(not result["failures"], str(result["failures"][:2]))
    trace = result["trace"]
    data = rom.read_bytes()
    rows = []
    for index, (before, after, restored) in enumerate(selected):
        name = source["spec"]["stages"][index]["id"]
        profile = source["stages"][index]["game"]["finale"]["component"]
        symbol = source["bindings"][index]["symbols"]["machine"]
        asset = report["rom_assets"][symbol]
        start = file_offset(asset["bank"], asset["address"])
        require(asset["bytes"] == 33*512, f"{name} has no component cells")
        cells = [data[start+i*512:start+(i+1)*512] for i in range(33)]
        contact = breaks[index]
        require(trace[contact-1]["part_hp"] > 0 and trace[contact]["part_hp"] == 0 and
                trace[contact]["bonus"] == trace[contact-1]["bonus"] + 500, f"{name} break")
        for age in range(profile["stun"]):
            row = trace[contact+age]
            require(row["part_stun"] == profile["stun"]-age and
                    row["boss_tick"] == trace[contact]["boss_tick"], f"{name} stun {age}")
        require(trace[contact+profile["stun"]]["part_stun"] == 0, f"{name} stun expiry")
        samples = {}
        for key, n, allowed in (("attached", before, [30, 31, 32]), ("exposed", after, [0, 6, 12]),
                                ("restored", restored, [24])):
            pixels = capture.tiles[n]
            matches = [i for i in allowed if pixels == cells[i]]
            require(matches and trace[n]["district_no"] == index + 1, f"{name} {key} at frame {n}")
            frame = out / f"frame_{n:06d}.png"
            samples[key] = dict(frame=n, cells=matches, tile_sha256=sha(pixels), png_sha256=sha(frame.read_bytes()))
        rows.append(dict(district=name, break_frame=contact, player=trace[contact]["part_player"],
                         hits=trace[contact]["part_hits"], stun=profile["stun"], samples=samples))
    evidence = dict(version=1, rom=report["sha256"], emulator=run([LUNA, "--version"]).strip(),
                    physical_console_tested=False, replay=digest(case), districts=rows)
    if capture.movie:
        evidence["movie"] = capture.movie
    if marks:
        evidence["attacks"] = check_patterns(capture, trace, marks)
    if "rally" in source["spec"]:
        tops = []
        phases = set()
        for n, row in trace.items():
            y = row["trooper_y"]
            if row["district_no"] != 4 or not 0 < y < 191:
                continue
            require(capture.roof[n+1] == (y-32,) + (y-40,)*4, f"trooper OAM at {n+1}")
            tops.append(y-40)
            phases.add(row["attack_phase"])
        require(phases == {1, 2} and min(tops) >= 40, "trooper overlaps the warning")
        evidence["roof"] = dict(airborne_updates=len(tops), phases=sorted(phases),
                                top=min(tops), warning_bottom=39)
    (out / "cells.json").write_text(json.dumps(evidence, indent=2) + "\n")
    return dict(ok=True, samples=len(capture.tiles), updates=result["updates"], output=str(out))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("package", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--fights", type=int, nargs="+", choices=range(1, 8), default=[],
                        help="also save fights.mp4 for these Story districts in order")
    args = parser.parse_args()
    try:
        print(json.dumps(check(args.package, args.output, args.fights)))
    except (ValueError, OSError, KeyError, IndexError, TypeError, wave.Error, StopIteration) as exc:
        print(json.dumps(dict(ok=False, error=str(exc))))
        sys.exit(1)
