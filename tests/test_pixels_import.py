"""Indexed PNGs from ordinary pixel editors convert to exact pixels.json sheets."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import pixels


def sheet_png(path, mode):
    """Two 16x16 frames of a 3-colour sprite (plus an empty third cell)."""
    idx = np.zeros((16, 48), dtype=np.uint8)
    idx[2:14, 3:13] = 1
    idx[4:8, 5:11] = 2
    idx[10, 2:14] = 3
    idx[1:15, 18:30] = 2
    colours = [(0, 0, 0), (200, 40, 30), (250, 220, 90), (20, 30, 60)]
    if mode == "P":
        im = Image.frombytes("P", (idx.shape[1], idx.shape[0]), idx.tobytes())
        im.putpalette([c for rgb in colours for c in rgb])
        im.info["transparency"] = 0
    else:
        rgba = np.zeros((16, 48, 4), dtype=np.uint8)
        for i, rgb in enumerate(colours[1:], 1):
            rgba[idx == i] = list(rgb) + [255]
        im = Image.fromarray(rgba)
    im.save(path, transparency=0) if mode == "P" else im.save(path)
    return idx, colours


class ImportPixels(unittest.TestCase):
    def check_round_trip(self, mode):
        with tempfile.TemporaryDirectory() as t:
            png = Path(t) / "hero.png"
            idx, colours = sheet_png(png, mode)
            out = Path(t) / "hero.pixels.json"
            proc = subprocess.run([str(ROOT / "cetras"), "import-pixels", str(png), "--out", str(out),
                                   "--frame", "16x16", "--names", "idle", "jump"],
                                  capture_output=True, text=True)
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertEqual(json.loads(proc.stdout)["frames"], ["idle", "jump"])
            sheet = pixels.Sheet(out)
            for name, x in (("idle", 0), ("jump", 16)):
                got = np.asarray(sheet.rgba(name))
                want = idx[:, x : x + 16]
                self.assertTrue(np.array_equal(got[:, :, 3] > 0, want > 0))
                for i, rgb in enumerate(colours[1:], 1):
                    self.assertTrue((got[want == i][:, :3] == rgb).all())
            if mode == "P":  # the artist's palette order is kept
                self.assertEqual(sheet.palette[:3], ["c8281e", "fadc5a", "141e3c"])

    def test_indexed_png_round_trips_exactly(self):
        self.check_round_trip("P")

    def test_rgba_png_with_few_colours_round_trips_exactly(self):
        self.check_round_trip("RGBA")

    def test_too_many_colours_is_rejected(self):
        with tempfile.TemporaryDirectory() as t:
            png = Path(t) / "busy.png"
            rgba = np.zeros((8, 32, 4), dtype=np.uint8)
            for i in range(20):
                rgba[0, i] = [i * 10, 0, 0, 255]
            Image.fromarray(rgba).save(png)
            with self.assertRaisesRegex(ValueError, "more than 15"):
                pixels.from_png(png)

    def test_names_never_shift_past_an_empty_cell(self):
        with tempfile.TemporaryDirectory() as t:
            png = Path(t) / "gap.png"
            idx, colours = sheet_png(png, "P")
            pixels.from_png(png, 16, 16, names=["idle", "jump"])  # the empty cell comes last
            flipped = Path(t) / "flipped.png"
            Image.open(png).transpose(Image.Transpose.FLIP_LEFT_RIGHT).save(flipped, transparency=0)
            with self.assertRaisesRegex(ValueError, "column 0, row 0 is empty, so --names would shift from 'idle'"):
                pixels.from_png(flipped, 16, 16, names=["idle", "jump"])
            with self.assertRaisesRegex(ValueError, "3 names for 2 drawn frames; fall name nothing"):
                pixels.from_png(png, 16, 16, names=["idle", "jump", "fall"])

    def test_force_overwrites(self):
        with tempfile.TemporaryDirectory() as t:
            png = Path(t) / "hero.png"
            sheet_png(png, "P")
            out = Path(t) / "hero.pixels.json"
            out.write_text("{}")
            args = [str(ROOT / "cetras"), "import-pixels", str(png), "--out", str(out), "--frame", "16x16"]
            proc = subprocess.run(args, capture_output=True, text=True)
            self.assertNotEqual(proc.returncode, 0)
            self.assertIn("--force", proc.stdout + proc.stderr)
            proc = subprocess.run(args + ["--force"], capture_output=True, text=True)
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertEqual(len(json.loads(out.read_text())["frames"]), 2)


if __name__ == "__main__":
    unittest.main()
