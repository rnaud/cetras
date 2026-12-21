"""16-bit SNES Turn-Based JRPG runtime (scene_rpg) and Astral Loom showcase tests."""
import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import native
import play
import starters


def run_cli(*args):
    proc = subprocess.run(
        [str(ROOT / "cetras"), *args],
        cwd=ROOT,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    data = json.loads(proc.stdout) if proc.stdout.strip().startswith("{") else {"raw": proc.stdout, "stderr": proc.stderr}
    return proc.returncode, data


def ram_trace(rom, case, arrays, extra=()):
    """{frame: {name: [bytes]}} at each update of replay `case`: the kit's
    static u8 arrays [(name, count)], or a Luna address such as "OAM:0"."""
    rom = Path(rom)
    sym = rom.with_suffix(".sym").read_text()
    peeks = []
    for name, count in arrays:
        where = name if ":" in name else play.probe_address(sym, name + ".rpg")
        peeks += ["--peek", f"{where}:{count:x}"]
    with tempfile.TemporaryDirectory() as t:
        play.run([play.LUNA, "state", rom, "--until-frame", str(case["frames"]), "--no-render",
                  "--peek-at", play.probe_address(sym, "ct_game_wait"), *peeks, *extra,
                  "--out", Path(t) / "state.json", *[str(a) for a in play.inputs(case)]], timeout=200)
        hits = json.loads((Path(t) / "state.json").read_text())["peek_hits"]
    out = {}
    for hit in hits:
        out.setdefault(hit["frame"], {name: list(bytes.fromhex(p["bytes_hex"]))
                                      for (name, _), p in zip(arrays, hit["peeks"])})
    return out


def taps(*presses, start=True):
    """Replay input: START at 30 (with `start`), then each (frame, buttons) held 3 frames."""
    p1 = [{"frame": 30, "buttons": ["start"]}, {"frame": 33, "buttons": []}] if start else []
    for frame, buttons in presses:
        p1 += [{"frame": frame, "buttons": buttons}, {"frame": frame + 3, "buttons": []}]
    return sorted(p1, key=lambda e: e["frame"])


class RpgTests(unittest.TestCase):
    def test_astral_loom_build_export_and_full_jrpg_journey(self):
        proc = subprocess.run(
            [str(ROOT / "tools/build-examples"), "astral-loom"],
            cwd=ROOT,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        ex = json.loads(proc.stdout)
        self.assertEqual(proc.returncode, 0, ex)
        self.assertTrue(ex["ok"], ex)
        self.assertTrue((ROOT / "roms/Astral-Loom.sfc").is_file())

        rc, test_out = run_cli("test", "--project", "games/astral-loom")
        self.assertEqual(rc, 0, test_out)
        self.assertTrue(test_out["ok"], test_out)
        sc = test_out["scenarios"]["journey"]
        self.assertEqual(sc["skipped"], 0, sc)
        self.assertEqual(sc["last"]["audio_faults"], 0, sc)
        self.assertEqual(sc["last"]["clear"], 1, sc)
        self.assertEqual(sc["last"]["saved"], 1, sc)
        self.assertGreaterEqual(sc["last"]["taken"], 4, sc)

        rom = Path(ex["examples"]["astral-loom"]["rom"])
        rep = json.loads((ROOT / "games/astral-loom/replays/journey.json").read_text())
        strict_res = play.strict(rom, rep)
        self.assertTrue(strict_res["ok"], strict_res)

    def test_rpg_starter_is_a_kit_game_that_clears(self):
        # `cetras new --template rpg` makes the rpg kit: two original rooms and a boss.
        game, replays = starters.build_preset(ROOT, "rpg", "WOOD WARDEN")
        self.assertEqual(native.kit_for(game), "rpg")
        self.assertEqual(len(game["scene"]["rpg"]["rooms"]), 2)
        self.assertTrue(any(e.get("boss") for e in game["scene"]["rpg"]["enemies"]))
        play_case = replays["play.json"]
        self.assertIn("max_wait_scanline", play_case)
        self.assertTrue(play_case["invariants"])
        self.assertEqual(play_case["checks"][-1]["state"]["clear"], 1)

        (ROOT / ".cache").mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT / ".cache") as tmp:
            proj = Path(tmp) / "starter"
            rc, out = run_cli("new", str(proj), "--template", "rpg", "--title", "WOOD WARDEN")
            self.assertEqual(rc, 0, out)
            rc, test_out = run_cli("test", "--project", str(proj))
            self.assertEqual(rc, 0, test_out)
            self.assertTrue(test_out["ok"], test_out)
            self.assertEqual(test_out["scenarios"]["play"]["skipped"], 0, test_out)
            self.assertIn("clear", test_out["scenarios"]["play"]["timing"])

    def test_encounters_in_rooms_4_to_7_stay_defeated(self):
        # The defeat mask holds bit room * 2 + slot: rooms 4..7 need bits 8..15.
        # An imp beside the start of room 4 is beaten once, then the boss.
        import copy
        (ROOT / ".cache").mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT / ".cache") as tmp:
            proj = Path(tmp) / "five"
            rc, out = run_cli("new", str(proj), "--template", "rpg", "--title", "WOOD WARDEN")
            self.assertEqual(rc, 0, out)
            game = json.loads((proj / "game.json").read_text())
            rpg = game["scene"]["rpg"]
            first, oak = rpg["rooms"]
            rooms = []
            for i in range(4):
                room = copy.deepcopy(first)
                room.update(id=f"room{i}", exits={"e": i + 1})
                room.pop("encounters", None)
                room.pop("chest", None)
                rooms.append(room)
            oak = copy.deepcopy(oak)
            oak["exits"] = {"w": 3}
            oak["encounters"] = [{"enemy": 1, "x": 112, "y": 104}, {"enemy": 0, "x": 40, "y": 104}]
            rpg["rooms"] = rooms + [oak]
            rpg["start_room"] = 4
            (proj / "game.json").write_text(json.dumps(game, indent=2) + "\n")
            p1 = [{"frame": 30, "buttons": ["start"]}, {"frame": 33, "buttons": []}]
            for f in range(40, 700, 10):
                held = [] if f < 300 else ["right"]
                p1 += [{"frame": f, "buttons": held + ["b"]}, {"frame": f + 3, "buttons": held}]
            case = {"frames": 760, "p1": p1, "p2": [],
                    "invariants": [{"state": "taken", "max": 2}],
                    "checks": [{"frame": 300, "state": {"level": 4, "live": 0, "taken": 1}},
                               {"frame": 740, "state": {"clear": 1, "taken": 2}}]}
            (proj / "replays/play.json").write_text(json.dumps(case) + "\n")
            rc, test_out = run_cli("test", "--project", str(proj))
            self.assertEqual(rc, 0, test_out)
            self.assertTrue(test_out["ok"], test_out)

    def test_party_arts_and_text_reach_the_kit(self):
        import scene_rpg
        game = json.loads((ROOT / "games/astral-loom/game.json").read_text())
        default = "\n".join(scene_rpg.declarations(game))
        for line in ('#define RPG_HERO1_NAME "LYRA"', '#define RPG_HERO2_HP 44', '#define RPG_ART12 "LOOM MEND 5"',
                     '#define RPG_T_OPENING "SPEAK WITH ELDER OR GO EAST"', "#define RPG_OPENING 1",
                     "static const u8 rpg_lv_xp[3] = {20, 45, 75};"):
            self.assertIn(line, default)
        rpg = game["scene"]["rpg"]
        rpg.update(party=[{"name": "WREN"}, {"name": "BRAND", "hp": 50}], arts=[["EMBERBOLT", "ASH MEND"], ["FORGE", "QUENCH"]],
                   item_label="SALVE", level_xp=[10, 30, 60], npc_lines=["HELLO", "HERMIT - KING FEARS FROST"],
                   text={"opening": "", "victory": "VICTORY - EMBERS COOL"})
        rpg["rooms"][0]["npc"]["msg"] = 1
        own = "\n".join(scene_rpg.declarations(game))
        for line in ('#define RPG_HERO1_SEL ">WREN "', '#define RPG_HERO1_HP 36', '#define RPG_HERO2_HP 50',
                     '#define RPG_ART11 "EMBERBOLT 4"', '#define RPG_ITEM_LABEL "SALVE "',
                     '#define RPG_T_VICTORY "VICTORY - EMBERS COOL"', '#define RPG_T_FALLEN "FALLEN - RETURN TO HAVEN"'):
            self.assertIn(line, own)
        self.assertNotIn("#define RPG_OPENING", own)
        rpg["rooms"][0]["npc"]["msg"] = 2
        with self.assertRaisesRegex(ValueError, "npc.msg: 2 names no line"):
            list(scene_rpg.declarations(game))


    # The rpg starter's first fight: walking right from frame 40 meets the
    # OLD OAK boss (40 HP, defence 2, weak to magic) at frame 179; hero 1's
    # command menu opens at 204, hero 2's after hero 1 acts.
    WALK = [(40, ["right"]), (43, ["right"]), (46, ["right"])]

    def starter(self, tmp, edit, art=None):
        """Build the rpg starter after `edit(game)`; the ROM path."""
        proj = Path(tmp) / "starter"
        rc, out = run_cli("new", str(proj), "--template", "rpg", "--title", "WOOD WARDEN")
        self.assertEqual(rc, 0, out)
        game = json.loads((proj / "game.json").read_text())
        edit(game)
        (proj / "game.json").write_text(json.dumps(game, indent=2) + "\n")
        for name, write in (art or {}).items():
            write(proj / "art" / name)
        rc, out = run_cli("build", "--project", str(proj))
        self.assertEqual(rc, 0, out)
        return out["rom"]

    def walk_case(self, frames, *presses):
        p1 = taps(*presses)
        p1 += [{"frame": 40, "buttons": ["right"]}, {"frame": 200, "buttons": []}]
        return {"frames": frames, "p1": sorted(p1, key=lambda e: e["frame"]), "p2": [], "checks": []}

    def test_arts_and_level_gains_come_from_data(self):
        # SURGE: 30 + 1 per level, 1.5x on a weak foe = 46, enough for the
        # 40 HP boss in one cast; 6 MP. Then the level-up adds each hero's gains.
        def edit(game):
            game["scene"]["rpg"].update(
                party=[{"hp_per_level": 10, "mp_per_level": 5}, {"hp_per_level": 2, "mp_per_level": 1}],
                arts=[[{"name": "SURGE", "cost": 6, "power": 30, "per_level": 1}, "MEND"], ["CLEAVE", "BREAK"]])
        (ROOT / ".cache").mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT / ".cache") as tmp:
            rom = self.starter(tmp, edit)
            case = self.walk_case(300, (210, ["down"]), (216, ["b"]), (222, ["b"]))
            tr = ram_trace(rom, case, [("rpg_b_ehp", 1), ("rpg_mp", 2), ("rpg_hp", 2), ("rpg_mhp", 2),
                                       ("rpg_mmp", 2), ("rpg_lv", 1)])
        self.assertEqual(tr[221]["rpg_b_ehp"], [40])
        self.assertEqual(tr[224]["rpg_b_ehp"], [0], "one SURGE beats the boss")
        self.assertEqual(tr[224]["rpg_mp"], [8, 10], "SURGE costs 6 MP")
        self.assertEqual(tr[290]["rpg_lv"], [2])
        self.assertEqual(tr[290]["rpg_mhp"], [46, 46])
        self.assertEqual(tr[290]["rpg_mmp"], [19, 11])
        self.assertEqual(tr[290]["rpg_hp"], [46, 46], "a level-up restores the party")

    def test_heal_art_mp_cost_and_attack_gain(self):
        # Hero 1's BALM heals 3 HP for 3 MP; hero 2's NOVA costs 20 MP, more
        # than the 10 hero 2 has, so it is refused; hero 2's plain attack is
        # 13 + 9 per level - 2 defence = 20.
        def edit(game):
            rpg = game["scene"]["rpg"]
            rpg["enemies"][1]["hp"] = 99
            rpg.update(party=[{}, {"atk_per_level": 9}],
                       arts=[[{"name": "BALM", "effect": "heal", "power": 3, "cost": 3}, "MEND"],
                             [{"name": "NOVA", "cost": 20}, "BREAK"]])
        (ROOT / ".cache").mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT / ".cache") as tmp:
            rom = self.starter(tmp, edit)
            case = self.walk_case(
                380,
                (210, ["down"]), (216, ["b"]), (222, ["b"]),  # hero 1: ARTS, BALM
                (256, ["down"]), (262, ["b"]), (268, ["b"]),  # hero 2: ARTS, NOVA (refused)
                (274, ["x"]), (280, ["up"]), (286, ["b"]),  # back, ATTACK (no timed press)
                (346, ["down"]), (352, ["b"]), (358, ["b"]))  # hero 1, hurt: BALM again
            tr = ram_trace(rom, case, [("rpg_b_ehp", 1), ("rpg_mp", 2), ("rpg_hp", 2), ("rpg_b_phase", 1)])
        self.assertEqual(tr[230]["rpg_mp"], [11, 10], "BALM costs 3 MP")
        self.assertEqual(tr[230]["rpg_b_ehp"], [99], "a heal does not hit the foe")
        self.assertEqual(tr[272]["rpg_b_phase"], [2], "NOVA's 20 MP cost keeps hero 2 in the arts menu")
        self.assertEqual(tr[272]["rpg_mp"], [11, 10])
        self.assertEqual(tr[310]["rpg_b_ehp"], [79], "attack 13 + 9 x level 1 - defence 2")
        self.assertEqual(tr[340]["rpg_hp"], [31, 44])
        self.assertEqual(tr[370]["rpg_hp"], [34, 44], "BALM restores 3 HP")
        self.assertEqual(tr[370]["rpg_mp"], [8, 10])

    def test_battle_backdrops_per_encounter_and_side_walk_frame(self):
        # An imp on the path in room 0 fights on art.rpg_battle_bg (none: the
        # kit's flat colour); the boss in room 1 on its own battle_bg, a red
        # PNG. The overworld sheet gives the hero a separate side-walk frame.
        from PIL import Image

        def edit(game):
            rpg = game["scene"]["rpg"]
            rpg["rooms"][0]["encounters"] = [{"enemy": 0, "x": 120, "y": 104}]
            rpg["rooms"][1]["encounters"][0]["battle_bg"] = "arena"
            game["art"]["rpg_overworld"] = "walkers"

        def sheet(path):
            fill = [dict(name="p" + c, rows=[c * 16] * 16) for c in "12"]
            frames = [dict(name=n, width=16, height=16, stamps=[dict(part=p, x=0, y=0)])
                      for n, p in (("hero_down", "p1"), ("hero_walk", "p1"), ("hero_side", "p1"),
                                   ("hero_side_walk", "p2"))]
            path.write_text(json.dumps(dict(version=1, palette=["000000", "3060f0", "f0c020"] + ["808080"] * 12,
                                            parts=fill, frames=frames)))

        art = {"arena.png": lambda p: Image.new("RGB", (256, 144), (200, 30, 30)).save(p),
               "walkers.pixels.json": sheet}
        presses = []
        for f in range(40, 580, 10):
            presses.append((f, ["right", "b"]))
        (ROOT / ".cache").mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT / ".cache") as tmp:
            rom = self.starter(tmp, edit, art)
            p1 = []
            for f, buttons in presses:
                p1 += [{"frame": f, "buttons": buttons}, {"frame": f + 3, "buttons": ["right"]}]
            case = {"frames": 600, "p1": taps() + p1, "p2": [], "checks": []}
            tr = ram_trace(rom, case, [("rpg_mode", 1), ("rpg_room", 1), ("rpg_bg_loaded", 1), ("OAM:0", 4)])
            shots = {}
            for frame in (150, 340):
                shot = Path(tmp) / f"{frame}.png"
                with tempfile.TemporaryDirectory() as t:
                    play.run([play.LUNA, "state", rom, "--until-frame", str(frame), "--screenshot", shot,
                              "--out", Path(t) / "s.json", *[str(a) for a in play.inputs(case)]], timeout=200)
                shots[frame] = Image.open(shot).convert("RGB").getpixel((8, 60))
        fights = {}
        for f, row in sorted(tr.items()):
            if row["rpg_mode"] == [1]:
                fights.setdefault(row["rpg_room"][0], set()).add(row["rpg_bg_loaded"][0])
        self.assertEqual(fights[0], {0}, "the imp fights on art.rpg_battle_bg")
        self.assertIn(1, fights[1], "the boss's battle_bg is loaded")
        self.assertEqual(tr[340]["rpg_bg_loaded"], [1])
        self.assertLess(max(shots[150]), 80, shots)  # the flat night colour
        self.assertGreater(shots[340][0], 150, shots)  # the red arena
        self.assertLess(shots[340][1], 60, shots)
        walk = {(r["OAM:0"][2] | (r["OAM:0"][3] & 1) << 8) for f, r in tr.items()
                if r["rpg_mode"] == [0] and 45 < f < 70}
        self.assertEqual(walk, {6, 204}, "walking right alternates hero_side (6) and hero_side_walk (204)")

    def test_continue_restores_the_saved_levels_maximums(self):
        # The starter's play replay beats the boss at level 2 and saves; a
        # Continue from that save starts with level 2's HP and MP.
        (ROOT / ".cache").mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT / ".cache") as tmp:
            rom = self.starter(tmp, lambda game: None)
            play_case = json.loads((Path(tmp) / "starter/replays/play.json").read_text())
            srm = Path(tmp) / "save.srm"
            ram_trace(rom, play_case, [("rpg_lv", 1)], extra=["--srm-out", srm])
            resume = {"frames": 60, "p1": taps((30, ["x", "start"]), start=False), "p2": [], "checks": []}
            tr = ram_trace(rom, resume, [("rpg_lv", 1), ("rpg_hp", 2), ("rpg_mhp", 2), ("rpg_mmp", 2)],
                           extra=["--srm-in", srm])
        self.assertEqual(tr[50]["rpg_lv"], [2])
        self.assertEqual(tr[50]["rpg_mhp"], [42, 50])
        self.assertEqual(tr[50]["rpg_mmp"], [17, 13])
        self.assertEqual(tr[50]["rpg_hp"], [42, 50])

    def test_art_rules_gains_and_backdrops_in_project_h(self):
        import rpg_text
        import scene_rpg
        game = json.loads((ROOT / "games/astral-loom/game.json").read_text())
        default = "\n".join(scene_rpg.declarations(game))
        for line in ("static const u8 rpg_art_cost[4] = {4, 5, 4, 5};",
                     "static const u8 rpg_art_effect[4] = {0, 1, 0, 2};",
                     "static const u8 rpg_art_power[4] = {14, 22, 18, 13};",
                     "static const u8 rpg_art_weak[4] = {1, 0, 0, 0};",
                     "static const u8 rpg_party_hp_per_level[2] = {6, 6};",
                     "#define RPG_BACKDROPS 1"):
            self.assertIn(line, default)
        self.assertNotIn("rpg_enc_bg", default)
        rpg = game["scene"]["rpg"]
        rpg["arts"] = [[{"name": "CURE", "effect": "heal", "power": 30}, "LOOM MEND"],
                       ["GEAR CLV", {"name": "QUAKE", "cost": 12, "effect": "damage", "power": 40}]]
        own = "\n".join(scene_rpg.declarations(game))
        self.assertIn('#define RPG_ART11 "CURE 4"', own)
        self.assertIn('#define RPG_ART22 "QUAKE 12"', own)
        self.assertIn("static const u8 rpg_art_effect[4] = {1, 1, 0, 0};", own)
        self.assertIn("static const u8 rpg_art_weak[4] = {0, 0, 0, 0};", own, "a heal drops the slot's weak bonus")
        fought = [room for room in rpg["rooms"] if room.get("encounters")]
        fought[0]["battle_bg"] = "cave"  # the room's default ...
        fought[-1]["encounters"][0]["battle_bg"] = "tower"  # ... and one encounter's own
        names, index = rpg_text.backdrops(game)
        self.assertEqual(names, [game["art"]["rpg_battle_bg"], "cave", "tower"])
        own = "\n".join(scene_rpg.declarations(game))
        self.assertIn("#define RPG_BACKDROPS 3", own)
        self.assertIn("static u8 *const rpg_bg_chr[RPG_BACKDROPS] = {ct_sky, ct_rbg1, ct_rbg2};", own)

    def test_rpg_data_limits_are_checked(self):
        from contract import check_game
        game = json.loads((ROOT / "games/astral-loom/game.json").read_text())
        rpg = game["scene"]["rpg"]
        check_game(game)
        bad = copy.deepcopy(game)
        bad["scene"]["rpg"]["party"] = [{"hp": 90, "hp_per_level": 5}, {}]
        with self.assertRaisesRegex(ValueError, r"party\[0\]: hp 90 \+ 3 level-ups of 5 reach 105"):
            check_game(bad)
        bad = copy.deepcopy(game)
        bad["scene"]["rpg"]["arts"] = [[{"name": "CURE", "effect": "heal", "per_level": 2}, "B"], ["C", "D"]]
        with self.assertRaisesRegex(ValueError, r"arts\[0\]\[0\]: a heal restores power HP"):
            check_game(bad)
        bad = copy.deepcopy(game)
        bad["scene"]["rpg"]["arts"] = [[{"name": "BIG", "power": 61}, "B"], ["C", "D"]]
        with self.assertRaises(ValueError):
            check_game(bad)
        bad = copy.deepcopy(game)
        for i, room in enumerate(bad["scene"]["rpg"]["rooms"]):
            room["battle_bg"] = f"bg{i}"
        with self.assertRaisesRegex(ValueError, "the kit holds 4 battle backdrops"):
            check_game(bad)
        self.assertGreater(len(rpg["rooms"]), 3)

    def test_side_walk_role_is_optional_and_defaults_to_hero_walk(self):
        import indexed_art
        import numpy as np
        import rpg_art
        walk = np.full((16, 16), 3, dtype=np.uint8)
        side = np.full((16, 16), 5, dtype=np.uint8)
        pal = {g: [(i, i, i) for i in range(15)] for g in rpg_art.GROUP_PAL}
        obj, _ = rpg_art.pack_rpg_sprites(indexed_art.Indexed(dict(hero_walk=walk), pal))
        self.assertTrue((obj[96:112, 96:112] == 3).all(), "without hero_side_walk the side walk is hero_walk")
        obj, _ = rpg_art.pack_rpg_sprites(indexed_art.Indexed(dict(hero_walk=walk, hero_side_walk=side), pal))
        self.assertTrue((obj[96:112, 96:112] == 5).all())
        self.assertTrue((obj[0:16, 16:32] == 3).all())
        # A whole-grid sheet drawn before the role existed (64x32) still loads.
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "ow.pixels.json"
            rows = ["1" * 64] * 32
            path.write_text(json.dumps(dict(version=1, palette=["101010"] * 15, parts=[dict(name="all", rows=rows)],
                                            frames=[dict(name="sheet", width=64, height=32,
                                                         stamps=[dict(part="all", x=0, y=0)])])))
            ind = indexed_art.load(path, rpg_art.OVERWORLD)
        self.assertIn("hero_side", ind.frames)
        self.assertNotIn("hero_side_walk", ind.frames)


if __name__ == "__main__":
    unittest.main()
