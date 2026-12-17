"""Measure a linked patrol, simulate an OBJ allocation, then test it on a new ROM."""
from hashlib import sha256
import json
from pathlib import Path
import struct
import wave

import numpy as np
from PIL import Image

import budget
import campaign
from campaign_rom import Bundle
from cartridge import file_offset, require
from contract import digest, FIELDS
from native import build, LUNA, run
from play import check_sprite_budget, inputs, patrol_owners, replay, strict, symbols
from review import peak_sprites

# road.h draws a 64x40 vehicle with two body objects and eight cap objects.
# 81..85 belong to shots and a warning. Front encounters reuse the lower slots.
BODY = range(71, 81)


def project(raw, previous):
    """The OAM upload trails gameplay by one probe. Never remove front markers."""
    if not previous:
        return raw
    out = bytearray(raw)
    # wall.h puts the barricade behind high-priority BG2, including its cap.
    # Keep its coordinates, palette, flip flags, tiles and projectiles intact.
    if previous.get("wall_pose") and not previous.get("front_kind"):
        for slot in range(95, 105):
            out[4*slot + 3] &= ~0x10
    if previous.get("bike_pose") and not any(
            previous.get(k) for k in ("front_kind", "room", "title", "boss", "loading")):
        for slot in BODY:
            out[4*slot + 1] = 224
    return bytes(out)


