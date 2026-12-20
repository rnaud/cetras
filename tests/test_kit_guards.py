"""Mistakes a new kit game makes are caught before the ROM is built."""
import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import agent_cli
import cli
import contract
import indexed_art
import play
from contract import check_game


def load(name):
    return json.loads((ROOT / "games" / name / "game.json").read_text())


def replay(**extra):
    case = {"frames": 120, "p1": [], "p2": [], "checks": []}
    case.update(extra)
    return case


class RoomLinks(unittest.TestCase):
    def test_showcase_games_pass(self):
        for name in ("sunstone-keep", "astral-loom"):
            check_game(load(name))

    def test_topdown_start_room_out_of_range(self):
        g = load("sunstone-keep")
        g["scene"]["topdown"]["start_room"] = len(g["scene"]["topdown"]["rooms"])
        with self.assertRaisesRegex(ValueError, "start_room"):
            check_game(g)

    def test_topdown_exit_out_of_range(self):
        g = load("sunstone-keep")
        room = g["scene"]["topdown"]["rooms"][0]
        room["exits"]["north"] = 14
        with self.assertRaisesRegex(ValueError, "14"):
            check_game(g)

    def test_rpg_encounter_names_missing_enemy(self):
        g = load("astral-loom")
        rooms = g["scene"]["rpg"]["rooms"]
        room = next(r for r in rooms if r.get("encounters"))
        room["encounters"][0]["enemy"] = len(g["scene"]["rpg"]["enemies"])
        with self.assertRaisesRegex(ValueError, "enemy"):
            check_game(g)

    def test_two_kit_blocks(self):
        g = load("sunstone-keep")
        g["scene"]["shmup"] = copy.deepcopy(load("sunken-crown")["scene"]["shmup"])
        with self.assertRaisesRegex(ValueError, "keep one of these blocks"):
            check_game(g)


class TopdownSlots(unittest.TestCase):
    def test_hud_slots_follow_what_the_game_gives(self):
        import scene_topdown
        spec = copy.deepcopy(load("sunstone-keep")["scene"]["topdown"])
        self.assertTrue({"boomerang", "bombs"} <= scene_topdown.gives(spec))
        for rm in spec["rooms"]:
            if rm.get("chest_item") in ("bombs", "boomerang"):
                rm["chest_item"] = "heart"
            rm["grid"] = [row.replace("N", ".") for row in rm["grid"]]
        spec["start_boomerang"] = False
        items = scene_topdown.gives(spec)
        self.assertNotIn("bombs", items)
        self.assertNotIn("boomerang", items)
        game = load("sunstone-keep")
        game["scene"]["topdown"] = spec
        defines = "\n".join(scene_topdown.declarations(game))
        self.assertIn("#define TD_GIVES_BOMBS 0", defines)
        self.assertIn("#define TD_GIVES_BOOM 0", defines)


class KitSchema(unittest.TestCase):
    def test_other_kit_blocks_and_art_are_forbidden(self):
        schema = contract.kit_schema("topdown")
        scene = schema["properties"]["scene"]["properties"]
        self.assertIn("not", scene["shmup"])
        self.assertIn("topdown kit", scene["shmup"]["description"])
        art = schema["properties"]["art"]["properties"]
        self.assertIn("not", art["shmup_pack"])

    def test_stage_label_only_where_drawn(self):
        for kit in ("topdown", "kart", "fighter", "platformer"):
            self.assertIn(f"scene.{kit}.stage_label", contract.KIT_UNUSED[kit])
        for kit in ("shmup", "rungun", "rpg"):
            self.assertNotIn(f"scene.{kit}.stage_label", contract.KIT_UNUSED[kit])

    def test_room_names_fit_the_hud(self):
        g = load("sunstone-keep")
        g["scene"]["topdown"]["rooms"][0]["name"] = "TEN LETTER"
        with self.assertRaises(ValueError):
            check_game(g)


class ArtNames(unittest.TestCase):
    def test_named_key_without_file_is_an_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(FileNotFoundError, "neither hero.pixels.json nor hero.png"):
                indexed_art.kit_input(tmp, {"topdown_sprites": "hero"}, "topdown_sprites")

    def test_left_out_key_is_built_in(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(indexed_art.kit_input(tmp, {}, "topdown_sprites"), (None, None))


class Invariants(unittest.TestCase):
    def test_min_above_max(self):
        case = replay(invariants=[{"state": "hearts", "min": 4, "max": 1}])
        with self.assertRaisesRegex(ValueError, "above max"):
            play.inputs(case)

    def test_from_past_the_end(self):
        case = replay(invariants=[{"state": "hearts", "from": 120, "min": 1}])
        with self.assertRaisesRegex(ValueError, "past the end"):
            play.inputs(case)


class Reports(unittest.TestCase):
    def test_kit_state_lists_written_fields(self):
        state = agent_cli.kit_state("topdown")
        for field in ("upgrades", "level", "boss", "clear", "ticks", "score_cue"):
            self.assertIn(field, state)
        self.assertNotIn("x9", state)

    def test_kit_report(self):
        g = load("sunstone-keep")
        report = agent_cli.kit_report(g, ROOT / "games/sunstone-keep/art")
        self.assertEqual(report["name"], "topdown")
        self.assertEqual(report["entry"], "kits/topdown/topdown.c")
        self.assertEqual(len(report["levels"]["rooms"]), len(g["scene"]["topdown"]["rooms"]))

    def test_export_skips_scratch_and_outside_projects(self):
        with tempfile.NamedTemporaryFile(suffix=".sfc") as rom:
            self.assertIsNone(cli.export_rom(rom.name, ROOT / ".cache" / "scratch" / "game"))
            self.assertIsNone(cli.export_rom(rom.name, tempfile.gettempdir()))


if __name__ == "__main__":
    unittest.main()
