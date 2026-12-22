"""Per-game menu chrome: art.ui_frame, art.ui_font and scene.menu (tools/ui_art.py)."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import art  # noqa: E402
import contract  # noqa: E402
import play  # noqa: E402
import indexed_art  # noqa: E402
import starters  # noqa: E402
import ui_art  # noqa: E402

FIXTURE = ROOT / "tests/fixtures/ui-menu"


def game_with(menu=None, art_keys=None, genre="topdown", banner=True):
    game, _ = starters.build_preset(ROOT, genre, "MENU TEST")
    if banner:
        game["art"]["title_banner"] = "banner"  # overlay only checks that one is named
    game["art"].update(art_keys or {})
    game["scene"].pop("menu", None)
    if menu is not None:
        game["scene"]["menu"] = menu
    return game


def maps(game, root=None):
    sheet, play, clear, title, perfect = art.overlay(game, root=root)
    grid = lambda m: np.frombuffer(bytes(m), dtype="<u2").reshape(32, 32)
    return sheet, grid(play), grid(clear), grid(title), grid(perfect)


def row_text(grid, y, x0=0, x1=32):
    """Map row y read back as text: panel letters (91..126) and ASCII glyphs."""
    out = []
    for w in grid[y, x0:x1]:
        n = int(w) & 0x3FF
        if 91 <= n < 91 + len(art.PANEL_CHARS):
            out.append(art.PANEL_CHARS[n - 91])
        elif 48 <= n <= 57 or 65 <= n <= 90:
            out.append(chr(n))
        elif n in (17, 45):
            out.append("-")
        else:
            out.append(" ")
    return "".join(out)


def tile_bytes(data):
    return art.tiles(np.asarray(data, dtype=np.uint8), 2)


class Sheets(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        for name in ("ui_frame", "ui_font"):
            shutil.copy(FIXTURE / f"{name}.pixels.json", self.root)
        self.frame = indexed_art.load(self.root / "ui_frame.pixels.json", ui_art.FRAME)
        self.font = indexed_art.load(self.root / "ui_font.pixels.json", ui_art.FONT)

    def tearDown(self):
        self.tmp.cleanup()

    def test_exact_sheets_land_pixel_exact_in_the_hud_tiles(self):
        game = game_with(art_keys=dict(ui_frame="ui_frame", ui_font="ui_font"))
        sheet = maps(game, self.root)[0]
        tile = lambda n: sheet[16 * n : 16 * n + 16]
        for role, data in self.frame.frames.items():
            self.assertEqual(tile(ui_art.FRAME_TILES[role][0]), tile_bytes(data), role)
        for role, data in self.font.frames.items():
            self.assertEqual(tile(ord(ui_art.FONT_ROLE_CHAR[role])), tile_bytes(data), role)
        # Panel letters: the font's tones 2 and 3 over the fill tile.
        fill = self.frame.frames["fill"]
        for n, ch in enumerate("AZ09", 0):
            src = self.font.frames[ui_art._font_role(ch)]
            want = np.where(src >= 2, src, fill)
            self.assertEqual(tile(91 + art.PANEL_CHARS.index(ch)), tile_bytes(want), ch)

    def test_font_alone_keeps_the_style_frame(self):
        plain = maps(game_with())[0]
        game = game_with(art_keys=dict(ui_font="ui_font"))
        sheet = maps(game, self.root)[0]
        for n in (1, 2, 3, 4, 5, 15, 41, 42, 43, 44, 127):
            self.assertEqual(sheet[16 * n : 16 * n + 16], plain[16 * n : 16 * n + 16], n)
        self.assertNotEqual(sheet[16 * 65 : 16 * 66], plain[16 * 65 : 16 * 66])  # 'A'

    def test_frame_palettes_replace_the_hud_style_colours(self):
        base = [0] * 16
        words = ui_art.palette16(base, self.frame)
        word = lambda c: ((c[2] >> 3) << 10) | ((c[1] >> 3) << 5) | (c[0] >> 3)
        for i, name in enumerate(ui_art.PALETTES):
            self.assertEqual(words[i * 4 + 1 : i * 4 + 4], [word(c) for c in self.frame.palettes[name][:3]])
            self.assertEqual(words[i * 4], 0)
        self.assertEqual(ui_art.palette16(base, None), base)

    def test_png_route_maps_brightness_to_tones(self):
        grid = np.zeros((16, 64, 4), dtype=np.uint8)
        grid[0:8, 0:8] = (255, 255, 255, 255)   # corner: bright -> 3
        grid[0:8, 8:16] = (40, 40, 40, 255)     # beam: dark -> 1
        grid[8:16, 24:32] = (128, 128, 128, 255)  # fill: mid -> 2
        grid[8:16, 24, :] = (255, 0, 255, 255)  # magenta -> 0
        png = self.root / "frame2x.png"
        Image.fromarray(grid.repeat(2, 0).repeat(2, 1)).save(png)
        ind = ui_art.indexed_from_png(png, ui_art.FRAME)
        self.assertTrue((ind.frames["corner"] == 3).all())
        self.assertTrue((ind.frames["beam"] == 1).all())
        self.assertTrue((ind.frames["fill"][:, 0] == 0).all() and (ind.frames["fill"][:, 1:] == 2).all())
        self.assertNotIn("jewel", ind.frames)
        Image.fromarray(grid[:, :60]).save(png)
        with self.assertRaisesRegex(ValueError, "64x16"):
            ui_art.indexed_from_png(png, ui_art.FRAME)

    def test_bad_sheets_are_refused(self):
        spec = json.loads((FIXTURE / "ui_frame.pixels.json").read_text())
        bad = self.root / "bad.pixels.json"
        hot = json.loads(json.dumps(spec))
        hot["parts"][0]["rows"][0] = "4" + hot["parts"][0]["rows"][0][1:]
        bad.write_text(json.dumps(hot))
        with self.assertRaisesRegex(ValueError, "allows 0..3"):
            indexed_art.load(bad, ui_art.FRAME)
        odd = json.loads(json.dumps(spec))
        odd["palettes"][0]["name"] = "gold"
        bad.write_text(json.dumps(odd))
        with self.assertRaisesRegex(ValueError, "unknown palette gold"):
            indexed_art.load(bad, ui_art.FRAME)
        game = game_with(art_keys=dict(ui_frame="missing"))
        with self.assertRaisesRegex(FileNotFoundError, "art.ui_frame names 'missing'"):
            maps(game, self.root)
        game = game_with(art_keys=dict(ui_frame="ui_frame"))
        game["scene"]["hud_frame"] = False
        with self.assertRaisesRegex(ValueError, "needs scene.hud_frame"):
            maps(game, self.root)


class Layouts(unittest.TestCase):
    def test_default_title_layout_is_unchanged_by_an_empty_title_menu(self):
        plain = maps(game_with())
        same = maps(game_with(menu=dict(title={})))
        self.assertTrue((plain[3] == same[3]).all())
        self.assertIn("PRESS START TO BEGIN", row_text(plain[3], 25))

    def test_title_positions(self):
        cases = [
            (dict(position="top", width=28, height=12), (1, 2)),
            (dict(position="centre", width=28, height=12), (8, 2)),
            (dict(position="left", width=28, height=12), (8, 1)),
            (dict(position="right", width=28, height=12), (8, 3)),
            (dict(x=3, y=14, width=28, height=13), (14, 3)),
        ]
        for cfg, (y0, x0) in cases:
            title = maps(game_with(menu=dict(title=cfg)))[3]
            self.assertEqual(int(title[y0, x0]) & 0x3FF, 41, cfg)  # plaque corner
            self.assertEqual(int(title[y0, x0 + cfg["width"] - 1]), 0x6400 | 41, cfg)

    def test_title_start_bar_left_aligned(self):
        menu = dict(title=dict(width=30, height=9, align="left", start_bar=True))
        title = maps(game_with(menu=menu))[3]
        # The box ends on row 24, right above the bar.
        self.assertEqual([row_text(title, y)[:8] for y in (17, 19, 21, 23)],
                         ["   START", "   X STA", "   Y SWO", "   EXPLO"])
        self.assertIn("PRESS START TO BEGIN", row_text(title, 26))
        self.assertEqual(int(title[25, 5]) & 0x3FF, 5)  # ribbon
        self.assertEqual(int(title[16, 1]) & 0x3FF, 41)
        self.assertEqual(int(title[24, 1]), 0xA400 | 41)
        # Left-aligned text starts next to the corner jewels' cells, so they are left out.
        self.assertNotIn(15, {int(w) & 0x3FF for w in title[16:25].ravel()})

    def test_frameless_title_floats_glyphs(self):
        menu = dict(title=dict(layout="frameless", width=32, height=11))
        title = maps(game_with(menu=menu))[3]
        self.assertEqual(int(title[16, 0]), 0)
        self.assertIn("PRESS START TO BEGIN", row_text(title, 25))
        self.assertTrue(all(int(w) & 0x3FF in (0, 45) or 48 <= int(w) & 0x3FF <= 90
                            for w in title[17:26].ravel()))

    def test_own_lines_and_prompt(self):
        menu = dict(title=dict(position="right", width=16, height=9, lines=["START  PLAY", "X  CONTINUE"],
                               prompt="PRESS START"))
        title = maps(game_with(menu=menu))[3]
        text = [row_text(title, y, 15, 32).strip() for y in range(28)]
        self.assertEqual([t for t in text if t], ["START  PLAY", "X  CONTINUE", "PRESS START"])

    def test_items_make_a_menu_of_choices(self):
        three = [dict(action="start"), dict(action="coop"), dict(action="continue")]
        for layout, cursor in (("frameless", ui_art.CURSOR_TILE), ("panel", 15)):
            game = game_with(menu=dict(title=dict(items=three, layout=layout)))
            info = ui_art.title_items(game)
            title = maps(game)[3]
            text = [row_text(title, y).strip() for y in range(28)]
            grey = ["CONTINUE"] if layout == "panel" else []  # no save at boot
            self.assertEqual([t for t in text if t], ["1 PLAYER", "2 PLAYERS"] + grey)
            y, x = info["y"], info["x"]
            self.assertEqual(int(title[y, x]) & 0x3FF, cursor)
            self.assertNotEqual(int(title[y + 2, x]) & 0x3FF, cursor)
            self.assertEqual(info["rows"].shape, (7, len("2 PLAYERS") + 2))
        lines = list(ui_art.title_declarations(game_with(menu=dict(title=dict(items=three)))))
        self.assertIn("#define TITLE_ITEMS 3", lines)
        self.assertIn(f"#define TITLE_ACTIONS {0x321}", lines)
        self.assertEqual(list(ui_art.title_declarations(game_with())), [])

    TALL = dict(items=[dict(action="start"), dict(action="coop"), dict(action="continue")],
                letters="serif", x=6, y=20, cursor=dict(tiles=[2, 4], size=16, palette=3),
                colors=dict(idle=["000000", "202020", "404040"], lit=["000000", "808080", "ffffff"],
                            glow=["000000", "f80000", "ffffff"]))

    def test_tall_letters_and_a_sprite_cursor(self):
        game = game_with(menu=dict(title=self.TALL))
        info = ui_art.title_items(game)
        self.assertEqual((info["x"], info["y"], info["width"]), (6, 20, 9))
        title = maps(game)[3]
        self.assertFalse(title[14:28].any(), "the kit writes the rows with their letters")
        blank = lambda n: np.zeros((8, 8), np.uint8)
        styles = {}
        for style in ("block", "stencil", "serif", "italic", "round"):
            info = ui_art.title_items(game_with(menu=dict(title=dict(self.TALL, letters=style))))
            tiles, rows = ui_art.tall_letters(info, blank, None)
            self.assertLessEqual(len(tiles), ui_art.TALL_TILES)
            self.assertEqual(rows.shape, (7, 2, info["width"]))
            self.assertFalse(rows[0].any(), "CONTINUE leaves no trace without a save")
            idle, lit = rows[1], rows[2]
            np.testing.assert_array_equal(idle & 0x3FF, lit & 0x3FF)
            self.assertEqual({int(w) >> 10 & 7 for w in lit.flat if w}, {1})
            styles[style] = b"".join(t.tobytes() for t in tiles)
        self.assertEqual(len(set(styles.values())), 5)
        lines = list(ui_art.title_declarations(game))
        self.assertIn("#define TITLE_LETTERS 1", lines)
        self.assertIn("#define TITLE_SPRITE_TILES 2, 4", lines)
        self.assertIn(f"#define TITLE_SPRITE_X ({6 * 8 - 18})", lines)
        glow = ui_art.title_glow(ui_art.title_items(game))
        self.assertEqual(glow.shape, (4, 3))
        self.assertEqual(glow[0].tolist(), [0, 0x10 * 0x421, 0x7FFF])
        self.assertEqual(int(glow[2, 1]), 0x1F)
        base = list(range(16))
        self.assertEqual(ui_art.title_palette(ui_art.title_items(game), base)[5:8], glow[0].tolist())

    def test_tall_letters_errors(self):
        for change, message in (
            (dict(layout="panel"), "need the frameless layout"),
            (dict(cursor=dict(tiles=[0], size=32)), "sprites are 8 or 16 pixels"),
            (dict(colors=dict(glow=["000000"] * 3)), "glow needs lit"),
        ):
            with self.assertRaisesRegex(ValueError, message):
                game = game_with(menu=dict(title=dict(self.TALL, **change)))
                list(ui_art.title_declarations(game))
        with self.assertRaisesRegex(ValueError, "colors needs art.title_banner"):
            ui_art.title_items(game_with(menu=dict(title=self.TALL), banner=False))

    def test_item_errors(self):
        start = dict(action="start")
        for title, message in (
            (dict(items=[start], prompt="PRESS START"), "items replaces prompt"),
            (dict(items=[dict(action="coop")]), "must have the action start"),
            (dict(items=[start, start]), "may appear once"),
            (dict(items=[start], width=5), "need a box at least 10x1"),
            (dict(items=[start], x=30), "leaves the 32x28 screen"),
        ):
            with self.assertRaisesRegex(ValueError, message):
                maps(game_with(menu=dict(title=title)))
        game = game_with(menu=dict(title=dict(items=[start, dict(action="continue")])))
        del game["scene"]["saves"]
        with self.assertRaisesRegex(ValueError, "needs scene.saves"):
            maps(game)

    def test_the_menu_starts_coop_and_continues_a_save(self):
        (ROOT / ".cache").mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT / ".cache") as tmp:
            proj = Path(tmp) / "menu"
            run = lambda *a: subprocess.run([str(ROOT / "cetras"), *a], cwd=ROOT, capture_output=True, text=True)
            self.assertEqual(run("new", str(proj), "--template", "topdown", "--title", "MENU").returncode, 0)
            proc = run("build", "--project", str(proj))
            self.assertEqual(proc.returncode, 0, proc.stdout[-2000:] + proc.stderr[-2000:])
            rom = Path(json.loads(proc.stdout.strip().splitlines()[-1])["rom"])
            sym = rom.with_suffix(".sym").read_text()

            def at_the_end(case, *extra):
                """The menu's choice, players in, title flag and room at the last update of `case`."""
                names = ("ct_title_at", "active.topdown", "title.topdown", "td_room.topdown")
                peeks = [a for n in names for a in ("--peek", f"{play.probe_address(sym, n)}:2")]
                out = Path(tmp) / "state.json"
                play.run([play.LUNA, "state", rom, "--until-frame", str(case["frames"]), "--no-render",
                          "--peek-at", play.probe_address(sym, "ct_game_wait"), *peeks, *map(str, extra),
                          "--out", out, *map(str, play.inputs(case))], timeout=200)
                last = json.loads(out.read_text())["peek_hits"][-1]["peeks"]
                return [int.from_bytes(bytes.fromhex(v["bytes_hex"]), "little") for v in last]

            def tap(*keys):
                """Pad 1 taps `keys` on the title, ten frames apart."""
                p1 = []
                for i, key in enumerate(keys):
                    p1 += [dict(frame=30 + 10 * i, buttons=[key]), dict(frame=33 + 10 * i, buttons=[])]
                return dict(frames=50 + 10 * len(keys), p1=p1, p2=[], checks=[])

            self.assertEqual(at_the_end(tap()), [0, 1, 1, 0])
            self.assertEqual(at_the_end(tap("down", "down")), [0, 1, 1, 0], "CONTINUE is skipped without a save")
            self.assertEqual(at_the_end(tap("start")), [0, 1, 0, 0])
            self.assertEqual(at_the_end(tap("down", "a")), [1, 2, 0, 0], "2 PLAYERS brings player 2 in")

            # The starter's own run saves the last room; the menu then opens on CONTINUE.
            save = Path(tmp) / "save.srm"
            quest = json.loads((proj / "replays/play.json").read_text())
            room = at_the_end(quest, "--srm-out", save)[3]
            self.assertGreater(room, 0)
            self.assertEqual(at_the_end(tap(), "--srm-in", save), [2, 1, 1, 0])
            self.assertEqual(at_the_end(tap("start"), "--srm-in", save), [2, 1, 0, room])
            self.assertEqual(at_the_end(tap("up", "up", "start"), "--srm-in", save), [0, 1, 0, 0], "a new game")

    def test_clear_full_and_minimal(self):
        game = game_with(menu=dict(clear=dict(layout="full")))
        _, _, clear, _, perfect = maps(game)
        cfg = game["scene"]["topdown"]
        self.assertIn(cfg.get("clear_title", "QUEST CLEAR"), row_text(clear, 1))
        self.assertIn("GRADE A", row_text(clear, 11))
        self.assertIn("GRADE S", row_text(perfect, 11))
        self.assertIn("PRESS START TO REPLAY", row_text(clear, 26))
        diff = [y for y in range(32) if (clear[y] != perfect[y]).any()]
        self.assertTrue(set(diff) <= set(ui_art.RESULT_ROWS), diff)

        game = game_with(menu=dict(clear=dict(layout="minimal")))
        _, _, clear, _, perfect = maps(game)
        self.assertEqual(int(clear[7, 0]) & 0x3FF, 5)
        self.assertIn("GRADE S", row_text(perfect, 10))
        self.assertEqual(int(clear[26, 5]), 0x2000 | 127)  # top-down seals the rows below its room
        diff = [y for y in range(32) if (clear[y] != perfect[y]).any()]
        self.assertTrue(set(diff) <= set(ui_art.RESULT_ROWS), diff)

        game = game_with(genre="platformer", menu=dict(clear=dict(layout="minimal")))
        _, _, clear, _, _ = maps(game)
        self.assertEqual(int(clear[26, 5]), 0)  # open playfield: nothing below the strip

    def test_layout_errors(self):
        cases = [
            (dict(title=dict(width=20)), "holds 18 per line"),
            (dict(title=dict(height=6)), "at least 7 rows high"),
            (dict(title=dict(x=10, width=28)), "leaves the 32x28 screen"),
            (dict(title=dict(position="centre", height=24, start_bar=True)), "must end above row 25"),
            (dict(title=dict(start_bar=True, lines=["START"], prompt="A" * 28)), None),
        ]
        for menu, message in cases:
            if message is None:
                maps(game_with(menu=menu))
                continue
            with self.assertRaisesRegex(ValueError, message, msg=menu):
                maps(game_with(menu=menu))
        game = game_with(menu=dict(clear=dict(layout="minimal")))
        game["scene"]["topdown"]["clear_good"] = "A VERY LONG RESULT LINE TO SHOW"
        with self.assertRaisesRegex(ValueError, "the line holds 32"):
            maps(game)
        with self.assertRaisesRegex(ValueError, "has no title_banner"):
            maps(game_with(menu=dict(title={}), banner=False))
        game = game_with(menu=dict(title={}))
        game["scene"]["hud_frame"] = False
        with self.assertRaisesRegex(ValueError, "needs scene.hud_frame"):
            maps(game)

    def test_schema_accepts_the_menu_and_refuses_typos(self):
        game = game_with(menu=dict(title=dict(layout="frameless", position="left", width=20, align="left"),
                                   clear=dict(layout="full", start_bar=False)),
                         art_keys=dict(ui_frame="ui_frame", ui_font="ui_font"))
        contract.check_game(game)
        game["scene"]["menu"]["title"]["position"] = "middle"
        with self.assertRaises(Exception):
            contract.check_game(game)
        game["scene"]["menu"] = dict(clear=dict(layout="grand"))
        with self.assertRaises(Exception):
            contract.check_game(game)


