"""preview and art-bible on kit games, and the behaviour they keep elsewhere."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import art_bible
import review


def run_cli(*args):
    proc = subprocess.run([str(ROOT / "cetras"), *args], cwd=ROOT, capture_output=True, text=True)
    data = json.loads(proc.stdout) if proc.stdout.strip().startswith("{") else {"raw": proc.stdout, "stderr": proc.stderr}
    return proc.returncode, data


def oam(objects):
    """544-byte OAM with (x, y, large) objects; the rest parked off-screen at y=240."""
    raw = bytearray(544)
    for i in range(128):
        raw[i * 4 + 1] = 240
    for i, (x, y, large) in enumerate(objects):
        raw[i * 4], raw[i * 4 + 1] = x, y
        if large:
            raw[512 + i // 4] |= 2 << (2 * (i % 4))
    return {"frame": 1, "peeks": [{"bytes_hex": ""}, {"bytes_hex": raw.hex()}]}


class SpriteSizes(unittest.TestCase):
    def test_obsel_size_pairs(self):
        self.assertEqual(review.obj_sizes(1 << 5), (8, 32))
        self.assertEqual(review.obj_sizes(3 << 5), (16, 32))
        self.assertEqual(review.obj_sizes(5 << 5 | 3), (32, 64))
        self.assertIsNone(review.obj_sizes(6 << 5))

    def test_peaks_use_the_selected_sizes(self):
        hit = oam([(16, 100, False), (40, 100, False), (80, 100, True)])
        small = review.peak_sprites([hit], sizes=(16, 32))
        self.assertEqual(small["objects"]["peak"], 3)
        self.assertEqual(small["slivers"]["peak"], 2 + 2 + 4)
        default = review.peak_sprites([hit])
        self.assertEqual(default["slivers"]["peak"], 1 + 1 + 4)


class KitArtBible(unittest.TestCase):
    def test_kit_game_init_accept_verify(self):
        with tempfile.TemporaryDirectory(dir=ROOT / ".cache") as tmp:
            proj = Path(tmp) / "cobalt-dash"
            shutil.copytree(ROOT / "games/cobalt-dash", proj)
            init = art_bible.init_bible(proj)
            self.assertTrue(init["ok"], init)
            self.assertTrue(init["build"]["ok"])
            self.assertGreater(init["kinds"]["illustration"], 0)
            bible = json.loads((proj / "art-bible.json").read_text())
            self.assertEqual(bible["assets"]["sprites_nb3"]["kind"], "illustration")
            self.assertEqual(bible["assets"]["hall"]["kind"], "indexed")
            self.assertTrue(art_bible.accept_asset(proj, "all")["ok"])
            self.assertTrue(art_bible.verify_bible(proj)["ok"])

            # An edited illustration is drift, like any other accepted asset.
            with Image.open(proj / "art/sprites_nb3.png") as im:
                im.convert("RGB").transpose(Image.FLIP_LEFT_RIGHT).save(proj / "art/sprites_nb3.png")
            drift = art_bible.verify_bible(proj)
            self.assertFalse(drift["ok"])
            self.assertTrue(any(f.startswith("sprites_nb3: SHA-256 drift") for f in drift["failures"]))

    def test_unread_high_colour_png_is_a_pinned_source(self):
        with tempfile.TemporaryDirectory(dir=ROOT / ".cache") as tmp:
            proj = Path(tmp) / "cobalt-dash"
            shutil.copytree(ROOT / "games/cobalt-dash", proj)
            noisy = Image.new("RGB", (20, 20))
            for i in range(400):
                noisy.putpixel((i % 20, i // 20), (i % 256, (i * 7) % 256, (i * 13) % 256))
            noisy.save(proj / "art/concept.png")
            art_bible.init_bible(proj)
            info = art_bible.accept_asset(proj, "concept")["inspection"]
            self.assertEqual(info["kind"], "source")
            self.assertFalse(info["ships"])

    def test_pixels_sheets_and_existing_bibles_stay_strict(self):
        # Sunken Crown's tracked bible predates asset kinds; it still verifies.
        self.assertTrue(art_bible.verify_bible(ROOT / "games/sunken-crown")["ok"])
        with tempfile.TemporaryDirectory(dir=ROOT / ".cache") as tmp:
            proj = Path(tmp) / "cobalt-dash"
            shutil.copytree(ROOT / "games/cobalt-dash", proj)
            sheet = json.loads((proj / "art/hall.pixels.json").read_text())
            sheet["palette"] = sheet["palette"] + ["%06x" % (0x101010 * i) for i in range(1, 8)]
            (proj / "art/hall.pixels.json").write_text(json.dumps(sheet))
            with self.assertRaisesRegex(ValueError, "hall.pixels.json.palette"):
                art_bible.init_bible(proj)


class KitPreview(unittest.TestCase):
    def short_case(self, tmp):
        case = json.loads((ROOT / "games/cobalt-dash/replays/dash.json").read_text())
        frames = 160
        short = dict(frames=frames, checks=[{"frame": 150, "state": {"clear": 0}}],
                     p1=[e for e in case["p1"] if e["frame"] < frames],
                     p2=[e for e in case.get("p2", []) if e["frame"] < frames])
        path = Path(tmp) / "short.json"
        path.write_text(json.dumps(short))
        return path

    def test_diagnose_on_a_kit_game(self):
        with tempfile.TemporaryDirectory(dir=ROOT / ".cache") as tmp:
            rc, out = run_cli("diagnose", str(self.short_case(tmp)), "--project", "games/cobalt-dash")
        self.assertEqual(rc, 0, out)
        self.assertTrue(out["ok"], out)
        self.assertEqual(out["obj_sizes"], [16, 32])
        self.assertIn("possible_overflow", out["sprites"]["objects"])

    @unittest.skipUnless(review.encoder(), "preview needs FFmpeg (tools/setup --video)")
    def test_preview_stills_on_a_kit_game(self):
        with tempfile.TemporaryDirectory(dir=ROOT / ".cache") as tmp:
            rc, out = run_cli("preview", str(self.short_case(tmp)), "--project", "games/cobalt-dash",
                              "--stills", "100")
        self.assertEqual(rc, 0, out)
        self.assertTrue(out["ok"], out)
        self.assertEqual(out["obj_sizes"], [16, 32])
        self.assertTrue(all(Path(p).is_file() for p in out["stills"]), out)

if __name__ == "__main__":
    unittest.main()
