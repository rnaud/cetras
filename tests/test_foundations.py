"""Milestone 0.7 · Engine foundations verification (scene rules, enemies, hooks, native)."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import components
import contract
import project_code
import scene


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


class FoundationsUnit(unittest.TestCase):
    def base_scene(self):
        return json.loads((ROOT / "templates/scene/game.json").read_text())

    def test_triggers_stomp_until_rules_camera_and_require_compile(self):
        game = self.base_scene()
        game["scene"]["rules"] = {"immunity_ticks": 25, "hazard_damage": 2, "stomp_bounce": 54}
        game["scene"]["camera"] = {
            "mode": "deadzone",
            "left_margin": 48,
            "right_margin": 160,
            "min_x": 0,
            "max_x": 256,
            "max_speed": 6,
        }
        game["scene"]["entities"] = [
            {
                "id": "switch",
                "x": 96,
                "y": 174,
                "collider": {"layer": "team", "half_width": 8, "half_height": 8},
                "phases": [{"ticks": 24, "dx": 0, "dy": 0, "frame": "on", "effect": "trigger", "palette": 4}],
            },
            {
                "id": "gate",
                "x": 150,
                "y": 174,
                "collider": {"layer": "team", "half_width": 8, "half_height": 8},
                "phases": [{"ticks": 24, "dx": 0, "dy": 0, "frame": "off", "effect": "hurt", "palette": 3}],
                "until": "switch",
            },
            {
                "id": "hopper",
                "x": 220,
                "y": 174,
                "collider": {"layer": "team", "half_width": 8, "half_height": 8},
                "phases": [
                    {"ticks": 20, "dx": -1, "dy": 0, "frame": "off", "effect": "stomp", "palette": 5},
                    {"ticks": 20, "dx": 1, "dy": 0, "frame": "off", "effect": "stomp", "palette": 5},
                ],
                "counts": True,
            },
            {
                "id": "medkit",
                "x": 290,
                "y": 174,
                "collider": {"layer": "team", "half_width": 7, "half_height": 7},
                "phases": [{"ticks": 24, "dx": 0, "dy": 0, "frame": "on", "effect": "heal"}],
            },
        ]
        game["scene"]["objective"] = {"collect": 1, "finish": "instant", "require": ["switch", "hopper"]}
        contract.check_game(game)
        info = scene.describe(game)
        self.assertEqual(info["rules"], {"immunity_ticks": 25, "hazard_damage": 2, "stomp_bounce": 54})
        self.assertEqual(info["objective"]["require_mask"], 1 | 4)
        self.assertEqual(info["entities"][1]["until"], 1)
        self.assertFalse(info["entities"][0]["collectible"])
        self.assertTrue(info["entities"][0]["event"])
        self.assertTrue(info["entities"][2]["collectible"])
        decls = "\n".join(scene.declarations(game))
        for expected in (
            "#define SCENE_IMMUNITY 25",
            "#define SCENE_DAMAGE 2",
            "#define SCENE_BOUNCE 54",
            "#define SCENE_REQUIRE 5",
            "#define SCENE_CAM_MODE 3",
            "#define SCENE_UNTIL 1",
            "#define SCENE_COUNTS 1",
            "#define SCENE_PALETTES 1",
        ):
            self.assertIn(expected, decls)

    def test_scene_validation_rejects_bad_rules_camera_and_dependencies(self):
        game = self.base_scene()
        # collect=0 with no require fails
        bad_obj = json.loads(json.dumps(game))
        bad_obj["scene"]["objective"] = {"collect": 0, "finish": "instant"}
        with self.assertRaises(ValueError):
            scene.describe(bad_obj)
        # deadzone left >= right fails
        bad_cam = json.loads(json.dumps(game))
        bad_cam["scene"]["camera"] = {"mode": "deadzone", "left_margin": 160, "right_margin": 160}
        with self.assertRaises(ValueError):
            scene.describe(bad_cam)
        # self until fails
        bad_until = json.loads(json.dumps(game))
        bad_until["scene"]["entities"][0]["until"] = "key"
        with self.assertRaises(ValueError):
            scene.describe(bad_until)
        # counts on non-collectible trigger fails
        bad_counts = json.loads(json.dumps(game))
        bad_counts["scene"]["entities"][1]["counts"] = True
        with self.assertRaises(ValueError):
            scene.describe(bad_counts)

    def test_components_extraction_preserves_resolved_entities(self):
        game = self.base_scene()
        proposal = components.propose(game, {})
        self.assertGreater(proposal["scene"]["programs"]["table_bytes_saved"], 0)
        self.assertEqual(len(proposal["patch"]["scene"]["components"]["colliders"]), 1)

    def test_project_code_validation(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            (p / "src").mkdir()
            (p / "src/helper.c").write_text("void f(void) {}\n")
            with self.assertRaises(ValueError):
                project_code.sources(p, {"title": "DEMO"})
            (p / "src/hooks.h").write_text("#define PROJECT_TICK() do {} while (0)\n")
            src = project_code.sources(p, {"title": "DEMO"})
            self.assertIn("hooks.h", src)
            self.assertIn("helper.c", src)


class FoundationsROM(unittest.TestCase):
    def test_starters_data_driven_enemy_and_rule_and_native_hooks(self):
        (ROOT / ".cache").mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT / ".cache") as tmp:
            root = Path(tmp)

            # 1. Fresh Circuit starter builds and passes.
            circuit_dir = root / "circuit"
            rc, out = run_cli("new", str(circuit_dir), "--template", "circuit", "--title", "CIRCUIT")
            self.assertEqual(rc, 0, out)
            rc, out = run_cli("test", "--project", str(circuit_dir))
            self.assertEqual(rc, 0, out)
            self.assertTrue(out["ok"], out)

            # 2. Fresh Standalone Native starter (Volt Vault: C + 65816 burst.asm) builds and passes.
            native_dir = root / "vault"
            rc, out = run_cli("new", str(native_dir), "--template", "native", "--title", "VOLT VAULT")
            self.assertEqual(rc, 0, out)
            rc, out = run_cli("test", "--project", str(native_dir))
            self.assertEqual(rc, 0, out)
            self.assertTrue(out["ok"], out)

            # 3. Fresh Scene starter (Relay) + linked components patch builds and passes.
            relay_dir = root / "relay"
            rc, out = run_cli("new", str(relay_dir), "--template", "scene", "--title", "RELAY")
            self.assertEqual(rc, 0, out)
            rc, out = run_cli("test", "--project", str(relay_dir))
            self.assertEqual(rc, 0, out)
            self.assertTrue(out["ok"], out)
            rc, out = run_cli("test", "--project", str(relay_dir), "--patch", "docs/relay-linked.json")
            self.assertEqual(rc, 0, out)
            self.assertTrue(out["ok"], out)

            # 4. Change rules + add a defeatable enemy + switch trigger WITHOUT editing shared C!
            mod_patch = root / "rule-and-enemy.json"
            mod_patch.write_text(json.dumps({
                "scene": {
                    "rules": {"hazard_damage": 2, "immunity_ticks": 20, "stomp_bounce": 50},
                    "camera": {"mode": "deadzone", "left_margin": 48, "right_margin": 152, "max_speed": 6},
                    "objective": {"collect": 1, "finish": "instant", "require": ["hopper"]},
                    "entities": [
                        {
                            "id": "breaker",
                            "x": 92,
                            "y": 174,
                            "collider": {"layer": "team", "half_width": 8, "half_height": 8},
                            "phases": [{"ticks": 24, "dx": 0, "dy": 0, "frame": "on", "effect": "trigger", "palette": 4}],
                        },
                        {
                            "id": "barrier",
                            "x": 140,
                            "y": 174,
                            "collider": {"layer": "team", "half_width": 8, "half_height": 8},
                            "phases": [{"ticks": 24, "dx": 0, "dy": 0, "frame": "off", "effect": "hurt", "palette": 3}],
                            "until": "breaker",
                        },
                        {
                            "id": "hopper",
                            "x": 196,
                            "y": 174,
                            "collider": {"layer": "team", "half_width": 8, "half_height": 8},
                            "phases": [
                                {"ticks": 16, "dx": 0, "dy": 0, "frame": "off", "effect": "stomp", "palette": 5},
                            ],
                        },
                        {
                            "id": "relic",
                            "x": 260,
                            "y": 174,
                            "collider": {"layer": "team", "half_width": 8, "half_height": 8},
                            "phases": [{"ticks": 24, "dx": 0, "dy": 0, "frame": "on", "effect": "take", "palette": 2}],
                            "after": "hopper",
                        },
                    ],
                }
            }))
            # Replay A: touch breaker (deactivates barrier, taken stays 0), jump & stomp hopper, collect relic -> clear!
            win_replay = root / "stomp-win.json"
            win_replay.write_text(json.dumps({
                "frames": 220,
                "p1": [
                    {"frame": 40, "buttons": ["start"]},
                    {"frame": 41, "buttons": ["right"]},
                    # Jump at f=85 (x=128) so descent crosses hopper at x=196 around f=119!
                    {"frame": 85, "buttons": ["right", "b"]},
                    {"frame": 86, "buttons": ["right"]},
                ],
                "p2": [],
                "checks": [
                    # After touching breaker at x=92 (around f=67): events bit 0 set, taken=0, barrier bit 1 deactivated!
                    {"frame": 72, "state": {"events": 1, "taken": 0, "live": 4, "hearts": 2, "clear": 0}},
                    # By f=200: hopper stomped (bit 2) and relic taken (bit 3) -> events=13, taken=1, clear=1!
                    {"frame": 200, "state": {"events": 13, "taken": 1, "hearts": 2, "clear": 1, "grade": 3}},
                ],
            }))
            rc, out = run_cli("replay", str(win_replay), "--project", str(relay_dir), "--patch", str(mod_patch))
            self.assertEqual(rc, 0, out)
            self.assertTrue(out["ok"], out)
            self.assertEqual(out["skipped"], 0)

            # Replay B: walk straight into hopper without jumping -> new rule hazard_damage=2 causes immediate 1-hit loss!
            loss_replay = root / "rule-loss.json"
            loss_replay.write_text(json.dumps({
                "frames": 160,
                "p1": [
                    {"frame": 40, "buttons": ["start"]},
                    {"frame": 41, "buttons": ["right"]},
                ],
                "p2": [],
                "checks": [
                    {"frame": 145, "state": {"hearts": 0, "lost": 1, "clear": 0}},
                ],
            }))
            rc, out = run_cli("replay", str(loss_replay), "--project", str(relay_dir), "--patch", str(mod_patch))
            self.assertEqual(rc, 0, out)
            self.assertTrue(out["ok"], out)

            # 5. Native hooks (src/hooks.h + 65816 assembly) extending the shared loop!
            hook_dir = root / "hooked"
            rc, out = run_cli("new", str(hook_dir), "--template", "scene", "--title", "HOOKED")
            self.assertEqual(rc, 0, out)
            (hook_dir / "src").mkdir()
            (hook_dir / "src/bump.asm").write_text(
                '.section ".text.hook_bump" superfree\n'
                '.accu 16\n'
                '.index 16\n'
                'hook_bump:\n'
                '    rep #$30\n'
                '    lda 4,s\n'
                '    clc\n'
                '    adc #1\n'
                '    sta.b tcc__r0\n'
                '    rtl\n'
                '.ends\n'
            )
            (hook_dir / "src/hooks.h").write_text(
                'extern u16 hook_bump(u16 value);\n'
                'static u16 hook_ticks, hook_vblanks;\n'
                '#define PROJECT_RESET() do { hook_ticks = 0; hook_vblanks = 0; } while (0)\n'
                '#define PROJECT_TICK() do { if (!title && !paused && !clear) hook_ticks = hook_bump(hook_ticks); } while (0)\n'
                '#define PROJECT_DRAW() do { telemetry[69] = hook_ticks; telemetry[70] = hook_vblanks; } while (0)\n'
                '#define PROJECT_VBLANK() do { hook_vblanks++; } while (0)\n'
            )
            hook_replay = root / "hook-check.json"
            hook_replay.write_text(json.dumps({
                "frames": 80,
                "p1": [{"frame": 40, "buttons": ["start"]}],
                "p2": [],
                "checks": [
                    # 20 active ticks after frame 40 start -> last_actor (telemetry[69]) == 20!
                    {"frame": 60, "state": {"last_actor": 20, "title": 0, "clear": 0}},
                ],
            }))
            rc, out = run_cli("replay", str(hook_replay), "--project", str(hook_dir))
            self.assertEqual(rc, 0, out)
            self.assertTrue(out["ok"], out)
            self.assertEqual(out["skipped"], 0)


if __name__ == "__main__":
    unittest.main()
