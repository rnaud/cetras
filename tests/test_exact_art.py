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
import street_art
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
    """OBJ palette `slot` colours 1..15, all of them: kits other than shmup and rungun no longer get
    the engine's icon colours over OBJ palettes 4 and 5 (docs/kit-art.md §0)."""
    return list(cgram[128 + slot * 16 + 1 : 128 + slot * 16 + 16])


def expect(pal, slot):
    return [word(c) for c in pal]


def bg_render(chr_bytes, map_bytes, cgram, rows=32):
    """A BG layer as CGRAM words per pixel (-1 where index 0 leaves it transparent)."""
    tiles = decode_4bpp(chr_bytes, width=8).reshape(-1, 8, 8)
    cgram = np.asarray(cgram, dtype=np.int64)
    nt = np.frombuffer(bytes(map_bytes)[:2048], dtype="<u2").reshape(32, 32)
    out = np.full((rows * 8, 256), -1, dtype=np.int64)
    for ty in range(rows):
        for tx in range(32):
            e = int(nt[ty, tx])
            t = tiles[e & 1023]
            t = t[:, ::-1] if e & 0x4000 else t
            t = t[::-1] if e & 0x8000 else t
            out[ty * 8 : ty * 8 + 8, tx * 8 : tx * 8 + 8] = np.where(t > 0, cgram[((e >> 10) & 7) * 16 + t], -1)
    return out


def tile_bank(seed, n):
    """`n` distinct random 8x8 tiles using indices 1..15 (and a few 0 holes)."""
    rng = np.random.default_rng(seed)
    bank = rng.integers(1, 16, (n, 8, 8)).astype(np.uint8)
    bank[:, 3, 3] = 0
    return bank


