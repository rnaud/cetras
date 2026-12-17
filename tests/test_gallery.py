import copy
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import campaign
import campaign_rom
import gallery
import port_paris
import savecheck
from streampack import bank_plan

GAME = ROOT / "games/liberation"


class GalleryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.spec = campaign.config(GAME, json.loads((GAME/"patches/paris-gallery.json").read_text()))

    def test_pack_and_restore(self):
        self.assertEqual(port_paris.gallery(), self.spec["gallery"])
        bundle = campaign_rom.Bundle(GAME, self.spec)
        self.assertEqual(bundle.banks, 128)
        self.assertEqual(bundle.report["gallery"]["fleet_sram"], [64,76])
        self.assertEqual(bundle.report["tour"]["score_sram"], [32,64])
        self.assertTrue(all("gpanel" not in b for _, b in bundle.stages[1:]))
        _, placed = bank_plan(bundle.payload.items())
        for i in range(gallery.BANKS):
            slot = placed[f"gpose{i}"]
            self.assertLessEqual(slot["offset"] + slot["bytes"], 32768)
        spec = self.spec["gallery"]
        gallery.verify(bundle.payload, spec)
        for key in ("gpose28", "gpanel", "glabels", "gink", "gpaper"):
            with self.assertRaisesRegex(ValueError, "gallery"):
                gallery.verify(dict(bundle.payload, **{key:b""}), spec)

    def test_menu_and_clip_lengths(self):
        for key in ("crew", "cards", "vehicles"):
            spec = copy.deepcopy(self.spec)
            spec["gallery"][key][0]["frames"].append("extra")
            with self.assertRaisesRegex(ValueError, "gallery"):
                campaign.check_spec(spec)
        spec = dict(self.spec, title_menu="checkpoint")
        with self.assertRaisesRegex(ValueError, "gallery"):
            campaign.check_spec(spec)

    def test_two_vehicle_writes_interleaved_with_story(self):
        trace = {n:dict(garage_mask=v, driver=1, run_mode=0, practice=0)
                 for n,v in [(1,0),(20,1),(21,1),(71,9)]}
        data = bytearray(savecheck.BLANK)
        hits = []
        for frame, offset, value in ((19,64,81),(19,65,174),(50,16,67),(71,70,84),(71,71,171)):
            hits.append(dict(frame=frame, peeks=[dict(bytes_hex=data[:76].hex())]))
            data[offset] = value
        events, journal, writes = savecheck.separate_garage(hits, bytes(data), trace)
        self.assertEqual(writes, [(20,0),(71,3)])
        self.assertEqual(journal[16], 67)
        self.assertEqual([h["frame"] for h in events], [50])
        data[72] ^= 1
        with self.assertRaisesRegex(ValueError, "battery"):
            savecheck.separate_garage(hits, bytes(data), trace)
        trace[20]["run_mode"] = 1
        with self.assertRaisesRegex(ValueError, "unlock"):
            list(savecheck.garage_writes(trace))
