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

import editor
import tiled


def cetras(*args):
    proc = subprocess.run([str(ROOT / "cetras"), *map(str, args)], capture_output=True, text=True)
    return json.loads(proc.stdout.strip().splitlines()[-1])


def scripted_edit(game):
    """What tests/editor_smoke.js does through the page: paint a spike at
    cell (2, 1) of the first stage, add a drone at pixel (80, 48)."""
    stage = game["scene"]["platformer"]["stages"][0]
    row = list(stage["grid"][1])
    row[2] = "^"
    stage["grid"][1] = "".join(row)
    stage["enemies"].append({"x": 80, "y": 48, "kind": "drone", "hp": 2})
    return game


class EditorTest(unittest.TestCase):
    def test_legends_come_from_the_generators(self):
        legends = editor.legends()
        for genre in tiled.GENRES:
            with self.subTest(genre=genre):
                chars = {t["char"] for t in legends[genre]["tiles"]}
                self.assertEqual(chars, tiled.legend(genre))
        platformer = {t["char"]: t for t in legends["platformer"]["tiles"]}
        self.assertEqual(platformer["^"]["label"], "crimson laser spikes (hazard)")
        self.assertEqual(platformer["\\"]["id"], 9)
        self.assertEqual(legends["platformer"]["kinds"], ["drone", "turret", "boss"])
        self.assertIn("overworld", legends["topdown"]["themes"])

    def test_export_edit_apply_reimport(self):
        with tempfile.TemporaryDirectory() as tmp:
            proj, out = Path(tmp) / "game", Path(tmp) / "editor"
            shutil.copytree(ROOT / "games/cobalt-dash", proj)
            exported = cetras("editor", "--project", proj, "--out", out)
            self.assertTrue(exported["ok"], exported)
            self.assertEqual(exported["genre"], "platformer")
            self.assertTrue((out / "index.html").is_file())
            data = editor.read_data(out)
            self.assertEqual(data["game"], json.loads((proj / "game.json").read_text()))
            edited = scripted_edit(copy.deepcopy(data["game"]))
            patch = editor.merge_patch(data["game"], edited)
            self.assertEqual(list(patch), ["scene"])
            (Path(tmp) / "patch.json").write_text(json.dumps(patch))
            applied = cetras("apply", "--project", proj, "--patch", Path(tmp) / "patch.json",
                             "--expect", data["revision"])
            self.assertTrue(applied["ok"], applied)
            self.assertEqual(json.loads((proj / "game.json").read_text()), edited)
            # A stale page is refused.
            stale = cetras("apply", "--project", proj, "--patch", Path(tmp) / "patch.json",
                           "--expect", data["revision"])
            self.assertFalse(stale["ok"])
            again = cetras("editor", "--project", proj, "--out", out)
            self.assertEqual(editor.read_data(out)["game"], edited)
            self.assertNotEqual(again["revision"], data["revision"])
            self.assertEqual(editor.merge_patch(edited, edited), {})

    def test_page_in_headless_chromium(self):
        node = shutil.which("node")
        if not node or subprocess.run([node, "-e", "require('playwright')"], capture_output=True).returncode:
            self.skipTest("node with playwright is not installed")
        game = json.loads((ROOT / "games/cobalt-dash/game.json").read_text())
        with tempfile.TemporaryDirectory() as tmp:
            page, out = Path(tmp) / "page", Path(tmp) / "out"
            out.mkdir()
            editor.export(game, page, "REV")
            proc = subprocess.run([node, str(ROOT / "tests/editor_smoke.js"), page, out,
                                   ROOT / "games/sunstone-keep/game.json"],
                                  capture_output=True, text=True, timeout=120)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            report = json.loads(proc.stdout.strip().splitlines()[-1])
            self.assertEqual(report["errors"], [])
            self.assertIn("platformer, 3 stages", report["status"])
            self.assertEqual(report["selected"], {"layer": "enemies", "index": 3})
            expected = scripted_edit(copy.deepcopy(game))
            patch = json.loads(Path(report["patch"]).read_text())
            self.assertEqual(patch, editor.merge_patch(game, expected))
            saved = Path(report["game"]).read_text()
            self.assertEqual(json.loads(saved), expected)
            self.assertEqual(saved, json.dumps(expected, indent=2, ensure_ascii=False) + "\n")
            self.assertIn("topdown, 12 rooms", report["other_status"])
            self.assertEqual(set(report["other_tiles"]), tiled.legend("topdown"))


if __name__ == "__main__":
    unittest.main()
