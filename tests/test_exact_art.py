"""Exact indexed kit art, `art quantize`, and the converter fixes from docs/kit-art.md §5.

A hand-drawn indexed sheet must reach the cartridge pixel for pixel: these
tests compile real kit games with such sheets and decode the emitted 4bpp
tiles and CGRAM words back to compare them with the source.
"""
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
import art
from art import compile_art
import art_quantize
import fighter_art
import indexed_art
import kart_art
import pixels
import platformer_art
import rpg_art
import topdown_art


def word(c):
    r, g, b = c
    return (r >> 3) | ((g >> 3) << 5) | ((b >> 3) << 10)


def decode_4bpp(data, width=128):
    """SNES 4bpp tiles (row-major, `width` px wide) back to an index grid."""
    t = np.frombuffer(bytes(data), dtype=np.uint8).reshape(-1, 32)
    rows = []
    for tile in t:
        grid = np.zeros((8, 8), dtype=np.uint8)
        for y in range(8):
            for plane, at in enumerate((2 * y, 2 * y + 1, 16 + 2 * y, 17 + 2 * y)):
                grid[y] |= ((tile[at] >> (7 - np.arange(8))) & 1).astype(np.uint8) << plane
        rows.append(grid)
    per_row = width // 8
    lines = [np.hstack(rows[i : i + per_row]) for i in range(0, len(rows), per_row)]
    return np.vstack(lines)


def decode_2bpp_tile(data, n):
    tile = np.frombuffer(bytes(data), dtype=np.uint8)[16 * n : 16 * n + 16]
    grid = np.zeros((8, 8), dtype=np.uint8)
    for y in range(8):
        grid[y] = ((tile[2 * y] >> (7 - np.arange(8))) & 1) | (((tile[2 * y + 1] >> (7 - np.arange(8))) & 1) << 1)
    return grid


def obj_palette(cgram, slot):
    """OBJ palette `slot` colours 1..15. Colours 1-4 of OBJ palettes 4 and 5 are always replaced by the
    engine's icon colours (tools/art.py, colors[192:197] and [208:213]); see docs/kit-art.md §5."""
    words = list(cgram[128 + slot * 16 + 1 : 128 + slot * 16 + 16])
    return words[4:] if slot in (4, 5) else words


def expect(pal, slot):
    words = [word(c) for c in pal]
    return words[4:] if slot in (4, 5) else words


def colours(seed, n=15):
    rng = np.random.default_rng(seed)
    return [tuple(int(v) for v in rng.integers(0, 256, 3)) for _ in range(n)]


def drawing(h, w, seed, top=15):
    """A deterministic 'hand-drawn' sprite: every index 1..top, holes of index 0, odd shapes."""
    rng = np.random.default_rng(seed)
    data = rng.integers(1, top + 1, (h, w)).astype(np.uint8)
    yy, xx = np.mgrid[0:h, 0:w]
    data[(xx + 2 * yy) % 7 == 0] = 0
    data[0, :] = 0
    return data


def grid_png(layout, path, seed, top=15):
    """The kit's whole grid as an indexed PNG, the way a pixel editor would save it."""
    width, height = layout.size
    idx = np.zeros((height, width), dtype=np.uint8)
    for i, r in enumerate(layout.roles):
        x, y = layout.where(r)
        idx[y : y + r.h, x : x + r.w] = drawing(r.h, r.w, seed + i, top)
    pal = [(0, 0, 0)] + colours(seed, 15)
    im = Image.frombytes("P", (width, height), idx.tobytes())
    im.putpalette([c for rgb in pal for c in rgb])
    im.save(path, transparency=0)
    return idx, pal[1:]


def import_png(png, out):
    out.write_text(json.dumps(pixels.from_png(png)) + "\n")


def copy_game(name, tmp):
    dst = Path(tmp) / name
    shutil.copytree(ROOT / "games" / name, dst, ignore=shutil.ignore_patterns("replays"))
    return dst, json.loads((dst / "game.json").read_text())


