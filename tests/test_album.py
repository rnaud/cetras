"""Check the album overlay and both Story record formats without an SDK."""
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
GAME = ROOT / "games/liberation"
sys.path.insert(0, str(GAME / "check"))
import album
import campaign
import console_check
import gallery
import journal
import savecheck
import tour


def patch(name):
    return campaign.config(GAME, json.loads((GAME/"patches"/(name+".json")).read_text()))


class AlbumTests(unittest.TestCase):
    def test_album_is_optional_and_keeps_old_routes(self):
        plan = patch("paris-album")
        old = patch("paris-collection")
        self.assertEqual(plan["gallery"].pop("postcards"), "lifetime")
        self.assertEqual(plan["extra_suites"].pop(), "album")
        self.assertEqual(plan, old)
        plan["gallery"]["postcards"] = "always"
        with self.assertRaises(ValueError):
            campaign.check_spec(plan)
        source = campaign.snapshot(GAME, patch("paris-album"))
        self.assertEqual(len(source["replays"]), 49)
        self.assertEqual(source["replays"].pop("album_row")["checks"][0]["state"]["gallery_dma"], 2162)
        self.assertEqual(source["replays"], campaign.snapshot(GAME, old)["replays"])

    def test_reuse_the_same_map_and_legend(self):
        new, old = [gallery.panels(patch(name)["gallery"]) for name in ("paris-album","paris-collection")]
        self.assertEqual(new["glabels"], old["glabels"])
        self.assertEqual(new["gphotos"], old["gphotos"])
        self.assertEqual(len(new["gpanel"]), 2048)
        self.assertEqual(new["gpanel"][:21*64], old["gpanel"][:21*64])
        self.assertEqual(new["gpanel"][23*64:26*64], old["gpanel"][22*64:25*64])

    def test_compatible_reader_and_widened_mask(self):
        spec = patch("paris-album")
        previous = album.previous()
        self.assertEqual(previous[2], 1)
        self.assertEqual(previous[23], 127)
        self.assertEqual(tour.story(spec)[:32], journal.full_slot(spec, 2) + journal.full_slot(spec, 1))
        self.assertEqual(tour.story()[2], 1)
        self.assertEqual(tour.story(spec)[2], 2)
        report = dict(campaign=spec, districts=[])
        self.assertIn("lifetime_album", console_check.checklist(report))
        for mask in range(128):
            data = savecheck.record(7, 256, 1, mask & 1, 7, 0, collection=mask)
            self.assertEqual((data[2], data[4], data[7]), (2, 0, mask & 1))
            self.assertEqual(data[10:14], bytes([mask, mask*2, 0, 0]))
            self.assertEqual(data[14] ^ data[15], 255)
        for mask in (-1, 0, 2, 128):
            with self.assertRaises(ValueError):
                savecheck.record(7, 1, 1, 1, 7, 0, collection=mask)

    def test_probes_discriminate_v1_and_v2(self):
        case = [dict(frame=200, district=1, total=7, album=1)]
        counts = journal.TOTALS[1:]
        counts = [b-a for a,b in zip(journal.TOTALS,counts)]
        for lifetime in (False, True):
            data = bytearray(savecheck.BLANK)
            goal = savecheck.record(7, 1, 1, 1, 7, 0, collection=1 if lifetime else None)
            hits = []
            for offset, byte in [(0,0), *enumerate(goal[1:], 1), (0,67)]:
                hits.append(dict(frame=199,peeks=[dict(bytes_hex=data[:32].hex())]))
                data[16+offset] = byte
            args = (hits, bytes(data), case, [0], counts)
            before, after, snapshots = next(savecheck.transactions(*args, lifetime=lifetime))
            self.assertEqual((before, after, len(snapshots)), (None, goal, 18))
            with self.assertRaises(ValueError):
                list(savecheck.transactions(*args, lifetime=not lifetime))
