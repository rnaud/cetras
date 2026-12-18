"""Unit and Luna emulator tests for the Contra III / Metal Slug scene_rungun engine and Iron Front showcase."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import contract
import play
import scene_rungun
import starters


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


class RungunUnit(unittest.TestCase):
    def test_schema_and_declarations(self):
        game, _ = starters.build_preset(ROOT, "rungun", "IRON FRONT")
        contract.check_game(game)
        self.assertTrue(scene_rungun.has_rungun(game))
        desc = scene_rungun.describe(game)
        self.assertEqual(desc["stage_label"], "STAGE")
        self.assertEqual(len(desc["stages"]), 2)
        self.assertTrue(desc["saves"])
        decls = "\n".join(scene_rungun.declarations(game))
        self.assertIn("#define HAS_SCENE_RUNGUN 1", decls)
        self.assertIn("#define HAS_ARCADE_SFX 1", decls)
        self.assertIn("#define RG_STAGES 2", decls)

        bad = json.loads(json.dumps(game))
        bad["scene"]["rungun"]["stages"][0]["spawns"][0]["kind"] = "dragon"
        with self.assertRaises(ValueError):
            contract.check_game(bad)

    def test_starter_sprite_pack_integrity(self):
        pack_path = ROOT / "templates/scene/art/rungun_starter.json"
        self.assertTrue(pack_path.is_file())
        pack = json.loads(pack_path.read_text())
        self.assertEqual(pack.get("license"), "MIT")
        for pal in ("p1", "p2", "weapon", "enemy0", "enemy1", "fx"):
            self.assertIn(pal, pack["palettes"])
            self.assertEqual(len(pack["palettes"][pal]), 15)
        expected = {
            "hero0": (32, 32), "hero1": (32, 32), "hero2": (32, 32), "slash": (32, 32),
            "exp0": (32, 32), "exp1": (32, 32), "exp2": (32, 32),
            "trooper": (32, 32), "grenadier": (32, 32), "sniper": (32, 32), "tankette": (32, 32),
            "crate": (32, 32), "pickup": (32, 32),
            "boss1": (64, 64), "boss2": (64, 64), "boss3": (64, 64),
            "shot16": (8, 16), "twin16": (8, 16), "orb16": (16, 16), "orb8": (8, 8), "spread8": (8, 8),
        }
        for name, dims in expected.items():
            rows = pack["sprites"][name]
            self.assertEqual((len(rows), len(rows[0])), dims, name)


class RungunROM(unittest.TestCase):
    def test_aim_lock_variable_jump_sram_and_iron_front(self):
        (ROOT / ".cache").mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT / ".cache") as tmp:
            root = Path(tmp)
            proj = root / "rg_test"
            rc, out = run_cli("new", str(proj), "--template", "rungun", "--title", "IRON FRONT")
            self.assertEqual(rc, 0, out)
            rc, built = run_cli("build", "--project", str(proj))
            self.assertEqual(rc, 0, built)
            rom = Path(built["rom"])

            # 1. Verify Contra III L-button aim-lock freezes horizontal x1 while aiming right + firing
            lock_case = {
                "frames": 66,
                "p1": [
                    {"frame": 40, "buttons": ["start"]},
                    {"frame": 42, "buttons": ["l", "right", "up", "y"]},
                    {"frame": 58, "buttons": []},
                ],
                "p2": [],
                "checks": [
                    {"frame": 58, "state": {"x1": 56}},
                ],
            }
            rep_lock = play.replay(rom, lock_case)
            self.assertEqual(rep_lock["failures"], [], rep_lock)
            self.assertGreater(rep_lock["last"]["shots_fired"], 0)

            # 2. Verify variable-height jump: short tap B stays visibly lower (larger y1) than full-hold B
            short_hop = {
                "frames": 56,
                "p1": [
                    {"frame": 40, "buttons": ["start"]},
                    {"frame": 42, "buttons": ["b"]},
                    {"frame": 44, "buttons": []},
                ],
                "p2": [],
                "checks": [],
            }
            full_jump = {
                "frames": 56,
                "p1": [
                    {"frame": 40, "buttons": ["start"]},
                    {"frame": 42, "buttons": ["b"]},
                    {"frame": 55, "buttons": []},
                ],
                "p2": [],
                "checks": [],
            }
            r_short = play.replay(rom, short_hop)
            r_full = play.replay(rom, full_jump)
            self.assertGreater(r_short["last"]["y1"], r_full["last"]["y1"], (r_short["last"], r_full["last"]))

        # 3. Verify flagship 3-stage Iron Front solo & co-op playthroughs pass with 0 skipped updates
        rc, res = run_cli("test", "--project", "games/iron-front")
        self.assertEqual(rc, 0, res)
        self.assertTrue(res["ok"], res)
        for name in ("solo", "coop"):
            sc = res["scenarios"][name]
            self.assertEqual(sc["skipped"], 0, sc)
            self.assertEqual(sc["failures"], [], sc)
            self.assertGreater(sc["peak_pcm"], 0)


if __name__ == "__main__":
    unittest.main()
