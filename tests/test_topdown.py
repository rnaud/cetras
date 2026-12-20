"""Top-down Zelda-style runtime (scene_topdown), topdown starter, and Sunstone Keep showcase tests."""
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
import scene_topdown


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


class TopdownTests(unittest.TestCase):
    def test_sunstone_keep_build_export_and_full_5_room_quest(self):
        proc = subprocess.run(
            [str(ROOT / "tools/build-examples"), "sunstone-keep"],
            cwd=ROOT,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        ex = json.loads(proc.stdout)
        self.assertEqual(proc.returncode, 0, ex)
        self.assertTrue(ex["ok"], ex)
        self.assertTrue((ROOT / "roms/Sunstone-Keep.sfc").is_file())

        rc, test_out = run_cli("test", "--project", "games/sunstone-keep")
        self.assertEqual(rc, 0, test_out)
        self.assertTrue(test_out["ok"], test_out)

        rom = Path(ex["examples"]["sunstone-keep"]["rom"])
        quest = json.loads((ROOT / "games/sunstone-keep/replays/quest.json").read_text())
        strict_res = play.strict(rom, quest)
        self.assertTrue(strict_res["ok"], strict_res)

    def test_topdown_starter_template_builds_and_clears(self):
        (ROOT / ".cache").mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT / ".cache") as tmp:
            proj = Path(tmp) / "vault_quest"
            rc, out = run_cli("new", str(proj), "--template", "topdown", "--title", "VAULT QUEST")
            self.assertEqual(rc, 0, out)
            rc, test_out = run_cli("test", "--project", str(proj))
            self.assertEqual(rc, 0, test_out)
            self.assertTrue(test_out["ok"], test_out)

    def test_new_enemy_kind_is_data_only(self):
        # A turret that stands still and, after an 8-update wind-up, fires
        # arrows on both diagonals every 28 updates: game.json alone, no kit
        # or core C changes.
        turret = {
            "name": "turret", "like": "archer", "hp": 4, "sprite": {"tile": 40, "pal": 2},
            "states": [{"name": "watch", "fire": {"cooldown": 20, "wind": 8, "shots": [
                {"shot": "arrow", "vx": 2, "vy": 2, "mirror": "none"},
                {"shot": "arrow", "vx": 2, "vy": -2, "mirror": "none"},
                {"shot": "arrow", "vx": -2, "vy": 2, "mirror": "none"},
                {"shot": "arrow", "vx": -2, "vy": -2, "mirror": "none"}]}}],
        }
        (ROOT / ".cache").mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT / ".cache") as tmp:
            proj = Path(tmp) / "turret"
            rc, out = run_cli("new", str(proj), "--template", "topdown", "--title", "TURRET TEST")
            self.assertEqual(rc, 0, out)
            game = json.loads((proj / "game.json").read_text())
            spec = game["scene"]["topdown"]
            spec["kinds"] = [turret]
            spec["rooms"][spec.get("start_room", 0)]["enemies"] = [{"x": 200, "y": 100, "kind": "turret"}]
            (proj / "game.json").write_text(json.dumps(game, indent=2))
            contract.check_game(game)

            rc, built = run_cli("build", "--project", str(proj))
            self.assertEqual(rc, 0, built)
            trace = play.entity_trace(Path(built["rom"]), 260, [
                ("ct_ent_live", 1), ("ct_ent_kind", 1), ("ct_ent_x", 1), ("ct_ent_y", 1), ("ct_ent_hp", 1),
                ("ct_ent_wind", 1), ("ct_shot_live", 8), ("ct_shot_vx", 8), ("ct_shot_vy", 8)], start=40)

        live = {f: t for f, t in trace.items() if t["ct_ent_live"][0]}
        self.assertGreater(len(live), 150)
        self.assertEqual({t["ct_ent_kind"][0] for t in live.values()}, {6})  # first kind after the built-ins
        self.assertEqual({(t["ct_ent_x"][0], t["ct_ent_y"][0]) for t in live.values()}, {(200, 100)})
        self.assertEqual({t["ct_ent_hp"][0] for t in live.values()}, {4})
        frames = sorted(live)
        counts = [sum(1 for on in trace[f]["ct_shot_live"] if on) for f in frames]
        volleys = [f for f, a, b in zip(frames[1:], counts, counts[1:]) if b >= a + 4]
        self.assertGreaterEqual(len(volleys), 3, counts)
        self.assertEqual({b - a for a, b in zip(volleys, volleys[1:])}, {28}, volleys)
        # Each volley follows a wind-up counting 8..1 and the turret holds still.
        winds = [trace[f]["ct_ent_wind"][0] for f in range(volleys[1] - 8, volleys[1] + 1)]
        self.assertEqual(winds, [8, 7, 6, 5, 4, 3, 2, 1, 0], winds)
        first = trace[volleys[0]]
        shots = sorted((vx, vy) for on, vx, vy in zip(first["ct_shot_live"], first["ct_shot_vx"], first["ct_shot_vy"]) if on)
        self.assertEqual(shots, [(-2, -2), (-2, 2), (2, -2), (2, 2)])


if __name__ == "__main__":
    unittest.main()
