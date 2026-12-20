"""Scrolling Action Platformer runtime (scene_platformer) and Cobalt Dash showcase tests."""
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import contract
import native
import play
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


class PlatformerTests(unittest.TestCase):
    def test_cobalt_dash_build_export_and_3_zone_clear(self):
        proc = subprocess.run(
            [str(ROOT / "tools/build-examples"), "cobalt-dash"],
            cwd=ROOT,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        ex = json.loads(proc.stdout)
        self.assertEqual(proc.returncode, 0, ex)
        self.assertTrue(ex["ok"], ex)
        self.assertTrue((ROOT / "roms/Cobalt-Dash.sfc").is_file())

        rc, test_out = run_cli("test", "--project", "games/cobalt-dash")
        self.assertEqual(rc, 0, test_out)
        self.assertTrue(test_out["ok"], test_out)
        sc = test_out["scenarios"]["dash"]
        self.assertEqual(sc["skipped"], 0, sc)
        self.assertEqual(sc["last"]["audio_faults"], 0, sc)
        self.assertEqual(sc["last"]["clear"], 1, sc)
        self.assertEqual(sc["last"]["saved"], 1, sc)
        self.assertEqual(sc["last"]["level"], 2, sc)

        rom = Path(ex["examples"]["cobalt-dash"]["rom"])
        rep = json.loads((ROOT / "games/cobalt-dash/replays/dash.json").read_text())
        strict_res = play.strict(rom, rep)
        self.assertTrue(strict_res["ok"], strict_res)

    def test_platformer_starter_is_a_kit_game_that_clears(self):
        # `cetras new --template platformer` makes the platformer kit: two original stages.
        game, replays = starters.build_preset(ROOT, "platformer", "HILL RUNNER")
        self.assertEqual(native.kit_for(game), "platformer")
        self.assertEqual(len(game["scene"]["platformer"]["stages"]), 2)
        self.assertNotIn("graphics", game["scene"])  # the kit draws its own stages
        play_case = replays["play.json"]
        self.assertIn("max_wait_scanline", play_case)
        self.assertTrue(play_case["invariants"])
        self.assertEqual(play_case["checks"][-1]["state"]["clear"], 1)

        (ROOT / ".cache").mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT / ".cache") as tmp:
            proj = Path(tmp) / "starter"
            rc, out = run_cli("new", str(proj), "--template", "platformer", "--title", "HILL RUNNER")
            self.assertEqual(rc, 0, out)
            rc, test_out = run_cli("test", "--project", str(proj))
            self.assertEqual(rc, 0, test_out)
            self.assertTrue(test_out["ok"], test_out)
            self.assertEqual(test_out["scenarios"]["play"]["skipped"], 0, test_out)
            self.assertIn("clear", test_out["scenarios"]["play"]["timing"])

    def test_new_enemy_kind_is_data_only(self):
        # A hopper that jumps every 40 updates and fires a 3-way spread, made
        # from game.json alone: no kit or core C changes.
        hopper = {
            "name": "hopper", "like": "drone", "hp": 3, "vx": 0,
            "sprite": {"tile": 64, "pal": 4},
            "states": [{"name": "hop", "move": {"mode": "hop", "jump": 6, "period": 40, "gravity": 1},
                        "fire": {"cooldown": 40, "count": 3, "spread": 1, "speed": 2}}],
        }
        # A pickup next to the player's spawn: collected on touch.
        cell = {"name": "cell", "like": "orb", "pickup": True, "harm": False, "damage": 1,
                "sprite": {"tile": 134, "pal": 3, "large": False}}
        (ROOT / ".cache").mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT / ".cache") as tmp:
            proj = Path(tmp) / "hopper"
            rc, out = run_cli("new", str(proj), "--template", "platformer", "--title", "HOP TEST")
            self.assertEqual(rc, 0, out)
            game = json.loads((proj / "game.json").read_text())
            spec = game["scene"]["platformer"]
            spec["kinds"] = [hopper, cell]
            spec["stages"][0]["enemies"] = [{"x": 232, "y": 176, "kind": "hopper"},
                                            {"x": 44, "y": 168, "kind": "cell"}]
            (proj / "game.json").write_text(json.dumps(game, indent=2))

            rc, built = run_cli("build", "--project", str(proj))
            self.assertEqual(rc, 0, built)
            rom = Path(built["rom"])
            trace = entity_trace(rom, 330, [("ct_ent_live", 2), ("ct_ent_kind", 2), ("ct_ent_y", 2),
                                            ("ct_shot_live", 8), ("ct_shot_vx", 8), ("ct_shot_vy", 8)])

        live = {f: t for f, t in trace.items() if t["ct_ent_live"][0]}
        self.assertGreater(len(live), 200)
        self.assertEqual({t["ct_ent_kind"][0] for t in live.values()}, {4})  # first kind after the built-ins
        cell_live = [t["ct_ent_live"][1] for f, t in sorted(trace.items()) if t["ct_ent_kind"][1] == 5]
        self.assertIn(1, cell_live)
        self.assertEqual(cell_live[-1], 0)  # collected, not shot or timed out
        ys = {f: t["ct_ent_y"][0] for f, t in live.items()}
        takeoffs = [f for f in sorted(ys) if f - 1 in ys and ys[f - 1] == 176 and ys[f] < 176]
        self.assertGreaterEqual(len(takeoffs), 4, ys)
        self.assertEqual({b - a for a, b in zip(takeoffs, takeoffs[1:])}, {40}, takeoffs)
        self.assertEqual(min(ys.values()), 176 - (6 + 5 + 4 + 3 + 2 + 1), ys)
        self.assertEqual(max(ys.values()), 176)
        # The first volley: three projectiles at once, aimed left at the
        # player, one level and one either side.
        volley = next(t for f, t in sorted(trace.items()) if sum(t["ct_shot_live"]) == 3)
        shots = [(vx, vy) for on, vx, vy in zip(volley["ct_shot_live"], volley["ct_shot_vx"], volley["ct_shot_vy"]) if on]
        self.assertEqual(sorted(shots), [(-2, -1), (-2, 0), (-2, 1)])

    def test_kind_references_are_checked(self):
        game, _ = starters.build_preset(ROOT, "platformer", "HILL RUNNER")
        spec = game["scene"]["platformer"]
        spec["stages"][0]["enemies"][0]["kind"] = "hopper"
        with self.assertRaisesRegex(ValueError, "unknown kind 'hopper'"):
            contract.check_game(game)
        spec["kinds"] = [{"name": "hopper", "states": [{"name": "a", "ticks": 10, "next": "b"}]}]
        with self.assertRaisesRegex(ValueError, "has no state 'b'"):
            contract.check_game(game)
        spec["kinds"][0]["states"].append({"name": "b", "move": {"mode": "bounce", "min": 300, "max": 360}})
        contract.check_game(game)


def entity_trace(rom, frames, arrays):
    """Read core entity arrays at every frame wait of an idle run that
    presses START at frame 25."""
    sym = rom.with_suffix(".sym").read_text()
    args = play.inputs(dict(frames=frames, p1=[{"frame": 25, "buttons": ["start"]}, {"frame": 28, "buttons": []}],
                            p2=[], checks=[]))
    peeks = []
    for name, count in arrays:
        peeks += ["--peek", f"{play.probe_address(sym, name)}:{2 * count:x}"]
    with tempfile.TemporaryDirectory() as t:
        play.run([play.LUNA, "state", rom, "--until-frame", str(frames), "--no-render",
                  "--peek-at", play.probe_address(sym, "ct_game_wait"), *peeks,
                  "--out", Path(t) / "state.json", *args], timeout=120)
        hits = json.loads((Path(t) / "state.json").read_text())["peek_hits"]
    out = {}
    for hit in hits:
        row = {}
        for (name, count), peek in zip(arrays, hit["peeks"]):
            row[name] = list(struct.unpack(f"<{count}h", bytes.fromhex(peek["bytes_hex"])))
        out.setdefault(hit["frame"], row)
    return out


if __name__ == "__main__":
    unittest.main()
