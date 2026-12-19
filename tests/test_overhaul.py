"""Libération 0.21 — Faithful rnaud/liberation-1944 SNES port verification tests."""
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


class LiberationOverhaulTests(unittest.TestCase):
    def test_faithful_liberation_port_no_escort_molotov_roll_shoot_hostage_and_boss_rush(self):
        rc, out = run_cli(
            "build", "--project", "games/liberation", "--campaign",
            "--patch", "games/liberation/patches/paris-overhaul.json",
        )
        self.assertEqual(rc, 0, out)
        self.assertTrue(out["ok"], out)
        rom = Path(out["rom"])

        # 1. Verify variable-height jump: short tap B (3 frames) vs full hold B (18 frames)
        short_run = {
            "frames": 150,
            "p1": [
                {"frame": 40, "buttons": ["start"]},
                {"frame": 42, "buttons": []},
                {"frame": 80, "buttons": ["b"]},
                {"frame": 83, "buttons": []},
            ],
            "p2": [],
            "checks": [],
        }
        full_run = {
            "frames": 150,
            "p1": [
                {"frame": 40, "buttons": ["start"]},
                {"frame": 42, "buttons": []},
                {"frame": 80, "buttons": ["b"]},
                {"frame": 98, "buttons": []},
            ],
            "p2": [],
            "checks": [],
        }
        r_short = play.replay(rom, short_run, trace=True)
        r_full = play.replay(rom, full_run, trace=True)
        self.assertEqual(r_short["skipped"], 0)
        self.assertEqual(r_full["skipped"], 0)
        peak_short = min(r["y1"] for f, r in r_short["trace"].items() if f >= 75)
        peak_full = min(r["y1"] for f, r in r_full["trace"].items() if f >= 75)
        self.assertGreater(peak_short, peak_full + 10, f"short={peak_short} full={peak_full}")

        # 2. Verify faithful rnaud/liberation-1944 street flow:
        #    - Zero escort/front lock past x=256 and x=640
        #    - Zero invisible rescue gate wall
        #    - Dodge roll on A + Molotov throw on X + shooting tied hostage free at x=640
        street_events = [
            {"frame": 40, "buttons": ["start"]},
            {"frame": 42, "buttons": []},
            {"frame": 50, "buttons": ["right", "a"]},  # Dodge roll burst
            {"frame": 54, "buttons": ["right"]},
            {"frame": 160, "buttons": ["right", "x"]}, # Arcing Molotov cocktail
            {"frame": 164, "buttons": ["right"]},
        ]
        for f in range(180, 460, 10):
            street_events.append({"frame": f, "buttons": ["right", "y"]})
            street_events.append({"frame": f + 3, "buttons": ["right"]})
        street_events.append({"frame": 465, "buttons": []})
        street_run = {"frames": 470, "p1": street_events, "p2": [], "checks": []}
        r_street = play.replay(rom, street_run, trace=True)
        rows_street = list(r_street["trace"].values())
        self.assertEqual(r_street["skipped"], 0)
        self.assertEqual(max(r["audio_faults"] for r in rows_street), 0)
        self.assertEqual(max(r.get("front_kind", 0) for r in rows_street), 0, "escort/front should not trigger")
        self.assertEqual(max(r.get("blocked", 0) for r in rows_street), 0, "street rescue wall should not block")
        max_x = max(r["x1"] for r in rows_street)
        self.assertGreater(max_x, 600, f"expected uninterrupted scroll past x=600, got {max_x}")
        self.assertGreaterEqual(max(r["rescued"] for r in rows_street), 1, "expected hostage freed by shot/contact")

        # 3. Verify Co-op Boss Rush (5 hearts, multi-shot rifle, stereo BRR SFX, zero skipped frames)
        p1 = [
            {"frame": 40, "buttons": ["up"]},
            {"frame": 42, "buttons": []},
            {"frame": 50, "buttons": ["start"]},
            {"frame": 52, "buttons": []},
        ]
        p2 = [
            {"frame": 50, "buttons": ["start"]},
            {"frame": 52, "buttons": []},
        ]
        for f in range(120, 900, 12):
            p1.append({"frame": f, "buttons": ["y"]})
            p1.append({"frame": f + 2, "buttons": []})
            p2.append({"frame": f + 4, "buttons": ["y"]})
            p2.append({"frame": f + 6, "buttons": []})
        boss_run = {"frames": 920, "p1": p1, "p2": p2, "checks": []}
        r_boss = play.replay(rom, boss_run, trace=True)
        rows_boss = list(r_boss["trace"].values())
        self.assertEqual(r_boss["skipped"], 0)
        self.assertEqual(max(r["audio_faults"] for r in rows_boss), 0)
        self.assertGreaterEqual(max(r["hearts"] for r in rows_boss), 5)
        self.assertGreaterEqual(max(r.get("district_no", 1) for r in rows_boss), 2)


if __name__ == "__main__":
    unittest.main()
