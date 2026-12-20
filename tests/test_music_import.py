"""import-music: MIDI, MOD and XM files written byte by byte in the test."""
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import music_import
import score
from contract import CUES, check_game, merge


def run_cli(*args):
    proc = subprocess.run([str(ROOT / "cetras"), *map(str, args)], cwd=ROOT,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    data = json.loads(proc.stdout) if proc.stdout.strip().startswith("{") else {
        "raw": proc.stdout, "stderr": proc.stderr}
    return proc.returncode, data


# ------------------------------------------------------------------ writers

def vlq(n):
    out = [n & 0x7F]
    n >>= 7
    while n:
        out.append(0x80 | (n & 0x7F))
        n >>= 7
    return bytes(reversed(out))


def track(events):
    """events: (absolute tick, raw bytes); returns an MTrk chunk."""
    body, now = b"", 0
    for tick, raw in sorted(events, key=lambda e: e[0]):
        body += vlq(tick - now) + raw
        now = tick
    body += b"\x00\xff\x2f\x00"
    return b"MTrk" + struct.pack(">I", len(body)) + body


def notes(channel, items):
    out = []
    for start, end, pitch in items:
        out.append((start, bytes([0x90 | channel, pitch, 100])))
        out.append((end, bytes([0x80 | channel, pitch, 0])))
    return out


def midi(tracks, fmt=1, division=480):
    return b"MThd" + struct.pack(">IHHH", 6, fmt, len(tracks), division) + b"".join(tracks)


def mod(rows, samples, speed_rows=None):
    """rows: {(row, channel): (sample, period, effect, param)} for one pattern."""
    head = b"TEST SONG".ljust(20, b"\0")
    data = b""
    for n in range(31):
        name, words, loop = samples.get(n + 1, ("", 0, 0))
        head += name.encode().ljust(22, b"\0") + struct.pack(">HbBHH", words, 0, 64, 0, loop or 1)
        data += bytes(words * 2)
    head += bytes([1, 127]) + bytes(128) + b"M.K."
    pattern = bytearray(64 * 4 * 4)
    for (row, channel), (sample, period, effect, param) in rows.items():
        at = (row * 4 + channel - 1) * 4
        pattern[at:at + 4] = bytes([(sample & 0xF0) | (period >> 8), period & 0xFF,
                                    ((sample & 0x0F) << 4) | effect, param])
    return head + bytes(pattern) + data


def xm(cells, instruments, rows=32, channels=4, speed=3, bpm=125):
    """cells: {(row, channel): (note, instrument, volume, effect, param)}."""
    head = b"Extended Module: " + b"TEST".ljust(20, b"\0") + b"\x1a" + b"cetras-test".ljust(20, b"\0")
    head += struct.pack("<HI", 0x0104, 276)
    head += struct.pack("<8H", 1, 0, channels, 1, len(instruments), 1, speed, bpm)
    head += bytes(256)
    packed = b""
    for row in range(rows):
        for channel in range(1, channels + 1):
            note, inst, vol, eff, par = cells.get((row, channel), (0, 0, 0, 0, 0))
            if not any((note, inst, vol, eff, par)):
                packed += b"\x80"
            else:
                packed += bytes([note, inst, vol, eff, par])
    head += struct.pack("<IBHH", 9, 0, rows, len(packed)) + packed
    for name, relative, length, loops in instruments:
        body = name.encode().ljust(22, b"\0") + b"\0" + struct.pack("<HI", 1, 40) + bytes(96)
        body = struct.pack("<I", 4 + len(body) + 114) + body + bytes(114)   # 243-byte header
        sample = struct.pack("<IIIBbBBbB", length, 0, length if loops else 0, 64, 0,
                             1 if loops else 0, 128, relative, 0) + name.encode().ljust(22, b"\0")
        head += body + sample + bytes(length)
    return head


# -------------------------------------------------------------------- files

def song_midi():
    meta = [(0, b"\xff\x51\x03" + (500000).to_bytes(3, "big")), (0, b"\xff\x58\x04\x04\x02\x18\x08"),
            (960, b"\xff\x51\x03" + (400000).to_bytes(3, "big"))]
    lead, bass, drums = [], [], []
    for bar in (0, 1920):
        # 730 is 10 ticks late: it lands on the fourth eighth (720).
        lead += [(bar, bar + 480, 72), (bar + 480, bar + 720, 76),
                 (bar + 730, bar + 960, 79), (bar + 960, bar + 1920, 100)]
        bass += [(bar, bar + 960, 48), (bar + 960, bar + 1440, 24)]
        drums += [(bar + t, bar + t + 60, k) for t, k in
                  ((0, 36), (240, 42), (480, 38), (720, 42), (960, 36), (960, 42))]
    return midi([
        track(meta),
        track(notes(0, lead) + [(10, b"\xe0\x00\x50")]),
        track(notes(1, bass)),
        track(notes(9, drums)),
        track(notes(2, [(0, 1920, 60)])),
    ])


def song_mod():
    rows = {
        (0, 1): (1, 428, 0x0F, 150), (4, 1): (1, 339, 4, 0x44), (8, 1): (1, 285, 0, 0),
        (12, 1): (1, 214, 0, 0), (16, 1): (0, 0, 0x0C, 0),
        (0, 2): (4, 856, 0, 0), (8, 2): (4, 570, 0, 0), (16, 2): (4, 856, 0, 0), (24, 2): (4, 570, 0, 0),
        (31, 2): (0, 0, 0x0D, 0),
    }
    for row in (0, 8, 16, 24):
        rows[(row, 3)] = (2, 428, 0, 0)
        rows[(row + 4, 4)] = (3, 428, 0, 0)
    samples = {1: ("lead", 100, 50), 2: ("kick", 400, 0), 3: ("snare", 400, 0), 4: ("bass", 100, 50)}
    return mod(rows, samples)


def song_xm():
    cells = {
        (0, 1): (49, 1, 0, 0, 0), (2, 1): (50, 0, 0, 0, 0), (4, 1): (53, 0, 0, 0, 0),
        (8, 1): (61, 0, 0, 0, 0), (12, 1): (97, 0, 0, 0, 0),
        (0, 2): (49, 2, 0, 0x11, 0x10), (16, 2): (49, 0, 0, 0, 0),
        (0, 4): (73, 1, 0x30, 0, 0),
    }
    for row in (0, 8, 16, 24):
        cells[(row, 3)] = (49, 3, 0, 0, 0)
    instruments = [("lead", 0, 32, True), ("bass", -12, 32, True), ("hihat", 0, 16, False)]
    return xm(cells, instruments)


def write(folder, name, data):
    path = Path(folder) / name
    path.write_bytes(data)
    return path


def lane(cue, name):
    return [v for index in cue["order"] for v in cue["bars"][index][name]]


class MusicImportTests(unittest.TestCase):
    def test_midi_type1_maps_lead_bass_and_drums(self):
        with tempfile.TemporaryDirectory() as tmp:
            patch, final, report = music_import.run(write(tmp, "a.mid", song_midi()))
        cue = patch["score"]["street"]
        self.assertEqual((cue["beats"], cue["ticks"]), (4, 15))   # 120 bpm: 0.25 s eighths
        self.assertEqual(cue["order"], [0, 0])                     # two identical bars share one
        bar = cue["bars"][0]
        self.assertEqual(bar["reed"], [72, -1, 76, 79, 88, -1, -1, -1])   # 100 folds to 88
        self.assertEqual(bar["bass"], [48, -1, -1, -1, 36, -1, 0, 0])     # 24 folds to 36
        self.assertEqual(bar["brush"], [1, 3, 2, 3, 1, 0, 0, 0])          # kick beats hat
        self.assertEqual(report["dropped_channels"], ["MIDI channel 3"])
        self.assertEqual(report["lanes"]["reed"]["pitch_folded"], 2)
        self.assertEqual(report["lanes"]["bass"]["source_range"], [24, 24])
        self.assertEqual(report["lanes"]["brush"]["dropped"], 2)
        self.assertAlmostEqual(report["timing"]["max_offset_ms"], 10.4, places=1)
        self.assertEqual(report["timing"]["ignored_tempo_changes"], [150.0])
        self.assertEqual(report["effects_dropped"], {"pitch bend": 1})
        self.assertEqual(final["levels"], music_import.DEFAULT_LEVELS)
        self.assertEqual(final["clear"]["order"], [0, 0])
        for name in CUES:
            self.assertIn(name, final)
        score.music_bank(final)

    def test_midi_type0_chords_split_into_reed_and_bass(self):
        events = [(0, b"\xff\x58\x04\x03\x02\x18\x08")]
        events += notes(0, [(0, 480, 48), (0, 480, 64), (0, 480, 67),
                            (480, 960, 69), (960, 1440, 43), (960, 1440, 71)])
        with tempfile.TemporaryDirectory() as tmp:
            patch, _, report = music_import.run(write(tmp, "b.mid", midi([track(events)], fmt=0)))
        cue = patch["score"]["street"]
        self.assertEqual(cue["beats"], 3)                           # 3/4 time
        self.assertEqual(cue["bars"][0]["reed"], [67, -1, 69, -1, 71, -1])
        self.assertEqual(cue["bars"][0]["bass"], [48, -1, 0, 0, 43, -1])
        self.assertEqual(cue["bars"][0]["brush"], [0] * 6)
        self.assertEqual(report["lanes"]["reed"]["channels"], ["MIDI channel 1"])

    def test_mod_reads_periods_speed_and_breaks(self):
        with tempfile.TemporaryDirectory() as tmp:
            patch, final, report = music_import.run(write(tmp, "c.mod", song_mod()))
        cue = patch["score"]["street"]
        self.assertEqual(cue["ticks"], 12)                          # F96: 150 bpm, 0.2 s eighths
        self.assertEqual(lane(cue, "reed"), [60, -1, 64, -1, 67, -1, 72, -1] + [0] * 8)
        self.assertEqual(lane(cue, "bass"), [48, -1, -1, -1, 55, -1, -1, -1] * 2)
        self.assertEqual(lane(cue, "brush"), [1, 0, 2, 0] * 4)
        self.assertEqual(cue["order"], [0, 1])
        self.assertEqual(report["effects_dropped"], {"vibrato": 1, "volume 0 as key off": 1})
        self.assertEqual(report["brush_map"], {"instrument 2 kick": 1, "instrument 3 snare": 2})
        self.assertIn("lead", report["instruments_ignored"])
        score.music_bank(final)

    def test_xm_coarsens_fast_rows_and_reports_drops(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = write(tmp, "d.xm", song_xm())
            patch, final, report = music_import.run(path)
            override, _, _ = music_import.run(path, channels="4,2,-")
        cue = patch["score"]["street"]
        # Speed 3 at 125 bpm makes 7-tick eighths; a quarter of the source becomes one eighth.
        self.assertEqual(cue["ticks"], 14)
        self.assertEqual(report["timing"]["grid"], "source quarter per CETRAS eighth")
        self.assertEqual(lane(cue, "reed"), [60, 64, 72, 0, 0, 0, 0, 0])
        self.assertEqual(lane(cue, "bass"), [48, -1, -1, -1, 48, -1, -1, -1])
        self.assertEqual(lane(cue, "brush"), [3, 0, 3, 0, 3, 0, 3, 0])
        self.assertEqual(report["lanes"]["reed"]["dropped"], 1)       # row 2 collides with row 4
        self.assertEqual(report["timing"]["max_offset_ms"], 120.0)
        self.assertEqual(report["dropped_channels"], ["XM channel 4"])
        self.assertEqual(report["effects_dropped"],
                         {"effect H": 1, "volume column (set volume)": 1})
        self.assertEqual(lane(override["score"]["street"], "reed"), [84, -1, -1, -1, -1, -1, -1, -1])
        self.assertEqual(lane(override["score"]["street"], "brush"), [0] * 8)
        score.music_bank(final)

    def test_cue_patch_validates_against_a_project(self):
        game = json.loads((ROOT / "games/sunken-crown/game.json").read_text())
        with tempfile.TemporaryDirectory() as tmp:
            patch, final, report = music_import.run(write(tmp, "e.mod", song_mod()), game, cue="4")
        self.assertEqual(list(patch["score"]), ["boss"])
        self.assertEqual(report["patch"], "cue")
        merged = merge(game, patch)
        check_game(merged)
        self.assertEqual(merged["score"]["street"], game["score"]["street"])
        self.assertEqual(merged["score"]["boss"]["ticks"], 12)
        described = score.describe(merged["score"])
        self.assertTrue(described)

    def test_scene_starter_plays_imported_score(self):
        with tempfile.TemporaryDirectory() as tmp:
            proj = Path(tmp) / "tune"
            rc, out = run_cli("new", proj, "--template", "scene", "--title", "TUNE")
            self.assertEqual(rc, 0, out)
            song = write(tmp, "song.xm", song_xm())
            rc, out = run_cli("import-music", song, "--out", Path(tmp) / "score.json", "--project", proj)
            self.assertEqual(rc, 0, out)
            self.assertTrue(out["ok"], out)
            self.assertEqual(out["report"]["patch"], "full score")
            rc, shown = run_cli("show", "--project", proj)
            rc, out = run_cli("apply", "--project", proj, "--patch", Path(tmp) / "score.json",
                              "--expect", shown["revision"])
            self.assertEqual(rc, 0, out)
            rc, out = run_cli("test", "--project", proj)
            self.assertEqual(rc, 0, out)
            self.assertTrue(out["ok"], out)
            self.assertTrue(out["scenarios"])
            for name, result in out["scenarios"].items():
                self.assertEqual(result["last"]["audio_faults"], 0, (name, result["last"]))
            self.assertTrue(any(r["last"].get("score_cue") for r in out["scenarios"].values()), out)

    def test_cli_refuses_to_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            song = write(tmp, "a.mid", song_midi())
            target = Path(tmp) / "score.json"
            target.write_text("{}")
            rc, out = run_cli("import-music", song, "--out", target)
            self.assertNotEqual(rc, 0)


if __name__ == "__main__":
    unittest.main()
