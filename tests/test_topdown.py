"""Top-down Zelda-style runtime (scene_topdown), topdown starter, and Sunstone Keep showcase tests."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import play
import scene_topdown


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


class TopdownTests(unittest.TestCase):
    def test_sunstone_keep_build_export_and_full_5_room_quest(self):
        proc = subprocess.run(
            [str(ROOT / "tools/build-examples"), "sunstone-keep", "--check"],
            cwd=ROOT,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        ex = json.loads(proc.stdout)
        self.assertEqual(proc.returncode, 0, ex)
        self.assertTrue(ex["ok"], ex)
        self.assertTrue((ROOT / "roms/Sunstone-Keep.sfc").is_file())

        rc, test_out = run_cli("test", "--project", "games/sunstone-keep")
        self.assertEqual(rc, 0, test_out)
        self.assertTrue(test_out["ok"], test_out)

        rom = Path(ex["examples"]["sunstone-keep"]["rom"])
        quest = json.loads((ROOT / "games/sunstone-keep/replays/quest.json").read_text())
        strict_res = play.strict(rom, quest)
        self.assertTrue(strict_res["ok"], strict_res)

    def test_topdown_starter_template_builds_and_clears(self):
        (ROOT / ".cache").mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT / ".cache") as tmp:
            proj = Path(tmp) / "vault_quest"
            rc, out = run_cli("new", str(proj), "--template", "topdown", "--title", "VAULT QUEST")
            self.assertEqual(rc, 0, out)
            rc, test_out = run_cli("test", "--project", str(proj))
            self.assertEqual(rc, 0, test_out)
            self.assertTrue(test_out["ok"], test_out)


if __name__ == "__main__":
    unittest.main()