def picture(seed, h, w, n):
    """A `w`x`h` picture built from `n` distinct tiles, so it fits a kit's tile budget."""
    rng = np.random.default_rng(seed + 1)
    bank = tile_bank(seed, n)
    pick = rng.integers(0, n, (h // 8, w // 8))
    pick.flat[:n] = np.arange(n)  # use every tile at least once
    return bank[pick].transpose(0, 2, 1, 3).reshape(h, w)


def write_sheet(path, frames, palettes):
    """Write a .pixels.json holding `frames` {name: grid} and `palettes` {name: colours}."""
    names = list(palettes)
    spec = indexed_art._sheet_spec("test", list(frames.items()), [(n, palettes[n]) for n in names])
    path.write_text(json.dumps(spec))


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


def street_columns(panel):
    """One street panel as packed (33 slots of 18 tiles, column by column) back to 144x256 indices."""
    cols = decode_4bpp(panel, width=8).reshape(32, 144, 8)
    return np.hstack(list(cols))


def words_of(pal):
    return np.array([0] + [word(c) for c in pal])


def banded(data, bands, pals):
    """`data` as CGRAM words per pixel, each row band in its own palette (-1 for index 0)."""
    out = np.full(data.shape, -1, dtype=np.int64)
    for group, y0, y1 in bands:
        part = data[y0:y1]
        out[y0:y1] = np.where(part > 0, words_of(pals[group])[part], -1)
    return out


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


class ExactBackdrops(unittest.TestCase):
    """Title banner, kart horizon, fighter stage and RPG battle backdrop: drawn, compiled, decoded."""

    def test_title_banner_layers_are_pixel_exact(self):
        rng = np.random.default_rng(3)
        owner = rng.integers(0, 3, (14, 32))  # tiles in banner1, banner4 and banner7
        owner[0, 0] = 3  # one tile left empty: index 0 everywhere
        cells = picture(30, 112, 256, 300)
        layers = {}
        for g, name in ((0, "banner1"), (1, "banner4"), (2, "banner7")):
            mask = np.repeat(np.repeat(owner == g, 8, axis=0), 8, axis=1)
            layers[name] = np.where(mask, cells, 0).astype(np.uint8)
        pals = {f"banner{i}": colours(40 + i) for i in range(1, 8)}
        with tempfile.TemporaryDirectory() as tmp:
            proj, game = copy_game("sunstone-keep", tmp)  # hud_frame: palette 0 stays the HUD's
            write_sheet(proj / "art" / (game["art"]["title_banner"] + ".pixels.json"), layers, pals)
            own = compile_art(game, proj / "art")
            colors = game["scene"]["menu"]["title"].pop("colors")  # unless the title has its own
            blobs = compile_art(game, proj / "art")
        pal = np.frombuffer(blobs["bannerpal"], dtype="<u2")
        cgram = np.frombuffer(blobs["colors"], dtype="<u2")
        self.assertEqual(list(pal[:16]), list(cgram[:16]))
        titled = list(np.frombuffer(own["bannerpal"], dtype="<u2"))
        self.assertEqual(titled[5:8], [word([int(c[i : i + 2], 16) for i in (0, 2, 4)]) for c in colors["lit"]])
        self.assertEqual(titled[8:], list(pal[8:]))
        for i in range(1, 8):
            self.assertEqual(list(pal[i * 16 + 1 : i * 16 + 16]), [word(c) for c in pals[f"banner{i}"]])
        shown = bg_render(blobs["banner"], blobs["bannermap"], pal, rows=14)
        want = np.full((112, 256), -1, dtype=np.int64)
        for name, data in layers.items():
            words = np.array([0] + [word(c) for c in pals[name]])
            want[data > 0] = words[data][data > 0]
        self.assertTrue(np.array_equal(shown, want))

    def test_full_screen_title_shares_tiles(self):
        cells = picture(31, 224, 128, 300)
        data = np.hstack((cells, cells[:, ::-1])).astype(np.uint8)  # the right half is the left, mirrored
        pal = colours(41)
        with tempfile.TemporaryDirectory() as tmp:
            proj, game = copy_game("cobalt-dash", tmp)
            path = proj / "art" / (game["art"]["title_banner"] + ".pixels.json")
            write_sheet(path, dict(banner2=data), dict(banner2=pal))
            blobs = compile_art(game, proj / "art")
            self.assertLessEqual(len(blobs["banner"]), 32 * 450)
            shown = bg_render(blobs["banner"], blobs["bannermap"], np.frombuffer(blobs["bannerpal"], dtype="<u2"), rows=28)
            words = np.array([0] + [word(c) for c in pal])
            self.assertTrue(np.array_equal(shown, np.where(data > 0, words[data], -1)))
            noise = np.random.default_rng(5).integers(1, 16, (224, 256)).astype(np.uint8)
            write_sheet(path, dict(banner2=noise), dict(banner2=pal))
            with self.assertRaisesRegex(ValueError, "896"):
                compile_art(game, proj / "art")

    def test_a_full_screen_png_is_reduced_to_the_tiles_that_fit(self):
        rng = np.random.default_rng(6)
        art_in = np.zeros((224, 256, 3), dtype=np.uint8)
        art_in[:112] = rng.integers(0, 256, (112, 256, 3))      # detail, which must survive
        art_in[112:] = 40 + rng.integers(0, 3, (112, 256, 3))   # nearly flat, which can be shared
        import marquee
        tiles = lambda a: a.reshape(28, 8, 32, 8, 3).transpose(0, 2, 1, 3, 4).reshape(896, 64, 3)
        out = marquee.share_tiles(tiles(art_in), marquee.FULL_TILES - 1)
        self.assertTrue(np.array_equal(out[:448], tiles(art_in)[:448]))
        with tempfile.TemporaryDirectory() as tmp:
            Image.fromarray(art_in).save(Path(tmp) / "t.png")
            packed = marquee.pack_banner(marquee.banner_indexed(Path(tmp) / "t.png"))
        self.assertLessEqual(len(packed["banner"]), 32 * marquee.FULL_TILES)

    def test_title_banner_from_one_imported_frame(self):
        with tempfile.TemporaryDirectory() as tmp:
            idx = picture(5, 112, 256, 448).astype(np.uint8)
            pal = colours(6)
            im = Image.frombytes("P", (256, 112), idx.tobytes())
            im.putpalette([c for rgb in [(0, 0, 0)] + pal for c in rgb])
            im.save(Path(tmp) / "b.png", transparency=0)
            proj, game = copy_game("sunken-crown", tmp)
            import_png(Path(tmp) / "b.png", proj / "art" / (game["art"]["title_banner"] + ".pixels.json"))
            blobs = compile_art(game, proj / "art")
        pal_words = np.frombuffer(blobs["bannerpal"], dtype="<u2")
        shown = bg_render(blobs["banner"], blobs["bannermap"], pal_words, rows=14)
        words = np.array([0] + [word(c) for c in pal])
        self.assertTrue(np.array_equal(shown, np.where(idx > 0, words[idx], -1)))

    def test_kart_horizon_is_pixel_exact(self):
        band = picture(7, 48, 128, 20)  # mirrored, so flips are shared; the doubled HUD rows add tiles
        pal, canyon = colours(8), colours(9)
        with tempfile.TemporaryDirectory() as tmp:
            proj, game = copy_game("apex-circuit", tmp)
            name = game["art"]["horizon"]
            write_sheet(proj / "art" / (name + ".pixels.json"), dict(base=band), dict(horizon=pal))
            for track in game["scene"]["kart"]["tracks"]:
                track["horizon"] = name  # every track: the horizon's own colours
            blobs = compile_art(game, proj / "art")
        lvlpal = np.frombuffer(blobs["lvlpal"], dtype="<u2")
        full = np.hstack((band, band[:, ::-1]))
        full = np.vstack((np.repeat(full[:16], 2, axis=0), full))
        words = np.array([0] + [word(c) for c in pal])
        for i in range(len(game["scene"]["kart"]["tracks"])):
            cg = lvlpal[i * 128 : (i + 1) * 128]
            self.assertEqual(list(cg[65:80]), [word(c) for c in pal])
            shown = bg_render(blobs[f"ksky{i}"], blobs[f"kskymap{i}"], cg, rows=10)
            self.assertTrue(np.array_equal(shown, np.where(full > 0, words[full], -1)))
        # A full 256x80 frame is shown as drawn; `canyon` replaces that theme's regrade.
        tall = picture(11, 80, 256, 110)
        _, sky_map, themes = kart_art.pack_horizon(indexed_art.Picture(dict(base=tall), dict(horizon=pal, canyon=canyon)))
        sky, _, _ = kart_art.pack_horizon(indexed_art.Picture(dict(base=tall), dict(horizon=pal)))
        cg = np.zeros(128, dtype=np.int64)
        cg[64:80] = themes["meadow"]
        shown = bg_render(sky, sky_map, cg, rows=10)
        self.assertTrue(np.array_equal(shown, np.where(tall > 0, np.array([0] + [word(c) for c in pal])[tall], -1)))
        self.assertEqual(themes["canyon"][1:], [word(c) for c in canyon])
        self.assertEqual(themes["starlight"][1:], [word(kart_art._horizon_regrade(c, "starlight")) for c in pal])

    def test_fighter_stage_is_pixel_exact(self):
        stage = np.vstack([picture(20, 64, 256, 150), picture(21, 80, 256, 180), picture(22, 80, 256, 170)])
        pals = dict(top=colours(23), middle=colours(24), bottom=colours(25))
        with tempfile.TemporaryDirectory() as tmp:
            proj, game = copy_game("solar-strike", tmp)
            for st in game["scene"]["fighter"]["stages"]:
                st["bg"] = "hand_stage"
            write_sheet(proj / "art" / "hand_stage.pixels.json", dict(stage=stage), pals)
            blobs = compile_art(game, proj / "art")
        cg = np.frombuffer(blobs["lvlpal"], dtype="<u2")[:128]
        for slot, name in ((2, "top"), (3, "middle"), (4, "bottom")):
            self.assertEqual(list(cg[slot * 16 + 1 : slot * 16 + 16]), [word(c) for c in pals[name]])
        shown = bg_render(blobs["fbg0"], blobs["fmap0"], cg, rows=28)
        want = np.full((224, 256), -1, dtype=np.int64)
        for (y0, y1), name in (((0, 64), "top"), ((64, 144), "middle"), ((144, 224), "bottom")):
            words = np.array([0] + [word(c) for c in pals[name]])
            part = stage[y0:y1]
            want[y0:y1] = np.where(part > 0, words[part], -1)
        self.assertTrue(np.array_equal(shown, want))

    def test_rpg_battle_backdrop_is_pixel_exact(self):
        bd = np.vstack([picture(50, 48, 256, 80), picture(51, 48, 256, 90), picture(52, 48, 256, 84)])
        pals = dict(top=colours(53), middle=colours(54), bottom=colours(55))
        with tempfile.TemporaryDirectory() as tmp:
            proj, game = copy_game("astral-loom", tmp)
            write_sheet(proj / "art" / (game["art"]["rpg_battle_bg"] + ".pixels.json"), dict(base=bd), pals)
            blobs = compile_art(game, proj / "art")
        cg = np.frombuffer(blobs["colors"], dtype="<u2")
        for slot, name in ((5, "top"), (6, "middle"), (7, "bottom")):
            self.assertEqual(list(cg[slot * 16 + 1 : slot * 16 + 16]), [word(c) for c in pals[name]])
        shown = bg_render(blobs["sky"], blobs["skymap"], cg)
        want = np.full((256, 256), -1, dtype=np.int64)
        for (y0, y1), name in (((0, 48), "top"), ((48, 96), "middle"), ((96, 144), "bottom")):
            words = np.array([0] + [word(c) for c in pals[name]])
            want[32 + y0 : 32 + y1] = np.where(bd[y0:y1] > 0, words[bd[y0:y1]], -1)
        self.assertTrue(np.array_equal(shown, want))

    def test_backdrops_reject_what_they_cannot_pack(self):
        import marquee
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "x.pixels.json"
            pal = dict(horizon=colours(1))
            write_sheet(path, dict(base=picture(1, 40, 256, 10)), pal)
            with self.assertRaisesRegex(ValueError, "frame base is 256x40; horizon needs 256x48 or 128x48 or 256x80"):
                indexed_art.load_backdrop(path, kart_art.HORIZON)
            write_sheet(path, dict(base=picture(1, 48, 256, 10)), dict(dusk=colours(1)))
            with self.assertRaisesRegex(ValueError, "unknown palette dusk"):
                indexed_art.load_backdrop(path, kart_art.HORIZON)
            write_sheet(path, dict(a=picture(1, 48, 256, 10), b=picture(2, 48, 256, 10)), pal)
            with self.assertRaisesRegex(ValueError, "horizon needs one frame; got a, b"):
                indexed_art.load_backdrop(path, kart_art.HORIZON)
            write_sheet(path, dict(base=picture(3, 48, 256, 160)), pal)
            with self.assertRaisesRegex(ValueError, r"horizon has \d+ unique 8x8 tiles .* holds 125"):
                kart_art.build_horizon_sky(path)
            write_sheet(path, dict(base=picture(4, 224, 256, 600)), dict(top=colours(2)))
            with self.assertRaisesRegex(ValueError, r"bg has \d+ unique 8x8 tiles .* holds 510"):
                fighter_art.compile_stage_bg(path, [0] * 16)
            write_sheet(path, dict(base=picture(5, 144, 256, 300)), dict(top=colours(2)))
            with self.assertRaisesRegex(ValueError, r"rpg_battle_bg has \d+ unique 8x8 tiles .* holds 254"):
                rpg_art.build_rpg_battle_bg(path)
            one = np.zeros((112, 256), dtype=np.uint8)
            one[8:16, 16:24] = 1
            write_sheet(path, dict(banner2=one, banner5=one), dict(banner2=colours(3)))
            with self.assertRaisesRegex(ValueError, "tile at x=16 y=8 is drawn in both banner2 and banner5"):
                marquee.banner(path)
            write_sheet(path, dict(banner2=one, sketch=one), dict(banner2=colours(3)))
            with self.assertRaisesRegex(ValueError, "title_banner needs frames named banner1, .*; got banner2, sketch"):
                marquee.banner(path)

    def test_missing_banner_names_both_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            proj, game = copy_game("cobalt-dash", tmp)
            game["art"]["title_banner"] = "nowhere"
            with self.assertRaisesRegex(ValueError, r"title_banner: no nowhere.pixels.json or nowhere.png"):
                compile_art(game, proj / "art")

    def test_over_budget_pictures_round_trip_through_their_sheets(self):
        # The high-colour step merges tiles past each budget; its sheet is what the kit shows,
        # so building the sheet gives the same bytes as building the PNG.
        rng = np.random.default_rng(9)
        with tempfile.TemporaryDirectory() as tmp:
            png = Path(tmp) / "noise.png"
            Image.fromarray(rng.integers(0, 256, (224, 256, 3)).astype(np.uint8)).save(png)
            for step, bd, build in (
                    (kart_art.horizon_indexed, kart_art.HORIZON, kart_art.build_horizon_sky),
                    (fighter_art.stage_bg_indexed, fighter_art.STAGE, lambda p: fighter_art.compile_stage_bg(p, [0] * 16)),
                    (rpg_art.battle_bg_indexed, rpg_art.BATTLE_BG, rpg_art.build_rpg_battle_bg)):
                with self.subTest(bd.key):
                    sheet = Path(tmp) / f"{bd.key}.pixels.json"
                    indexed_art.write_backdrop(step(png), bd, sheet, force=True)
                    self.assertEqual(build(sheet), build(png))


class StreetBackdrops(unittest.TestCase):
    """Shmup and run-and-gun sky, street and ground (street_art): drawn, compiled, decoded."""

    def sheets(self, art_dir, names, seed=60):
        sky = np.vstack([picture(seed, 56, 256, 140), picture(seed + 1, 40, 256, 100)])
        street = np.vstack([picture(seed + 2, 48, 256, 120), picture(seed + 3, 56, 256, 150)])
        street[:9, 40:90] = 0  # open sky between the roofs
        ground = picture(seed + 4, 40, 256, 90)
        pals = dict(sky_top=colours(seed + 5), sky_low=colours(seed + 6), roof=colours(seed + 7),
                    facade=colours(seed + 8), ground=colours(seed + 9))
        for key, data, groups in (("sky", sky, ("sky_top", "sky_low")), ("street", street, ("roof", "facade")),
                                  ("ground", ground, ("ground",))):
            write_sheet(art_dir / (names[key] + ".pixels.json"), dict(base=data), {g: pals[g] for g in groups})
        return sky, street, ground, pals

    def test_shmup_sky_street_and_ground_are_pixel_exact(self):
        with tempfile.TemporaryDirectory() as tmp:
            proj, game = copy_game("sunken-crown", tmp)  # its PNGs stay beside the sheets
            game.pop("facade_tint", None)
            game["sections"]["pages"][1]["shift"] = 40
            sky, street, ground, pals = self.sheets(proj / "art", game["art"])
            blobs = compile_art(game, proj / "art")
        cg = np.frombuffer(blobs["colors"], dtype="<u2")
        for bank, group in ((1, "sky_top"), (2, "sky_low"), (3, "roof"), (4, "facade"), (5, "ground")):
            self.assertEqual(list(cg[bank * 16 + 1 : bank * 16 + 16]), [word(c) for c in pals[group]], group)
        shown = bg_render(blobs["sky"], blobs["skymap"], cg, rows=12)
        self.assertTrue(np.array_equal(shown, banded(sky, street_art.SKY.bands, pals)))
        skymap = np.frombuffer(blobs["skymap"], dtype="<u2").reshape(64, 32)
        self.assertTrue((skymap[12:23] == skymap[11]).all())  # last sky row repeated to the street
        panel = np.vstack((street, ground))
        bands = street_art.STREET.bands + (("ground", 104, 144),)
        shown = bg_render(blobs["street"], blobs["streetmap"], cg)[80:224]
        self.assertTrue(np.array_equal(shown, banded(panel, bands, pals)))
        # Page 1 is the same picture scrolled by its shift; the ground does not scroll.
        page1 = street_columns(blobs["panel1"])
        self.assertTrue(np.array_equal(page1, np.vstack((np.roll(street, -40, axis=1), ground))))

    def test_rungun_stage_backdrops_are_pixel_exact(self):
        with tempfile.TemporaryDirectory() as tmp:
            proj, game = copy_game("iron-front", tmp)
            stage = game["scene"]["rungun"]["stages"][1]
            stage["tint"] = dict(rgb="000000", percent=0)
            names = dict(sky=stage["sky"], street=stage["street"], ground=game["art"]["ground"])
            sky, street, ground, pals = self.sheets(proj / "art", names, seed=70)
            blobs = compile_art(game, proj / "art")
        cg = np.frombuffer(blobs["lvlpal"], dtype="<u2")[128:256]  # 128 colours per stage
        for bank, group in ((1, "sky_top"), (2, "sky_low"), (3, "roof"), (4, "facade"), (5, "ground")):
            self.assertEqual(list(cg[bank * 16 + 1 : bank * 16 + 16]), [word(c) for c in pals[group]], group)
        shown = bg_render(blobs["rgsky1"], blobs["rgskymap1"], cg, rows=12)
        self.assertTrue(np.array_equal(shown, banded(sky, street_art.SKY.bands, pals)))
        packed = street_columns(blobs["rgstr1"][32 : 32 + 32 * 18 * 32])
        self.assertTrue(np.array_equal(packed, np.vstack((street, ground))))
        # Stage 0 keeps its PNGs; its ground is the exact sheet too.
        self.assertTrue(np.array_equal(street_columns(blobs["rgstr0"][32 : 32 + 32 * 18 * 32])[104:], ground))

    def test_picture_sheets_stay_pictures(self):
        # The starters' grid, hall and deck name no backdrop palettes: drawn and re-quantized as before.
        for name, key in (("grid", "sky"), ("hall", "street"), ("deck", "ground")):
            self.assertEqual(street_art.route(ROOT / "templates/circuit/art", name, key)[0], "picture")

    def test_backdrops_reject_what_they_cannot_draw(self):
        with tempfile.TemporaryDirectory() as tmp:
            proj, game = copy_game("sunken-crown", tmp)
            art_dir = proj / "art"
            self.sheets(art_dir, game["art"])
            sky = art_dir / (game["art"]["sky"] + ".pixels.json")
            street = art_dir / (game["art"]["street"] + ".pixels.json")
            cases = [
                (lambda g: write_sheet(sky, dict(base=picture(1, 104, 256, 50)),
                                       dict(sky_top=colours(1), sky_low=colours(2))),
                 "frame base is 256x104; sky needs 256x96"),
                (lambda g: write_sheet(sky, dict(base=picture(1, 96, 256, 50)), dict(sky_top=colours(1))),
                 r"an exact sky sheet names every palette \(sky_top, sky_low\); it names only sky_top"),
                (lambda g: write_sheet(street, dict(base=picture(1, 104, 256, 50)),
                                       dict(roof=colours(1), facade=colours(2), dusk=colours(3))),
                 "unknown palette dusk"),
                (lambda g: g["art"].update(sky_crop=[0, 0, 100, 50]), r"\$.art.sky_crop: shapes a PNG sky"),
                (lambda g: g["art"].update(street_bands=[[0, 10]]), r"\$.art.street_bands: shapes a PNG street"),
                (lambda g: g["art"].update(street_repeat="panorama"), r"\$.art.street_repeat: panorama"),
                (lambda g: g["sections"]["pages"][0]["scenery"].append(
                    dict(atlas="x", frame=0, left=0, bottom=180, width=16)),
                 r"\$.sections.pages\[0\].scenery: blends a picture into the street"),
            ]
            for change, message in cases:
                with self.subTest(message):
                    self.sheets(art_dir, game["art"])
                    trial = json.loads(json.dumps(game))
                    change(trial)
                    with self.assertRaisesRegex(ValueError, message):
                        compile_art(trial, art_dir)


class IconColours(unittest.TestCase):
    def test_only_games_that_draw_the_icons_get_their_colours(self):
        icon4 = [0x1842, 0x7FFF, 0x137F, 0x10BF]
        for name, draws in (("sunken-crown", True), ("iron-front", True), ("liberation", True),
                            ("cobalt-dash", False), ("sunstone-keep", False), ("apex-circuit", False),
                            ("solar-strike", False), ("astral-loom", False)):
            with self.subTest(name):
                game = json.loads((ROOT / "games" / name / "game.json").read_text())
                self.assertEqual(art.draws_icons(game), draws)
                blobs = compile_art(game, ROOT / "games" / name / "art")
                cgram = list(np.frombuffer(blobs["colors"], dtype="<u2"))
                heart = decode_4bpp(blobs["actors"])[232:240, 32:40]  # tile 468, the HUD heart
                self.assertEqual(cgram[193:197] == icon4, draws)
                self.assertEqual(bool(heart.any()), draws)


class Quantize(unittest.TestCase):
    def test_quantize_then_exact_build_matches_the_high_colour_build(self):
        # For every kit showcase: write the indexed sheets, hide the PNGs, rebuild: same bytes.
        backdrops = {"apex-circuit": {"title_banner", "horizon"}, "astral-loom": {"title_banner", "rpg_battle_bg"},
                     "solar-strike": {"title_banner", "bg"},
                     "sunken-crown": {"title_banner", "sky", "street", "ground"},
                     "iron-front": {"title_banner", "sky", "street", "ground"}}
        for name in ("cobalt-dash", "sunstone-keep", "solar-strike", "apex-circuit", "astral-loom",
                     "sunken-crown", "iron-front"):
            with self.subTest(name), tempfile.TemporaryDirectory() as tmp:
                proj, game = copy_game(name, tmp)
                before = compile_art(game, ROOT / "games" / name / "art")
                report = art_quantize.quantize(proj)
                self.assertTrue(report["written"], report)
                keys = {item["key"] for item in report["written"]}
                self.assertLessEqual(backdrops.get(name, {"title_banner"}), keys)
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