class ExactRoute(unittest.TestCase):
    def roles(self, layout, idx):
        out = {}
        for r in layout.roles:
            x, y = layout.where(r)
            out[r.name] = idx[y : y + r.h, x : x + r.w]
        return out

    def test_platformer_sprites_and_tiles_are_pixel_exact(self):
        with tempfile.TemporaryDirectory() as tmp:
            proj, game = copy_game("cobalt-dash", tmp)
            src_s, pal_s = grid_png(platformer_art.SPRITES, Path(tmp) / "s.png", 10)
            src_t, pal_t = grid_png(platformer_art.TILES, Path(tmp) / "t.png", 40)
            import_png(Path(tmp) / "s.png", proj / "art" / (game["art"]["platformer_sprites"] + ".pixels.json"))
            import_png(Path(tmp) / "t.png", proj / "art" / (game["art"]["platformer_tiles"] + ".pixels.json"))
            blobs = compile_art(game, proj / "art")
        obj = decode_4bpp(blobs["actors"])
        cgram = np.frombuffer(blobs["colors"], dtype="<u2")
        roles = self.roles(platformer_art.SPRITES, src_s)
        for name, (y, x) in platformer_art.SPRITE_SLOTS.items():
            data = roles[name]
            self.assertTrue(np.array_equal(obj[y : y + data.shape[0], x : x + data.shape[1]], data), name)
        for slot in (0, 2, 3, 4):  # hero, enemy, boss and gem groups share the one imported palette
            self.assertEqual(obj_palette(cgram, slot), expect(pal_s, slot))
        street = decode_4bpp(blobs["street"], width=8)
        for k, r in enumerate(platformer_art.TILES.roles, 1):
            want = self.roles(platformer_art.TILES, src_t)[r.name]
            q = [street[(4 * k + j) * 8 : (4 * k + j + 1) * 8] for j in range(4)]
            got = np.vstack([np.hstack(q[:2]), np.hstack(q[2:])])
            self.assertTrue(np.array_equal(got, want), r.name)
        self.assertEqual(list(cgram[33:48]), [word(c) for c in pal_t])

    def test_topdown_sprites_and_tiles_are_pixel_exact(self):
        with tempfile.TemporaryDirectory() as tmp:
            proj, game = copy_game("sunstone-keep", tmp)
            src_s, pal_s = grid_png(topdown_art.SPRITES, Path(tmp) / "s.png", 70)
            src_t, pal_t = grid_png(topdown_art.TILES, Path(tmp) / "t.png", 90)
            import_png(Path(tmp) / "s.png", proj / "art" / (game["art"]["topdown_sprites"] + ".pixels.json"))
            import_png(Path(tmp) / "t.png", proj / "art" / (game["art"]["topdown_tiles"] + ".pixels.json"))
            blobs = compile_art(game, proj / "art")
        obj = decode_4bpp(blobs["actors"])
        cgram = np.frombuffer(blobs["colors"], dtype="<u2")
        roles = self.roles(topdown_art.SPRITES, src_s)

        def at(tile, size):
            y, x = (tile // 16) * 8, (tile % 16) * 8
            return obj[y : y + size, x : x + size]

        for name, tile, size in (("hero_down", 0, 16), ("hero_up", 4, 16), ("hero_right", 8, 16),
                                 ("slime", 32, 16), ("knight", 36, 16), ("archer", 40, 16),
                                 ("boomerang", 44, 16), ("key", 68, 16), ("relic", 70, 16), ("sword", 72, 16),
                                 ("heart", 100, 8), ("key_icon", 105, 8), ("boomerang_icon", 106, 8),
                                 ("sword_icon", 107, 8)):
            self.assertTrue(np.array_equal(at(tile, size), roles[name]), name)
        boss = np.vstack([np.hstack([at(64, 16), at(66, 16)]), np.hstack([at(96, 16), at(98, 16)])])
        self.assertTrue(np.array_equal(boss, roles["boss"]))
        for slot in (0, 2, 3, 4, 5, 6):
            self.assertEqual(obj_palette(cgram, slot), expect(pal_s, slot))
        street = decode_4bpp(blobs["street"], width=8)
        for k, r in enumerate(topdown_art.TILES.roles):
            want = self.roles(topdown_art.TILES, src_t)[r.name]
            q = [street[(4 * k + j) * 8 : (4 * k + j + 1) * 8] for j in range(4)]
            self.assertTrue(np.array_equal(np.vstack([np.hstack(q[:2]), np.hstack(q[2:])]), want), r.name)
        self.assertEqual(list(cgram[33:48]), [word(c) for c in pal_t])  # overworld theme

    def test_fighter_poses_are_pixel_exact_with_named_palettes(self):
        with tempfile.TemporaryDirectory() as tmp:
            proj, game = copy_game("solar-strike", tmp)
            src, pal = grid_png(fighter_art.SPRITES, Path(tmp) / "f.png", 120)
            spec = pixels.from_png(Path(tmp) / "f.png")
            rival = colours(5)
            spec["palettes"] = [dict(name="rival2", colors=indexed_art.rgb_hex(rival))]
            out = proj / "art" / (game["art"]["fighter_sprites"] + ".pixels.json")
            out.write_text(json.dumps(spec))
            blobs = compile_art(game, proj / "art")
        obj = decode_4bpp(blobs["actors"])
        cgram = np.frombuffer(blobs["colors"], dtype="<u2")
        roles = self.roles(fighter_art.SPRITES, src)
        for p, name in enumerate(fighter_art.POSES):
            dr, dc = divmod(p, 2)
            self.assertTrue(np.array_equal(obj[dr * 48 : dr * 48 + 48, dc * 48 : dc * 48 + 48], roles[name]), name)
        self.assertEqual(list(cgram[129:144]), [word(c) for c in pal])
        self.assertEqual(list(cgram[161:176]), [word(c) for c in rival])  # rival2 = OBJ palette 2
        builtin = [word(c) for c in fighter_art.BUILTIN_RGB["rival1"]]
        self.assertEqual(list(cgram[145:160]), builtin)  # not named: built-in colourway

    def test_kart_rpg_and_portrait_pack_exactly(self):
        # Kart: drawn indices go straight into the team slots.
        ind = indexed_art.Indexed(dict(kart=drawing(32, 32, 1), kart_far=drawing(16, 16, 2), orb=drawing(16, 16, 3)),
                                  dict(team=colours(1), items=colours(2)))
        obj, pals = kart_art.pack_kart_actors(ind, tracks=None)
        self.assertTrue(np.array_equal(obj[0:32, 0:32], ind.frames["kart"]))
        self.assertTrue(np.array_equal(obj[64:80, 32:48], ind.frames["kart_far"]))
        self.assertTrue(np.array_equal(obj[80:96, 16:32], ind.frames["orb"]))
        self.assertEqual(pals[1:16], [word(c) for c in colours(1)])
        self.assertEqual(pals[81:96], [word(c) for c in colours(2)])
        # RPG: two sheets share palette groups.
        ow = indexed_art.Indexed(dict(hero_down=drawing(16, 16, 4)), dict(hero=colours(3)), {"hero"})
        bt = indexed_art.Indexed(dict(boss_idle=drawing(64, 64, 5)), dict(boss=colours(4)))
        obj, pals = rpg_art.pack_rpg_sprites(rpg_art.merge_sprites(ow, bt))
        self.assertTrue(np.array_equal(obj[0:16, 0:16], ow.frames["hero_down"]))
        self.assertTrue(np.array_equal(obj[128:192, 0:64], bt.frames["boss_idle"]))
        self.assertEqual(pals[1:16], [word(c) for c in colours(3)])
        self.assertEqual(pals[113:128], [word(c) for c in colours(4)])
        clash = indexed_art.Indexed(dict(hero_battle=drawing(32, 32, 6)), dict(hero=colours(9)), {"hero"})
        with self.assertRaisesRegex(ValueError, "palette group hero differs"):
            rpg_art.merge_sprites(ow, clash)
        # Portrait: 2bpp indices land in HUD tiles 6-9 and 16 as drawn.
        face = drawing(16, 16, 7, top=3)
        sheet = art._ornate_hud_sheet(emblem="crest", portrait=indexed_art.Indexed(
            dict(portrait=face, badge=drawing(8, 8, 8, top=3)), dict(hud=art.PORTRAIT_PREVIEW)))
        self.assertTrue(np.array_equal(sheet[0:8, 48:64], face[0:8]))
        self.assertTrue(np.array_equal(sheet[0:8, 64:80], face[8:16]))
        self.assertTrue(np.array_equal(sheet[8:16, 0:8], drawing(8, 8, 8, top=3)))

    def test_exact_route_rejects_what_it_cannot_pack(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "x.pixels.json"
            spec = dict(version=1, palette=["ffffff"] * 15,
                        parts=[dict(name="p", rows=["1" * 30] * 30)],
                        frames=[dict(name="hero_idle", width=30, height=30, stamps=[dict(part="p", x=0, y=0)])])
            path.write_text(json.dumps(spec))
            with self.assertRaisesRegex(ValueError, "hero_idle is 30x30; platformer_sprites needs 32x32"):
                indexed_art.load(path, platformer_art.SPRITES)
            spec["frames"][0].update(name="sheet", width=128, height=64)
            spec["parts"][0]["rows"] = ["1"] * 1
            spec["frames"][0]["stamps"] = [dict(part="p", x=90, y=60)]  # gem 64..79 x 32..47, boss from x=96
            path.write_text(json.dumps(spec))
            with self.assertRaisesRegex(ValueError, "x=90 y=60 lies outside every platformer_sprites role"):
                indexed_art.load(path, platformer_art.SPRITES)
            spec["frames"][0]["stamps"][0].update(x=0, y=0)
            spec["palettes"] = [dict(name="villain", colors=["000000"] * 15)]
            path.write_text(json.dumps(spec))
            with self.assertRaisesRegex(ValueError, "unknown palette villain"):
                indexed_art.load(path, platformer_art.SPRITES)
            del spec["palettes"]
            spec["frames"][0].update(name="floor", width=16, height=16)
            path.write_text(json.dumps(spec))
            with self.assertRaisesRegex(ValueError, "needs every role; missing"):
                indexed_art.load(path, platformer_art.TILES)
            spec["parts"][0]["rows"] = ["4"]
            spec["frames"][0].update(name="sheet", width=24, height=16)
            path.write_text(json.dumps(spec))
            with self.assertRaisesRegex(ValueError, "uses index 4; hud_portrait allows 0..3"):
                indexed_art.load(path, art.PORTRAIT)


class Quantize(unittest.TestCase):
    def test_quantize_then_exact_build_matches_the_high_colour_build(self):
        # For every kit showcase: write the indexed sheets, hide the PNGs, rebuild: same bytes.
        for name in ("cobalt-dash", "sunstone-keep", "solar-strike", "apex-circuit", "astral-loom"):
            with self.subTest(name), tempfile.TemporaryDirectory() as tmp:
                proj, game = copy_game(name, tmp)
                before = compile_art(game, ROOT / "games" / name / "art")
                report = art_quantize.quantize(proj)
                self.assertTrue(report["written"], report)
                for item in report["written"]:
                    self.assertTrue(Path(item["preview"]).is_file())
                    Path(item["source"]).rename(Path(item["source"]).with_suffix(".was"))
                after = compile_art(game, proj / "art")
                changed = sorted(k for k, v in before.items()
                                 if isinstance(v, (bytes, bytearray)) and bytes(after.get(k, b"")) != bytes(v))
                self.assertEqual(changed, [])

    def test_cli_quantize_one_key_and_refuse_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            proj, game = copy_game("cobalt-dash", tmp)
            run = lambda *extra: subprocess.run(
                [str(ROOT / "cetras"), "art", "quantize", "--project", str(proj), *extra],
                capture_output=True, text=True)
            proc = run("--key", "platformer_sprites")
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            out = json.loads(proc.stdout)
            self.assertEqual([w["key"] for w in out["written"]], ["platformer_sprites"])
            sheet = proj / "art" / (game["art"]["platformer_sprites"] + ".pixels.json")
            self.assertTrue(sheet.is_file())
            self.assertEqual(sorted(pixels.Sheet(sheet).palettes), ["boss", "enemy", "gem", "hero"])
            proc = run("--key", "platformer_sprites")
            self.assertNotEqual(proc.returncode, 0)
            self.assertIn("already exact", proc.stdout + proc.stderr)  # the .pixels.json now wins over the PNG
            proc = run("--key", "platformer_sprites", "--force")
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            proc = run("--key", "rpg_tiles")
            self.assertNotEqual(proc.returncode, 0)
            self.assertIn("not a quantizable input", proc.stdout + proc.stderr)


class ConverterFixes(unittest.TestCase):
    def test_empty_cell_groups_no_longer_crash(self):
        blank = np.zeros((32, 32, 4), dtype=np.uint8)
        for quantize in (platformer_art._quantize_rgba_group, topdown_art._quantize_rgba_group):
            _, pal, idx = quantize([blank, blank])
            self.assertEqual(len(pal), 15)
            self.assertFalse(idx[0].any())
        words, idx, pal = kart_art._quantize_kt_group([blank])
        self.assertEqual(len(words), 16)
        with tempfile.TemporaryDirectory() as tmp:
            sheet = np.zeros((128, 256, 3), dtype=np.uint8)
            sheet[:] = (255, 0, 255)
            sheet[8:56, 8:56] = (40, 120, 200)  # only the first hero cell is drawn; the boss cell is empty
            Image.fromarray(sheet).save(Path(tmp) / "s.png")
            obj, pals = platformer_art.build_platformer_sprites(Path(tmp) / "s.png")
            self.assertFalse(obj[32:64, 64:96].any())

    def test_pack_palette_must_have_15_colours(self):
        with tempfile.TemporaryDirectory() as tmp:
            proj, game = copy_game("sunken-crown", tmp)
            path = proj / "art" / (game["art"]["shmup_pack"] + ".json")
            pack = json.loads(path.read_text())
            pack["palettes"]["p1"] = pack["palettes"]["p1"][:14]
            path.write_text(json.dumps(pack))
            with self.assertRaisesRegex(ValueError, r"shmup_pack\.palettes\.p1: expected 15 colours .* got 14"):
                compile_art(game, proj / "art")
        with self.assertRaisesRegex(ValueError, r"rungun_pack\.palettes\.fx\[2\]: expected an rrggbb"):
            art.pack_ramp({"fx": ["000000", "ffffff", "red"] + ["000000"] * 12}, "rungun_pack", "fx")

    def test_kits_without_a_portrait_get_a_neutral_crest(self):
        def emblem(name, drop_portrait):
            proj, game = copy_game(name, tmp)
            if drop_portrait:
                game["art"].pop("hud_portrait", None)
            hud = compile_art(game, proj / "art")["hud"]
            return [decode_2bpp_tile(hud, n).tolist() for n in (6, 7, 8, 9, 16)]

        with tempfile.TemporaryDirectory() as tmp:
            submarine = emblem("sunken-crown", False)  # the shmup keeps its submarine
            crest = emblem("cobalt-dash", True)
            self.assertNotEqual(crest, submarine)
            self.assertEqual(crest, emblem("solar-strike", True))
        # Every non-shmup showcase draws its own portrait, so none of them shows the fallback.
        for name in ("cobalt-dash", "sunstone-keep", "solar-strike", "apex-circuit", "astral-loom", "iron-front"):
            game = json.loads((ROOT / "games" / name / "game.json").read_text())
            self.assertTrue((ROOT / "games" / name / "art" / (game["art"]["hud_portrait"] + ".png")).is_file())

    def test_fighter_stage_docstring_names_the_real_size(self):
        doc = fighter_art.compile_stage_bg.__doc__
        self.assertIn("256x224", doc)
        self.assertNotIn("256x168", doc)

    def test_purple_is_kept_on_the_exact_route_only(self):
        purple = (100, 40, 140)  # dark purple: not keyed as background, so the spill rule blackens it
        im = Image.new("RGBA", (4, 4), purple + (255,))
        keyed = np.asarray(platformer_art._chroma_key_magenta(im))
        self.assertEqual(tuple(keyed[0, 0, :3]), (16, 16, 24))  # legacy high-colour route, unchanged
        keyed = np.asarray(fighter_art._chroma_key_magenta(im))
        self.assertEqual(tuple(keyed[0, 0, :3]), (16, 16, 24))
        ind = indexed_art.Indexed(dict(hero_idle=np.full((32, 32), 3, dtype=np.uint8)),
                                  dict(hero=[(0, 0, 0)] * 2 + [purple] + [(0, 0, 0)] * 12))
        obj, pals = platformer_art.pack_platformer_sprites(ind)
        self.assertEqual(pals[3], word(purple))
        self.assertTrue((obj[0:32, 0:32] == 3).all())


class StarterWithHandDrawnArt(unittest.TestCase):
    def test_platformer_starter_builds_and_clears_with_indexed_art(self):
        (ROOT / ".cache").mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT / ".cache") as tmp:
            proj = Path(tmp) / "starter"
            proc = subprocess.run([str(ROOT / "cetras"), "new", str(proj), "--template", "platformer",
                                   "--title", "HAND DRAWN"], capture_output=True, text=True)
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            grid_png(platformer_art.SPRITES, Path(tmp) / "s.png", 200)
            grid_png(platformer_art.TILES, Path(tmp) / "t.png", 300)
            for png, key in (("s.png", "hand_sprites"), ("t.png", "hand_tiles")):
                proc = subprocess.run([str(ROOT / "cetras"), "import-pixels", str(Path(tmp) / png),
                                       "--out", str(proj / "art" / (key + ".pixels.json"))],
                                      capture_output=True, text=True)
                self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            game = json.loads((proj / "game.json").read_text())
            game["art"].update(platformer_sprites="hand_sprites", platformer_tiles="hand_tiles")
            (proj / "game.json").write_text(json.dumps(game, indent=1) + "\n")
            proc = subprocess.run([str(ROOT / "cetras"), "test", "--project", str(proj)],
                                  capture_output=True, text=True)
            self.assertEqual(proc.returncode, 0, proc.stdout[-2000:] + proc.stderr[-2000:])
            out = json.loads(proc.stdout)
            self.assertTrue(out["ok"], out)
            self.assertEqual(out["scenarios"]["play"]["skipped"], 0)


if __name__ == "__main__":
    unittest.main()
