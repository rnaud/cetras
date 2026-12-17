"""Offline controller and sound checks for the packaged seven-district score."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
import shutil
import sys
import wave

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'tools'))
import cartridge
from contract import CUES, digest
from native import LUNA, run
from play import replay
from review import require_encoder
from score import describe, rows


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class Recording:
    """Preserve the exact PCM from the same run as the telemetry."""

    def __init__(self, path):
        self.path = path

    def options(self, folder):
        return ["--no-render", "--peek", "OAM:0:220"]

    def collect(self, folder, state):
        shutil.copyfile(folder / "sound.wav", self.path)

    def samples(self):
        with wave.open(str(self.path), "rb") as f:
            if f.getsampwidth() != 2 or f.getnchannels() != 2:
                raise ValueError("expected signed stereo PCM16")
            return f.getframerate(), np.frombuffer(f.readframes(f.getnframes()), "<i2").reshape(-1, 2)


def perform(rom, report, case, output):
    audio = Recording(output)
    result = replay(rom, case, trace=True, review=audio, campaign=report["campaign"], sprite_gate=True)
    if result["failures"]:
        raise ValueError(f"{output.stem} failed {result['failures'][:2]}")
    trace = result.pop("trace")
    rate, samples = audio.samples()
    if abs(len(samples) * 60.0988 / rate - case["frames"]) > 4:
        raise ValueError("truncated PCM")
    if samples.min() <= -32768 or samples.max() >= 32767:
        raise ValueError(f"{output.stem} clipped")
    stats = {k: result[k] for k in ("checks", "updates", "skipped", "sprites", "peak_pcm",
                                   "max_wait_scanline", "journey")}
    stats.update(input_sha256=digest(case), wav_sha256=sha(output), sample_rate=rate)
    return trace, samples, stats


def check_run(trace, scores, samples, frames):
    """Check which score plays and count actual attacks against the written bars."""
    sheets = [{name: list(rows(s[name])) for name in CUES} for s in scores]
    heard = [{} for _ in scores]
    previous = None
    attacks = position = 0
    for frame, state in trace.items():
        if state["audio_faults"]:
            raise ValueError(f"frame {frame}: audio fault")
        if state["loading"]:
            previous = None
            continue
        district = state["district_no"] - 1
        wanted = (0 if state["title"] else 5 if state["clear"] else
                  0 if state["boss"] in (6, 7) else 4 if state["boss"] else
                  2 if state["room"] else 3 if state["driver"] else 1)
        if state["score_cue"] != wanted:
            raise ValueError(f"frame {frame}: wrong scene music")
        if not wanted:
            previous = None
            continue
        name = CUES[wanted-1]
        notes = sheets[district][name]
        period = scores[district][name]["ticks"]
        if previous != (district, name):
            previous = district, name
            attacks = position = 0
        cue = heard[district].setdefault(name, dict(first=frame, frames=0, starts=0, attacks=0))
        # The instrument dispatch for a given step is split across lanes 0..2.
        # Blanked reloads can hold the clock. A hold must never replay an onset.
        end = len(notes) * period
        now = state["score_step"] * period + state["score_phase"]
        if now != position:
            if position == end and name != "clear":
                position = 0
            if now != position + 1 or now > end:
                raise ValueError(f"frame {frame}: unexpected {name} clock {position} -> {now}")
            if not position:
                cue["starts"] += 1
            step, lane = divmod(position, period)
            if lane < 3 and notes[step][lane] > 0:
                attacks += 1
                cue["attacks"] += 1
            position = now
        if attacks != state["score_events"]:
            raise ValueError(f"frame {frame}: {name} expected {attacks} attacks, got {state['score_events']}")
        cue["frames"] += 1
        block = samples[frame*len(samples)//frames:(frame+1)*len(samples)//frames]
        cue["peak"] = max(cue.get("peak", 0), int(np.max(np.abs(block))))
    for i, district in enumerate(heard):
        for name, cue in district.items():
            if not cue["peak"] or not cue["attacks"]:
                raise ValueError(f"district {i+1}: no sound for {name}")
    return heard


def listen(rom, report, archive, out):
    """Eight seconds per street, from the ordinary title practice selector."""
    sections, clips = [], []
    for index, stage in enumerate(archive["campaign"]["spec"]["stages"]):
        name = stage["id"]
        original = archive["replays"]["theme_" + name]
        case = dict(original, frames=650, checks=original["checks"][:1], pcm=original["pcm"][:1],
                    p1=[e for e in original["p1"] if e["frame"] <= 126])
        trace, audio, stats = perform(rom, report, case, out / (name + ".wav"))
        first = min(k for k, row in trace.items() if row["score_cue"] == 1)
        rate = stats["sample_rate"]
        start = first * len(audio) // case["frames"]
        clip = audio[start:start + rate * 8].astype(float)
        if len(clip) != rate * 8 or any(row["score_cue"] != 1 or row["district_no"] != index+1
                                      for k, row in trace.items() if first <= k < first+481):
            raise ValueError(f"{name}: street excerpt interrupted")
        # Keep the relative mix levels. Only the sampler gets a short fade and fixed gain.
        clip[-rate//4:] *= np.linspace(1, 0, len(clip[-rate//4:]))[:, None]
        sections.append(dict(district=name, start_seconds=index*8, first_frame=first,
                             pcm_sha256=stats["wav_sha256"], peak=stats["peak_pcm"]))
        clips.append(clip)
    mixed = np.concatenate(clips)
    gain = min(4, 27500 / np.abs(mixed).max())
    wav = out / "streets.wav"
    with wave.open(str(wav), "wb") as f:
        f.setparams((2, 2, rate, 0, "NONE", "not compressed"))
        f.writeframes(np.rint(mixed * gain).astype("<i2").tobytes())
    mp3 = out / "streets.mp3"
    run([require_encoder(), "-nostdin", "-v", "error", "-i", wav, "-map_metadata", "-1",
         "-codec:a", "libmp3lame", "-b:a", "112k", mp3])
    return dict(sections=sections, gain=gain, fade_ms=250, wav_sha256=sha(wav), mp3_sha256=sha(mp3))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("package", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    package, rom, archive, report = cartridge.audit(args.package)
    out = args.output
    out.mkdir(parents=True, exist_ok=False)
    scores = [stage["game"]["score"] for stage in archive["campaign"]["stages"]]
    result = dict(version=1, rom_sha256=report["sha256"], manifest_sha256=package["manifest_sha256"],
                  emulator=run([LUNA, "--version"]).strip(), physical_console_tested=False,
                  scores=[describe(s) for s in scores])
    result["sampler"] = listen(rom, report, archive, out)
    for route in ("coop-cards", "solo"):
        case = json.loads((ROOT / f"docs/replays/paris-ending-{route}.json").read_text())
        trace, samples, stats = perform(rom, report, case, out / (route+".wav"))
        fields = ("audio_faults", "loading", "district_no", "title", "clear", "boss", "room",
                  "driver", "score_cue", "score_step", "score_phase", "score_events", "sfx_pitch")
        clock = {k: {key: row[key] for key in fields} for k, row in trace.items()}
        with gzip.open(out / (route + ".json.gz"), "wt") as file:
            json.dump(dict(stats=stats, clock=clock), file)
        stats["cues"] = check_run(clock, scores, samples, case["frames"])
        if route == "coop-cards" and any(set(d) != set(CUES) for d in stats["cues"]):
            raise ValueError("co-op route missed a cue")
        if len(stats["journey"]["clears"]) != 7:
            raise ValueError(f"{route}: campaign incomplete")
        result[route] = stats
    (out / "evidence.json").write_text(json.dumps(result, indent=2) + "\n")
    return dict(ok=True, rom_sha256=report["sha256"], evidence=str(out / "evidence.json"))


if __name__ == "__main__":
    try:
        print(json.dumps(main()))
    except (ValueError, KeyError, OSError, IndexError, wave.Error) as exc:
        print(json.dumps(dict(ok=False, error=str(exc))))
        sys.exit(1)
