"""1v1 SNES Arcade Fighter runtime (scene_fighter) and Solar Strike showcase tests."""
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


class FighterTests(unittest.TestCase):
    def test_solar_strike_build_export_and_3_stage_arcade_ladder(self):
        proc = subprocess.run(
            [str(ROOT / "tools/build-examples"), "solar-strike", "--check"],
            cwd=ROOT,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        ex = json.loads(proc.stdout)
        self.assertEqual(proc.returncode, 0, ex)
        self.assertTrue(ex["ok"], ex)
        self.assertTrue((ROOT / "roms/Solar-Strike.sfc").is_file())

        rc, test_out = run_cli("test", "--project", "games/solar-strike")
        self.assertEqual(rc, 0, test_out)
        self.assertTrue(test_out["ok"], test_out)
        sc = test_out["scenarios"]["arcade"]
        self.assertEqual(sc["skipped"], 0, sc)
        self.assertEqual(sc["last"]["audio_faults"], 0, sc)
        self.assertEqual(sc["last"]["clear"], 1, sc)
        self.assertEqual(sc["last"]["saved"], 1, sc)
        self.assertEqual(sc["last"]["taken"], 6, sc)

        rom = Path(ex["examples"]["solar-strike"]["rom"])
        rep = json.loads((ROOT / "games/solar-strike/replays/arcade.json").read_text())
        strict_res = play.strict(rom, rep)
        self.assertTrue(strict_res["ok"], strict_res)


if __name__ == "__main__":
    unittest.main()
