"""Zero-Fork 1.0 Trial: build a custom game with JSON + src/hooks.h without touching engine/."""
import hashlib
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


class ZeroForkTrialTests(unittest.TestCase):
    def test_new_project_with_json_edit_native_hook_and_reproducible_release(self):
        """Prove a creator can ship a customized SNES ROM + release bundle without forking engine/."""
        (ROOT / ".cache").mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT / ".cache") as tmp:
            proj = Path(tmp) / "zero_fork_game"
            # 1. Scaffold a brand-new project on the generic scene runtime (the one
            #    that runs project hooks; genre kits own their whole frame loop)
            rc, out = run_cli("new", str(proj), "--template", "scene", "--title", "ZERO FORK")
            self.assertEqual(rc, 0, out)
            self.assertTrue(out["ok"], out)

            # 2. Customize game.json without breaking the starter route
            gpath = proj / "game.json"
            game = json.loads(gpath.read_text())
            game["scene"]["instruction"] = "ZERO FORK EDIT"
            gpath.write_text(json.dumps(game, indent=2) + "\n")

            # 3. Attach a native C hook in src/hooks.h (grants a custom bonus score tick without editing engine/)
            src_dir = proj / "src"
            src_dir.mkdir(exist_ok=True)
            (src_dir / "hooks.h").write_text(
                "/* Project-local native hook: zero engine/ edits required. */\n"
                "static u16 zf_ticks;\n"
                "#define PROJECT_RESET() do { zf_ticks = 0; } while (0)\n"
                "#define PROJECT_TICK() do { if (!title && !clear) { zf_ticks++; bonus = zf_ticks; } } while (0)\n"
            )

            # 4. Run full Luna verification on the customized project
            rc, test_out = run_cli("test", "--project", str(proj))
            self.assertEqual(rc, 0, test_out)
            self.assertTrue(test_out["ok"], test_out)
            sc = test_out["scenarios"]["run"]
            self.assertEqual(sc["skipped"], 0, sc)
            self.assertEqual(sc["last"]["taken"], 3, sc)
            self.assertGreater(sc["last"]["bonus"], 50, "PROJECT_TICK native hook did not execute")

            # 5. Export reproducible release bundle twice and verify identical SHA-256
            rel1 = Path(tmp) / "rel1"
            rel2 = Path(tmp) / "rel2"
            rc1, r1 = run_cli("release", str(rel1), "--project", str(proj))
            self.assertEqual(rc1, 0, r1)
            self.assertTrue(r1["ok"], r1)
            rc2, r2 = run_cli("release", str(rel2), "--project", str(proj))
            self.assertEqual(rc2, 0, r2)
            self.assertTrue(r2["ok"], r2)
            rom1 = Path(r1["rom"])
            rom2 = Path(r2["rom"])
            self.assertEqual(
                hashlib.sha256(rom1.read_bytes()).hexdigest(),
                hashlib.sha256(rom2.read_bytes()).hexdigest(),
            )


if __name__ == "__main__":
    unittest.main()
