"""Offline arrangement for three fixed S-DSP voices. All addresses are bytes."""

import hashlib
import math
import struct

import audio_plan
from contract import CUES, digest

LANES = ("reed", "bass", "brush")
SFX_SAMPLES = ("sfxboom", "sfxzap", "sfxclang", "sfxroar")
RATE = 60.0988
# One period of each original waveform, quantized to signed four-bit samples.
# Filter zero means the loop is independent of the previous block's history.
REED = "024677766555555554433333333322110ffeedddddddddccbbbbbbbbaa999ace"
BASS = "0123445666777777766655444332211000ffeeddcccbbaaa9999999aaabccdef"
BRUSH_PITCH = (0, 768, 1350, 2280)


def brr(data, loop):
    if not data or len(data) % 8:
        raise ValueError("incomplete BRR block")
    out = bytearray()
    for i in range(0, len(data), 8):
        flags = (3 if loop else 1) if i + 8 == len(data) else 0
        out.append(0xB0 | flags)
        out.extend(data[i : i + 8])
    return bytes(out)


def brush():
    # A short deterministic noise burst, tapered to zero. Replaying the
    # same transient at three rates keeps the percussion bank small.
    state = 1944
    nibbles = []
    for i in range(512):
        state = (state * 25173 + 13849) & 65535
        amplitude = (512 - i) ** 2
        v = ((state >> 12) - 8) * amplitude
        nibbles.append(round(v / 262144) & 15)
    return bytes(a * 16 + b for a, b in zip(nibbles[::2], nibbles[1::2]))


def pcm_to_brr(samples, loop=False):
    """Encode signed float PCM samples (-1.0..1.0) into filter-0 SNES BRR blocks."""
    pad = (-len(samples)) % 16
    if pad:
        samples = list(samples) + [0.0] * pad
    out = bytearray()
    total = len(samples)
    for off in range(0, total, 16):
        block = samples[off : off + 16]
        peak = max(abs(x) for x in block)
        scaled = [max(-32767, min(32767, int(round(x * 28000)))) for x in block]
        # Pick smallest shift s (0..12) so every sample fits in signed 4-bit (-8..7)
        shift = 0
        peak_i = max(abs(v) for v in scaled) if peak > 0 else 0
        while shift < 12 and (peak_i >> shift) > 7:
            shift += 1
        flags = (3 if loop else 1) if off + 16 == total else 0
        out.append((shift << 4) | flags)
        step = 1 << shift
        nibs = []
        for v in scaled:
            q = int(round(v / step))
            q = max(-8, min(7, q))
            nibs.append(q & 15)
        for a, b in zip(nibs[::2], nibs[1::2]):
            out.append((a << 4) | b)
    return bytes(out)


def arcade_sfx_bank():
    """Synthesize 4 punchy arcade BRR SFX samples (boom, zap, clang, roar) fitting in ~3 KB ARAM."""
    # 1. Crunchy filtered noise explosion + sub-bass thump (1536 samples -> 864 bytes)
    st = 0x5A3C
    lp = 0.0
    boom = []
    n_boom = 1536
    for i in range(n_boom):
        t = i / n_boom
        st = (st * 1103515245 + 12345) & 0x7FFFFFFF
        white = ((st >> 16) & 0x7FFF) / 16384.0 - 1.0
        # Sweep low-pass cutoff from crunchy crackle to deep rumble
        alpha = 0.65 * (1.0 - t) + 0.10
        lp = lp + alpha * (white - lp)
        sub = math.sin(2.0 * math.pi * (90.0 * (1.0 - 0.6 * t)) * (i / 16000.0))
        env = ((1.0 - t) ** 1.6) * (min(1.0, i / 12.0))
        boom.append(max(-1.0, min(1.0, (0.78 * lp + 0.42 * sub) * env)))

    # 2. Fast descending R-Type / arcade plasma laser sweep (768 samples -> 432 bytes)
    zap = []
    phase = 0.0
    n_zap = 768
    for i in range(n_zap):
        t = i / n_zap
        freq = 1900.0 * ((0.18) ** t)
        phase += 2.0 * math.pi * freq / 16000.0
        # Crunchy pulse-saw hybrid
        sig = (0.65 if math.sin(phase) >= 0 else -0.65) + 0.35 * math.sin(2.0 * phase)
        env = ((1.0 - t) ** 1.1) * min(1.0, i / 8.0)
        zap.append(max(-1.0, min(1.0, sig * env)))

    # 3. Bright metallic impact / Force Pod shield clang / pickup chime (640 samples -> 360 bytes)
    clang = []
    n_clang = 640
    for i in range(n_clang):
        t = i / n_clang
        sec = i / 16000.0
        sig = (
            0.50 * math.sin(2.0 * math.pi * 1180.0 * sec)
            + 0.32 * math.sin(2.0 * math.pi * 1790.0 * sec)
            + 0.22 * math.sin(2.0 * math.pi * 2840.0 * sec)
        )
        env = math.exp(-4.5 * t) * min(1.0, i / 6.0)
        clang.append(max(-1.0, min(1.0, sig * env)))

    # 4. Resonant Wave Cannon / boss plasma roar (1280 samples -> 720 bytes)
    roar = []
    st = 0x1337
    lp = 0.0
    phase = 0.0
    n_roar = 1280
    for i in range(n_roar):
        t = i / n_roar
        st = (st * 1103515245 + 12345) & 0x7FFFFFFF
        white = ((st >> 16) & 0x7FFF) / 16384.0 - 1.0
        lp = lp + 0.28 * (white - lp)
        freq = 140.0 + 360.0 * ((1.0 - t) ** 1.5)
        phase += 2.0 * math.pi * freq / 16000.0
        growl = math.tanh(2.2 * math.sin(phase))
        env = ((1.0 - t) ** 1.2) * min(1.0, i / 18.0)
        roar.append(max(-1.0, min(1.0, (0.58 * growl + 0.50 * lp) * env)))

    return dict(
        sfxboom=pcm_to_brr(boom, False),
        sfxzap=pcm_to_brr(zap, False),
        sfxclang=pcm_to_brr(clang, False),
        sfxroar=pcm_to_brr(roar, False),
    )


