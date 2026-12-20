import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import watch


class WatchUnitTest(unittest.TestCase):
    def test_snapshot_sees_watched_files_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            (p / "game.json").write_text("{}")
            (p / "art").mkdir()
            (p / "art" / "hero.png").write_bytes(b"x")
            (p / "art" / ".hero.png.swp").write_bytes(b"x")
            (p / "notes.txt").write_text("ignored")
            before = watch.snapshot(p)
            self.assertEqual(sorted(before), ["art/hero.png", "game.json"])
            (p / "replays").mkdir()
            (p / "replays" / "a.json").write_text("{}")
            (p / "art" / "hero.png").write_bytes(b"xy")
            (p / "notes.txt").write_text("still ignored")
            self.assertEqual(watch.changes(before, watch.snapshot(p)), ["art/hero.png", "replays/a.json"])

    def test_short_case_cuts_inputs_and_checks(self):
        case = watch.short_case(ROOT / "games/cobalt-dash/replays/dash.json", 100)
        self.assertEqual(case["frames"], 100)
        self.assertTrue(all(e["frame"] < 100 for e in case["p1"]))
        self.assertEqual(case["checks"], [])
        self.assertNotIn("max_wait_scanline", case)
        self.assertEqual(watch.short_case(None, None), watch.DEFAULT_CASE)


class WatchLoopTest(unittest.TestCase):
    def test_rebuilds_on_change_and_survives_a_broken_save(self):
        with tempfile.TemporaryDirectory() as tmp:
            proj, cap = Path(tmp) / "game", Path(tmp) / "shot.png"
            shutil.copytree(ROOT / "games/cobalt-dash", proj)
            proc = subprocess.Popen(
                [str(ROOT / "cetras"), "watch", "--project", str(proj), "--cycles", "3",
                 "--frames", "120", "--capture", str(cap), "--interval", "0.2"],
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            try:
                first = json.loads(proc.stdout.readline())
                self.assertTrue(first["ok"], first)
                self.assertEqual((first["cycle"], first["changed"]), (1, []))
                self.assertEqual(first["capture"], str(cap))
                self.assertTrue(cap.is_file())
                shot = cap.read_bytes()

                game = json.loads((proj / "game.json").read_text())
                game["scene"]["platformer"]["stages"][0]["name"] = "MOSS CAVE"
                time.sleep(0.05)
                (proj / "game.json").write_text(json.dumps(game, indent=2) + "\n")
                second = json.loads(proc.stdout.readline())
                self.assertTrue(second["ok"], second)
                self.assertEqual((second["cycle"], second["changed"]), (2, ["game.json"]))
                self.assertNotEqual(second["sha256"], first["sha256"])
                self.assertNotEqual(cap.read_bytes(), shot)  # the stage name is on screen

                (proj / "game.json").write_text("{ not json")
                third = json.loads(proc.stdout.readline())
                self.assertFalse(third["ok"])
                self.assertEqual(third["changed"], ["game.json"])
                self.assertIn("error", third)
                summary = json.loads(proc.stdout.readline())
                self.assertEqual(summary["command"], "watch")
                self.assertEqual(summary["cycles"], 3)
                self.assertFalse(summary["ok"])
                self.assertEqual(proc.wait(timeout=30), 1)
            finally:
                if proc.poll() is None:
                    proc.kill()
                proc.stdout.close()
                proc.stderr.close()

    def test_once_reports_a_missing_project(self):
        with tempfile.TemporaryDirectory() as tmp:
            proc = subprocess.run([str(ROOT / "cetras"), "watch", "--once", "--project", tmp],
                                  capture_output=True, text=True)
            result = json.loads(proc.stdout)
            self.assertFalse(result["ok"])
            self.assertIn("no game.json", result["error"])


if __name__ == "__main__":
    unittest.main()
