import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import tiled


class TiledTest(unittest.TestCase):
    def test_round_trip_is_exact(self):
        for name in ("cobalt-dash", "sunstone-keep", "astral-loom"):
            with self.subTest(game=name):
                text = (ROOT / "games" / name / "game.json").read_text()
                game = json.loads(text)
                with tempfile.TemporaryDirectory() as tmp:
                    tiled.export_project(game, Path(tmp))
                    back = copy.deepcopy(game)
                    tiled.import_project(back, Path(tmp))
                self.assertEqual(json.dumps(back, indent=2) + "\n", text)

    def test_edits_come_back(self):
        game = json.loads((ROOT / "games/cobalt-dash/game.json").read_text())
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            tiled.export_project(game, out)
            ts = json.loads((out / "tiles.tsj").read_text())
            gid = {p["value"]: t["id"] + 1 for t in ts["tiles"] for p in t["properties"]}
            tmj = json.loads((out / "skyway.tmj").read_text())
            grid = tmj["layers"][0]
            grid["data"][0] = gid["#"]
            enemies = next(l for l in tmj["layers"] if l["name"] == "enemies")
            enemies["objects"][0]["x"] = 200.4
            enemies["objects"][0]["properties"][0]["value"] = 5
            enemies["objects"].append({"id": 99, "name": "", "type": "drone", "x": 64, "y": 96,
                                       "properties": [{"name": "hp", "type": "int", "value": 1}]})
            for prop in tmj["properties"]:
                if prop["name"] == "name":
                    prop["value"] = "NEW CAVE"
            (out / "skyway.tmj").write_text(json.dumps(tmj))
            tiled.import_project(game, out)
        stage = game["scene"]["platformer"]["stages"][0]
        self.assertEqual(stage["grid"][0][0], "#")
        self.assertEqual(stage["name"], "NEW CAVE")
        self.assertEqual(stage["enemies"][0], {"x": 200, "y": 144, "kind": "drone", "hp": 5})
        self.assertEqual(stage["enemies"][-1], {"x": 64, "y": 96, "kind": "drone", "hp": 1})
        self.assertEqual(list(stage["enemies"][-1]), ["x", "y", "kind", "hp"])

    def test_tileset_has_every_genre_tile(self):
        game = json.loads((ROOT / "games/astral-loom/game.json").read_text())
        with tempfile.TemporaryDirectory() as tmp:
            tiled.export_project(game, Path(tmp))
            ts = json.loads((Path(tmp) / "tiles.tsj").read_text())
        chars = {p["value"] for t in ts["tiles"] for p in t["properties"]}
        self.assertTrue(tiled.legend("rpg") <= chars)
        self.assertEqual(ts["tilecount"], len(chars))

    def test_import_refuses_a_changed_project(self):
        game = json.loads((ROOT / "games/cobalt-dash/game.json").read_text())
        with tempfile.TemporaryDirectory() as tmp:
            tiled.export_project(game, Path(tmp), revision="a" * 64)
            with self.assertRaisesRegex(ValueError, "changed since this export"):
                tiled.import_project(copy.deepcopy(game), Path(tmp), revision="b" * 64)
            tiled.import_project(copy.deepcopy(game), Path(tmp), revision="a" * 64)
            tiled.import_project(copy.deepcopy(game), Path(tmp), revision=None)

    def test_unknown_tile_is_an_error(self):
        game = json.loads((ROOT / "games/sunstone-keep/game.json").read_text())
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            names = tiled.export_project(game, out)[1]
            tmj = json.loads((out / f"{names[0]}.tmj").read_text())
            tmj["layers"][0]["data"][3] = 999
            (out / f"{names[0]}.tmj").write_text(json.dumps(tmj))
            with self.assertRaisesRegex(ValueError, "no 'char' property"):
                tiled.import_project(game, out)

    def test_game_without_grids(self):
        game = json.loads((ROOT / "games/sunken-crown/game.json").read_text())
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(ValueError, "no grid levels"):
                tiled.export_project(game, Path(tmp))


if __name__ == "__main__":
    unittest.main()
