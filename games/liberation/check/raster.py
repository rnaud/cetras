"""Replay Montmartre and compare every gameplay state and latched hardware sprite byte."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import wave

import numpy as np

from tour import Battery, BLANK, LUNA, VRAM, audit, digest, replay, require, run, sha

# Gallery-era co-op route, including the congested exit from the vehicle.
ROUTE = "part_first"
FRAMES = (60, 120, 199, 266, 2000, 3328, 4600, 6035, 6695, 6734, 6740, 6741,
          6742, 6743, 6744, 6745, 6750, 6780, 6801, 7660, 9380, 10500, 10819)


def levels(path):
    """50 ms windows separate note-level changes from per-sample phase shifts."""
    with wave.open(str(path), "rb") as f:
        rate = f.getframerate()
        channels = f.getnchannels()
        require(channels == 2 and f.getsampwidth() == 2 and rate in (32000,32040), "unexpected PCM format")
        windows = []
        while True:
            buf = f.readframes(rate//20)
            if not buf:
                break
            samples = np.frombuffer(buf, dtype="<i2").astype(np.float64)
            require(samples.min() > -32768 and samples.max() < 32767, "PCM hit clip limit")
            windows.append(float(np.sqrt(np.mean(samples*samples))))
        return dict(frames=f.getnframes(), rate=rate, channels=channels, rms=windows)


class Raster(Battery):
    def options(self, folder):
        # The counter is part of the actual cartridge and appears on results.
        address = VRAM["clearmap"] + 2*32 + 11
        return super().options(folder) + ["--peek", f"VRAM:{address:x}:14"]

    def collect(self, folder, state):
        super().collect(folder, state)
        self.lines = {}
        self.results = {}
        oam = hashlib.sha256()
        telemetry = hashlib.sha256()
        for hit in state["peek_hits"]:
            frame = hit["frame"]
            require(frame not in self.lines, f"duplicate update {frame}")
            self.lines[frame] = hit["line"]
            if 10812 <= frame <= 10828:
                self.results[frame] = bytes.fromhex(hit["peeks"][2]["bytes_hex"])
            for index, h in enumerate((telemetry, oam)):
                block = bytes.fromhex(hit["peeks"][index]["bytes_hex"])
                if index == 1:
                    require(len(block) == 544, "missing OAM high table")
                h.update(frame.to_bytes(4,"little"))
                h.update(block)
        self.hashes = dict(oam=oam.hexdigest(), state=telemetry.hexdigest(),
                           sram=sha(self.image), pcm=levels(folder/"sound.wav"),
                           audio=sha((folder/"sound.wav").read_bytes()))


def capture(rom, plan, case, out):
    review = Raster(BLANK, out, FRAMES)
    result = replay(rom, case, trace=True, review=review, campaign=plan, sprite_gate=True)
    require(not result["failures"] and not result["skipped"] and result["peak_pcm"] > 0,
            f"failed co-op replay {result['failures'][:4]}")
    trace = result.pop("trace")
    meter = bytes(v for c in "MISS 00000" for v in (0 if c == " " else ord(c), 0x24))
    for f in range(10812,10829):
        require(trace[f]["clear"] and review.results.get(f) == meter, f"unexpected results counter at {f}")
    peak = max(review.lines, key=review.lines.get)
    state = trace[peak]
    fields = ("camera","players","x1","x2","y1","y2","driver","patrol_count","blast_count")
    return dict(rom_sha256=sha(rom.read_bytes()), input_sha256=digest(case), **review.hashes,
                pictures={str(f):sha((out/f"frame_{f:06d}.png").read_bytes()) for f in FRAMES},
                results_meter=dict(text="MISS 00000", first=10812, last=10828),
                lines=list(review.lines.values()), peak_frame=peak, peak={k:state[k] for k in fields},
                **{k:result[k] for k in ("checks","first_frame","last_frame","updates","skipped",
                                          "max_wait_scanline","cpu_active_pct","dma_pct","peak_pcm")})


def compare_audio(a, b):
    for field in ("frames", "channels", "rate"):
        require(a[field] == b[field], "audio length or format changed")
    x, y = np.array(a["rms"]), np.array(b["rms"])
    require(x.shape == y.shape and len(x) > 1 and x.std() > 0 and y.std() > 0, "empty audio")
    corr = float(np.corrcoef(x, y)[0,1])
    change = float(10*np.log10(np.mean(y*y)/np.mean(x*x)))
    require(corr >= .98 and abs(change) <= .5, "audio envelope changed")
    return dict(window_ms=50, windows=len(x), rms_correlation=round(corr,6),
                level_delta_db=round(change,5))


def compare(a, b):
    for key in ("input_sha256","state","oam","sram","pictures","first_frame","last_frame","updates"):
        require(a[key] == b[key], f"replay differs: {key}")
    lines = a["lines"], b["lines"]
    require(len(lines[0]) == len(lines[1]) == a["updates"], "missing line samples")
    saving = [x-y for x,y in zip(*lines)]
    return dict(envelope=compare_audio(a["pcm"], b["pcm"]),
                peak_reduction=max(lines[0])-max(lines[1]),
                old_peak_reduction=saving[a["peak_frame"]-a["first_frame"]],
                mean_reduction=round(sum(saving)/len(saving),2),
                earlier=sum(v>0 for v in saving), later=sum(v<0 for v in saving),
                unchanged=saving.count(0), audio_identical=a["audio"]==b["audio"])


def measure(package, out):
    _, rom, archive, report = audit(package)
    result = capture(rom, report["campaign"], archive["replays"][ROUTE], out)
    cases = report["scenarios"]
    result["assets"] = digest(archive["assets"])
    result["recordings"] = digest(archive["replays"])
    result["journeys"] = {name:case["journey"]["trace_sha256"] for name,case in cases.items()}
    result["recorded_peak"] = max(s["max_wait_scanline"] for s in cases.values())
    return result


def verify(before, after, output):
    output.mkdir(parents=True)
    a = measure(before, output/"before")
    b = measure(after, output/"after")
    for key in ("assets", "recordings", "journeys"):
        require(a[key] == b[key], f"different packaged {key}")
    stats = compare(a, b)
    require(b["recorded_peak"] < a["recorded_peak"], "packaged peak did not improve")
    require(stats["peak_reduction"] > 0 and stats["mean_reduction"] > 0, "no timing improvement")
    for result in (a,b):
        result["pcm"]["rms_sha256"] = digest(result["pcm"].pop("rms"))
        result["timing_sha256"] = digest(result.pop("lines"))
    return dict(ok=True, version=1, emulator=run([LUNA,"--version"]).strip(),
                physical_console_tested=False, route=ROUTE, before=a, after=b, difference=stats)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("before","after","output"):
        parser.add_argument(name, type=Path)
    try:
        print(json.dumps(verify(**vars(parser.parse_args()))))
    except (OSError, KeyError, TypeError, IndexError, ValueError, wave.Error) as exc:
        print(json.dumps(dict(ok=False, error=str(exc))))
        sys.exit(1)
