"""Core library: the self-test ROM and the replay timing budget."""
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import corelib
import play


class CoreROM(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.rom, cls.report = corelib.build_test(cls.tmp.name)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_every_module_check_passes(self):
        case = dict(frames=45, p1=[], p2=[], checks=[dict(frame=15, state=corelib.EXPECTED),
                                                       dict(frame=40, state=corelib.EXPECTED_PHASE2)])
        result = play.replay(self.rom, case)
        self.assertEqual(result["failures"], [])
        self.assertEqual(result["skipped"], 0)

    def test_scanline_budget_fails_when_exceeded(self):
        case = dict(frames=30, p1=[], p2=[], checks=[], max_wait_scanline=1)
        result = play.replay(self.rom, case)
        self.assertTrue(any("exceeds budget" in str(f) for f in result["failures"]), result["failures"])
        case["max_wait_scanline"] = 261
        self.assertEqual(play.replay(self.rom, case)["failures"], [])


if __name__ == "__main__":
    unittest.main()
