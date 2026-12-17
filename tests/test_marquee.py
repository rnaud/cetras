"""The illustrated Paris title is optional and shares the existing street tile ring."""
import hashlib
import json
from pathlib import Path
import sys
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"tools"))
import campaign
import campaign_rom
import marquee
from art import VRAM

GAME = ROOT/"games/liberation"


class MarqueeTests(unittest.TestCase):
    def test_font_cells(self):
        font = marquee.font()
        self.assertEqual(len(font), 128*16)
        self.assertEqual(font[:16], bytes(16))
        self.assertEqual(len(set(font[ord(c)*16:ord(c)*16+16] for c in marquee.FACE)), len(marquee.FACE))
        for name, glyph in marquee.FACE.items():
            self.assertEqual(len(bytes.fromhex(glyph)), 7, name)
            self.assertLess(max(bytes.fromhex(glyph)), 128, name)

    def test_title_and_street(self):
        brief = json.loads((GAME/"reference/masthead.json").read_text())
        for key, name in (("reference_sha256","cast"), ("sha256","masthead")):
            self.assertEqual(hashlib.sha256((GAME/"art"/(name+".png")).read_bytes()).hexdigest(), brief[key])
        spec = campaign.config(GAME, json.loads((GAME/"patches/paris-arcade.json").read_text()))
        bundle = campaign_rom.Bundle(GAME, spec)
        data = bundle.payload
        self.assertLess(len(data["banner"]), 2*(VRAM["streetmap"]-VRAM["street"]))
        self.assertEqual(data["banner"][:32], bytes(32))
        cells = np.frombuffer(data["bannermap"],dtype="<u2")
        self.assertEqual(list(cells[:448] & 1023), list(range(1,449)))
        self.assertTrue(np.all((cells[:448]>>10) >= 1))
        self.assertTrue(np.all((cells[:448]>>10) <= 7))
        self.assertFalse(cells[448:].any())
        self.assertEqual(len(data["bannerpal"]), 256)
        self.assertEqual(len(data["scorecards"]), 6*512+20)
        for _, blobs in bundle.stages:
            self.assertEqual(blobs["hud"], marquee.font())
            self.assertEqual(blobs["intro"][15*64:18*64], data["choices"][:192])
            self.assertEqual(blobs["intro"][19*64:22*64], data["saves"][:192])
            self.assertNotIn(0x242a, np.frombuffer(blobs["life"], dtype="<u2"))
        raw = [dict(b) for _, b in bundle.stages]
        campaign_rom.Bundle.restore(bundle.source, restored=raw)
        raw[0]["banner"] = raw[0]["banner"][:-32]
        with self.assertRaisesRegex(ValueError,"title artwork size"):
            campaign_rom.Bundle.restore(bundle.source, restored=raw)
