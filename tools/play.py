"""Headless controller replays. Probe once per native game loop, before the VBlank wait."""

import json
from pathlib import Path
import re
import struct
import tempfile
import wave
import numpy as np
from art import VRAM
from contract import validate, REPLAY, FIELDS, SCENE_FIELDS, SCENE_WORLD_FIELDS, USER_FIELDS, BUTTONS
from native import run, LUNA
import journey
import resources_snes


def patrol_owners(bodies):
    """Slot names for the linked campaign's 40- and 48-row layouts."""
    civilian = (2*bodies+8)//4
    groups = {"hero":range(civilian), "civilian":(civilian,civilian+1),
              "ride":(16,17) if bodies==16 else (20,21),
              "patrol":(27,42,47,52,57), "traffic":range(71,86),
              "barrier":range(95,105)}
    return {slot:name for name,slots in groups.items() for slot in slots}


def inputs(case):
    validate(case, REPLAY)
    for i, inv in enumerate(case.get("invariants", [])):
        if "min" in inv and "max" in inv and inv["min"] > inv["max"]:
            raise ValueError(f"invariants[{i}]: min {inv['min']} is above max {inv['max']} "
                             f"for {inv['state']}, so every frame would fail")
        if inv.get("from", 0) >= case["frames"]:
            raise ValueError(f"invariants[{i}]: from {inv['from']} is past the end of the "
                             f"replay (frames is {case['frames']}), so it checks nothing")
    args = []
    for pad, option in (("p1", "--input"), ("p2", "--input2")):
        events = []
        prev = -1
        for change in case[pad]:
            frame = change["frame"]
            if frame >= case["frames"]:
                raise ValueError(f"{pad}: input at frame {frame} is past the end of the replay "
                                 f"(frames is {case['frames']}); raise frames or drop the event")
            if frame <= prev:
                raise ValueError(f"{pad}: input frames must increase ({frame} follows {prev})")
            prev = frame
            mask = sum(BUTTONS[k] for k in set(change["buttons"]))
            events.append(f"{frame}:{mask:x}")
        if events:
            args += [option, ",".join(events)]
    if any(c["frame"] >= case["frames"] for c in case["checks"]):
        raise ValueError("check outside replay")
    for i, span in enumerate(case.get("pcm", [])):
        if not span["first"] <= span["last"] < case["frames"]:
            raise ValueError(f"$.pcm[{i}]: expected inclusive frames within replay")
        if "tone" in span and span["last"] - span["first"] < 6:
            raise ValueError(f"$.pcm[{i}].tone: use at least seven frames")
        if span["min_rms"] > span["max_rms"]:
            raise ValueError(f"$.pcm[{i}]: min_rms exceeds max_rms")
    return args


def tone_rms(block, rate, midi):
    """Hann-windowed projection at a musical frequency, per channel.

    Normalize to the RMS of a sinusoid. Averaging channel powers avoids
    cancellation with inverted stereo. This tests energy, not voice identity.
    """
    hz = 440 * 2 ** ((midi - 69) / 12)
    phase = np.arange(len(block)) * (2 * np.pi * hz / rate)
    window = np.hanning(len(block))
    projection = (window * np.exp(-1j * phase)) @ block
    return float(np.sqrt(2 * np.mean(np.abs(projection)**2)) / window.sum())


