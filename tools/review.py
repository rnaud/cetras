"""Offline replay evidence for both humans and agents. All frame numbers are PPU frames."""

import hashlib
import json
import os
from pathlib import Path
import shutil
import tempfile

from PIL import Image

from art import VRAM
from motion import pixel_checks
from contract import digest, FIELDS, kit_of
from native import CACHE, LUNA, run
from play import replay, strict

RATE = "60.0988"
# Preserve integer 4x storage. A 7:6 sample aspect presents 256x224 at 4:3.
DISPLAY = "setsar=7/6"


def encoder():
    override = os.getenv("FFMPEG")
    if override:
        return shutil.which(override)
    if shutil.which("ffmpeg"):
        return shutil.which("ffmpeg")
    folder = CACHE / "video/imageio_ffmpeg/binaries"
    return next(
        (str(p) for p in sorted(folder.glob("ffmpeg-*")) if os.access(p, os.X_OK)), None
    )


def require_encoder():
    exe = encoder()
    if not exe:
        raise ValueError(
            "preview requires FFmpeg. Set FFMPEG or run tools/setup --video"
        )
    return exe


def video(args, path):
    run(
        [
            require_encoder(),
            "-nostdin",
            "-v",
            "error",
            "-filter_threads",
            "2",
            "-filter_complex_threads",
            "2",
            *args,
            "-c:v",
            "libx264",
            "-threads:v",
            "2",
            "-crf",
            "14",
            "-preset",
            "fast",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            path,
        ],
        timeout=300,
    )


def allocation(sizes):
    """Hardware addresses use words. Resource sizes and gaps use bytes."""
    regions = sorted(VRAM.items(), key=lambda item: item[1])
    return {
        name: dict(
            word=start, bytes=sizes[name], free_bytes=2 * (end - start) - sizes[name]
        )
        for (name, start), (_, end) in zip(regions, regions[1:] + [("", 0x8000)])
    }


# OBSEL ($2101) bits 5-7 select the small and large square OBJ sizes.
# Selections 6 and 7 use rectangular objects, which these bounds don't model.
OBJ_SIZES = {0: (8, 16), 1: (8, 32), 2: (8, 64), 3: (16, 32), 4: (16, 64), 5: (32, 64)}


def obj_sizes(obsel):
    """(small, large) OBJ sizes for an OBSEL value, or None if not square."""
    return OBJ_SIZES.get((obsel >> 5) & 7)


