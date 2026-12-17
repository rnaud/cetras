"""Exercise Paris save reconstruction independently of a console or SDK."""
import copy
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
GAME = ROOT / "games/liberation"
sys.path.insert(0, str(GAME/"check"))
import continuity
import campaign
from cartridge import sha
from contract import digest
from play import inputs
from savecheck import BLANK, garage_image, record


def read(path):
    return json.loads(path.read_text())


class CollectionTests(unittest.TestCase):
    def test_all_previous_cases_plus_gallery_exits(self):
        def cases(patch):
            spec = campaign.config(GAME, read(GAME/"patches"/(patch+".json")))
            return campaign.snapshot(GAME,spec)["replays"]
        old = cases("paris-arenas")
        old.update(cases("paris-arcade"))
        new = cases("paris-collection")
        self.assertEqual(len(old), 44)
        for name, case in old.items():
            self.assertEqual(new[name], case)
        additions = {"gallery_to_"+k for k in ("story","practice","arcade","rush")}
        self.assertEqual(new.keys()-old.keys(), additions)
        for key in additions:
            inputs(new[key])

    def test_battery_reconstruction_rejects_mixed_traces(self):
        route = read(ROOT/"docs/replays/arenas-team.json")
        for district in (1,3):
            inputs(continuity.sidetrip(route,district))
        data = bytearray(BLANK)
        points = []
        for i,total in enumerate([7,13,19,24,29,34,39], 1):
            cards = (1<<i)-1
            offset = 16*(i%2)
            data[offset:offset+16] = record(7,i,i,cards,total,0)
            points.append(dict(district=i,players=2,album=cards,frame=i*10,snapshots=[data[:32].hex()]))
        writes = [(5,0),(19,2),(33,3),(42,5)]
        report = dict(sha256="a"*64)
        saves = dict(ok=True,rom_sha256=report["sha256"],input_sha256=digest(route),
                     replay=dict(skipped=0),checkpoints=points,failures=[],garage_writes=writes,
                     sram_sha256=sha(garage_image(data,writes)))
        images = continuity.restore(report,saves,route)
        self.assertEqual(continuity.mask(images[2]),5)
        self.assertEqual(continuity.mask(images[7]),45)
        self.assertEqual(images[2][:64],continuity.tour.story()[:64])
        for key in ("rom_sha256","input_sha256","sram_sha256","garage_writes"):
            with self.assertRaises(ValueError):
                continuity.restore(report,dict(saves, **{key:[]}),route)
        bad = copy.deepcopy(saves)
        bad["checkpoints"][1]["snapshots"] = ["00"*32]
        with self.assertRaisesRegex(ValueError, "slot 2"):
            continuity.restore(report,bad,route)