def measure_pcm(audio, channels, rate, case):
    """Measure the original emulator WAV before any review gain or limiter."""
    if not len(audio) or channels < 1 or len(audio) % channels:
        raise ValueError("missing or incomplete emulator PCM")
    count = case["frames"]
    frames = audio.reshape(-1, channels)
    # Map the full recording to the replay, keeping stereo samples together.
    # A truncated capture must never satisfy an expected quiet window.
    if abs(len(frames) * 60.0988 / rate - count) > 4:
        raise ValueError("emulator PCM duration disagrees with replay")
    results = []
    for span in case["pcm"]:
        start = span["first"] * len(frames) // count
        end = (span["last"] + 1) * len(frames) // count
        block = frames[start:end].astype(np.float64)
        if not block.size:
            raise ValueError("empty emulator PCM window")
        rms = float(np.sqrt(np.mean(block * block)))
        rails = int(np.count_nonzero((block == 32767) | (block == -32768)))
        tone = span.get("tone")
        extra = {}
        if tone:
            if end - start < max(4, rate // 10):
                raise ValueError("PCM tone needs at least 100 ms of steady audio")
            energy = tone_rms(block, rate, tone["midi"])
            extra["tone_rms"] = round(energy, 3)
        results.append(
            dict(
                **span, **extra,
                samples=end - start,
                rms=round(rms, 3),
                peak=int(np.abs(block).max()),
                rail_samples=rails,
                ok=not rails and span["min_rms"] <= rms <= span["max_rms"]
                   and (not tone or energy >= tone["min_rms"]),
            )
        )
    return results


def probe_address(text, name):
    # PVSnesLib emits an unsectioned bank/address table.
    m = re.search(r"^(?:00)?([0-9a-f]{2}):?([0-9a-f]{4}) " + re.escape(name) + "$",
                  text, re.I | re.M)
    if not m:
        raise ValueError(f"missing ROM symbol {name}")
    return ":".join(m.groups())


def symbols(rom):
    text = rom.with_suffix(".sym").read_text()

    if re.search(r" ct_user$", text, re.M):
        wait = "ct_game_wait" if re.search(r" ct_game_wait$", text, re.M) else "WaitForVBlank"
        return probe_address(text, wait), probe_address(text, "ct_user"), 0, len(USER_FIELDS)
    # A newer feature includes the preceding words, even without a score.
    words = FIELDS.index("score_cue")
    for marker, last in (
        ("hoist", "boardable"), ("wiring", "resets"), ("phrases", "audio_faults")
    ):
        if re.search(rf" ct_{marker}$", text, re.M):
            words = FIELDS.index(last) + 1
            break
    if re.search(r" scene_events$", text, re.M):
        words = len(SCENE_WORLD_FIELDS) if re.search(r" scene_level$", text, re.M) else len(SCENE_FIELDS)
    if re.search(r" stage_index$", text, re.M):
        words = FIELDS.index("rescued_total") + 1
    if re.search(r" patrol_slot$", text, re.M):
        words = FIELDS.index("hostile") + 1
        if re.search(r" patrol_x$", text, re.M):
            words = FIELDS.index("hostile_y") + 1
            if re.search(r" patrol_hp$", text, re.M):
                words = FIELDS.index("heavy_fired") + 1
                if re.search(r" bike_phase$", text, re.M):
                    words = FIELDS.index("pellets") + 1
                if re.search(r" ct_wall$", text, re.M):
                    words = FIELDS.index("low2") + 1
                    if re.search(r" route_request$", text, re.M):
                        words = FIELDS.index("saved_clear") + 1
                        if re.search(r" ct_endcards$", text, re.M):
                            words = FIELDS.index("ending_page") + 1
                        if re.search(r" component_life$", text, re.M):
                            words = FIELDS.index("part_bonus") + 1
                        if re.search(r" attack_phase$", text, re.M):
                            words = FIELDS.index("boss_height") + 1
                        if re.search(r" ct_signals$", text, re.M):
                            words = FIELDS.index("front_owner") + 1
                        if re.search(r" ct_scorecards$", text, re.M):
                            words = FIELDS.index("score_saved") + 1
                        if re.search(r" ct_gpanel$", text, re.M):
                            words = FIELDS.index("gallery_dma") + 1
                        if re.search(r" ct_crewpal$", text, re.M):
                            words = FIELDS.index("crew_count") + 1
    return (
        probe_address(text, "ct_game_wait" if re.search(r" ct_game_wait$", text, re.M) else "WaitForVBlank"),
        probe_address(text, "telemetry"),
        32 if re.search(r" ct_neutral$", text, re.M) else
        16 if re.search(r" ct_tops0$", text, re.M) else 0,
        words,
    )


def timing(hits, frames, count):
    """Assign each wait to its actual state, including return visits.

    Missing waits belong to the preceding state. Exclude startup before
    the first WaitForVBlank. Keep the worst frame for targeted captures.
    """
    by_area = {}
    for i, hit in enumerate(hits):
        n = hit["frame"]
        t = frames[n]
        context = next((k for k in ("title", "paused", "room", "clear") if t.get(k)), None)
        if not context and t.get("front_kind"):
            context = "front_" + str(t["front_no"])
        if not context and t.get("boss"):
            context = "boss_" + str(t["boss"])
        kind = "room" if "reg0" in t else ("scene" if "events" in t else "street")
        key = context or f"{kind}_{t['section']}"
        if t.get("district_no"):
            if t["loading"]:
                context = key = "loading"
            key = f"district_{t['district_no']}_{key}"
        area = by_area.setdefault(
            key,
            dict(
                first=n,
                updates=0,
                skipped=0,
                driving=0,
                blocked=0,
                max_wait_scanline=-1,
            ),
        )
        area["last"] = n
        area["updates"] += 1
        end = hits[i + 1]["frame"] if i + 1 < len(hits) else count
        area["skipped"] += end - n - 1
        area["driving"] += int(not context and bool(t.get("driver")))
        area["blocked"] += int(not context and bool(t.get("blocked")))
        if hit["line"] > area["max_wait_scanline"]:
            area.update(max_wait_scanline=hit["line"], worst_frame=n)
    return by_area


def hud_prompt(raw):
    """Decode the street HUD's twelve tiles as uploaded, including the palette."""
    if len(raw) != 24:
        raise ValueError("incomplete HUD prompt from Luna")
    tiles = struct.unpack("<12H", raw)
    return "".join(" " if not t else chr(t & 255) if 0x2421 <= t <= 0x247e else
                   "\ufffd" for t in tiles).rstrip()


def check_sprite_budget(peaks):
    return [f"frame {p['frame']} line {p['line']}: {p['peak']} {key} exceed {p['limit']}"
            for key, p in peaks.items() if p["possible_overflow"]]


def check_invariant(inv, frames):
    """A rule that must hold on every update from frame `from` on: a field
    stays within [min, max], or never decreases. Returns the first breach."""
    field, prev = inv["state"], None
    for n in sorted(frames):
        if n < inv.get("from", 0):
            continue
        if field not in frames[n]:
            return [f"invariant: no field {field} in this ROM's telemetry"]
        v = frames[n][field]
        if ("min" in inv and v < inv["min"]) or ("max" in inv and v > inv["max"]):
            return [dict(frame=n, invariant=inv, observed=v)]
        if inv.get("never_decreases") and prev is not None and v < prev:
            return [dict(frame=n, invariant=inv, observed=v, previous=prev)]
        prev = v
    return []


def replay(rom, case, capture=None, trace=False, review=None, campaign=None, patrol_capacity=0,
           sprite_gate=False, vram_probes=()):
    args = inputs(case)
    n = str(case["frames"])
    wait, table, bodies, words = symbols(rom)
    inspect_prompt = any("hud_prompt" in c["state"] for c in case["checks"])
    if inspect_prompt and words == len(USER_FIELDS):
        raise ValueError("hud_prompt requires the shared HUD tilemap")
    fields = USER_FIELDS if words == len(USER_FIELDS) else FIELDS
    sym_text = rom.with_suffix(".sym").read_text()
    if words == len(SCENE_WORLD_FIELDS) and re.search(r" scene_level$", sym_text, re.M):
        fields = SCENE_WORLD_FIELDS
    elif words == len(SCENE_FIELDS) and re.search(r" scene_events$", sym_text, re.M):
        fields = SCENE_FIELDS
    with tempfile.TemporaryDirectory() as t:
        folder = Path(t)
        extra = []
        if capture:
            capture.parent.mkdir(parents=True, exist_ok=True)
            extra = ["--screenshot", capture]
        if not capture and not review:
            # Luna still advances the PPU, sprite flags and audio. Skip
            # pixel composition only for state-only controller tests.
            extra.append("--no-render")
        if patrol_capacity and (review or words <= FIELDS.index("post_age")):
            raise ValueError("actor inspection needs a linked patrol replay")
        if vram_probes:
            if words != len(USER_FIELDS) or review or sprite_gate or patrol_capacity:
                raise ValueError("VRAM probes need a standalone native replay")
            for _, _, word, data in vram_probes:
                extra += ["--peek", f"VRAM:{word:x}:{len(data):x}"]
        elif review:
            extra += review.options(folder)
        else:
            window = "OAM:0:100" if words > FIELDS.index("hoist_phase") else "OAM:0:40"
            if bodies == 32:
                window = "OAM:0:100"
            if words > FIELDS.index("bike_phase"):
                window = "OAM:0:180"
            if patrol_capacity:
                dead = probe_address(rom.with_suffix(".sym").read_text(), "patrol_dead")
                extra += ["--peek", "OAM:0:220", "--peek", dead + f":{2*patrol_capacity:x}"]
            elif sprite_gate:
                extra += ["--peek", "OAM:0:220"]
            else:
                extra += ["--peek", window, "--peek", "OAM:200:3" if bodies == 32 else "OAM:200:2"]
        if inspect_prompt:
            extra += ["--peek", f"VRAM:{VRAM['hudmap'] + 130:x}:18"]
        run(
            [
                LUNA,
                "state",
                rom,
                "--until-frame",
                n,
                "--peek-at",
                wait,
                "--peek",
                table + f":{2 * words:x}",
                "--peek-at-out",
                folder / "hits.csv",
                "--out",
                folder / "state.json",
                "--audio-out",
                folder / "sound.wav",
                *args,
                *extra,
            ],
            timeout=120 + case["frames"] // 30,
        )
        state = json.loads((folder / "state.json").read_text())
        if review:
            review.collect(folder, state)
        with wave.open(str(folder / "sound.wav"), "rb") as f:
            if f.getsampwidth() != 2:
                raise ValueError("expected signed 16-bit emulator PCM")
            audio = np.frombuffer(f.readframes(f.getnframes()), dtype="<i2")
            if "pcm" in case:
                windows = measure_pcm(audio, f.getnchannels(), f.getframerate(), case)
            peak = int(np.abs(audio.astype("int32")).max()) if len(audio) else 0
    hits = state.get("peek_hits", [])
    if not hits:
        raise ValueError("No game ticks detected. Check boot and symbol mapping.")
    frames = {}
    for row in hits:
        data = bytes.fromhex(row["peeks"][0]["bytes_hex"])
        values = struct.unpack(f"<{words}H", data)
        frames[row["frame"]] = dict(zip(fields, values))
        if inspect_prompt:
            frames[row["frame"]]["hud_prompt"] = hud_prompt(bytes.fromhex(row["peeks"][-1]["bytes_hex"]))
        if fields is USER_FIELDS:
            continue
        # Read the actual display list. It trails the CPU state by one update.
        raw = bytes.fromhex(row["peeks"][1]["bytes_hex"])
        oam = raw[bodies:]
        high_table = (
            raw[512:] if review or patrol_capacity or sprite_gate else bytes.fromhex(row["peeks"][2]["bytes_hex"])
        )
        if len(raw) < max(64, 2 * bodies + 12) or len(high_table) < max(2, bodies // 16 + 1):
            raise ValueError("Missing hero sprite data from Luna")
        if frames[row["frame"]].get("hoist_oam"):
            # The display trails gameplay by one update. Read the left end cap.
            base = frames[row["frame"]]["hoist_oam"]
            if base * 4 + 1 >= len(raw):
                raise ValueError("missing lift display data")
            frames[row["frame"]]["deck_y"] = raw[base * 4 + 1]
        if patrol_capacity:
            if len(row["peeks"]) < 3 or len(raw) != 544:
                raise ValueError("incomplete actor inspection probes")
            removed = bytes.fromhex(row["peeks"][2]["bytes_hex"])
            if len(removed) != 2*patrol_capacity:
                raise ValueError("incomplete patrol status")
            frames[row["frame"]]["removed_rows"] = sum(
                1 << j for j in range(patrol_capacity) if removed[j*2])
        if "patrol_count" in frames[row["frame"]]:
            # This profile always has an open cab and no roof objects.
            for suffix, slot in zip("abcde", (27, 42, 47, 52, 57)):
                offset = 4 * slot
                if "patrol_" + suffix not in frames[row["frame"]]:
                    continue
                if patrol_capacity:
                    flags = high_table[slot // 4] >> (2*(slot % 4))
                    frames[row["frame"]]["patrol_left_" + suffix] = raw[offset] - ((flags & 1) << 8)
                    frames[row["frame"]]["patrol_large_" + suffix] = (flags >> 1) & 1
                frames[row["frame"]]["patrol_flip_" + suffix] = (raw[offset + 3] >> 6) & 1
                frames[row["frame"]]["patrol_y_" + suffix] = raw[offset + 1]
                frames[row["frame"]]["patrol_tile_" + suffix] = (
                    raw[offset + 2] | ((raw[offset + 3] & 1) << 8)
                )
        if "bike_phase" in frames[row["frame"]]:
            base = 71 * 4
            frames[row["frame"]]["bike_y"] = raw[base + 1]
            frames[row["frame"]]["bike_tile"] = raw[base + 2] | ((raw[base + 3] & 1) << 8)
        # The first civilian follows the complete pair of hero metasprites.
        civ = 2 * bodies + 8
        frames[row["frame"]]["civilian_y"] = raw[civ + 1]
        frames[row["frame"]]["civilian_tile"] = raw[civ + 2] | ((raw[civ + 3] & 1) << 8)
        for i in range(2):
            # Each high-table byte carries four X sign and size bit pairs.
            high = high_table[bodies // 16] >> (2 * i)
            frames[row["frame"]][f"obj_size{i + 1}"] = 32 if high & 2 else 8
            frames[row["frame"]][f"obj_top{i + 1}"] = (
                raw[i * (bodies + 8) + 1] if bodies else oam[i * 4 + 1]
            )
            frames[row["frame"]][f"obj_tile{i + 1}"] = oam[i * 4 + 2] | (
                (oam[i * 4 + 3] & 1) << 8
            )
            frames[row["frame"]][f"obj_flip{i + 1}"] = (oam[i * 4 + 3] >> 6) & 1
            frames[row["frame"]][f"obj_y{i + 1}"] = oam[i * 4 + 1]
            frames[row["frame"]][f"obj_palette{i + 1}"] = (oam[i * 4 + 3] >> 1) & 7
    failures = []
    for c in case["checks"]:
        actual = frames.get(c["frame"], {})
        for key, value in c["state"].items():
            if actual.get(key) != value:
                failures.append(
                    dict(
                        frame=c["frame"],
                        field=key,
                        expected=value,
                        observed=actual.get(key),
                    )
                )
    for inv in case.get("invariants", []):
        failures.extend(check_invariant(inv, frames))
    stats = state["stats"]["mclk"]
    if frames[max(frames)].get("audio_faults"):
        failures.append("native audio initialization or playback failed")
    missed = case["frames"] - min(frames) - len(frames)
    if missed:
        failures.append("missed game updates")
    if fields is USER_FIELDS and len(hits) != len(frames):
        failures.append("multiple native probes in one frame")
    # Optional timing budget: Luna is deterministic, so a budget a few lines
    # above today's worst update catches regressions before frames drop.
    worst = max(row["line"] for row in hits)
    if "max_wait_scanline" in case and worst > case["max_wait_scanline"]:
        failures.append(f"worst wait scanline {worst} exceeds budget {case['max_wait_scanline']}")
    result = dict(
        checks=len(case["checks"]),
        failures=failures,
        last=frames[max(frames)],
        first_frame=min(frames),
        last_frame=max(frames),
        updates=len(hits),
        skipped=missed,
        peak_pcm=peak,
        max_wait_scanline=worst,
        timing=timing(hits, frames, case["frames"]),
        cpu_active_pct=round(100 * stats["cpu_active"] / stats["total"], 2),
        dma_pct=round(100 * stats["dma"] / stats["total"], 2),
    )
    if vram_probes:
        result["vram_checks"] = resources_snes.compare(vram_probes, hits[-1])
        for item in result["vram_checks"]:
            if not item["ok"]:
                failures.append(f"frame {item['frame']}: {item['owner']} differs from {item['asset']} in VRAM")
    if patrol_capacity or sprite_gate:
        from review import peak_sprites
        owners = patrol_owners(bodies) if "truck_index" in frames[max(frames)] else {}
        result["sprites"] = peak_sprites(hits, owners)
        if sprite_gate:
            failures.extend(check_sprite_budget(result["sprites"]))
    if campaign:
        try:
            result["journey"] = journey.measure(frames, campaign)
        except ValueError as error:
            failures.append(str(error))
    if "pcm" in case:
        result["pcm"] = windows
        for i, window in enumerate(windows):
            if not window["ok"]:
                failures.append(dict(window=i, pcm=window))
    if capture:
        result["screenshot"] = str(capture)
    if trace:
        result["trace"] = frames
    return result


def strict(rom, case):
    return json.loads(
        run(
            [
                LUNA,
                "strict",
                rom,
                "--frames",
                str(case["frames"]),
                "--json",
                *inputs(case),
            ],
            allowed=(0, 1),
            timeout=120 + case["frames"] // 30,
        )
    )


def entity_trace(rom, frames, arrays, start=25):
    """Read 16-bit RAM arrays [(symbol, count)] at every frame wait of an
    idle run that presses START at frame `start`: {frame: {symbol: [values]}}."""
    rom = Path(rom)
    sym = rom.with_suffix(".sym").read_text()
    args = inputs(dict(frames=frames, p1=[{"frame": start, "buttons": ["start"]},
                                          {"frame": start + 3, "buttons": []}], p2=[], checks=[]))
    peeks = []
    for name, count in arrays:
        peeks += ["--peek", f"{probe_address(sym, name)}:{2 * count:x}"]
    with tempfile.TemporaryDirectory() as t:
        run([LUNA, "state", rom, "--until-frame", str(frames), "--no-render",
             "--peek-at", probe_address(sym, "ct_game_wait"), *peeks,
             "--out", Path(t) / "state.json", *args], timeout=120)
        hits = json.loads((Path(t) / "state.json").read_text())["peek_hits"]
    out = {}
    for hit in hits:
        row = {}
        for (name, count), peek in zip(arrays, hit["peeks"]):
            row[name] = list(struct.unpack(f"<{count}h", bytes.fromhex(peek["bytes_hex"])))
        out.setdefault(hit["frame"], row)
    return out
