"""Scrolling Action Platformer runtime (scene_platformer) and Cobalt Dash showcase tests."""
import json
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import play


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


class PlatformerTests(unittest.TestCase):
    def test_cobalt_dash_build_export_and_3_zone_clear(self):
        proc = subprocess.run(
            [str(ROOT / "tools/build-examples"), "cobalt-dash", "--check"],
            cwd=ROOT,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        ex = json.loads(proc.stdout)
        self.assertEqual(proc.returncode, 0, ex)
        self.assertTrue(ex["ok"], ex)
        self.assertTrue((ROOT / "roms/Cobalt-Dash.sfc").is_file())

        rc, test_out = run_cli("test", "--project", "games/cobalt-dash")
        self.assertEqual(rc, 0, test_out)
        self.assertTrue(test_out["ok"], test_out)
        sc = test_out["scenarios"]["dash"]
        self.assertEqual(sc["skipped"], 0, sc)
        self.assertEqual(sc["last"]["audio_faults"], 0, sc)
        self.assertEqual(sc["last"]["clear"], 1, sc)
        self.assertEqual(sc["last"]["saved"], 1, sc)
        self.assertEqual(sc["last"]["level"], 2, sc)

        rom = Path(ex["examples"]["cobalt-dash"]["rom"])
        rep = json.loads((ROOT / "games/cobalt-dash/replays/dash.json").read_text())
        strict_res = play.strict(rom, rep)
        self.assertTrue(strict_res["ok"], strict_res)


if __name__ == "__main__":
    unittest.main()
