"""`--debug` builds define CT_DEBUG; core's ct_game_wait then dims the screen
from the scanline where each update ended (a CPU meter). Release builds are
unchanged: tools/build-examples checks their hashes."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import watch


def cetras(*args):
    proc = subprocess.run([str(ROOT / "cetras"), *map(str, args)], capture_output=True, text=True)
    return json.loads(proc.stdout.strip().splitlines()[-1])


def row_brightness(png):
    from PIL import Image
    img = Image.open(png).convert("L")
    w, h = img.size
    px = img.load()
    return [sum(px[x, y] for x in range(w)) / w for y in range(h)]


class DebugBuildTest(unittest.TestCase):
    def test_cpu_meter_dims_below_the_end_of_work(self):
        game = ROOT / "games/cobalt-dash"
        with tempfile.TemporaryDirectory() as tmp:
            case = Path(tmp) / "case.json"
            case.write_text(json.dumps(watch.short_case(game / "replays/dash.json", 240)))
            release = cetras("replay", "--capture", "--project", game, case)
            debug = cetras("replay", "--debug", "--capture", "--project", game, case)
        self.assertTrue(release["ok"] and debug["ok"], (release, debug))
        self.assertTrue(debug["debug"])
        self.assertNotIn("debug", release)
        self.assertNotEqual(release["sha256"], debug["sha256"])
        # The game plays the same: same state at the last frame.
        self.assertEqual(release["last"], debug["last"])
        a, b = row_brightness(release["screenshot"]), row_brightness(debug["screenshot"])
        top = [y for y in range(len(a)) if abs(a[y] - b[y]) < 0.5]
        dim = [y for y in range(len(a)) if a[y] > 8 and b[y] < a[y] * 0.7]
        self.assertTrue(top and dim, "expected an unchanged top and a dimmed band")
        self.assertLess(max(y for y in top if y < min(dim)), min(dim))
        self.assertLessEqual(min(dim), debug["max_wait_scanline"] + 8)

    def test_debug_refuses_the_pv_backend(self):
        result = cetras("build", "--debug", "--sdk", "pv", "--project", ROOT / "games/cobalt-dash")
        self.assertFalse(result["ok"])
        self.assertIn("OpenSNES", result["error"])


if __name__ == "__main__":
    unittest.main()
