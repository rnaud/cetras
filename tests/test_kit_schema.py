"""A kit game validates against what its kit reads; the generic scene schema is unchanged."""
import copy
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import contract
from art import compile_art
from contract import KIT_OPTIONAL, KIT_SETTINGS, KIT_UNUSED, SCENE, SchemaError, check_game
import migrate

SHOWCASE = {"shmup": "sunken-crown", "rungun": "iron-front", "topdown": "sunstone-keep",
            "kart": "apex-circuit", "fighter": "solar-strike", "platformer": "cobalt-dash",
            "rpg": "astral-loom"}


def cli(*args):
    proc = subprocess.run([str(ROOT / "cetras"), *args], cwd=ROOT, capture_output=True, text=True)
    return proc.returncode, json.loads(proc.stdout)


def load(name):
    return json.loads((ROOT / "games" / name / "game.json").read_text())


def template():
    return json.loads((ROOT / "templates/scene/game.json").read_text())


def old_style(game):
    """`game` with the generic-runtime fields every kit game had to carry before."""
    base = template()
    old = copy.deepcopy(game)
    old["district"] = "VAULT KEYS"
    old["movement"] = base["movement"]
    old["art"]["objects"] = base["art"]["objects"]
    old["scene"].update(camera_lead=96, hearts=3, camera={"mode": "locked", "lock_x": 0})
    if "sections" not in old:
        page = dict(name="FUSE ROOM", shift=0, platforms=[], exit="open", material="timber",
                    scenery=[])
        old["sections"] = dict(version=1, pages=[page] * (old["distance"] // 256))
    return old


class KitTables(unittest.TestCase):
    def test_every_kit_has_tables_that_name_real_fields(self):
        self.assertEqual(set(KIT_UNUSED), set(KIT_SETTINGS))
        self.assertEqual(set(KIT_OPTIONAL), set(KIT_SETTINGS))
        for kit in KIT_SETTINGS:
            self.assertFalse(set(KIT_UNUSED[kit]) & set(KIT_OPTIONAL[kit]))
            for path in list(KIT_UNUSED[kit]) + list(KIT_OPTIONAL[kit]):
                node = SCENE
                for key in path.split("."):
                    node = node["properties"][key]
                self.assertTrue(contract.kit_guidance(kit, path), path)
                self.assertNotIn("<genre>", contract.kit_guidance(kit, path))
        # These feed bytes into every kit ROM, so they stay required.
        for kit in KIT_SETTINGS:
            required = contract.kit_schema(kit)["required"]
            self.assertIn("animation", required)
            self.assertIn("palettes", required)
            self.assertIn("entities", contract.kit_schema(kit)["properties"]["scene"]["required"])
        self.assertIn("sections", contract.kit_schema("shmup")["required"])

    def test_showcase_games_carry_only_what_their_kit_reads(self):
        for kit, name in SHOWCASE.items():
            game = load(name)
            self.assertEqual(contract.kit_of(game), kit)
            self.assertEqual(contract.kit_unread(game), [], name)
            check_game(game)


class KitSchema(unittest.TestCase):
    def test_ignored_field_is_an_error_with_guidance(self):
        game = load("cobalt-dash")
        game["movement"] = template()["movement"]
        with self.assertRaises(SchemaError) as caught:
            check_game(game)
        self.assertEqual(caught.exception.issue["code"], "schema.forbidden")
        self.assertEqual(caught.exception.issue["path"], "$.movement")
        self.assertIn("scene.platformer.jump", str(caught.exception))
        self.assertNotIn("movement", caught.exception.issue["fields"])

        game = load("apex-circuit")
        game["scene"]["hearts"] = 3
        with self.assertRaisesRegex(SchemaError, r"\$\.scene\.hearts: .*no lives setting"):
            check_game(game)

        game = load("sunken-crown")
        game["art"]["objects"] = "relics"
        with self.assertRaisesRegex(SchemaError, r"\$\.art\.objects: ignored by the shmup kit"):
            check_game(game)

    def test_hud_frame_decides_whether_district_and_sections_are_read(self):
        game = load("cobalt-dash")
        game["district"] = "SPORE GROTTO"
        with self.assertRaisesRegex(ValueError, r"\$\.district: unread by the platformer kit"):
            check_game(game)
        # A title screen without a banner shows the district under a one-word title.
        bare = copy.deepcopy(game)
        del bare["art"]["title_banner"]
        bare["title"] = "COBALT"
        check_game(bare)
        self.assertEqual(migrate.migrate_document(bare)[0]["district"], "SPORE GROTTO")
        game["scene"]["hud_frame"] = False
        game["scene"].pop("hud_style", None)
        # The menu sheets and layout need the frame, so they go with it.
        for key in ("ui_frame", "ui_font"):
            game["art"].pop(key, None)
        game["scene"].pop("menu", None)
        check_game(game)
        game["sections"] = old_style(load("cobalt-dash"))["sections"]
        check_game(game)
        # Both stay optional with the frame off.
        del game["district"], game["sections"]
        check_game(game)
        self.assertIn("labels", compile_art(game, ROOT / "games/cobalt-dash/art"))
        # Shmup lays out one backdrop panel per page, so it keeps sections.
        game = load("sunken-crown")
        del game["sections"]
        with self.assertRaisesRegex(SchemaError, "missing sections"):
            check_game(game)

    def test_minimal_kit_game_validates_without_generic_fields(self):
        game = load("cobalt-dash")
        for key in ("movement", "district", "sections"):
            self.assertNotIn(key, game)
        self.assertNotIn("objects", game["art"])
        for key in ("camera_lead", "hearts", "camera", "rules"):
            self.assertNotIn(key, game["scene"])
        check_game(game)
        self.assertEqual(len(contract.pages(game)), game["distance"] // 256)

    def test_generic_scene_and_liberation_keep_their_schema(self):
        game = template()
        self.assertIsNone(contract.kit_of(game))
        check_game(game)
        for path in ("movement", "district", "sections", "art.objects", "scene.camera_lead",
                     "scene.hearts"):
            broken = copy.deepcopy(game)
            *parents, leaf = path.split(".")
            node = broken
            for key in parents:
                node = node[key]
            del node[leaf]
            with self.assertRaises(SchemaError, msg=path) as caught:
                check_game(broken)
            self.assertEqual(caught.exception.issue["code"], "schema.missing", path)
        liberation = load("liberation")
        check_game(liberation)
        self.assertEqual(contract.kit_unread(liberation), [])

    def test_errors_name_the_limit_and_come_all_at_once(self):
        game = load("astral-loom")
        game["scene"]["rpg"]["party"] = [{"name": "LONGNAME"}, {"name": "CAEL"}]
        game["scene"]["rpg"]["item_label"] = "POTIONS"
        with self.assertRaises(SchemaError) as caught:
            check_game(game)
        message = str(caught.exception)
        self.assertIn("at most 5 characters", message)
        self.assertIn("LONGNAME", message)
        self.assertIn("(and 1 more", message)
        others = caught.exception.issue["others"]
        self.assertEqual(len(others), 1)
        self.assertEqual(others[0]["path"], "$.scene.rpg.item_label")

    def test_schema_command_emits_the_kit_schema(self):
        rc, out = cli("schema", "scene", "--kit", "platformer")
        self.assertEqual(rc, 0, out)
        schema = out["schema"]
        self.assertNotIn("movement", schema["required"])
        self.assertIn("not", schema["properties"]["movement"])
        self.assertNotIn("sections", schema["required"])
        self.assertIn("hud_frame", schema["properties"]["sections"]["description"])
        rc, out = cli("schema", "scene")
        self.assertEqual(rc, 0, out)
        self.assertEqual(out["schema"], json.loads(json.dumps(SCENE)))
        rc, out = cli("schema", "circuit", "--kit", "platformer")
        self.assertEqual(rc, 1, out)


class KitMigration(unittest.TestCase):
    def test_migrate_strips_unread_fields_from_every_showcase_game(self):
        for kit, name in SHOWCASE.items():
            current = load(name)
            migrated, steps = migrate.migrate_document(old_style(current))
            self.assertEqual(migrated, current, name)
            self.assertIn(f"drop_movement_unread_by_{kit}_kit", steps)

    def test_migrate_dry_run_then_apply(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp) / "dash"
            shutil.copytree(ROOT / "games/cobalt-dash", project)
            old = json.dumps(old_style(load("cobalt-dash")), indent=2) + "\n"
            (project / "game.json").write_text(old)
            rc, out = cli("validate", "--project", str(project))
            self.assertEqual(rc, 1, out)
            self.assertEqual(out["issue"]["code"], "schema.forbidden")
            rc, out = cli("migrate", "--project", str(project))
            self.assertEqual(rc, 0, out)
            self.assertTrue(out["changed"])
            self.assertFalse(out["applied"])
            self.assertIn("drop_sections_unread_by_platformer_kit", out["steps"])
            self.assertEqual((project / "game.json").read_text(), old)
            rc, out = cli("migrate", "--project", str(project), "--apply")
            self.assertEqual(rc, 0, out)
            self.assertTrue(out["applied"])
            self.assertEqual(json.loads((project / "game.json").read_text()), load("cobalt-dash"))
            rc, out = cli("migrate", "--project", str(project))
            self.assertFalse(out["changed"])
            rc, out = cli("validate", "--project", str(project))
            self.assertEqual(rc, 0, out)


if __name__ == "__main__":
    unittest.main()
