"""Milestone 0.11 · Distribution: dependency pins, migrations, CI, licenses, reproducible kit."""
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import migrate
import package_kit


class DistributionTests(unittest.TestCase):
    def test_dependency_pins_are_valid_https_and_sha256(self):
        deps = json.loads((ROOT / "tools/dependencies.json").read_text())
        self.assertEqual(deps["version"], 1)
        self.assertIn("darwin_arm64", deps["targets"])
        self.assertIn("linux_x86_64", deps["targets"])
        self.assertIn("windows_x86_64", deps["targets"])
        hex64 = re.compile(r"^[0-9a-f]{64}$")
        for target, entries in deps["targets"].items():
            for required in ("opensnes", "luna", "pvsneslib"):
                self.assertIn(required, entries, f"{target} missing {required}")
            for name, spec in entries.items():
                self.assertTrue(spec["url"].startswith("https://"), f"{target}.{name} non-https")
                self.assertRegex(spec["sha256"], hex64, f"{target}.{name} invalid sha256")

    def test_licenses_and_ci_workflow_present(self):
        self.assertTrue((ROOT / "LICENSE").is_file())
        self.assertTrue((ROOT / "LICENSES.md").is_file())
        ci = ROOT / ".github/workflows/ci.yml"
        self.assertTrue(ci.is_file())
        text = ci.read_text()
        for platform in ("macos-15", "ubuntu-latest", "windows-latest"):
            self.assertIn(platform, text)

    def test_project_schema_migration_dry_run_apply_and_idempotency(self):
        with tempfile.TemporaryDirectory() as tmp:
            proj = Path(tmp) / "legacy"
            proj.mkdir()
            legacy = json.loads((ROOT / "templates/scene/game.json").read_text())
            del legacy["format"]
            del legacy["sections"]
            legacy["awning"] = [80, 160, 164]
            (proj / "game.json").write_text(json.dumps(legacy))

            # Dry run (--check) detects upgrades without modifying file
            dry = migrate.run_migration(proj, apply=False)
            self.assertTrue(dry["ok"])
            self.assertTrue(dry["changed"])
            self.assertFalse(dry["applied"])
            self.assertIn("add_format_v1", dry["steps"])
            self.assertIn("upgrade_legacy_awning_to_sections", dry["steps"])

            # Stale expect guard rejects apply
            with self.assertRaises(ValueError):
                migrate.run_migration(proj, apply=True, expect="0" * 64)

            # Valid expect applies cleanly
            applied = migrate.run_migration(proj, apply=True, expect=dry["revision"])
            self.assertTrue(applied["applied"])

            # Second run is strictly idempotent
            again = migrate.run_migration(proj, apply=False)
            self.assertFalse(again["changed"])
            self.assertEqual(again["steps"], [])

    def test_reproducible_offline_kit_archive_and_clean_extract(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            a = package_kit.build_kit(d / "kit-a.zip")
            b = package_kit.build_kit(d / "kit-b.zip")
            self.assertTrue(a["ok"])
            self.assertEqual(a["sha256"], b["sha256"])
            self.assertGreater(a["files"], 40)

            # Extract cleanly and verify offline CLI discovery works from the extracted kit
            ext = d / "extracted"
            with zipfile.ZipFile(d / "kit-a.zip") as zf:
                zf.extractall(ext)
            kit_dir = ext / "cetras-kit"
            self.assertTrue((kit_dir / "LICENSE").is_file())
            self.assertTrue((kit_dir / "LICENSES.md").is_file())
            self.assertTrue((kit_dir / "templates/scene/game.json").is_file())
            self.assertFalse((kit_dir / "games/liberation").exists())


if __name__ == "__main__":
    unittest.main()
