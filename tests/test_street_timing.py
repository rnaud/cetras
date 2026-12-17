"""Offline equivalence checks for the opt-in linked street optimizations."""
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
GAME = ROOT/"games/liberation"
sys.path.insert(0, str(GAME/"check"))
import tour
import campaign
import native
import raster
import attract


def patch(name):
    return tour.read(GAME/"patches"/("paris-"+name+".json"))


def constants(label):
    asm = (ROOT/"engine/sprites.asm").read_text()
    values = []
    for line in asm.split(label+":\n")[1].splitlines():
        if not line.strip().startswith((".dw ", ".db ")):
            break
        values.extend(int(token.replace("$","0x"),0) for token in line.split()[1].split(","))
    return values


class StreetTiming(unittest.TestCase):
    def test_same_content_and_controller_scripts(self):
        old = campaign.config(GAME,patch("crew"))
        new = campaign.config(GAME,patch("timing"))
        self.assertEqual(new, dict(old,sprite_writer="packed",rescue_index="pages"))
        a, b = [campaign.snapshot(GAME,p) for p in (old,new)]
        self.assertEqual(len(b["replays"]),51)
        self.assertEqual(a["replays"],b["replays"])
        self.assertEqual(a["stages"],b["stages"])
        for key in ("sprite_writer", "rescue_index"):
            with self.assertRaises(ValueError):
                campaign.check_spec(dict(new,**{key:"invalid"}))

    def test_rescue_windows_at_every_street_position(self):
        # First two pages include exact sprite and interaction boundaries.
        maps = [(512,[12,240,241,244,256,268,500])]
        for stage in campaign.snapshot(GAME,campaign.config(GAME,patch("timing")))["stages"]:
            game = stage["game"]
            maps.append((game["distance"],game["rescue"]))
        for distance, goals in maps:
            start = native.rescue_index(goals,distance)
            for x in range(distance+1):
                candidates = goals[start[x >> 8]:]
                for low, high in ((-15,271),(-12,12)):
                    self.assertEqual([g for g in candidates if low <= g-x <= high],
                                     [g for g in goals if low <= g-x <= high])

    def test_packed_fields_preserve_neighbours_and_sizes(self):
        tiles = constants("street_tiles")
        self.assertEqual(tiles,[((s&28)<<4) + ((s&3)<<2) for s in range(32)])
        bits, clear, strips = map(constants,("street_bit","street_clear","street_strip_clear"))
        for start in range(4):
            shift = start * 2
            self.assertEqual(bits[start],1 << shift)
            self.assertEqual(clear[start],255 ^ (1 << shift))
            self.assertEqual(strips[start],65535 ^ (0x55 << shift))
            self.assertEqual(strips[start] & 0xaaaa,0xaaaa)

    def test_recording_preserves_every_held_button_and_freezes_on_results(self):
        case = tour.read(GAME/"campaign/charges/replays/part_first.json")
        data = attract.track(case,11,attract.END)
        events = {clock:(a,b) for clock,a,b in zip(data[::3],data[1::3],data[2::3])}
        self.assertEqual(len(events)*3,len(data))
        self.assertEqual(data[-3:],[65535,0,0])
        pads = [0,0]
        by_frame = [{v["frame"]:sum(tour.BUTTONS[k] for k in v["buttons"]) for v in case[p]}
                    for p in ("p1","p2")]
        latched = (0,0)
        for t in range(11,attract.END):
            for i,rows in enumerate(by_frame):
                pads[i] = rows.get(t,pads[i])
            latched = events.get(t-11,latched)
            self.assertEqual(latched,tuple(pads))
        self.assertEqual(latched,(0,0))
        self.assertNotIn("WaitForVBlank",attract.hook(data))
        self.assertIn("WaitForVBlank",attract.hook(data,True))

    def test_bad_display_data_and_missing_audio_fail(self):
        pcm = dict(frames=4800,channels=2,rate=32000,rms=[10,100,60])
        run = dict(input_sha256="case", pictures={},state="cpu",sram="s",oam="obj",
                   first_frame=11,last_frame=12,updates=2,lines=[222,180],peak_frame=11,
                   audio="pcm",pcm=pcm)
        faster = dict(run,lines=[190,170])
        self.assertEqual(raster.compare(run,faster)["peak_reduction"],32)
        for key in ("state","oam","pictures","sram","input_sha256"):
            with self.assertRaisesRegex(ValueError,key):
                raster.compare(run,dict(faster,**{key:"changed"}))
        for bad in (dict(pcm,frames=4799),dict(pcm,rms=[0,0,0]),dict(pcm,rms=[80,10,40])):
            with self.assertRaises(ValueError):
                raster.compare(run,dict(faster,pcm=bad))
