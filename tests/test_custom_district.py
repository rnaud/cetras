"""Prove a brand-new Libération district can be authored purely from versioned data (no shared C edits)."""
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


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


class CustomDistrictTests(unittest.TestCase):
    def test_author_bastille_district_without_editing_shared_c(self):
        """Author a new 4-page BASTILLE district via JSON merge patch, build ROM, and clear in Luna."""
        (ROOT / ".cache").mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT / ".cache") as tmp:
            root = Path(tmp)
            bastille_patch = root / "bastille.json"
            bastille_patch.write_text(json.dumps({
                "district": "BASTILLE",
                "distance": 1024,
                "rescue": [220, 480, 740],
                "guards": [320, 620],
                "postcard": 340,
                "facade_tint": {"rgb": "2c2238", "percent": 18},
                "vehicle": None,
                "finale": None,
                "sections": {
                    "version": 1,
                    "upper_rescues": None,
                    "room": None,
                    "hoist": None,
                    "pages": [
                        {"name": "PLACE", "shift": 0, "platforms": [[96, 176, 162]], "exit": "open", "material": "awning", "scenery": []},
                        {"name": "ARCADE", "shift": 0, "platforms": [[80, 168, 162]], "exit": "open", "material": "timber", "scenery": []},
                        {"name": "CANAL", "shift": 0, "platforms": [[104, 184, 162]], "exit": "open", "material": "awning", "scenery": []},
                        {"name": "SQUARE", "shift": 0, "platforms": [], "exit": "rescue", "material": "timber", "scenery": []},
                    ],
                },
            }))

            # 1. Validate new district purely from versioned JSON patch
            rc, val = run_cli("validate", "--project", "games/liberation", "--patch", str(bastille_patch))
            self.assertEqual(rc, 0, val)
            self.assertTrue(val["ok"], val)

            # 2. Compile real SNES cartridge and clear all 3 rescues + exit in Luna!
            replay_path = root / "bastille-clear.json"
            replay_path.write_text(json.dumps({
                "frames": 620,
                "p1": [
                    {"frame": 40, "buttons": ["start"]},
                    {"frame": 41, "buttons": ["right", "y"]},
                    # Fire periodically to defeat guards at 320 and 620 while advancing to exit
                    {"frame": 160, "buttons": ["right"]},
                    {"frame": 161, "buttons": ["right", "y"]},
                    {"frame": 300, "buttons": ["right"]},
                    {"frame": 301, "buttons": ["right", "y"]},
                ],
                "p2": [],
                "checks": [
                    {"frame": 580, "state": {"rescued": 3, "clear": 1}},
                ],
            }))
            rc, rep = run_cli("replay", str(replay_path), "--project", "games/liberation", "--patch", str(bastille_patch))
            self.assertEqual(rc, 0, rep)
            self.assertTrue(rep["ok"], rep)
            self.assertEqual(rep["skipped"], 0)
            self.assertGreater(rep["peak_pcm"], 0)


if __name__ == "__main__":
    unittest.main()
