"""Import Standard MIDI Files, ProTracker MOD and FastTracker XM into a CETRAS score.

Pure Python, no dependencies. The result is a merge patch ``{"score": ...}``
for game.json plus a report of everything the score format could not keep.

The CETRAS score has three lanes (reed, bass, brush) with fixed instruments,
one value per straight eighth note and one tempo per cue. Import therefore:

* picks up to three source channels (lead, bass, percussion),
* quantizes every onset to the nearest eighth of the source's own beat grid,
* folds pitches into MIDI 36..88 by octaves,
* maps percussion onto the three brush sounds,
* drops samples, effects, volumes, tempo changes and extra channels,
  listing each in the report.
"""

import math
import struct
from pathlib import Path

from contract import CUES, SCHEMA, check_score, merge, validate
from score import RATE, music_bank

LANES = ("reed", "bass", "brush")
LOW, HIGH = 36, 88
DEFAULT_LEVELS = [34, 40, 22]
MAX_BARS, MAX_ORDER = 32, 64
# General MIDI percussion keys to the three brush sounds (1 low, 2 mid, 3 high).
KICKS = {35, 36}
SNARES = {37, 38, 39, 40}
DRUM_WORDS = (
    (1, ("kick", "bassdrum", "bass drum", "bd")),
    (2, ("snare", "sd", "clap", "rim", "tom")),
    (3, ("hat", "hihat", "hh", "cym", "ride", "crash", "shaker", "perc", "tamb")),
)
MOD_CHANNELS = {b"M.K.": 4, b"M!K!": 4, b"FLT4": 4, b"4CHN": 4, b"6CHN": 6,
                b"8CHN": 8, b"CD81": 8, b"OKTA": 8, b"FLT8": 8}
PAL_CLOCK = 7093789.2
EFFECT_NAMES = {0: "arpeggio", 1: "portamento up", 2: "portamento down", 3: "tone portamento",
                4: "vibrato", 5: "tone portamento + volume slide", 6: "vibrato + volume slide",
                7: "tremolo", 8: "panning", 9: "sample offset", 10: "volume slide",
                12: "set volume", 14: "extended (Exy)"}


class Note:
    __slots__ = ("start", "end", "pitch", "key")

    def __init__(self, start, end, pitch, key):
        # start/end in source units; key identifies the drum sound
        self.start, self.end, self.pitch, self.key = start, end, pitch, key


class Song:
    """A parsed source: notes per channel on a source time grid."""

    def __init__(self, kind):
        self.kind = kind
        self.channels = {}        # channel id -> [Note]
        self.drums = set()        # channel ids that hold percussion
        self.names = {}           # channel id -> label for the report
        self.instruments = {}     # instrument/sample id -> name
        self.unit = 1             # source units per eighth note
        self.eighth = 0.25        # seconds per eighth note at the first tempo
        self.length = 0           # song length in source units
        self.beats = 4
        self.tempos = []          # distinct tempos seen, for the report
        self.effects = {}         # effect name -> count
        self.loops = []           # loop constructs not unrolled
        self.drum_kind = {}       # key -> brush value (1..3)

    def effect(self, name, count=1):
        self.effects[name] = self.effects.get(name, 0) + count


# --------------------------------------------------------------------- MIDI

def _varlen(data, i):
    value = 0
    while True:
        byte = data[i]
        i += 1
        value = (value << 7) | (byte & 0x7F)
        if not byte & 0x80:
            return value, i


