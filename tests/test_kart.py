"""Real SNES Mode 7 Kart Racer runtime (scene_kart), racing starter, and Apex Circuit showcase tests."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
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


class KartTests(unittest.TestCase):
    def test_apex_circuit_build_export_and_full_3_circuit_grand_prix(self):
        proc = subprocess.run(
            [str(ROOT / "tools/build-examples"), "apex-circuit"],
            cwd=ROOT,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        ex = json.loads(proc.stdout)
        self.assertEqual(proc.returncode, 0, ex)
        self.assertTrue(ex["ok"], ex)
        self.assertTrue((ROOT / "roms/Apex-Circuit.sfc").is_file())

        rc, test_out = run_cli("test", "--project", "games/apex-circuit")
        self.assertEqual(rc, 0, test_out)
        self.assertTrue(test_out["ok"], test_out)
        sc = test_out["scenarios"]["grand_prix"]
        self.assertEqual(sc["skipped"], 0, sc)
        self.assertEqual(sc["last"]["audio_faults"], 0, sc)
        self.assertEqual(sc["last"]["clear"], 1, sc)
        self.assertEqual(sc["last"]["saved"], 1, sc)

        rom = Path(ex["examples"]["apex-circuit"]["rom"])
        gp = json.loads((ROOT / "games/apex-circuit/replays/grand_prix.json").read_text())
        strict_res = play.strict(rom, gp)
        self.assertTrue(strict_res["ok"], strict_res)

        # scene.menu.clear "minimal": the last view of the track fills the lines
        # between the text strip (rows 7..11) and the PRESS START bar (rows 25..27).
        from PIL import Image
        with tempfile.TemporaryDirectory() as tmp:
            shot = Path(tmp) / "clear.png"
            subprocess.run([str(play.LUNA), "state", str(rom), "--until-frame", str(gp["frames"] - 5),
                            "--screenshot", str(shot), "--out", str(Path(tmp) / "s.json"),
                            *[str(a) for a in play.inputs(gp)]], check=True, capture_output=True)
            ground = Image.open(shot).convert("RGB").crop((0, 100, 256, 196))
            self.assertGreaterEqual(len(set(ground.getdata())), 8, "the clear screen shows no track")

    def test_racing_starter_template_builds_and_clears(self):
        (ROOT / ".cache").mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT / ".cache") as tmp:
            proj = Path(tmp) / "turbo_cup"
            rc, out = run_cli("new", str(proj), "--template", "racing", "--title", "TURBO CUP")
            self.assertEqual(rc, 0, out)
            rc, test_out = run_cli("test", "--project", str(proj))
            self.assertEqual(rc, 0, test_out)
            self.assertTrue(test_out["ok"], test_out)
            sc = test_out["scenarios"]["play"]
            self.assertEqual(sc["skipped"], 0, sc)
            self.assertEqual(sc["last"]["clear"], 1, sc)
            self.assertEqual(sc["last"]["saved"], 1, sc)


if __name__ == "__main__":
    unittest.main()
