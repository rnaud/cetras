"""Dedicated unit and Luna emulator tests for the generalized scene_shmup subsystem and shmup starter."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import contract
import play
import scene_shmup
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


class ShmupUnit(unittest.TestCase):
    def test_generic_and_alias_kinds_compile_identically(self):
        generic, _ = starters.build_preset(ROOT, "shmup", "STAR SWEEP")
        contract.check_game(generic)

        # Replace generic kinds with legacy underwater aliases and verify identical compiled wave/boss tables.
        aliased = json.loads(json.dumps(generic))
        wmap = {"weaver": "jelly", "striker": "nautilus", "powerup": "pod"}
        bmap = {"spread": "leviathan", "swoop": "manta", "barrage": "kraken"}
        for st in aliased["scene"]["shmup"]["stages"]:
            st["boss"]["kind"] = bmap[st["boss"]["kind"]]
            for w in st["waves"]:
                w["kind"] = wmap[w["kind"]]
        contract.check_game(aliased)

        dec_g = list(scene_shmup.declarations(generic))
        dec_a = list(scene_shmup.declarations(aliased))
        self.assertEqual(dec_g, dec_a)

        # Verify custom tuning macros and describe() metadata
        joined = "\n".join(dec_g)
        self.assertIn("#define SHMUP_PLAYER_SPEED 2", joined)
        self.assertIn("#define SHMUP_CHARGE_TICKS 16", joined)
        self.assertIn("#define SHMUP_WAVE_DMG 4", joined)

        desc = scene_shmup.describe(generic)
        self.assertEqual(desc["stage_label"], "STAGE")
        self.assertEqual(desc["charge_ticks"], 16)
        self.assertEqual(len(desc["stages"]), 2)
        self.assertTrue(desc["saves"])

        # Omitting optional tuning macros keeps declarations minimal for backwards-compatible ROMs.
        minimal = json.loads(json.dumps(generic))
        for k in ("player_speed", "charge_ticks", "wave_damage", "stage_label", "clear_label", "clear_title", "clear_subtitle", "clear_banner", "clear_perfect", "clear_good"):
            minimal["scene"]["shmup"].pop(k, None)
        contract.check_game(minimal)
        dec_m = "\n".join(scene_shmup.declarations(minimal))
        self.assertNotIn("SHMUP_PLAYER_SPEED", dec_m)
        self.assertNotIn("SHMUP_CHARGE_TICKS", dec_m)
        self.assertNotIn("SHMUP_WAVE_DMG", dec_m)

    def test_schema_rejects_invalid_shmup_fields(self):
        game, _ = starters.build_preset(ROOT, "shmup", "STAR SWEEP")

        bad_wave = json.loads(json.dumps(game))
        bad_wave["scene"]["shmup"]["stages"][0]["waves"][0]["kind"] = "laser_cat"
        with self.assertRaises(ValueError):
            contract.check_game(bad_wave)

        bad_boss = json.loads(json.dumps(game))
        bad_boss["scene"]["shmup"]["stages"][0]["boss"]["kind"] = "dragon"
        with self.assertRaises(ValueError):
            contract.check_game(bad_boss)

        bad_speed = json.loads(json.dumps(game))
        bad_speed["scene"]["shmup"]["player_speed"] = 9
        with self.assertRaises(ValueError):
            contract.check_game(bad_speed)

        bad_charge = json.loads(json.dumps(game))
        bad_charge["scene"]["shmup"]["charge_ticks"] = 3
        with self.assertRaises(ValueError):
            contract.check_game(bad_charge)

    def test_starter_sprite_pack_integrity(self):
        pack_path = ROOT / "templates/scene/art/shmup_starter.json"
        self.assertTrue(pack_path.is_file())
        pack = json.loads(pack_path.read_text())
        self.assertEqual(pack.get("license"), "MIT")
        for pal in ("p1", "p2", "weapon", "enemy0", "enemy1", "fx"):
            self.assertIn(pal, pack["palettes"])
            self.assertEqual(len(pack["palettes"][pal]), 15)
        expected_dims = {
            "hero0": (32, 32), "hero1": (32, 32), "wave": (32, 32),
            "exp0": (32, 32), "exp1": (32, 32), "exp2": (32, 32),
            "enemy0": (32, 32), "enemy1": (32, 32), "powerup": (32, 32), "relic": (32, 32),
            "boss1": (64, 64), "boss2": (64, 64), "boss3": (64, 64),
            "shot16": (8, 16), "twin16": (8, 16), "orb16": (16, 16),
            "orb8": (8, 8), "spread8": (8, 8),
        }
        for name, (h, w) in expected_dims.items():
            rows = pack["sprites"][name]
            self.assertEqual((len(rows), len(rows[0])), (h, w), name)


class ShmupROM(unittest.TestCase):
    def test_starter_custom_tuning_coop_and_sram_resume(self):
        (ROOT / ".cache").mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT / ".cache") as tmp:
            root = Path(tmp)
            proj = root / "star_sweep"
            rc, out = run_cli("new", str(proj), "--template", "shmup", "--title", "STAR SWEEP")
            self.assertEqual(rc, 0, out)

            # 1. Default starter playthrough clears both 64x64 bosses with zero skipped updates
            rc, res = run_cli("test", "--project", str(proj))
            self.assertEqual(rc, 0, res)
            self.assertTrue(res["ok"], res)
            sc = res["scenarios"]["play"]
            self.assertEqual(sc["skipped"], 0, sc)
            self.assertEqual(sc["failures"], [], sc)
            self.assertGreater(sc["peak_pcm"], 0)

            # 2. Customize speed (3 px/tick), faster charge (10 ticks), heavier Wave Cannon (6 dmg), and SECTOR HUD label
            game = json.loads((proj / "game.json").read_text())
            game["scene"]["shmup"]["player_speed"] = 3
            game["scene"]["shmup"]["charge_ticks"] = 10
            game["scene"]["shmup"]["wave_damage"] = 6
            game["scene"]["shmup"]["stage_label"] = "SECTOR"
            (proj / "game.json").write_text(json.dumps(game, indent=2) + "\n")

            rc, built = run_cli("build", "--project", str(proj))
            self.assertEqual(rc, 0, built)
            rom = Path(built["rom"])

            # 3. Verify custom speed (3 px/tick vs default 2) + 10-tick Wave Cannon + Stage 1 SRAM save
            srm_file = root / "shmup_save.srm"

            class SaveOut:
                def options(self, folder):
                    return ["--peek", "OAM:0:220", "--srm-out", str(srm_file)]
                def collect(self, folder, state):
                    pass

            p1 = [
                {"frame": 40, "buttons": ["start"]},
                {"frame": 41, "buttons": ["right"]},
                {"frame": 51, "buttons": []},
            ]
            # Rapid fire through waves and boss, plus a fast 11-tick Wave Cannon charge
            for f in range(52, 206, 12):
                p1.append({"frame": f, "buttons": ["b"]})
                p1.append({"frame": f + 2, "buttons": []})
            p1.extend([
                {"frame": 210, "buttons": ["y"]},
                {"frame": 222, "buttons": []},
            ])
            for f in range(230, 340, 12):
                p1.append({"frame": f, "buttons": ["b"]})
                p1.append({"frame": f + 2, "buttons": []})
            stage1_case = {
                "frames": 350,
                "p1": p1,
                "p2": [{"frame": 40, "buttons": ["start"]}, {"frame": 41, "buttons": []}],
                "checks": [
                    # Moving right for 10 ticks at speed 3 puts x1 well ahead of speed 2 (44 + 30 = 74 + camera)
                    {"frame": 51, "state": {"players": 2, "level": 0}},
                    {"frame": 340, "state": {"players": 2, "level": 1, "upgrades": 15, "saved": 1, "clear": 0}},
                ],
            }
            rep = play.replay(rom, stage1_case, review=SaveOut())
            self.assertEqual(rep["failures"], [], rep)
            self.assertEqual(rep["skipped"], 0, rep)
            self.assertTrue(srm_file.is_file())
            # Also confirm player_speed=3 moved farther right than speed=2 would in 10 frames (44 + 30 + camera)
            speed_probe = {
                "frames": 54,
                "p1": [
                    {"frame": 40, "buttons": ["start"]},
                    {"frame": 41, "buttons": ["right"]},
                    {"frame": 51, "buttons": []},
                ],
                "p2": [],
                "checks": [],
            }
            rep_spd = play.replay(rom, speed_probe)
            # At speed=3 over 10 ticks, sub_x reaches 74 (vs 64 at speed=2); x1 = camera + sub_x >= 78
            self.assertGreaterEqual(rep_spd["last"]["x1"], 78, rep_spd["last"])

            # 4. Boot with X + Start from saved SRAM -> resumes directly at Stage 2 with Force Pod retained!
            class SaveIn:
                def __init__(self, path):
                    self.path = path
                def options(self, folder):
                    return ["--peek", "OAM:0:220", "--srm-in", str(self.path)]
                def collect(self, folder, state):
                    pass

            resume_case = {
                "frames": 70,
                "p1": [{"frame": 40, "buttons": ["x", "start"]}, {"frame": 41, "buttons": []}],
                "p2": [],
                "checks": [
                    {"frame": 55, "state": {"level": 1, "upgrades": 15, "saved": 1, "clear": 0}},
                ],
            }
            rep2 = play.replay(rom, resume_case, review=SaveIn(srm_file))
            self.assertEqual(rep2["failures"], [], rep2)
            self.assertEqual(rep2["skipped"], 0, rep2)

    def test_new_enemy_kind_is_data_only(self):
        # A lancer that glides in and fires orbs up and down at 1.5 px per
        # update, made from game.json alone: no kit or core C changes.
        lancer = {
            "name": "lancer", "like": "weaver", "hp": 3, "sprite": {"tile": 448, "pal": 3},
            "states": [{"name": "glide", "move": {"mode": "glide"}, "fire": {"cooldown": 40, "shots": [
                {"shot": "orb", "dx": -8, "vx": -3, "vy": -1, "mirror": "none"},
                {"shot": "orb", "dx": -8, "vx": -3, "vy": 1, "mirror": "none"}]}}],
        }
        (ROOT / ".cache").mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT / ".cache") as tmp:
            proj = Path(tmp) / "lancer"
            rc, out = run_cli("new", str(proj), "--template", "shmup", "--title", "LANCER TEST")
            self.assertEqual(rc, 0, out)
            game = json.loads((proj / "game.json").read_text())
            spec = game["scene"]["shmup"]
            spec["kinds"] = [lancer]
            spec["stages"][0]["waves"] = [{"frame": 16, "kind": "lancer", "y": 100, "speed": 1, "fire_rate": 30}]
            (proj / "game.json").write_text(json.dumps(game, indent=2))
            contract.check_game(game)

            rc, built = run_cli("build", "--project", str(proj))
            self.assertEqual(rc, 0, built)
            trace = play.entity_trace(Path(built["rom"]), 240, [
                ("ct_ent_live", 1), ("ct_ent_kind", 1), ("ct_ent_x", 1), ("ct_ent_y", 1), ("ct_ent_hp", 1),
                ("ct_shot_live", 12), ("ct_shot_x", 12), ("ct_shot_y", 12), ("ct_shot_vx", 12),
                ("ct_shot_vy", 12)], start=40)

        live = {f: t for f, t in trace.items() if t["ct_ent_live"][0]}
        self.assertGreater(len(live), 120)
        self.assertEqual({t["ct_ent_kind"][0] for t in live.values()}, {9})  # first kind after the built-ins
        self.assertEqual({t["ct_ent_y"][0] for t in live.values()}, {100})
        self.assertEqual({t["ct_ent_hp"][0] for t in live.values()}, {3})
        xs = [live[f]["ct_ent_x"][0] for f in sorted(live)]
        self.assertEqual({a - b for a, b in zip(xs, xs[1:])}, {1})  # the wave's speed
        frames = sorted(live)
        counts = [sum(1 for on in trace[f]["ct_shot_live"] if on) for f in frames]
        volleys = [f for f, a, b in zip(frames[1:], counts, counts[1:]) if b >= a + 2]
        self.assertGreaterEqual(len(volleys), 3, counts)
        self.assertEqual({b - a for a, b in zip(volleys, volleys[1:])}, {30}, volleys)  # the wave's rate
        first = trace[volleys[0]]
        shots = sorted((vx, vy) for on, vx, vy in zip(first["ct_shot_live"], first["ct_shot_vx"], first["ct_shot_vy"]) if on)
        self.assertEqual(shots, [(-3, -1), (-3, 1)])
        # Half pixels: after its first update (2 px left, 1 up) the upper orb
        # steps 1, 2, 1, 2 px left and 0, 1, 0, 1 px up.
        slot = next(i for i, (on, vy) in enumerate(zip(first["ct_shot_live"], first["ct_shot_vy"])) if on and vy < 0)
        path = [(trace[f]["ct_shot_x"][slot], trace[f]["ct_shot_y"][slot]) for f in range(volleys[0], volleys[0] + 5)]
        steps = [(a[0] - b[0], a[1] - b[1]) for a, b in zip(path, path[1:])]
        self.assertEqual(steps, [(1, 0), (2, 1), (1, 0), (2, 1)], path)


if __name__ == "__main__":
    unittest.main()