def parse_midi(data):
    if data[:4] != b"MThd":
        raise ValueError("not a Standard MIDI File")
    size, fmt, ntrks, division = struct.unpack(">IHHH", data[4:14])
    if fmt not in (0, 1):
        raise ValueError(f"MIDI type {fmt} is not supported, use type 0 or 1")
    if division & 0x8000:
        raise ValueError("SMPTE time division is not supported, use ticks per quarter note")
    song = Song("midi")
    song.unit = max(1, division // 2)
    pos = 8 + size
    tempo = None
    signature = None
    open_notes = {}
    raw = {}
    end_tick = 0
    programs = {}
    for _ in range(ntrks):
        if data[pos:pos + 4] != b"MTrk":
            raise ValueError("MIDI track chunk missing")
        length = struct.unpack(">I", data[pos + 4:pos + 8])[0]
        i, stop = pos + 8, pos + 8 + length
        pos = stop
        tick = 0
        status = 0
        while i < stop:
            delta, i = _varlen(data, i)
            tick += delta
            byte = data[i]
            if byte & 0x80:
                status = byte
                i += 1
            if status == 0xFF:
                kind = data[i]
                n, i = _varlen(data, i + 1)
                body = data[i:i + n]
                i += n
                if kind == 0x51 and n == 3:
                    us = int.from_bytes(body, "big")
                    if tempo is None:
                        tempo = us
                    bpm = round(60e6 / us, 2)
                    if bpm not in song.tempos:
                        song.tempos.append(bpm)
                elif kind == 0x58 and n >= 2 and signature is None:
                    signature = (body[0], 2 ** body[1])
                elif kind == 0x2F:
                    end_tick = max(end_tick, tick)
                    break
                continue
            if status in (0xF0, 0xF7):
                n, i = _varlen(data, i)
                i += n
                song.effect("system exclusive")
                continue
            kind, channel = status & 0xF0, status & 0x0F
            if kind in (0xC0, 0xD0):
                value = data[i]
                i += 1
                if kind == 0xC0:
                    programs.setdefault(channel, set()).add(value)
                else:
                    song.effect("channel pressure")
                continue
            a, b = data[i], data[i + 1]
            i += 2
            if kind == 0x90 and b:
                open_notes.setdefault((channel, a), []).append(tick)
            elif kind in (0x80, 0x90):
                starts = open_notes.get((channel, a))
                if starts:
                    raw.setdefault(channel, []).append((starts.pop(0), tick, a))
            elif kind == 0xB0:
                song.effect(f"controller {a}")
            elif kind == 0xE0:
                song.effect("pitch bend")
            elif kind == 0xA0:
                song.effect("key pressure")
        end_tick = max(end_tick, tick)
    for (channel, pitch), starts in open_notes.items():
        for start in starts:
            raw.setdefault(channel, []).append((start, end_tick, pitch))
    tempo = tempo or 500000
    if not song.tempos:
        song.tempos.append(120.0)
    song.eighth = tempo / 2e6
    if signature:
        eighths = signature[0] * 8 // signature[1]
        song.beats = 3 if eighths in (3, 6, 12) else 4
    for channel, notes in sorted(raw.items()):
        notes.sort()
        song.channels[channel + 1] = [Note(s, e, p, p) for s, e, p in notes]
        song.names[channel + 1] = f"MIDI channel {channel + 1}"
        if channel == 9:
            song.drums.add(channel + 1)
            for _, _, p in notes:
                song.drum_kind[p] = 1 if p in KICKS else 2 if p in SNARES else 3
    for channel, values in sorted(programs.items()):
        for value in sorted(values):
            song.instruments[f"ch{channel + 1}:program {value}"] = f"program {value}"
    song.length = max([end_tick] + [n.end for ns in song.channels.values() for n in ns])
    return song


# ------------------------------------------------------------- tracker core

def _bcd(value):
    return (value >> 4) * 10 + (value & 0x0F)


def _walk_tracker(song, orders, patterns, channels, speed, bpm, cell, rows_per_eighth):
    """Play the order list row by row. ``cell(pattern, row, channel)`` returns
    (note, instrument, effect, param, extra) with note None, 'off' or a MIDI pitch
    and extra a list of extra effect names to count."""
    song.unit = rows_per_eighth
    held = {}            # channel -> [Note, instrument]
    last_instrument = {}
    notes = {c: [] for c in range(1, channels + 1)}
    row_index = 0
    seen = set()
    order, row = 0, 0
    first_tempo = None
    while order < len(orders):
        pattern = orders[order]
        if pattern >= len(patterns) or (order, row) in seen:
            if (order, row) in seen:
                song.loops.append(f"order {order} row {row} jumps back; the song loops from there")
            break
        seen.add((order, row))
        rows = patterns[pattern]
        jump = None
        for channel in range(1, channels + 1):
            note, instrument, effect, param, extra = cell(rows, row, channel)
            for name in extra:
                song.effect(name)
            if effect == 0x0F and param:
                if param < 32:
                    speed = param
                else:
                    bpm = param
            elif effect == 0x0B:
                jump = (param, 0)
            elif effect == 0x0D:
                jump = (order + 1 if jump is None else jump[0], _bcd(param))
            elif effect == 0x0C and param == 0 and note is None:
                note = "off"
                song.effect("volume 0 as key off")
            elif effect == 0x0E and param >> 4 == 6:
                song.loops.append(f"pattern loop at order {order} row {row} not repeated")
            elif effect == 0x0E and param >> 4 == 0x0C:
                song.effect("note cut")
            elif effect or param:
                song.effect(EFFECT_NAMES.get(effect, f"effect {effect:X}"))
            if instrument:
                last_instrument[channel] = instrument
            if note is None:
                continue
            current = held.pop(channel, None)
            if current:
                current[0].end = min(current[0].end, row_index)
            if note == "off":
                continue
            instrument = last_instrument.get(channel, 0)
            pitch, duration = note, None
            if isinstance(note, tuple):
                pitch, duration = note
            end = 1 << 30
            if duration is not None:
                seconds_per_row = speed * 2.5 / bpm
                end = row_index + max(1, math.ceil(duration / seconds_per_row))
            item = Note(row_index, end, pitch, instrument)
            notes[channel].append(item)
            held[channel] = [item, instrument]
        if first_tempo is None:
            first_tempo = (speed, bpm)
            song.eighth = speed * 2.5 / bpm * rows_per_eighth
        tempo = round(bpm * 6 / speed, 2)
        if tempo not in song.tempos:
            song.tempos.append(tempo)
        row_index += 1
        if jump is not None:
            if jump[0] <= order and jump[1] == 0 and jump[0] != order + 1:
                song.loops.append(f"order {order} jumps back to order {jump[0]}; the song loops there")
                break
            order, row = jump
        else:
            row += 1
            if row >= len(rows):
                order, row = order + 1, 0
    for item in held.values():
        item[0].end = min(item[0].end, row_index)
    song.length = row_index
    for channel, items in notes.items():
        for item in items:
            item.end = min(item.end, row_index)
        if items:
            song.channels[channel] = items
            song.names[channel] = f"{song.kind.upper()} channel {channel}"
    _find_drums(song)
    return song


def _find_drums(song):
    """A tracker channel is percussion when every instrument on it plays at
    most two pitches, or its sample names read as drums."""
    def word(name):
        lowered = name.lower()
        for kind, words in DRUM_WORDS:
            for w in words:
                if (len(w) <= 3 and w in lowered.replace("-", " ").replace("_", " ").split()) or (len(w) > 2 and w in lowered):
                    return kind
        return 0

    drum_instruments = {}
    for channel, notes in song.channels.items():
        pitches = {}
        for n in notes:
            pitches.setdefault(n.key, set()).add(n.pitch)
        named = [word(song.instruments.get(k, "")) for k in pitches]
        if all(named) or (len(notes) >= 2 and all(len(p) <= 2 for p in pitches.values()) and len(pitches) >= 2):
            song.drums.add(channel)
            for k, p in pitches.items():
                drum_instruments.setdefault(k, []).extend(p)
    named = {k: word(song.instruments.get(k, "")) for k in drum_instruments}
    unnamed = sorted((sum(v) / len(v), k) for k, v in drum_instruments.items() if not named[k])
    for k, kind in named.items():
        if kind:
            song.drum_kind[k] = kind
    for rank, (_, k) in enumerate(unnamed):
        if len(unnamed) == 1:
            song.drum_kind[k] = 2
        else:
            song.drum_kind[k] = 1 + round(2 * rank / (len(unnamed) - 1))


# ---------------------------------------------------------------------- MOD

def parse_mod(data, rows_per_eighth=2):
    if len(data) < 1084:
        raise ValueError("MOD file too short")
    tag = data[1080:1084]
    channels = MOD_CHANNELS.get(tag)
    if channels is None and tag[2:] == b"CH" and tag[:2].isdigit():
        channels = int(tag[:2])
    if channels is None and tag[1:] == b"CHN" and tag[:1].isdigit():
        channels = int(tag[:1])
    if not channels:
        raise ValueError(f"unsupported MOD signature {tag!r}, expected M.K. or a channel tag")
    song = Song("mod")
    samples = {}
    for s in range(31):
        base = 20 + 30 * s
        name = data[base:base + 22].split(b"\0")[0].decode("latin-1").strip()
        length, _, _, _, loop = struct.unpack(">HbBHH", data[base + 22:base + 30])
        samples[s + 1] = (length * 2, loop > 1)
        if length:
            song.instruments[s + 1] = name or f"sample {s + 1}"
    count = data[950]
    orders = list(data[952:952 + count])
    total = max(data[952:1080]) + 1
    size = 64 * channels * 4
    patterns = [data[1084 + p * size:1084 + (p + 1) * size] for p in range(total)]
    patterns = [p if len(p) == size else p + bytes(size - len(p)) for p in patterns]
    rows = [[p[r * channels * 4:(r + 1) * channels * 4] for r in range(64)] for p in patterns]

    def cell(pattern_rows, row, channel):
        b = pattern_rows[row][(channel - 1) * 4:channel * 4]
        sample = (b[0] & 0xF0) | (b[2] >> 4)
        period = ((b[0] & 0x0F) << 8) | b[1]
        effect, param = b[2] & 0x0F, b[3]
        note = None
        if period:
            # Period 428 is ProTracker C-2, read as middle C (MIDI 60).
            pitch = 60 + round(12 * math.log2(428 / period))
            length, loops = samples.get(sample or cell.last.get(channel, 0), (0, True))
            duration = None
            if length and not loops:
                duration = length / (PAL_CLOCK / (2 * period))
            note = (pitch, duration)
        if sample:
            cell.last[channel] = sample
        return note, sample, effect, param, []

    cell.last = {}
    return _walk_tracker(song, orders, rows, channels, 6, 125, cell, rows_per_eighth)


# ----------------------------------------------------------------------- XM

def parse_xm(data, rows_per_eighth=2):
    if data[:17] != b"Extended Module: ":
        raise ValueError("not a FastTracker XM file")
    header = struct.unpack("<I", data[60:64])[0]
    length, _, channels, npatterns, ninstruments, _, speed, bpm = struct.unpack(
        "<8H", data[64:80])
    orders = list(data[80:80 + length])
    song = Song("xm")
    pos = 60 + header
    patterns = []
    for _ in range(npatterns):
        hlen, _, nrows, packed = struct.unpack("<IBHH", data[pos:pos + 9])
        body = data[pos + hlen:pos + hlen + packed]
        pos += hlen + packed
        cells = []
        i = 0
        for _ in range(nrows):
            row = []
            for _ in range(channels):
                if not packed:
                    row.append((0, 0, 0, 0, 0))
                    continue
                first = body[i]
                fields = [0, 0, 0, 0, 0]
                if first & 0x80:
                    i += 1
                    for bit in range(5):
                        if first & (1 << bit):
                            fields[bit] = body[i]
                            i += 1
                else:
                    fields = list(body[i:i + 5])
                    i += 5
                row.append(tuple(fields))
            cells.append(row)
        patterns.append(cells)
    instruments = {}
    for number in range(1, ninstruments + 1):
        size = struct.unpack("<I", data[pos:pos + 4])[0]
        name = data[pos + 4:pos + 26].split(b"\0")[0].decode("latin-1").strip()
        nsamples = struct.unpack("<H", data[pos + 27:pos + 29])[0]
        keymap = data[pos + 33:pos + 129] if nsamples else b""
        pos += size
        heads = []
        for _ in range(nsamples):
            slen, _, loop_len = struct.unpack("<III", data[pos:pos + 12])
            kind = data[pos + 14]
            relative = struct.unpack("<b", data[pos + 16:pos + 17])[0]
            sname = data[pos + 18:pos + 40].split(b"\0")[0].decode("latin-1").strip()
            frames = slen // 2 if kind & 0x10 else slen
            heads.append((frames, bool(kind & 3) and loop_len > 0, relative, sname, slen))
            pos += 40
        pos += sum(h[4] for h in heads)   # skip the sample data itself
        instruments[number] = (keymap, heads)
        if nsamples:
            song.instruments[number] = name or heads[0][3] or f"instrument {number}"

    def cell(pattern_rows, row, channel):
        if row >= len(pattern_rows):
            return None, 0, 0, 0, []
        raw, instrument, volume, effect, param = pattern_rows[row][channel - 1]
        extra = []
        if 0x10 <= volume <= 0x50:
            extra.append("volume column (set volume)")
        elif volume:
            extra.append("volume column effect")
        note = None
        if raw == 97:
            note = "off"
        elif 1 <= raw <= 96:
            number = instrument or cell.last.get(channel, 0)
            keymap, heads = instruments.get(number, (b"", []))
            relative, duration = 0, None
            if heads:
                index = keymap[raw - 1] if keymap and keymap[raw - 1] < len(heads) else 0
                frames, loops, relative = heads[index][:3]
                if frames and not loops:
                    duration = frames / (8363 * 2 ** ((raw + relative - 49) / 12))
            # XM note 49 is C-4, read as middle C (MIDI 60).
            note = (raw + relative + 11, duration)
        if instrument:
            cell.last[channel] = instrument
        if effect > 0x0F:
            extra.append(f"effect {chr(ord('G') + effect - 16) if effect < 36 else effect}")
            effect, param = 0, 0
        return note, instrument, effect, param, extra

    cell.last = {}
    patterns = [p or [[(0, 0, 0, 0, 0)] * channels] * 64 for p in patterns]
    return _walk_tracker(song, orders, patterns, channels, speed or 6, bpm or 125, cell, rows_per_eighth)


def parse(path, rows_per_eighth=2):
    data = Path(path).read_bytes()
    if data[:4] == b"MThd":
        return parse_midi(data)
    if data[:17] == b"Extended Module: ":
        return parse_xm(data, rows_per_eighth)
    if len(data) >= 1084:
        return parse_mod(data, rows_per_eighth)
    raise ValueError(f"{path}: not a MIDI, MOD or XM file")


# ----------------------------------------------------------- lane mapping

def _average(notes):
    return sum(n.pitch for n in notes) / len(notes)


def choose_channels(song, override=None):
    """Return {lane: [channel ids]} using the override 'a,b,c' when given.
    Each item may be a channel number, several joined with '+', or '-'."""
    if override:
        parts = [p.strip() for p in override.split(",")]
        if len(parts) != 3:
            raise ValueError("--channels needs three items: reed,bass,brush (use - for none)")
        lanes = {}
        for lane, part in zip(LANES, parts):
            ids = [] if part in ("-", "") else [int(v) for v in part.split("+")]
            for c in ids:
                if c not in song.channels:
                    raise ValueError(f"--channels: channel {c} has no notes "
                                     f"(channels with notes: {sorted(song.channels)})")
            lanes[lane] = ids
        return lanes
    melodic = [c for c in song.channels if c not in song.drums]
    lanes = dict(reed=[], bass=[], brush=sorted(song.drums))
    if melodic:
        lead = max(melodic, key=lambda c: (len({n.start for n in song.channels[c]}),
                                           _average(song.channels[c])))
        lanes["reed"] = [lead]
        rest = [c for c in melodic if c != lead]
        if rest:
            lanes["bass"] = [min(rest, key=lambda c: _average(song.channels[c]))]
        else:
            lanes["bass"] = [lead]   # one polyphonic part: bass takes its lowest voice
    return lanes


# ---------------------------------------------------------------- render

def _fold(pitch, report):
    original = pitch
    while pitch < LOW:
        pitch += 12
    while pitch > HIGH:
        pitch -= 12
    if pitch != original:
        report["pitch_folded"] += 1
        report["source_range"][0] = min(report["source_range"][0], original)
        report["source_range"][1] = max(report["source_range"][1], original)
    return pitch


def render(song, lanes, grid, slots, transpose, report):
    """Quantize lanes onto ``slots`` eighth notes of ``grid`` source units."""
    seconds = song.eighth * grid / song.unit
    errors = []
    out = {}
    shared = lanes["reed"] and lanes["reed"] == lanes["bass"]
    for lane in LANES:
        events = [n for c in lanes[lane] for n in song.channels[c]]
        onsets = {}
        for n in events:
            slot = math.floor(n.start / grid + 0.5)
            if slot >= slots:
                continue
            end = max(slot + 1, math.floor(n.end / grid + 0.5))
            onsets.setdefault(slot, []).append((n, end))
            errors.append(abs(n.start - slot * grid) * seconds / grid)
        values = []
        info = dict(channels=[song.names[c] for c in lanes[lane]], notes=0, dropped=0,
                    pitch_folded=0, source_range=[999, -999])
        held_end = 0
        playing = False
        for slot in range(slots):
            here = onsets.get(slot, [])
            if lane == "brush":
                kinds = [song.drum_kind.get(n.key) or (1 if n.pitch < 48 else 2 if n.pitch < 72 else 3)
                         for n, _ in here]
                values.append(min(kinds) if kinds else 0)
                info["notes"] += bool(kinds)
                info["dropped"] += max(0, len(kinds) - 1)
                continue
            if here:
                pick = (min if lane == "bass" else max)(here, key=lambda h: h[0].pitch)
                if shared and lane == "bass" and len({h[0].pitch for h in here}) < 2:
                    here, pick = [], None
            else:
                pick = None
            if pick:
                values.append(_fold(pick[0].pitch + transpose, info))
                info["notes"] += 1
                info["dropped"] += len(here) - 1
                held_end, playing = pick[1], True
            elif playing and slot < held_end:
                values.append(-1)
            else:
                values.append(0)
                playing = False
        if info["source_range"][0] == 999:
            info["source_range"] = None
        report["lanes"][lane] = info
        out[lane] = values
    if errors:
        report["timing"]["max_offset_ms"] = round(1000 * max(errors), 1)
        report["timing"]["mean_offset_ms"] = round(1000 * sum(errors) / len(errors), 1)
    return out


def _sanitize(cue):
    """Turn a tie after silence (only possible after cutting) into a rest."""
    for lane in ("reed", "bass"):
        previous = 0
        for index in cue["order"]:
            bar = cue["bars"][index][lane]
            for n, value in enumerate(bar):
                if value == -1 and not previous:
                    bar[n] = 0
                elif value != -1:
                    previous = value
    return cue


def build_cue(lanes, beats, ticks, report):
    width = 2 * beats
    slots = len(lanes["reed"])
    sequence = [tuple(tuple(lanes[lane][b:b + width]) for lane in LANES)
                for b in range(0, slots, width)]
    # Drop silent bars at the end (but keep at least one bar).
    while len(sequence) > 1 and not any(v > 0 for row in sequence[-1] for v in row):
        sequence.pop()
    unique, order = [], []
    for bar in sequence:
        if bar not in unique:
            if len(unique) == MAX_BARS:
                break
            unique.append(bar)
        if len(order) == MAX_ORDER:
            break
        order.append(unique.index(bar))
    if len(order) < len(sequence):
        report["truncated"] = dict(source_bars=len(sequence), kept_bars=len(order),
                                   reason=f"a cue holds at most {MAX_BARS} distinct bars and {MAX_ORDER} in its order")
    bars = [dict(zip(LANES, (list(row) for row in bar))) for bar in unique]
    cue = dict(beats=beats, ticks=ticks, bars=bars, order=order)
    return _sanitize(cue)


def jingle(cue):
    """A clear jingle from the first sounding bars of the imported cue."""
    sounding = [j for j, index in enumerate(cue["order"])
                if any(v > 0 for row in cue["bars"][index].values() for v in row)]
    start = sounding[0] if sounding else 0
    picked = cue["order"][start:start + 2]
    bars = [{lane: list(cue["bars"][i][lane]) for lane in LANES} for i in dict.fromkeys(picked)]
    remap = {i: n for n, i in enumerate(dict.fromkeys(picked))}
    return _sanitize(dict(beats=cue["beats"], ticks=cue["ticks"], bars=bars,
                          order=[remap[i] for i in picked]))


def timing(song, tempo_scale):
    """Pick the source grid (units per CETRAS eighth) and ticks."""
    grid = song.unit
    grids = []
    while True:
        seconds = song.eighth * grid / song.unit / tempo_scale
        ticks = round(seconds * RATE)
        grids.append(grid)
        if ticks < 10 and grid * 2 not in grids:
            grid *= 2
        elif ticks > 24 and grid % 2 == 0 and grid // 2 not in grids:
            grid //= 2
        else:
            break
    return grid, max(10, min(24, ticks)), seconds


def import_song(song, channels=None, tempo_scale=1.0, beats=None, transpose=0):
    if not song.channels:
        raise ValueError("the file holds no notes")
    if tempo_scale <= 0:
        raise ValueError("--tempo-scale must be positive")
    beats = beats or song.beats
    lanes = choose_channels(song, channels)
    grid, ticks, seconds = timing(song, tempo_scale)
    used = {c for ids in lanes.values() for c in ids}
    source_bpm = song.tempos[0] if song.tempos else round(30 / song.eighth, 2)
    report = dict(
        format=song.kind,
        channels={song.names[c]: dict(notes=len(ns), percussion=c in song.drums,
                                      lane=next((lane for lane in LANES if c in lanes[lane]), None))
                  for c, ns in sorted(song.channels.items())},
        dropped_channels=[song.names[c] for c in sorted(song.channels) if c not in used],
        lanes={},
        timing=dict(
            source_bpm=source_bpm,
            tempo_scale=tempo_scale,
            grid={0.5: "source sixteenth", 1: "source eighth", 2: "source quarter",
                  4: "source half note"}.get(grid / song.unit, f"{grid / song.unit:g} source eighths")
            + " per CETRAS eighth",
            ticks=ticks,
            cetras_bpm=round(RATE * 30 / ticks, 2),
            speed_change_percent=round(100 * (seconds * RATE / ticks - 1), 2),
            ignored_tempo_changes=song.tempos[1:],
        ),
        effects_dropped=dict(sorted(song.effects.items())),
        loops_not_unrolled=song.loops,
        instruments_ignored=sorted(map(str, song.instruments.values()))
        if song.kind != "midi" else sorted(song.instruments),
        sound="CETRAS plays fixed reed, bass and brush instruments; source samples, "
              "programs, volumes and panning are not imported",
    )
    if song.drums:
        label = (lambda k: f"key {k}") if song.kind == "midi" else (
            lambda k: f"instrument {k} {song.instruments.get(k, '')}".strip())
        report["brush_map"] = {label(k): v for k, v in sorted(song.drum_kind.items())}
    slots = -(-song.length // grid)
    slots = max(2 * beats, -(-slots // (2 * beats)) * 2 * beats)
    values = render(song, lanes, grid, slots, transpose, report)
    cue = build_cue(values, beats, ticks, report)
    if not any(v > 0 for i in cue["order"] for row in cue["bars"][i].values() for v in row):
        raise ValueError("no notes left after mapping; choose channels with --channels")
    report["bars"] = dict(distinct=len(cue["bars"]), order=len(cue["order"]))
    return cue, report


def score_patch(cue, project_score=None, target=None):
    """Full score, or a patch that replaces one cue of an existing score."""
    if project_score is not None and target:
        part = cue if target != "clear" else jingle(cue)
        return {"score": {target: part}}
    full = dict(version=1, levels=list(project_score["levels"]) if project_score else DEFAULT_LEVELS)
    for name in CUES:
        full[name] = jingle(cue) if name == "clear" else cue
    return {"score": full}


def check(score):
    validate(score, SCHEMA["properties"]["score"], "$.score")
    check_score(score)
    music_bank(score)


def cue_name(value):
    if value is None:
        return None
    if str(value).isdigit():
        n = int(value)
        if not 1 <= n <= len(CUES):
            raise ValueError(f"--cue: use 1..{len(CUES)} or one of {', '.join(CUES)}")
        return CUES[n - 1]
    if value not in CUES:
        raise ValueError(f"--cue: use 1..{len(CUES)} or one of {', '.join(CUES)}")
    return value


def run(path, project_game=None, cue=None, channels=None, tempo_scale=1.0,
        beats=None, transpose=0, rows_per_eighth=2):
    song = parse(path, rows_per_eighth)
    target = cue_name(cue)
    imported, report = import_song(song, channels, tempo_scale, beats, transpose)
    existing = project_game.get("score") if project_game else None
    patch = score_patch(imported, existing, target)
    final = merge(existing, patch["score"]) if existing else patch["score"]
    check(final)
    report["cue"] = target or "all"
    report["patch"] = "cue" if existing and target else "full score"
    return patch, final, report
