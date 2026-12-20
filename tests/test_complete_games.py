"""Milestone 0.9 · Multi-level progression, upgrades, combat, SRAM saves, ARAM audio & genre starters."""
import json
import math
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
import wave

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import audio_plan
import native
import play
import score
import starters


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


class CompleteGamesUnit(unittest.TestCase):
    def test_wav_to_brr_import_and_aram_planning(self):
        with tempfile.TemporaryDirectory() as tmp:
            wav_path = Path(tmp) / "lead.wav"
            with wave.open(str(wav_path), "wb") as w:
                w.setnchannels(1)
                w.setsampwidth(2)
                w.setframerate(32000)
                samples = [int(12000 * math.sin(2 * math.pi * i / 32)) for i in range(64)]
                w.writeframes(struct.pack("<" + "h" * len(samples), *samples))
            brr_data, meta = audio_plan.import_sample(wav_path, loop=True)
            self.assertEqual(len(brr_data) % 9, 0)
            self.assertEqual(meta["blocks"], 4)
            self.assertTrue(meta["loop"])
            audio_plan.validate_brr(brr_data, "lead")

            plan = audio_plan.plan_aram({"tone": 1350, "lead": brr_data, "bass": 36})
            self.assertEqual(plan["capacity_bytes"], 65536)
            self.assertGreater(plan["free_bytes"], 50000)
            self.assertEqual(plan["voices"]["sfx"]["high"]["ducks_music"], True)

            with self.assertRaisesRegex(ValueError, "giant"):
                audio_plan.plan_aram({"giant": 60000})

    def test_score_describe_includes_aram_plan(self):
        # Verify ARAM plan is embedded in score.describe for real multi-instrument scores.
        patch = json.loads((ROOT / "games/liberation/patches/montmartre-score.json").read_text())
        info = score.describe(patch["score"])
        self.assertIn("aram", info)
        self.assertEqual(info["aram"]["capacity_bytes"], 65536)
        self.assertGreater(info["aram"]["free_bytes"], 50000)


