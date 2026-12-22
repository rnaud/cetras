"""tools/run-tests must run every test exactly once, however it is split up."""
import importlib.machinery
import importlib.util
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


def load(name):
    """A tool without .py in its name, as a module."""
    loader = importlib.machinery.SourceFileLoader(name.replace("-", "_"), str(ROOT / "tools" / name))
    module = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
    keep, sys.dont_write_bytecode = sys.dont_write_bytecode, True
    try:
        loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = keep
    return module


class RunTests(unittest.TestCase):
    def test_shards_hold_every_discovered_test_once(self):
        runner = load("run-tests")
        found = list(runner.tests_in(unittest.TestLoader().discover(str(ROOT / "tests"))))
        units, weight = runner.discover()
        self.assertEqual(sum(units.values()), len(found))
        for parts in (1, 3, 4):
            split = [u for i in range(parts) for u in runner.shard(units, weight, i + 1, parts)]
            self.assertEqual(sorted(split), sorted(units))
            self.assertEqual(len(split), len(set(split)))

    def test_a_kept_rom_is_tied_to_its_recipe_and_platform(self):
        build = load("build-examples")
        spec = dict(args=["build"], ref="a" * 40, sha256="0" * 64)
        key = build.reuse_key(spec, "linux_x86_64")
        self.assertEqual(key, build.reuse_key(dict(spec), "linux_x86_64"))
        for other, host in ((dict(spec, ref="b" * 40), "linux_x86_64"), (dict(spec, sha256="1" * 64), "linux_x86_64"),
                            (dict(spec, args=["build", "--pv"]), "linux_x86_64"), (spec, "darwin_arm64")):
            self.assertNotEqual(key, build.reuse_key(other, host))
        with tempfile.TemporaryDirectory() as tmp:
            run = subprocess.run([sys.executable, str(ROOT / "tools/build-examples"), "--reuse", tmp],
                                 capture_output=True, text=True)
        self.assertNotEqual(run.returncode, 0)
        self.assertIn("--reuse needs --check", run.stderr)


if __name__ == "__main__":
    unittest.main()