class Starter(unittest.TestCase):
    def test_starter_builds_with_custom_menus(self):
        with tempfile.TemporaryDirectory() as tmp:
            proj = Path(tmp) / "neon"
            run = lambda *a: subprocess.run([str(ROOT / "cetras"), *a], cwd=ROOT, capture_output=True, text=True)
            self.assertEqual(run("new", str(proj), "--template", "topdown", "--title", "NEON KEEP").returncode, 0)
            for name in ("ui_frame", "ui_font"):
                shutil.copy(FIXTURE / f"{name}.pixels.json", proj / "art")
            game = json.loads((proj / "game.json").read_text())
            game["art"].update(ui_frame="ui_frame", ui_font="ui_font")
            game["scene"]["menu"] = dict(clear=dict(layout="full"))
            (proj / "game.json").write_text(json.dumps(game, indent=1))
            blobs = art.compile_art(game, proj / "art")
            frame = indexed_art.load(FIXTURE / "ui_frame.pixels.json", ui_art.FRAME)
            colors = np.frombuffer(bytes(blobs["colors"]), dtype="<u2")
            self.assertEqual(list(colors[1:4]), ui_art.palette16([0] * 16, frame)[1:4])
            proc = run("build", "--project", str(proj))
            self.assertEqual(proc.returncode, 0, proc.stdout[-2000:] + proc.stderr[-2000:])


if __name__ == "__main__":
    unittest.main()