class CompleteGamesROM(unittest.TestCase):
    def test_genre_starters_and_interrupted_sram_saves_and_coop(self):
        (ROOT / ".cache").mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT / ".cache") as tmp:
            root = Path(tmp)

            # 1. Build and run every genre starter (each on its kit) with its own replay suite.
            for genre in starters.GENRES:
                proj = root / f"starter_{genre}"
                rc, out = run_cli("new", str(proj), "--template", genre, "--title", genre.upper())
                self.assertEqual(rc, 0, f"{genre} new failed: {out}")
                rc, out = run_cli("test", "--project", str(proj))
                self.assertEqual(rc, 0, f"{genre} test failed: {out}")
                self.assertTrue(out["ok"], f"{genre} not ok: {out}")

            # 2. Verify multi-level SRAM save persistence, interrupted-write recovery, corrupt-save reset, and co-op
            # on a two-level relic quest built on the generic scene runtime (the rpg starter is now the rpg kit).
            rpg = root / "relic_quest"
            rc, out = run_cli("new", str(rpg), "--template", "scene", "--title", "RELIC QUEST")
            self.assertEqual(rc, 0, out)
            gpath = rpg / "game.json"
            game = json.loads(gpath.read_text())

            def ent(eid, x, effect, frame, pal, **extra):
                e = {"id": eid, "x": x, "y": 174,
                     "collider": {"layer": "team", "half_width": 8, "half_height": 8},
                     "phases": [{"ticks": 24, "dx": 0, "dy": 0, "frame": frame,
                                 "effect": effect, "palette": pal}]}
                e.update(extra)
                return e

            orb = ent("orb", 104, "take", "on", 2, grants="shot")
            game["district"] = "RELIC QUEST"
            game["scene"].update(
                instruction="COLLECT RELICS AND SAVE",
                saves=True,
                combat={"enabled": True},
                objective={"collect": 1, "finish": "instant"},
                entities=[orb],
                levels=[
                    {"id": "glade", "name": "GLADE", "dialogue": "CLAIM THE BLAST RELIC",
                     "objective": {"collect": 1, "finish": "instant"}, "entities": [orb]},
                    {"id": "keep", "name": "KEEP", "dialogue": "DEFEAT THE GUARDIAN",
                     "objective": {"collect": 1, "finish": "instant"},
                     "entities": [ent("guardian", 148, "stomp", "off", 5, counts=True)]},
                ],
            )
            gpath.write_text(json.dumps(game, indent=2) + "\n")
            for replay in (rpg / "replays").glob("*.json"):
                replay.unlink()
            rc, build_out = run_cli("build", "--project", str(rpg))
            self.assertEqual(rc, 0, build_out)
            rom = Path(build_out["rom"])
            srm = root / "rpg.srm"

            # Run Level 0 -> pick up orb (shot upgrade) -> auto-advance & save Level 1 to SRAM.
            save_run = {
                "frames": 100,
                "p1": [
                    {"frame": 40, "buttons": ["start"]},
                    {"frame": 41, "buttons": ["right"]},
                ],
                "p2": [],
                "checks": [
                    {"frame": 90, "state": {"level": 1, "upgrades": 8, "saved": 1, "clear": 0}},
                ],
            }
            srm_file = root / "save1.srm"

            class SaveOut:
                def options(self, folder):
                    return ["--peek", "OAM:0:220", "--srm-out", str(srm_file)]
                def collect(self, folder, state):
                    pass

            res = play.replay(rom, save_run, review=SaveOut())
            self.assertEqual(res["failures"], [], res)
            self.assertTrue(srm_file.is_file())
            raw_sram = bytearray(srm_file.read_bytes())

            # Simulate an interrupted write corrupting the inactive slot (slot 0) while slot 1 stays intact!
            corrupted_partial = bytearray(raw_sram)
            corrupted_partial[0:8] = b"\xff\x00\xaa\x55\x11\x22\x33\x44"
            partial_srm = root / "partial.srm"
            partial_srm.write_bytes(corrupted_partial)

            class SaveIn:
                def __init__(self, path):
                    self.path = path
                def options(self, folder):
                    return ["--peek", "OAM:0:220", "--srm-in", str(self.path)]
                def collect(self, folder, state):
                    pass

            # Boot with X + Start from partial-corrupt SRAM -> resumes Level 1 with shot upgrade (8)!
            resume_case = {
                "frames": 120,
                "p1": [
                    {"frame": 40, "buttons": ["x", "start"]},
                    {"frame": 41, "buttons": []},
                    {"frame": 50, "buttons": ["y"]},
                    {"frame": 51, "buttons": []},
                ],
                "p2": [],
                "checks": [
                    {"frame": 45, "state": {"level": 1, "upgrades": 8, "saved": 1, "clear": 0}},
                    {"frame": 110, "state": {"level": 1, "shots_fired": 1, "clear": 1}},
                ],
            }
            res = play.replay(rom, resume_case, review=SaveIn(partial_srm))
            self.assertEqual(res["failures"], [], res)

            # Corrupt BOTH slots -> clean fresh boot at level 0 with saved == 0!
            totally_corrupt = root / "corrupt.srm"
            totally_corrupt.write_bytes(b"\xff" * len(raw_sram))
            fresh_case = {
                "frames": 60,
                "p1": [{"frame": 40, "buttons": ["x", "start"]}],
                "p2": [],
                "checks": [
                    {"frame": 50, "state": {"level": 0, "upgrades": 0, "saved": 0, "clear": 0}},
                ],
            }
            res = play.replay(rom, fresh_case, review=SaveIn(totally_corrupt))
            self.assertEqual(res["failures"], [], res)

            # Co-op multi-level run on the relic quest (both P1 and P2 active from title)!
            coop_case = {
                "frames": 180,
                "p1": [
                    {"frame": 40, "buttons": ["start"]},
                    {"frame": 41, "buttons": ["right"]},
                    {"frame": 90, "buttons": ["y"]},
                    {"frame": 91, "buttons": []},
                ],
                "p2": [
                    {"frame": 40, "buttons": ["start", "right"]},
                    {"frame": 80, "buttons": []},
                ],
                "checks": [
                    {"frame": 45, "state": {"players": 2, "level": 0}},
                    {"frame": 160, "state": {"players": 2, "level": 1, "upgrades": 8, "clear": 1}},
                ],
            }
            res = play.replay(rom, coop_case)
            self.assertEqual(res["failures"], [], res)


if __name__ == "__main__":
    unittest.main()
