"""The GitHub Pages web arcade (docs/play) in Chromium with a stubbed controller.

tools/check-arcade serves the site with the EmulatorJS version player.html pins and
checks that a cartridge runs, that each standard gamepad button reaches the SNES button
in the same position, that SELECT + START returns to the shelf, and that the shelf's
controller mode picks and opens a game. Skipped without node, npm, Playwright or the
built ROMs (./tools/build-examples)."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]


def playwright_env():
    if not (shutil.which("node") and shutil.which("npm")):
        return None
    env = dict(os.environ)
    root = subprocess.run(["npm", "root", "-g"], capture_output=True, text=True).stdout.strip()
    if root:
        env["NODE_PATH"] = os.pathsep.join(filter(None, [env.get("NODE_PATH"), root]))
    probe = subprocess.run(["node", "-e", "require('playwright')"], env=env, capture_output=True)
    return env if probe.returncode == 0 else None


class WebArcade(unittest.TestCase):
    def test_arcade_plays_with_a_controller(self):
        env = playwright_env()
        if env is None:
            self.skipTest("needs node, npm and Playwright")
        if not (ROOT / "roms/Sunken-Crown.sfc").is_file():
            self.skipTest("run ./tools/build-examples first")
        run = subprocess.run([str(ROOT / "tools/check-arcade")], cwd=ROOT, env=env,
                             capture_output=True, text=True, timeout=600)
        result = json.loads(run.stdout.strip().splitlines()[-1])
        self.assertTrue(result["ok"], result)
        self.assertEqual(result["checks"]["button_map"]["0"], 0)  # bottom button: SNES B
        self.assertEqual(result["checks"]["button_map"]["1"], 8)  # right button: SNES A


if __name__ == "__main__":
    unittest.main()
