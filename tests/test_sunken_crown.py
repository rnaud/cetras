"""Milestone 1.0 · Independent production verification (Sunken Crown 3-level underwater game)."""
import json
from pathlib import Path
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]


def run_cmd(*args):
    proc = subprocess.run(
        args,
        cwd=ROOT,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    data = json.loads(proc.stdout) if proc.stdout.strip().startswith("{") else {"raw": proc.stdout, "stderr": proc.stderr}
    return proc.returncode, data


class SunkenCrownTests(unittest.TestCase):
    def test_art_bible_recipe_and_full_playthroughs(self):
        # 1. Offline art bible verification (all 5 original MIT sheets)
        rc, ab = run_cmd(str(ROOT / "cetras"), "art-bible", "--project", "games/sunken-crown", "--verify")
        self.assertEqual(rc, 0, ab)
        self.assertTrue(ab["ok"], ab)
        self.assertGreaterEqual(ab["accepted"], 5)

        # 2. Builds from the working tree (published-ROM hashes are checked
        #    separately by `build-examples --check` against the pinned ref)
        rc, ex = run_cmd(str(ROOT / "tools/build-examples"), "sunken-crown")
        self.assertEqual(rc, 0, ex)
        self.assertTrue(ex["ok"], ex)

        # 3. Full solo & co-op 3-level Luna controller replays
        rc, res = run_cmd(str(ROOT / "cetras"), "test", "--project", "games/sunken-crown")
        self.assertEqual(rc, 0, res)
        self.assertTrue(res["ok"], res)
        for case in ("voyage", "coop_voyage"):
            sc = res["scenarios"][case]
            self.assertEqual(sc["skipped"], 0, sc)
            self.assertEqual(sc["failures"], [], sc)
            self.assertGreater(sc["peak_pcm"], 0)


if __name__ == "__main__":
    unittest.main()
