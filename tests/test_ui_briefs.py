"""Menu and HUD exploration briefs (`cetras art ui_menu` and friends). Offline: no request is made."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import ai


class UiBriefs(unittest.TestCase):
    def game(self, name):
        return json.loads((ROOT / "games" / name / "game.json").read_text())

    def test_brief_names_the_genre_and_sends_the_banner(self):
        spec = ai.brief(self.game("apex-circuit"), "ui_menu", "a kerb-striped box", ai.MODEL)
        self.assertEqual(spec["target"], [256, 224])
        self.assertEqual(spec["ratio"], "1:1")
        self.assertIn("a Mode 7 kart racer", spec["prompt"])
        self.assertIn("2 bits per pixel", spec["prompt"])
        self.assertEqual(spec["references"], [self.game("apex-circuit")["art"]["title_banner"]])
        spec = ai.brief(self.game("astral-loom"), "ui_font", "gold serif capitals", ai.MODEL)
        self.assertEqual(spec["target"], [104, 24])
        self.assertIn("a turn-based role-playing game", spec["prompt"])

    def test_scenery_options_are_refused(self):
        with self.assertRaises(ValueError):
            ai.brief(self.game("apex-circuit"), "ui_frame", "brass", ai.MODEL, section=0)

    def test_an_exploration_patches_nothing(self):
        game = self.game("sunken-crown")
        spec = ai.brief(game, "ui_clear", "coral and brass", ai.MODEL)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            banner = ROOT / "games" / "sunken-crown" / "art" / (game["art"]["title_banner"] + ".png")
            (root / banner.name).write_bytes(banner.read_bytes())
            sent = {}

            def fake(spec, refs=()):
                sent["refs"] = list(refs)
                return banner.read_bytes()

            with mock.patch.object(ai, "request_image", fake):
                result = ai.generate(spec, root, game)
            self.assertEqual(result["patch"], {})
            self.assertFalse(result["cached"])
            self.assertEqual(sent["refs"], [banner.read_bytes()])
            self.assertTrue(Path(result["asset"]).with_suffix(".prompt.json").is_file())
            with mock.patch.object(ai, "request_image", side_effect=AssertionError("no request")):
                self.assertTrue(ai.generate(spec, root, game)["cached"])


if __name__ == "__main__":
    unittest.main()