def object_x(raw, i):
    return raw[4*i] - ((raw[512+i//4] >> (2*(i % 4))) & 1)*256


def visible(raw):
    """Hash coordinates, tile, attributes and size. Ignore stale data in parked slots."""
    data = bytearray()
    for i in range(128):
        high = (raw[512+i//4] >> (2*(i % 4))) & 3
        width = 32 if high & 2 else 8
        y = raw[i*4+1]
        x = object_x(raw, i)
        if (224 <= y <= 256-width) or (x != -256 and x+width <= 0):
            continue
        data.extend((i, high))
        data.extend(raw[i*4:i*4+4])
    return bytes(data)


def vehicle(raw, previous):
    for slot in (71, 72):
        if raw[4*slot+1] == 224:
            continue
        attr = raw[4*slot+3]
        return dict(district=previous["district_no"], pose=previous["bike_pose"],
                    truck=bool(previous["truck_index"]), flip=bool(attr & 64),
                    flash=((attr >> 1) & 7) == 7, x=object_x(raw, slot)-32*(slot-71),
                    y=raw[4*slot+1]-8)


def sound_blocks(path):
    """RMS per stereo channel in 512-sample windows. Keep memory bounded."""
    levels = []
    with wave.open(str(path)) as source:
        require(source.getsampwidth() == 2 and source.getnchannels() == 2, "expected stereo PCM")
        while True:
            block = source.readframes(512 * 128)
            if not block:
                break
            pcm = np.frombuffer(block, "<i2").reshape(-1, 2).astype(float)
            stop = len(pcm) // 512 * 512
            if stop:
                levels.append(np.sqrt(np.mean(pcm[:stop].reshape(-1, 512, 2)**2, axis=1)))
            if stop < len(pcm):
                levels.append(np.sqrt(np.mean(pcm[stop:]**2, axis=0, keepdims=True)))
    return np.concatenate(levels) if levels else np.zeros((0, 2))


def audio_check(old, new):
    # Different CPU instruction timing can move sample onsets a few samples.
    # Compare both envelopes as well as requiring identical sound event probes.
    if old.shape != new.shape or not len(old):
        return dict(ok=False, reason="different or empty audio window counts")
    energy = np.sqrt((old**2).sum(axis=0))
    error = np.sqrt(((old-new)**2).sum(axis=0)) / np.maximum(energy, 1.0)
    return dict(ok=bool(np.all(error <= 0.05)), windows=len(old),
                window_samples=512, relative_rms_error=error.round(6).tolist(), limit=0.05)


class Probe:
    def __init__(self, folder, owners, predict, samples):
        self.folder, self.owners = folder, owners
        self.predict, self.samples = predict, samples
        self.vehicles = {}

    def options(self, folder):
        args = ["--peek", "OAM:0:220"]
        if not self.samples:
            return args + ["--no-render"]
        self.folder.mkdir()
        args += ["--screenshot-dir", self.folder]
        for n in sorted(self.samples):
            args += ["--screenshot-frames", f"{n}..{n}"]
        return args

    def collect(self, folder, state):
        require(state["ppu"]["obsel"] >> 5 == 1, "expected the 8/32 object layout")
        game, objects, original = sha256(), sha256(), sha256()

        def snapshots():
            prior = None
            for hit in state["peek_hits"]:
                n = hit["frame"]
                tick, raw = (bytes.fromhex(p["bytes_hex"]) for p in hit["peeks"][:2])
                require(len(raw) == 544, "expected complete OAM")
                game.update(struct.pack("<I", n) + tick)
                moved = project(raw, prior) if self.predict else raw
                if moved != raw and prior.get("bike_pose"):
                    pose = vehicle(raw, prior)
                    if pose:
                        self.vehicles[n+1] = pose
                shown = visible(raw)
                key = struct.pack("<I", n)
                original.update(key + shown)
                objects.update(key + (visible(moved) if moved != raw else shown))
                prior = dict(zip(FIELDS, struct.unpack(f"<{len(tick)//2}H", tick)))
                yield dict(frame=n, peeks=[{}, dict(bytes_hex=moved.hex())])

        if self.predict:
            self.projection = peak_sprites(snapshots(), self.owners)
        else:
            for _ in snapshots():
                pass
        self.envelope = sound_blocks(folder / "sound.wav")
        self.hashes = dict(telemetry=game.hexdigest(), objects=original.hexdigest(),
                           wav=sha256((folder / "sound.wav").read_bytes()).hexdigest())
        if self.predict:
            self.hashes["projected_objects"] = objects.hexdigest()

    def select(self, peaks):
        """Capture first and worst violations. PNG numbers are one-based."""
        frames = set()
        for peak in peaks.values():
            if peak["possible_overflow"]:
                frames.update((peak["frame"]+1, peak["first_overflow"]["frame"]+1))
        return {n: self.vehicles[n] for n in sorted(frames) if n in self.vehicles}


def verify_pixels(path, pose, bundle, product):
    """Look for the linked 4bpp vehicle at the old sprite coordinates on BG2."""
    names = bundle.sources[pose["district"]-1]
    rom = Path(product["rom"]).read_bytes()

    def asset(key):
        entry = product["rom_assets"][names[key]]
        start = file_offset(entry["bank"], entry["address"])
        return rom[start:start+entry["bytes"]]

    offset = (pose["pose"]-1 + 4*pose["truck"])*1280
    data = asset("bike")[offset:offset+1280]
    planes = np.unpackbits(np.frombuffer(data[1024:]+data[:1024], "u1").reshape(5,8,2,8,2,1), axis=-1)
    ids = planes.transpose(0,3,1,5,2,4).reshape(40,64,4) @ [1,2,4,8]
    if pose["flip"]:
        ids = ids[:, ::-1]
    palette = asset("trafficflash" if pose["flash"] else "colors")
    colors = (np.frombuffer(palette[:32], "<u2")[:, None] >> [0,5,10]) & 31
    with Image.open(path) as image:
        screen = np.asarray(image.convert("RGB")) >> 3
    y, x = np.nonzero(ids)
    expected = colors[ids[y, x]]
    x += pose["x"]
    y += pose["y"]
    # Score the same interior pixels at every offset, even for a clipped vehicle.
    inside = (x >= 4) & (x < 252) & (y >= 2) & (y < 222)
    x, y, expected = x[inside], y[inside], expected[inside]

    def score(dx, dy):
        return int(np.all(screen[y+dy, x+dx] == expected, axis=1).sum())

    matched = score(0, 0)
    other = max(score(dx, dy) for dx in range(-4, 5) for dy in range(-2, 3) if dx or dy)
    return dict(**pose, checked=len(y), matched=matched, best_alternative=other,
                ok=matched >= 32 and matched > other, png_sha256=sha256(path.read_bytes()).hexdigest())


def measure(bundle, product, case, folder, predict=False, samples=None):
    rom = Path(product["rom"])
    probe = Probe(folder, patrol_owners(symbols(rom)[2]), predict, samples)
    result = replay(rom, case, review=probe, campaign=bundle.report, sprite_gate=True)
    peaks = result["sprites"]
    over = check_sprite_budget(peaks)
    failures = [f for f in result["failures"] if f not in over]
    if not result["peak_pcm"]:
        failures.append("missing native audio")
    record = {k:result[k] for k in ("checks", "updates", "skipped", "max_wait_scanline",
                                    "cpu_active_pct", "dma_pct", "peak_pcm", "sprites", "journey")
              if k in result}
    record.update(input_sha256=digest(case), hashes=probe.hashes, failures=failures, overflow=over)
    if predict:
        record["projected"] = probe.projection
        record["samples"] = probe.select(peaks)
    if samples:
        record["images"] = {}
        for n, pose in samples.items():
            path = folder / f"frame_{n:06d}.png"
            image = verify_pixels(path, pose, bundle, product)
            record["images"][n] = image
            if not image["ok"]:
                failures.append(f"frame {n}: could not confirm traffic at the original coordinates")
    return record, probe.envelope


def compile_bundle(bundle):
    product = build(*bundle.stages[0], bundle=bundle)
    run([LUNA, "cart-check", product["rom"]])
    return product


def assess(before, after):
    failures = after["failures"] + after["overflow"]
    if before["hashes"]["telemetry"] != after["hashes"]["telemetry"]:
        failures.append("native telemetry changed")
    if before["hashes"]["projected_objects"] != after["hashes"]["objects"]:
        failures.append("visible objects differed from prediction")
    if before["projected"] != after["sprites"]:
        failures.append("actual scanline counts differed from prediction")
    return failures


def repair(project, changes, cases, out):
    require(isinstance(changes, dict), "expected a campaign merge patch")
    for case in cases:
        inputs(case)
    spec = campaign.config(project, changes)
    bundle = Bundle(project, spec)
    require(all("convoy" in game.get("patrol", {}) and "bike" in blobs
                for game, blobs in bundle.stages), "repair-sprites requires a linked convoy campaign")
    original = compile_bundle(bundle)
    can_move = "traffic_layer" not in spec
    before, audio = zip(*(measure(bundle, original, case, None, predict=can_move) for case in cases))
    report = dict(version=1, physical_console_tested=False, emulator=run([LUNA, "--version"]).strip(),
                  campaign_revision=digest(spec), before_sha256=original["sha256"], before=before)

    def finish(status, ok=False):
        report.update(status=status, ok=ok)
        with (out / "report.json").open("x") as dest:
            json.dump(report, dest, indent=2)
            dest.write("\n")
        response = dict(report, report=str(out / "report.json"))
        if "patch" in response:
            response["patch"] = str(out / "patch.json")
        return response

    if any(r["failures"] for r in before):
        return finish("baseline_failed")
    if not any(r["overflow"] for r in before):
        return finish("within_budget", True)
    if not can_move:
        return finish("traffic_already_on_bg2")
    if any(check_sprite_budget(r["projected"]) for r in before):
        return finish("unresolved_overflow")
    if any(r["overflow"] and not r["samples"] for r in before):
        return finish("no_visible_sample")

    # Preserve the snapshot of every stage and the complete original merge patch.
    proposed = dict(changes, traffic_layer="bg2")
    target = dict(spec, traffic_layer="bg2")
    candidate = Bundle.restore(dict(bundle.source, spec=target), art=project / "art")
    districts = budget.districts(candidate)
    report["resources"] = dict(districts[0]["sidecar"], moved_slots=[71, 80],
                               barrier_slots=[95, 104], barrier_priority=2,
                               asset_banks=candidate.report["asset_banks"],
                               peak_vram_bytes=max(d["vram_bytes"] for d in districts))
    # With an assault controller the same runtime feature can also enable
    # channel 5 for the flood line. Expose that separate visual effect.
    report["resources"]["other_hdma"] = [
        dict(stage=d["stage_id"], **d["finale"]["attack"]["hdma"])
        for d in districts if d["finale"].get("attack", {}).get("hdma")]
    updated = compile_bundle(candidate)
    report.update(after_sha256=updated["sha256"], after=[], failures=[])
    for i, (case, baseline) in enumerate(zip(cases, before)):
        after, levels = measure(candidate, updated, case, out / f"case-{i+1}", samples=baseline["samples"])
        after["audio_comparison"] = audio_check(audio[i], levels)
        if not after["audio_comparison"]["ok"]:
            after["failures"].append("native audio envelope mismatch")
        check = strict(Path(updated["rom"]), case)
        after["strict"] = check["ok"]
        if not check["ok"]:
            after["failures"].extend(check["faults"] or ["strict emulator checks failed"])
        report["after"].append(after)
        report["failures"].extend(dict(case=i+1, reason=f) for f in assess(baseline, after))
    if report["failures"]:
        return finish("candidate_failed")
    require(campaign.config(project, proposed) == target and
            campaign.snapshot(project, spec) == bundle.source, "campaign changed during verification")
    with (out / "patch.json").open("x") as dest:
        json.dump(proposed, dest, indent=2)
        dest.write("\n")
    report.update(patch="patch.json", proposed_revision=digest(target))
    return finish("verified", True)
