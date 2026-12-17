"""SPC700 ARAM 64 KB memory planner, BRR sample import, and SFX priority model."""
import hashlib
from pathlib import Path
import wave

import numpy as np

ARAM_CAPACITY = 65536
DEFAULT_DRIVER_BYTES = 8192
DEFAULT_DIR_BYTES = 256
DEFAULT_ECHO_BYTES = 2048

SFX_PRIORITIES = {
    "low": {"voice": 3, "min_level": 1, "ducks_music": False},
    "medium": {"voice": 4, "min_level": 62, "ducks_music": False},
    "high": {"voice": 5, "min_level": 96, "ducks_music": True},
}


def encode_brr_pcm(samples, loop=False):
    """Encode 16-bit signed mono PCM samples into SNES 9-byte BRR blocks (filter 0)."""
    arr = np.asarray(samples, dtype=np.int32).ravel()
    if len(arr) == 0:
        raise ValueError("empty PCM sample")
    pad = (-len(arr)) % 16
    if pad:
        arr = np.concatenate([arr, np.zeros(pad, dtype=np.int32)])
    blocks = arr.reshape(-1, 16)
    out = bytearray()
    total = len(blocks)
    for idx, block in enumerate(blocks):
        peak = int(np.max(np.abs(block)))
        shift = 0
        while shift < 12 and (peak >> shift) > 7:
            shift += 1
        nibbles = np.clip(np.round(block / (1 << shift)).astype(np.int32), -8, 7) & 0x0F
        flags = (3 if loop else 1) if idx == total - 1 else 0
        out.append(((shift & 0x0F) << 4) | flags)
        for i in range(0, 16, 2):
            out.append((int(nibbles[i]) << 4) | int(nibbles[i + 1]))
    return bytes(out)


def import_sample(path, loop=False):
    """Import a .wav (16-bit PCM) or raw .brr sample offline and return BRR bytes + metadata."""
    p = Path(path)
    if not p.is_file():
        raise FileNotFoundError(f"missing audio sample {p}")
    if p.suffix.lower() == ".brr":
        raw = p.read_bytes()
        validate_brr(raw, p.name)
        return raw, dict(
            source=str(p),
            format="brr",
            bytes=len(raw),
            blocks=len(raw) // 9,
            loop=bool(raw[-9] & 2),
            sha256=hashlib.sha256(raw).hexdigest(),
        )
    if p.suffix.lower() != ".wav":
        raise ValueError(f"{p.name}: expected .wav or .brr sample")
    with wave.open(str(p), "rb") as w:
        channels = w.getnchannels()
        width = w.getsampwidth()
        rate = w.getframerate()
        if width != 2 or channels not in (1, 2):
            raise ValueError(f"{p.name}: expected 16-bit mono or stereo WAV")
        raw = w.readframes(w.getnframes())
    pcm = np.frombuffer(raw, dtype="<i2").astype(np.int32)
    if channels == 2:
        pcm = (pcm[0::2] + pcm[1::2]) // 2
    brr_data = encode_brr_pcm(pcm, loop=loop)
    return brr_data, dict(
        source=str(p),
        format="wav->brr",
        rate=rate,
        input_samples=len(pcm),
        bytes=len(brr_data),
        blocks=len(brr_data) // 9,
        loop=loop,
        sha256=hashlib.sha256(brr_data).hexdigest(),
    )


def validate_brr(data, label="sample"):
    if not data or len(data) % 9 != 0:
        raise ValueError(f"{label}: BRR length {len(data)} must be a positive multiple of 9 bytes")
    if not (data[-9] & 1):
        raise ValueError(f"{label}: final BRR block must set END flag (bit 0)")


def plan_aram(samples, driver_bytes=DEFAULT_DRIVER_BYTES, dir_bytes=DEFAULT_DIR_BYTES,
              echo_bytes=DEFAULT_ECHO_BYTES):
    """Plan SPC700 64 KB ARAM by owner and reject overflows before build."""
    regions = []
    cursor = 0
    for owner, size in (("driver", driver_bytes), ("directory", dir_bytes), ("echo", echo_bytes)):
        regions.append(dict(owner=owner, kind="system", start=cursor, bytes=size))
        cursor += size
    for owner, data in samples.items():
        size = len(data) if isinstance(data, (bytes, bytearray)) else int(data)
        if cursor + size > ARAM_CAPACITY:
            over = cursor + size - ARAM_CAPACITY
            raise ValueError(
                f"SPC700 ARAM overflow at owner '{owner}': needs {size} bytes, exceeds 65536-byte ARAM by {over} bytes"
            )
        regions.append(dict(owner=owner, kind="sample", start=cursor, bytes=size))
        cursor += size
    return dict(
        version=1,
        capacity_bytes=ARAM_CAPACITY,
        used_bytes=cursor,
        free_bytes=ARAM_CAPACITY - cursor,
        voices=dict(music=[0, 1, 2], sfx=SFX_PRIORITIES),
        regions=regions,
    )
