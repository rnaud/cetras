"""Kit settings come from game data, and validate names the fields a kit ignores."""
import copy
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from art import compile_art
from contract import check_game
import native


def cli(*args):
    proc = subprocess.run([str(ROOT / "cetras"), *args], cwd=ROOT, capture_output=True, text=True)
    return proc.returncode, json.loads(proc.stdout)


def digest(blobs):
    return {k: hashlib.sha256(bytes(v)).hexdigest() for k, v in blobs.items()
            if isinstance(v, (bytes, bytearray))}


class KitSettings(unittest.TestCase):
    def test_settings_are_in_the_schema(self):
        game = json.loads((ROOT / "games/cobalt-dash/game.json").read_text())
        game["scene"]["platformer"].update(hearts=2, jump=8, run_speed=3,
                                           title_lines=["B JUMP  Y LANTERN", "2 STAGES"])
        check_game(game)
        game["scene"]["platformer"]["hearts"] = 5
        with self.assertRaises(Exception):
            check_game(game)

    def test_title_lines_replace_only_the_title_screen(self):
        game = json.loads((ROOT / "games/cobalt-dash/game.json").read_text())
        art = ROOT / "games/cobalt-dash/art"
        before = digest(compile_art(game, art))
        game["scene"]["platformer"]["title_lines"] = ["B JUMP  Y LANTERN", "2 STAGES"]
        after = digest(compile_art(game, art))
        changed = sorted(k for k in before if before[k] != after.get(k))
        self.assertEqual(changed, ["intro"])

    def test_hearts_setting_reaches_the_rom(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp) / "dash"
            shutil.copytree(ROOT / "games/cobalt-dash", project)
            game = json.loads((project / "game.json").read_text())
            game["scene"]["platformer"]["hearts"] = 2
            (project / "game.json").write_text(json.dumps(game, indent=2) + "\n")
            for old in (project / "replays").glob("*.json"):
                old.unlink()
            case = {"frames": 80,
                    "p1": [{"frame": 25, "buttons": ["start"]}, {"frame": 28, "buttons": []}], "p2": [],
                    "checks": [{"frame": 70, "state": {"hearts": 2, "title": 0}}]}
            (project / "replays/start.json").write_text(json.dumps(case))
            rc, out = cli("test", "--project", str(project))
            self.assertEqual(rc, 0, out)
            self.assertTrue(out["ok"], out)

    def test_validate_warns_about_ignored_fields(self):
        rc, out = cli("validate", "--project", "games/cobalt-dash")
        self.assertEqual(rc, 0, out)
        warnings = out.get("warnings", [])
        self.assertTrue(any("movement" in w for w in warnings), warnings)
        self.assertTrue(any("scene.hearts" in w for w in warnings), warnings)

    def test_every_kit_has_an_ignore_list(self):
        self.assertEqual(set(native.KIT_IGNORES), {"shmup", "rungun", "topdown", "kart",
                                                    "fighter", "platformer", "rpg"})
        game = json.loads((ROOT / "games/sunken-crown/game.json").read_text())
        names = native.kit_ignored(game)
        self.assertIn("movement", names)
        liberation = json.loads((ROOT / "games/liberation/game.json").read_text())
        self.assertEqual(native.kit_ignored(liberation), [])
        self.assertEqual(native.kit_warnings(liberation), [])


if __name__ == "__main__":
    unittest.main()