def scanline_owners(raw, line, owners, sizes=(8, 32)):
    """Group an OBJ scanline by the submitting subsystem and slot."""
    groups = {}
    for i in range(128):
        flags = raw[512+i//4] >> (2*(i%4))
        width = sizes[1] if flags&2 else sizes[0]
        x = raw[i*4] - ((flags&1)<<8)
        y = raw[i*4+1]
        if (x != -256 and x+width <= 0) or ((line-y)&255) >= width:
            continue
        label = owners.get(i, "other")
        group = groups.setdefault(label, dict(slots=[], tiles=0))
        group["slots"].append(i)
        group["tiles"] += width//8
    return groups


def peak_sprites(hits, owners=None, sizes=(8, 32)):
    """Conservative bounds for one OBJ size selection, 8/32 by default.

    Count partial sprites at their full width, including transparent tiles.
    The PPU still evaluates an object parked at x=-256. Sum vertical spans
    with differences so the long replay cost scales with the number of objects.
    """
    peaks = {"objects": {"limit": 32, "peak": 0}, "slivers": {"limit": 34, "peak": 0}}
    snapshots = {}
    for hit in hits:
        raw = bytes.fromhex(hit["peeks"][1]["bytes_hex"])
        if len(raw) != 544:
            raise ValueError("Luna returned an incomplete OAM snapshot")
        spans = [0] * 225
        widths = [0] * 225
        for i in range(128):
            high = raw[512 + i // 4] >> (2 * (i % 4))
            x = raw[i * 4] - (256 if high & 1 else 0)
            y = raw[i * 4 + 1]
            size = sizes[1] if high & 2 else sizes[0]
            if x != -256 and x + size <= 0:
                continue
            if y + size > 256:
                y -= 256
            a, b = max(0, y), min(224, y + size)
            if a >= b:
                continue
            spans[a] += 1
            spans[b] -= 1
            widths[a] += size // 8
            widths[b] -= size // 8
        for key, values in (("objects", spans), ("slivers", widths)):
            active = 0
            peak = peaks[key]
            first = None
            for line, delta in enumerate(values):
                active += delta
                if active > peak["limit"] and first is None:
                    first = line
                if active > peak["peak"]:
                    peak.update(peak=active, line=line, frame=hit["frame"])
                    snapshots[key] = raw
            if owners is not None:
                peak.setdefault("over_budget_frames", 0)
                if first is not None:
                    peak["over_budget_frames"] += 1
                    if "first_overflow" not in peak:
                        peak["first_overflow"] = dict(frame=hit["frame"], line=first,
                            owners=scanline_owners(raw, first, owners, sizes))
    for key,peak in peaks.items():
        peak["possible_overflow"] = peak["peak"] > peak["limit"]
        if owners is not None and key in snapshots:
            peak["owners"] = scanline_owners(snapshots[key], peak["line"], owners, sizes)
    return peaks


class Review:
    def __init__(self, case, out, selected):
        self.native = False
        self.count = case["frames"]
        self.out = out
        self.selected = selected
        self.details = {}

    def options(self, folder):
        opts = ["--peek", "OAM:0:220"]
        if self.selected:
            opts += [
                "--screenshot-frames",
                f"1..{self.count}",
                "--screenshot-dir",
                folder / "frames",
            ]
        return opts

    def collect(self, folder, state):
        sizes = obj_sizes(state["ppu"]["obsel"])
        if sizes is None:
            self.details["sprites"] = {"measured": False,
                                       "reason": "rectangular OBJ sizes (OBSEL %d) are not modeled"
                                       % ((state["ppu"]["obsel"] >> 5) & 7)}
        else:
            self.details["sprites"] = peak_sprites(state["peek_hits"], sizes=sizes)
        self.details["obj_sizes"] = list(sizes) if sizes else None
        # OAM is latched one tick after telemetry. Attribute the displayed
        # scene to the preceding update, excluding uninitialized startup OAM.
        arena = []
        previous = False
        pos = FIELDS.index("boss") * 4
        for hit in state["peek_hits"]:
            if previous:
                arena.append(hit)
            sample = hit["peeks"][0]["bytes_hex"][pos : pos + 2]
            previous = bool(sample) and int(sample, 16) in range(1, 8)
        if arena and sizes:
            self.details["arena_sprites"] = peak_sprites(arena, sizes=sizes)
        audio = folder / "sound.wav"
        self.details["audio_sha256"] = hashlib.sha256(audio.read_bytes()).hexdigest()
        self.details["audio_rms"] = _rms_windows(audio)
        if not self.selected:
            return
        frames = folder / "frames"
        hashes = []
        for n in range(1, self.count + 1):
            src = frames / f"frame_{n:06d}.png"
            with Image.open(src) as im:
                hashes.append(hashlib.sha256(im.convert("RGB").tobytes()).hexdigest())
            if n in self.selected:
                shutil.copyfile(src, self.out / src.name)
        self.details.update(
            frame_hashes=hashes,
            selected=sorted(self.selected),
            video_display_aspect=[4, 3],
        )
        video(
            [
                "-framerate",
                RATE,
                "-start_number",
                "1",
                "-i",
                frames / "frame_%06d.png",
                "-i",
                audio,
                "-vf",
                "scale=1024:896:flags=neighbor," + DISPLAY,
                "-af",
                "volume=4,alimiter=limit=0.95:latency=1",
                "-c:a",
                "aac",
                "-ar",
                "48000",
                "-b:a",
                "160k",
            ],
            self.out / "play.mp4",
        )


def review(product, case, root, assets, selected=None, game=None, art_root=None):
    """selected=None requests diagnostics only. [] chooses checkpoint stills."""
    if selected is not None:
        require_encoder()
        selected = set(
            selected or [max(1, c["frame"]) for c in case["checks"]] + [case["frames"]]
        )
        if any(n < 1 or n > case["frames"] for n in selected):
            raise ValueError("still outside 1..frames")
    rom = Path(product["rom"])
    root.mkdir(parents=True, exist_ok=True)
    name = f"{product['sha256'][:12]}-{digest(case)[:12]}-"
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        out = Path(tmp) / "review"
        out.mkdir()
        probe = Review(case, out, selected)
        probe.native = "native" in product
        result = replay(rom, case, trace=True, review=probe, campaign=product.get("campaign"))
        hardware = strict(rom, case)
        if not hardware["ok"]:
            result["failures"].append({"strict": hardware["faults"]})
        trace = result.pop("trace")
        summary = dict(
            ok=not result["failures"],
            sha256=product["sha256"],
            case_sha256=digest(case),
            emulator=run([LUNA, "--version"]).strip(),
            strict=hardware["ok"],
            vram_bytes=assets["vram_bytes"],
            sprites=probe.details["sprites"],
            obj_sizes=probe.details["obj_sizes"],
            **result,
        )
        if "arena_sprites" in probe.details:
            summary["arena_sprites"] = probe.details["arena_sprites"]
        if game and "animation" in game:
            summary["max_sprite_dma"] = max(
                t["sprite_dma"] + t.get("boss_dma", 0) for t in trace.values()
            )
            # Kits draw their own sprites, not the animation atlases, so
            # there are no atlas poses to compare in a kit game.
            if selected and not kit_of(game):
                roster = product.get("campaign",{}).get("gallery",{}).get("roster")
                samples = pixel_checks(game, art_root, trace, out, selected, roster)
                probe.details["pose_checks"] = samples
                summary["pose_pixels"] = samples["pixels"]
                summary["pose_mismatches"] = samples["mismatch"]
        report = dict(
            format=1,
            case=case,
            trace=trace,
            hardware=hardware,
            summary=summary,
            vram=allocation(assets["banks"]) if "banks" in assets else None,
            stream=assets.get("stream"),
            room=assets.get("room"),
            finale=assets.get("finale"),
            score=assets.get("score"),
            animation=assets.get("animation"),
            revision=assets["revision"],
            **probe.details,
        )
        if "resources" in assets:
            report["resources"] = assets["resources"]
        if "districts" in assets:
            report["campaign"] = product["campaign"]
            report["districts"] = [
                dict(d, vram=allocation(d["banks"])) for d in assets["districts"]
            ]
        (out / "report.json").write_text(json.dumps(report, indent=2) + "\n")
        # Unique paths preserve evidence from earlier runs of the same replay.
        dest = Path(tempfile.mkdtemp(prefix=name, dir=root))
        out.replace(dest)
    summary["report"] = str(dest / "report.json")
    if selected:
        summary.update(
            video=str(dest / "play.mp4"),
            stills=[str(dest / f"frame_{n:06d}.png") for n in sorted(selected)],
        )
    return summary


def changes(old, new):
    if old["format"] != 1 or new["format"] != 1 or old["case"] != new["case"]:
        raise ValueError(
            "comparison requires identical controller inputs, duration and checks"
        )
    a, b = old["summary"], new["summary"]
    ticks = sorted(set(old["trace"]) | set(new["trace"]), key=int)
    changed = [int(i) for i in ticks if old["trace"].get(i) != new["trace"].get(i)]
    metrics = [
        "cpu_active_pct",
        "dma_pct",
        "skipped",
        "peak_pcm",
        "vram_bytes",
        "max_wait_scanline",
    ]
    result = dict(
        before=a["sha256"],
        after=b["sha256"],
        ok=b["ok"],
        before_ok=a["ok"],
        changed_ticks=len(changed),
        first_changed_tick=next(iter(changed), None),
        audio_changed=old["audio_sha256"] != new["audio_sha256"],
        delta={k: None if a[k] is None or b[k] is None else round(b[k] - a[k], 2)
               for k in metrics},
        failures=b["failures"],
    )
    if "frame_hashes" in old and "frame_hashes" in new:
        frames = [
            i
            for i, (x, y) in enumerate(zip(old["frame_hashes"], new["frame_hashes"]), 1)
            if x != y
        ]
        result.update(
            changed_frames=len(frames), first_changed_frame=next(iter(frames), None)
        )
    return result


def _rms_windows(path):
    import wave
    import numpy as np
    with wave.open(str(path), "rb") as w:
        rate = w.getframerate()
        out = []
        while True:
            buf = w.readframes(max(1, rate // 20))
            if not buf:
                break
            s = np.frombuffer(buf, dtype="<i2").astype(np.float64)
            out.append(round(float(np.sqrt(np.mean(s * s))), 3))
        return dict(window_ms=50, rate=rate, frames=w.getnframes(), rms=out)


def _compare_rms(a, b):
    if not (isinstance(a, dict) and isinstance(b, dict) and a.get("rms") and b.get("rms")):
        return None
    import numpy as np
    x = np.array(a["rms"], dtype=np.float64)
    y = np.array(b["rms"], dtype=np.float64)
    n = min(len(x), len(y))
    if n < 2 or x[:n].std() == 0 or y[:n].std() == 0:
        return dict(window_ms=50, windows=int(n), rms_correlation=None, level_delta_db=None)
    corr = float(np.corrcoef(x[:n], y[:n])[0, 1])
    delta = float(10 * np.log10(max(1e-12, float(np.mean(y[:n] * y[:n]))) / max(1e-12, float(np.mean(x[:n] * x[:n])))))
    return dict(
        window_ms=50,
        windows=int(n),
        rate_before=a.get("rate"),
        rate_after=b.get("rate"),
        frames_before=a.get("frames"),
        frames_after=b.get("frames"),
        rms_correlation=round(corr, 6),
        level_delta_db=round(delta, 5),
    )


def compare(before, after, root):
    old, new = [json.loads(p.read_text()) for p in (before, after)]
    result = changes(old, new)
    env = _compare_rms(old.get("audio_rms"), new.get("audio_rms"))
    if env is not None:
        result["audio_envelope"] = env
    if "changed_frames" in result:
        root.mkdir(parents=True, exist_ok=True)
        dest = Path(tempfile.mkdtemp(prefix="compare-", dir=root)) / "side-by-side.mp4"
        video(
            [
                "-i",
                before.parent / "play.mp4",
                "-i",
                after.parent / "play.mp4",
                "-filter_complex",
                "[0:v][1:v]hstack=inputs=2," + DISPLAY + "[v]",
                "-map",
                "[v]",
                "-map",
                "1:a",
                "-c:a",
                "copy",
            ],
            dest,
        )
        result["video"] = str(dest)
    return result
