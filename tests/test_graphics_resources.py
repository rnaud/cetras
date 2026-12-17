"""Milestone 0.8 · Graphics effects, persistent art bible, and unified hardware resource planning."""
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
import art_bible
import contract
import resources_snes
import scene_fx


def run_cli(*args):
    proc = subprocess.run(
        [str(ROOT / "cetras"), *args],
        cwd=ROOT,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    data = json.loads(proc.stdout) if proc.stdout.strip().startswith("{") else {"raw": proc.stdout, "stderr": proc.stderr}
    return proc.returncode, data


class GraphicsAndResourcesUnit(unittest.TestCase):
    def test_scene_fx_declarations_and_clips(self):
        game = json.loads((ROOT / "templates/scene/game.json").read_text())
        game["scene"]["graphics"] = {
            "parallax": {"sky_shift": 2},
            "water": {"line": 120, "cyan": 14, "mode": "add", "shimmer": True},
            "particles": {"kind": "bubbles", "count": 4, "speed_x": 0, "speed_y": -1, "palette": 4},
            "transition": {"fade_ticks": 10},
            "attachments": [{"id": "lamp", "owner": "p1", "dx": 10, "dy": -24, "tile_offset": 1, "palette": 4}],
            "clips": [{"id": "swim", "frames": ["run0", "run1", "run2"], "ticks": 6}],
        }
        contract.check_game(game)
        info = scene_fx.describe(game)
        self.assertEqual(info["water"]["hdma"]["channel"], 5)
        self.assertEqual(info["particles"]["oam_slots"], [33, 34, 35, 36])
        self.assertEqual(info["attachments"][0]["oam_slot"], 39)
        self.assertEqual(info["clips"][0]["duration"], 18)
        decls = "\n".join(scene_fx.declarations(game))
        for token in (
            "#define HAS_SCENE_FX 1",
            "#define SCENE_SKY_SHIFT 2",
            "#define SCENE_FX_WATER 1",
            "#define SCENE_WATER_LINE 120",
            "#define SCENE_FX_PARTICLES 1",
            "#define SCENE_FX_FADE 1",
            "#define SCENE_FX_ATTACHMENTS 1",
        ):
            self.assertIn(token, decls)

    def test_multipool_overlap_detection_and_repair(self):
        sizes = {"a": 2048, "b": 2048, "pal1": 32, "pal2": 32}
        # 1. VRAM conflict
        vram_layout = {
            "version": 1,
            "vram": [
                {"owner": "a", "word": 0, "align": 1024, "assets": ["a"]},
                {"owner": "b", "word": 0, "align": 1024, "assets": ["b"]},
            ],
        }
        with self.assertRaises(resources_snes.Overlap) as ctx:
            resources_snes.plan(vram_layout, sizes)
        proposals = resources_snes.repair_overlap(vram_layout, sizes, ctx.exception)
        self.assertEqual(len(proposals), 2)
        self.assertEqual(proposals[0]["word"], 1024)

        # 2. CGRAM conflict
        cgram_layout = {
            "version": 1,
            "vram": [{"owner": "a", "word": 0, "assets": ["a"]}],
            "cgram": [
                {"owner": "pal1", "color": 0, "align": 16, "assets": ["pal1"]},
                {"owner": "pal2", "color": 0, "align": 16, "assets": ["pal2"]},
            ],
        }
        with self.assertRaises(resources_snes.Overlap) as ctx:
            resources_snes.plan(cgram_layout, sizes)
        proposals = resources_snes.repair_overlap(cgram_layout, sizes, ctx.exception)
        self.assertEqual(len(proposals), 2)
        self.assertEqual(proposals[0]["color"], 16)

        # 3. OAM conflict
        oam_layout = {
            "version": 1,
            "vram": [{"owner": "a", "word": 0, "assets": ["a"]}],
            "oam": [
                {"owner": "hero", "slot": 0, "slots": 6},
                {"owner": "enemy", "slot": 4, "slots": 4},
            ],
        }
        with self.assertRaises(resources_snes.Overlap) as ctx:
            resources_snes.plan(oam_layout, sizes)
        proposals = resources_snes.repair_overlap(oam_layout, sizes, ctx.exception)
        self.assertTrue(any(p["owner"] == "enemy" and p["slot"] == 6 for p in proposals))

        # 4. DMA/HDMA channel conflict
        ch_layout = {
            "version": 1,
            "vram": [{"owner": "a", "word": 0, "assets": ["a"]}],
            "channels": [
                {"owner": "opensnes", "channel": 0, "mode": "dma"},
                {"owner": "water_hdma", "channel": 0, "mode": "hdma"},
            ],
        }
        with self.assertRaises(resources_snes.Overlap) as ctx:
            resources_snes.plan(ch_layout, sizes)
        proposals = resources_snes.repair_overlap(ch_layout, sizes, ctx.exception)
        self.assertTrue(any(p["owner"] == "water_hdma" and p["channel"] == 1 for p in proposals))

    def test_art_bible_offline_acceptance_and_palette_gate(self):
        (ROOT / ".cache").mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT / ".cache") as tmp:
            p = Path(tmp) / "proj"
            (p / "art").mkdir(parents=True)
            (p / "game.json").write_text(json.dumps({"title": "REEF"}))
            # Valid 4bpp PNG (4 opaque colors, 16x16)
            valid = Image.new("RGBA", (16, 16), (0, 0, 0, 0))
            for x in range(4):
                valid.putpixel((x, 0), (x * 60, 120, 200, 255))
            valid.save(p / "art/hero.png")
            ref = p / "ref.png"
            valid.save(ref)

            # Invalid PNG with 20 opaque colors (> 15 SNES 4bpp limit)
            too_many = Image.new("RGBA", (16, 16), (0, 0, 0, 255))
            for i in range(20):
                too_many.putpixel((i % 16, i // 16), (i * 12, i * 10, 255 - i * 10, 255))
            too_many.save(p / "art/noisy.png")

            # Init should fail on noisy.png (>15 colors)
            with self.assertRaises(ValueError):
                art_bible.init_bible(p)
            (p / "art/noisy.png").unlink()

            init = art_bible.init_bible(p)
            self.assertTrue(init["ok"])
            acc = art_bible.accept_asset(p, "hero", reference=ref)
            self.assertTrue(acc["ok"])
            self.assertEqual(acc["inspection"]["opaque_colors"], 4)
            ver = art_bible.verify_bible(p)
            self.assertTrue(ver["ok"])
            self.assertEqual(ver["accepted"], 1)

            # Mutating the accepted file must be detected by --verify
            valid.putpixel((5, 5), (255, 255, 255, 255))
            valid.save(p / "art/hero.png")
            drift = art_bible.verify_bible(p)
            self.assertFalse(drift["ok"])
            self.assertTrue(any("SHA-256 drift" in f for f in drift["failures"]))


class GraphicsAndResourcesROM(unittest.TestCase):
    def test_water_hdma_particles_fade_attachments_and_conflict_repair_cli(self):
        (ROOT / ".cache").mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT / ".cache") as tmp:
            root = Path(tmp)
            proj = root / "fxscene"
            rc, out = run_cli("new", str(proj), "--template", "scene", "--title", "FX SCENE")
            self.assertEqual(rc, 0, out)

            # Test art-bible CLI offline init/accept/verify on fresh project
            rc, out = run_cli("art-bible", "--project", str(proj), "--init")
            self.assertEqual(rc, 0, out)
            rc, out = run_cli("art-bible", "--project", str(proj), "--accept", "grid")
            self.assertEqual(rc, 0, out)
            rc, out = run_cli("art-bible", "--project", str(proj), "--verify")
            self.assertEqual(rc, 0, out)
            self.assertTrue(out["ok"], out)

            # Apply full Milestone 0.8 graphics effects patch (water HDMA + bubbles + fade + attachment + parallax)
            fx_patch = root / "fx.json"
            fx_patch.write_text(json.dumps({
                "scene": {
                    "graphics": {
                        "parallax": {"sky_shift": 2},
                        "water": {"line": 124, "cyan": 14, "mode": "add", "shimmer": True},
                        "particles": {"kind": "bubbles", "count": 4, "speed_x": 0, "speed_y": -1, "palette": 4},
                        "transition": {"fade_ticks": 8},
                        "attachments": [{"id": "lamp", "owner": "p1", "dx": 10, "dy": -24, "tile_offset": 1, "palette": 4}],
                        "clips": [{"id": "swim", "frames": ["run0", "run1"], "ticks": 6}],
                    }
                }
            }))
            rc, val = run_cli("validate", "--project", str(proj), "--patch", str(fx_patch))
            self.assertEqual(rc, 0, val)
            self.assertEqual(val["graphics"]["water"]["hdma"]["channel"], 5)
            self.assertIn("resources", val)
            self.assertTrue(any(c["owner"] == "scene_water" for c in val["resources"]["channels"]["regions"]))

            # Compile and run real SNES ROM in Luna with screenshot capture
            rc, rep = run_cli(
                "replay", str(proj / "replays/run.json"),
                "--project", str(proj), "--patch", str(fx_patch), "--capture",
            )
            self.assertEqual(rc, 0, rep)
            self.assertTrue(rep["ok"], rep)
            self.assertEqual(rep["skipped"], 0)
            self.assertGreater(rep["peak_pcm"], 0)
            self.assertTrue(Path(rep["screenshot"]).is_file())

            # Test CLI automatic repair proposal on an intentional OAM overlap in Volt Vault!
            vault = root / "vault"
            rc, out = run_cli("new", str(vault), "--template", "native", "--title", "VOLT VAULT")
            self.assertEqual(rc, 0, out)
            bad_oam = root / "bad-oam.json"
            bad_oam.write_text(json.dumps({
                "native": {
                    "layout": {
                        "oam": [
                            {"owner": "pilot", "slot": 0, "slots": 5},
                            {"owner": "goal", "slot": 2, "slots": 1},
                        ]
                    }
                }
            }))
            rc, err = run_cli("validate", "--project", str(vault), "--patch", str(bad_oam))
            self.assertNotEqual(rc, 0)
            self.assertEqual(err["issue"]["code"], "layout.overlap")
            self.assertEqual(err["issue"]["pool"], "oam")
            self.assertTrue(any(p["owner"] == "goal" and p["slot"] == 5 for p in err["issue"]["proposals"]))


if __name__ == "__main__":
    unittest.main()
