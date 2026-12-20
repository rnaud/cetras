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
        case = dict(frames=110, p1=[], p2=[], checks=[dict(frame=15, state=corelib.EXPECTED),
                                                        dict(frame=40, state=corelib.EXPECTED_PHASE2),
                                                        dict(frame=65, state=corelib.EXPECTED_PHASE3),
                                                        dict(frame=105, state=corelib.EXPECTED_PHASE4)])
        result = play.replay(self.rom, case)
        self.assertEqual(result["failures"], [])
        self.assertEqual(result["skipped"], 0)

    def test_scanline_budget_fails_when_exceeded(self):
        case = dict(frames=30, p1=[], p2=[], checks=[], max_wait_scanline=1)
        result = play.replay(self.rom, case)
        self.assertTrue(any("exceeds budget" in str(f) for f in result["failures"]), result["failures"])
        case["max_wait_scanline"] = 261
        self.assertEqual(play.replay(self.rom, case)["failures"], [])

    def test_invariants_check_every_update(self):
        base = dict(frames=30, p1=[], p2=[], checks=[])
        ok = play.replay(self.rom, dict(base, invariants=[dict(state="ticks", never_decreases=True),
                                                           dict(state="clear", min=1, max=1)]))
        self.assertEqual(ok["failures"], [])
        bad = play.replay(self.rom, dict(base, invariants=[dict(state="ticks", max=5)]))
        self.assertTrue(any(isinstance(f, dict) and f.get("observed") == 6 for f in bad["failures"]),
                        bad["failures"])



class ReplayInputs(unittest.TestCase):
    def case(self, *frames):
        return {"frames": 100, "p1": [{"frame": f, "buttons": []} for f in frames],
                "p2": [], "checks": []}

    def test_event_past_the_end_says_so(self):
        with self.assertRaisesRegex(ValueError, "past the end of the replay"):
            play.inputs(self.case(10, 100))

    def test_out_of_order_events_say_so(self):
        with self.assertRaisesRegex(ValueError, "must increase"):
            play.inputs(self.case(20, 10))


if __name__ == "__main__":
    unittest.main()
