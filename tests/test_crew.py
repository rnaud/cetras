"""Offline invariants for a two-controller, four-person roster."""
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
GAME = ROOT/"games/liberation"
sys.path.insert(0, str(GAME/"check"))
import tour
import campaign
import crew
import port_paris
import roster


def patch(name="crew"):
    return tour.read(GAME/"patches"/f"paris-{name}.json")


def plan():
    return campaign.config(GAME, patch())


class CrewTests(unittest.TestCase):
    def test_opt_in_keeps_prior_routes(self):
        self.assertEqual(port_paris.selectable(patch("album")), patch())
        spec = plan()
        old = campaign.config(GAME, patch("album"))
        new = campaign.snapshot(GAME, spec)["replays"]
        for name in ("swap", "matching"):
            self.assertIn("hero1", new.pop(name)["checks"][0]["state"])
        self.assertEqual(len(new), 49)
        self.assertEqual(new, campaign.snapshot(GAME, old)["replays"])
        spec["gallery"].pop("roster")
        self.assertEqual(spec["extra_suites"].pop(), "crew")
        self.assertEqual(spec, old)

    def test_roster_requires_gallery_and_marquee(self):
        spec = plan()
        del spec["marquee"]
        with self.assertRaises(ValueError):
            campaign.check_spec(spec)
        spec = plan()
        spec["gallery"].pop("postcards")
        with self.assertRaises(ValueError):
            campaign.check_spec(spec)
        spec = plan()
        spec["gallery"]["crew"][2]["name"] = "ABCDEFGHI"
        with self.assertRaises(ValueError):
            campaign.check_spec(spec)
        spec = plan()
        spec["gallery"]["roster"]["extras"][0]["bonus"] = 17
        with self.assertRaises(ValueError):
            campaign.check_spec(spec)

    def test_pose_cache_and_provenance(self):
        spec = plan()
        game = campaign.snapshot(GAME, spec)["stages"][0]["game"]
        gallery = spec["gallery"]
        blobs = dict(actors=bytes(16384), colors=bytes(512))
        for key in ("tops", "motion", "motionext"):
            for pad in ("0", "1"):
                blobs[key+pad] = bytes(crew.SIZES[key+"2"])
        output = crew.compile_crew(GAME/"art", game, gallery, blobs)
        self.assertEqual({k:len(b) for k,b in output.items()}, crew.SIZES)
        self.assertEqual(len(set(output["crewlabels"][i:i+32] for i in range(0,256,32))), 8)
        for name in ("tops", "motion", "motionext"):
            self.assertNotEqual(output[name+"2"], output[name+"3"])
        palettes = output["crewpal"]
        for i in (64,96):
            self.assertEqual(palettes[i:i+2], bytes(2))
            self.assertNotEqual(palettes[i:i+32], palettes[128+i:160+i])
        blobs.update(output)
        crew.verify(game, gallery, blobs)
        blobs["motionext2"] = blobs["motionext2"][:-1]
        with self.assertRaisesRegex(ValueError, "motionext2"):
            crew.verify(game, gallery, blobs)
        gallery["roster"]["pin"] = "0"*64
        with self.assertRaisesRegex(ValueError, "pinned atlas"):
            crew.compile_crew(GAME/"art", game, gallery, blobs)

    def test_alternate_routes_use_ordinary_inputs(self):
        for case in (roster.select((2,-2),4,(3,4)), roster.resume(), roster.rush()):
            for name in ("p1","p2","checks"):
                frames = [entry["frame"] for entry in case[name]]
                self.assertEqual(sorted(set(frames)), frames)
                self.assertLess(frames[-1], case["frames"])