def command(voice, value):
    if voice == "brush":
        return BRUSH_PITCH[value]
    if value == -1:
        return 0  # leave the current envelope alone
    if value == 0:
        return 1  # key off
    hz = 440 * 2 ** ((value - 69) / 12)
    return round(hz * 64 * 4096 / 32000)


def rows(cue):
    for index in cue["order"]:
        bar = cue["bars"][index]
        yield from zip(*(bar[lane] for lane in LANES))


def layout(score):
    offset = 0
    for number, name in enumerate(CUES, 1):
        cue = score[name]
        steps = len(cue["order"]) * cue["beats"] * 2
        yield name, number, offset, steps
        offset += steps * 6


def music_bank(score):
    # Render note values to DSP pitch words offline. Runtime reads one
    # word on each of the first three updates of an eighth note.
    sheet = bytearray()
    for name, _, offset, _ in layout(score):
        if len(sheet) != offset:
            raise ValueError("score offset mismatch")
        for row in rows(score[name]):
            for voice, value in zip(LANES, row):
                sheet.extend(struct.pack("<H", command(voice, value)))
    if len(sheet) > 32768:
        raise ValueError("$.score: timeline exceeds a LoROM bank")
    return dict(
        reed=brr(bytes.fromhex(REED), True),
        bass=brr(bytes.fromhex(BASS), True),
        brush=brr(brush(), False),
        phrases=bytes(sheet),
    )


def cue_tables(score):
    """All four tables travel with the timeline, even when its notes are shared."""
    parts = list(layout(score))
    return dict(cue_base=[0] + [p[2] for p in parts],
                cue_steps=[0] + [p[3] for p in parts],
                cue_period=[0] + [score[p[0]]["ticks"] for p in parts],
                cue_levels=score["levels"])


def declarations(score):
    lines = ["#define HAS_SCORE 1"]
    for name, n, _, _ in layout(score):
        lines.append(f"#define CUE_{name.upper()} {n}")
    for name, values in cue_tables(score).items():
        lines.append("const u16 " + name + "[]={" + ",".join(map(str, values)) + "};")
    return lines


def describe(score, selected=None, blobs=None):
    if blobs is None:
        blobs = music_bank(score)
    assets = {name: blobs[name] for name in (*LANES, "phrases")}
    cues = {}
    for name, number, offset, steps in layout(score):
        cue = score[name]
        period = cue["ticks"]
        body = blobs["phrases"][offset : offset + steps * 6]
        info = dict(
            id=number,
            byte_offset=offset,
            bytes=len(body),
            beats_per_bar=cue["beats"],
            bpm=round(RATE * 30 / period, 2),
            steps=steps,
            ticks=period * steps,
            seconds=round(period * steps / RATE, 3),
            loop=name != "clear",
            attacks={k: 0 for k in LANES},
        )
        events = []
        for step, row in enumerate(rows(cue)):
            for lane, (instrument, value) in enumerate(zip(LANES, row)):
                word = struct.unpack_from("<H", body, step * 6 + lane * 2)[0]
                if word > 1:
                    info["attacks"][instrument] += 1
                if name == selected and word:
                    events.append(
                        dict(
                            tick=step * period + lane,
                            voice=lane,
                            instrument=instrument,
                            value=value,
                            pitch=word if word > 1 else 0,
                            action="on" if word > 1 else "off",
                        )
                    )
        if name == selected:
            info["events"] = events
        cues[name] = info
    aram = audio_plan.plan_aram({k: blobs[k] for k in LANES if k in blobs})
    return dict(
        version=score["version"],
        score_sha256=digest(score),
        levels=score["levels"],
        cues=cues,
        rom_bytes=sum(map(len, assets.values())),
        added_sample_bytes=sum(len(assets[k]) for k in LANES),
        aram=aram,
        assets={
            k: dict(bytes=len(v), sha256=hashlib.sha256(v).hexdigest())
            for k, v in assets.items()
        },
    )
