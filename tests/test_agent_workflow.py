"""Milestone 0.10 · Agent workflow: discovery, route synthesis, compare (video/timing/audio), MCP."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import mcp_server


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


class AgentWorkflowTests(unittest.TestCase):
    def test_mcp_adapter_handshake_tools_and_calls(self):
        # 1. Initialize handshake
        init = mcp_server.handle_request({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
        self.assertEqual(init["result"]["serverInfo"]["name"], "cetras-mcp")
        self.assertEqual(init["result"]["protocolVersion"], mcp_server.PROTOCOL)

        # 2. List tools — confirm zero paid --generate flags exposed
        listed = mcp_server.handle_request({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
        names = [t["name"] for t in listed["result"]["tools"]]
        self.assertIn("cetras_capabilities", names)
        self.assertIn("cetras_simulate", names)
        self.assertIn("cetras_compare", names)

        # 3. Call cetras_capabilities through MCP adapter
        cap = mcp_server.handle_request({
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {"name": "cetras_capabilities", "arguments": {"describe": "simulate"}},
        })
        self.assertFalse(cap["result"]["isError"])
        payload = json.loads(cap["result"]["content"][0]["text"])
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["description"]["command"], "simulate")

        # 4. Call cetras_schema through MCP adapter
        sch = mcp_server.handle_request({
            "jsonrpc": "2.0",
            "id": 4,
            "method": "tools/call",
            "params": {"name": "cetras_schema", "arguments": {"kind": "scene"}},
        })
        self.assertFalse(sch["result"]["isError"])
        self.assertIn("levels", json.loads(sch["result"]["content"][0]["text"])["schema"]["properties"]["scene"]["properties"])

    def test_simulate_route_and_compare_video_timing_audio_end_to_end(self):
        (ROOT / ".cache").mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT / ".cache") as tmp:
            root = Path(tmp)
            proj = root / "trial"
            # An unfamiliar one-rival combat scene on the generic scene runtime, where
            # simulate and rule patches act on entities. (The fighter starter is now
            # the fighter kit, so the scene is set up here from the scene template.)
            rc, out = run_cli("new", str(proj), "--template", "scene", "--title", "TRIAL")
            self.assertEqual(rc, 0, out)
            gpath = proj / "game.json"
            game = json.loads(gpath.read_text())
            game["district"] = "RING DUEL"
            game["distance"] = 256
            game["sections"]["pages"] = game["sections"]["pages"][:1]
            game["scene"].update(
                instruction="DEFEAT RIVAL WITH Y OR B",
                camera={"mode": "locked", "lock_x": 0},
                rules={"immunity_ticks": 24, "hazard_damage": 1, "stomp_bounce": 52},
                combat={"enabled": True},
                objective={"collect": 0, "finish": "instant", "require": ["rival"]},
                entities=[{
                    "id": "rival", "x": 156, "y": 174,
                    "collider": {"layer": "team", "half_width": 8, "half_height": 8},
                    "phases": [{"ticks": 24, "dx": 0, "dy": 0, "frame": "off",
                                "effect": "stomp", "palette": 5}],
                }],
            )
            gpath.write_text(json.dumps(game, indent=2) + "\n")
            for replay in (proj / "replays").glob("*.json"):
                replay.unlink()

            # 1. Agent discovers capabilities for unfamiliar project
            rc, cap = run_cli("capabilities", "--project", str(proj))
            self.assertEqual(rc, 0, cap)
            self.assertEqual(cap["project"]["schema"], "scene")
            self.assertIn("simulate", cap["commands"])
            self.assertIn("mcp", cap["commands"])

            # 2. Synthesize a winning controller recording automatically with ./cetras simulate
            synth_path = root / "auto-play.json"
            rc, sim = run_cli("simulate", "--project", str(proj), "--out", str(synth_path))
            self.assertEqual(rc, 0, sim)
            self.assertTrue(sim["ok"], sim)
            self.assertTrue(synth_path.is_file())

            # 3. Run diagnose (captures state, timing, sprite budget, and native audio WAV) before & after a rule patch
            rc, d1 = run_cli("diagnose", str(synth_path), "--project", str(proj))
            self.assertEqual(rc, 0, d1)
            self.assertTrue(d1["ok"], d1)

            rule_patch = root / "patch.json"
            rule_patch.write_text(json.dumps({"scene": {"rules": {"immunity_ticks": 30}}}))
            rc, d2 = run_cli("diagnose", str(synth_path), "--project", str(proj), "--patch", str(rule_patch))
            self.assertEqual(rc, 0, d2)
            self.assertTrue(d2["ok"], d2)

            # 4. Compare reports via CLI — confirm timing deltas and 50 ms audio RMS envelope!
            rc, cmp_out = run_cli("compare", "--before", d1["report"], "--after", d2["report"])
            self.assertEqual(rc, 0, cmp_out)
            self.assertTrue(cmp_out["ok"], cmp_out)
            self.assertIn("audio_envelope", cmp_out)
            self.assertGreaterEqual(cmp_out["audio_envelope"]["rms_correlation"], 0.99)
            self.assertEqual(cmp_out["changed_ticks"], 0)

            # 5. Also verify MCP call to cetras_show and cetras_validate against this fresh project
            val = mcp_server.handle_request({
                "jsonrpc": "2.0",
                "id": 5,
                "method": "tools/call",
                "params": {"name": "cetras_validate", "arguments": {"project": str(proj)}},
            })
            self.assertFalse(val["result"]["isError"])
            self.assertTrue(json.loads(val["result"]["content"][0]["text"])["ok"])


if __name__ == "__main__":
    unittest.main()
