"""16-bit SNES Turn-Based JRPG runtime (scene_rpg) and Astral Loom showcase tests."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import native
import play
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


class RpgTests(unittest.TestCase):
    def test_astral_loom_build_export_and_full_jrpg_journey(self):
        proc = subprocess.run(
            [str(ROOT / "tools/build-examples"), "astral-loom"],
            cwd=ROOT,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        ex = json.loads(proc.stdout)
        self.assertEqual(proc.returncode, 0, ex)
        self.assertTrue(ex["ok"], ex)
        self.assertTrue((ROOT / "roms/Astral-Loom.sfc").is_file())

        rc, test_out = run_cli("test", "--project", "games/astral-loom")
        self.assertEqual(rc, 0, test_out)
        self.assertTrue(test_out["ok"], test_out)
        sc = test_out["scenarios"]["journey"]
        self.assertEqual(sc["skipped"], 0, sc)
        self.assertEqual(sc["last"]["audio_faults"], 0, sc)
        self.assertEqual(sc["last"]["clear"], 1, sc)
        self.assertEqual(sc["last"]["saved"], 1, sc)
        self.assertGreaterEqual(sc["last"]["taken"], 4, sc)

        rom = Path(ex["examples"]["astral-loom"]["rom"])
        rep = json.loads((ROOT / "games/astral-loom/replays/journey.json").read_text())
        strict_res = play.strict(rom, rep)
        self.assertTrue(strict_res["ok"], strict_res)

    def test_rpg_starter_is_a_kit_game_that_clears(self):
        # `cetras new --template rpg` makes the rpg kit: two original rooms and a boss.
        game, replays = starters.build_preset(ROOT, "rpg", "WOOD WARDEN")
        self.assertEqual(native.kit_for(game), "rpg")
        self.assertEqual(len(game["scene"]["rpg"]["rooms"]), 2)
        self.assertTrue(any(e.get("boss") for e in game["scene"]["rpg"]["enemies"]))
        play_case = replays["play.json"]
        self.assertIn("max_wait_scanline", play_case)
        self.assertTrue(play_case["invariants"])
        self.assertEqual(play_case["checks"][-1]["state"]["clear"], 1)

        (ROOT / ".cache").mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT / ".cache") as tmp:
            proj = Path(tmp) / "starter"
            rc, out = run_cli("new", str(proj), "--template", "rpg", "--title", "WOOD WARDEN")
            self.assertEqual(rc, 0, out)
            rc, test_out = run_cli("test", "--project", str(proj))
            self.assertEqual(rc, 0, test_out)
            self.assertTrue(test_out["ok"], test_out)
            self.assertEqual(test_out["scenarios"]["play"]["skipped"], 0, test_out)
            self.assertIn("clear", test_out["scenarios"]["play"]["timing"])

    def test_encounters_in_rooms_4_to_7_stay_defeated(self):
        # The defeat mask holds bit room * 2 + slot: rooms 4..7 need bits 8..15.
        # An imp beside the start of room 4 is beaten once, then the boss.
        import copy
        (ROOT / ".cache").mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT / ".cache") as tmp:
            proj = Path(tmp) / "five"
            rc, out = run_cli("new", str(proj), "--template", "rpg", "--title", "WOOD WARDEN")
            self.assertEqual(rc, 0, out)
            game = json.loads((proj / "game.json").read_text())
            rpg = game["scene"]["rpg"]
            first, oak = rpg["rooms"]
            rooms = []
            for i in range(4):
                room = copy.deepcopy(first)
                room.update(id=f"room{i}", exits={"e": i + 1})
                room.pop("encounters", None)
                room.pop("chest", None)
                rooms.append(room)
            oak = copy.deepcopy(oak)
            oak["exits"] = {"w": 3}
            oak["encounters"] = [{"enemy": 1, "x": 112, "y": 104}, {"enemy": 0, "x": 40, "y": 104}]
            rpg["rooms"] = rooms + [oak]
            rpg["start_room"] = 4
            (proj / "game.json").write_text(json.dumps(game, indent=2) + "\n")
            p1 = [{"frame": 30, "buttons": ["start"]}, {"frame": 33, "buttons": []}]
            for f in range(40, 700, 10):
                held = [] if f < 300 else ["right"]
                p1 += [{"frame": f, "buttons": held + ["b"]}, {"frame": f + 3, "buttons": held}]
            case = {"frames": 760, "p1": p1, "p2": [],
                    "invariants": [{"state": "taken", "max": 2}],
                    "checks": [{"frame": 300, "state": {"level": 4, "live": 0, "taken": 1}},
                               {"frame": 740, "state": {"clear": 1, "taken": 2}}]}
            (proj / "replays/play.json").write_text(json.dumps(case) + "\n")
            rc, test_out = run_cli("test", "--project", str(proj))
            self.assertEqual(rc, 0, test_out)
            self.assertTrue(test_out["ok"], test_out)

    def test_party_arts_and_text_reach_the_kit(self):
        import scene_rpg
        game = json.loads((ROOT / "games/astral-loom/game.json").read_text())
        default = "\n".join(scene_rpg.declarations(game))
        for line in ('#define RPG_HERO1_NAME "LYRA"', '#define RPG_HERO2_HP 44', '#define RPG_ART12 "LOOM MEND 5"',
                     '#define RPG_T_OPENING "SPEAK WITH ELDER OR GO EAST"', "#define RPG_OPENING 1",
                     "static const u8 rpg_lv_xp[3] = {20, 45, 75};"):
            self.assertIn(line, default)
        rpg = game["scene"]["rpg"]
        rpg.update(party=[{"name": "WREN"}, {"name": "BRAND", "hp": 50}], arts=[["EMBERBOLT", "ASH MEND"], ["FORGE", "QUENCH"]],
                   item_label="SALVE", level_xp=[10, 30, 60], npc_lines=["HELLO", "HERMIT - KING FEARS FROST"],
                   text={"opening": "", "victory": "VICTORY - EMBERS COOL"})
        rpg["rooms"][0]["npc"]["msg"] = 1
        own = "\n".join(scene_rpg.declarations(game))
        for line in ('#define RPG_HERO1_SEL ">WREN "', '#define RPG_HERO1_HP 36', '#define RPG_HERO2_HP 50',
                     '#define RPG_ART11 "EMBERBOLT 4"', '#define RPG_ITEM_LABEL "SALVE "',
                     '#define RPG_T_VICTORY "VICTORY - EMBERS COOL"', '#define RPG_T_FALLEN "FALLEN - RETURN TO HAVEN"'):
            self.assertIn(line, own)
        self.assertNotIn("#define RPG_OPENING", own)
        rpg["rooms"][0]["npc"]["msg"] = 2
        with self.assertRaisesRegex(ValueError, "npc.msg: 2 names no line"):
            list(scene_rpg.declarations(game))


if __name__ == "__main__":
    unittest.main()
