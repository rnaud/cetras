"""Original MIT-licensed 16-bit 4bpp pixel art generator for CETRAS scene_topdown.

`topdown_tiles` and `topdown_sprites` have two routes (see indexed_art.py):
`<name>.pixels.json` is packed exactly; `<name>.png` is keyed, scaled and
quantized first (`topdown_*_indexed`). Both end in `pack_topdown_*`.
"""
import numpy as np

from indexed_art import Indexed, Layout, Role

TILE_NAMES = ("floor", "wall", "water", "bush", "switch_off", "switch_on", "door", "gate",
              "chest", "chest_open", "brazier", "carpet", "cracked", "pedestal")
TILES = Layout("topdown_tiles", 16, 16, 4, 4, tuple(
    Role(name, i // 4, i % 4, 16, 16, "tiles") for i, name in enumerate(TILE_NAMES)
), required=True, optional=("cracked", "pedestal"), extra_palettes=("dungeon", "sanctum"),
    note="Tiles 0-13 in order. Without `cracked` the wall gets drawn cracks; without `pedestal` the floor "
         "gets a pedestal in indices 1, 14 and 15. `tiles` is the overworld palette; `dungeon` and `sanctum` "
         "(optional) default to regrades of it.")
SPRITES = Layout("topdown_sprites", 32, 32, 4, 3, (
    Role("hero_down", 0, 0, 16, 16, "hero"),
    Role("hero_up", 0, 1, 16, 16, "hero"),
    Role("hero_right", 0, 2, 16, 16, "hero"),
    Role("slime", 0, 3, 16, 16, "slime"),
    Role("knight", 1, 0, 16, 16, "knight"),
    Role("archer", 1, 1, 16, 16, "archer"),
    Role("boomerang", 1, 2, 16, 16, "items"),
    Role("boomerang_icon", 1, 2, 8, 8, "items", x=16),
    Role("key", 1, 3, 16, 16, "items"),
    Role("key_icon", 1, 3, 8, 8, "items", x=16),
    Role("boss", 2, 0, 32, 32, "boss"),
    Role("relic", 2, 1, 16, 16, "items"),
    Role("sword", 2, 2, 16, 16, "items"),
    Role("sword_icon", 2, 2, 8, 8, "items", x=16),
    Role("heart", 2, 3, 8, 8, "knight"),
), extra_palettes=("hero_p2",),
    note="Each role sits at its cell's top-left; an 8x8 icon sits right of its 16x16 sprite. Hero faces right "
         "(mirrored for left); the sword points up. Walk frames are the drawn frame with a 1 px bob. "
         "`hero_p2` (optional) defaults to a regrade of `hero`.")


def _pal_bgr555(hex_list):
    out = [0]
    for h in hex_list:
        r, g, b = int(h[0:2], 16) >> 3, int(h[2:4], 16) >> 3, int(h[4:6], 16) >> 3
        out.append(r | (g << 5) | (b << 10))
    while len(out) < 16:
        out.append(0)
    return out[:16]


def _draw_grid(rows, mapping=None):
    h, w = len(rows), len(rows[0])
    arr = np.zeros((h, w), dtype=np.uint8)
    for y, line in enumerate(rows):
        for x, ch in enumerate(line):
            if mapping and ch in mapping:
                arr[y, x] = mapping[ch]
            elif ch in "123456789":
                arr[y, x] = int(ch)
            elif ch in "abcdef":
                arr[y, x] = 10 + ord(ch) - ord("a")
            elif ch in "ABCDEF":
                arr[y, x] = 10 + ord(ch) - ord("A")
    return arr


def build_bg_tiles():
    """Return 12 crisp 16x16 metatiles packed into a (48*8, 8) or (16, 12*16) sheet -> 48 8x8 tiles."""
    # Pack each 16x16 metatile as 4 sequential 8x8 tiles: TL, TR, BL, BR
    # Palette slots (indices 1..15):
    # 1=deep outline, 2=dark floor, 3=mid floor, 4=light floor,
    # 5=dark wall, 6=mid wall, 7=light wall, 8=wall highlight,
    # 9=deep water/accent, 10=mid water/accent, 11=bright water/cyan,
    # 12=dark wood/gold, 13=mid gold/amber, 14=bright gold/crimson, 15=pure highlight
    meta = []

    # 0: Floor / Grass with subtle texture tufts
    m0 = np.full((16, 16), 3, dtype=np.uint8)
    m0[0, :] = 3
    for yy, xx, c in ((2, 3, 4), (3, 4, 2), (5, 11, 4), (6, 12, 2), (10, 5, 4), (11, 6, 2), (13, 12, 4), (14, 13, 2)):
        m0[yy, xx] = c
    m0[0, ::4] = 2
    m0[8, 2::4] = 4
    meta.append(m0)

    # 1: Solid Beveled Stone Wall / Hedge Block
    m1 = np.full((16, 16), 6, dtype=np.uint8)
    m1[0, :] = 1
    m1[15, :] = 1
    m1[:, 0] = 1
    m1[:, 15] = 1
    m1[1, 1:15] = 8
    m1[2, 1:14] = 7
    m1[1:14, 1] = 7
    m1[14, 1:15] = 5
    m1[13, 2:15] = 5
    m1[2:14, 14] = 5
    # Masonry brick seams
    m1[7, 1:15] = 1
    m1[8, 2:14] = 7
    m1[1:7, 8] = 1
    m1[8:15, 4] = 1
    m1[8:15, 11] = 1
    meta.append(m1)

    # 2: Deep Sparkling Water
    m2 = np.full((16, 16), 9, dtype=np.uint8)
    m2[1:15, 1:15] = 10
    for yy in (3, 9, 13):
        m2[yy, 2:7] = 11
        m2[yy, 10:14] = 11
    m2[3, 3:5] = 15
    m2[9, 11:13] = 15
    m2[0, :] = 9
    m2[15, :] = 9
    meta.append(m2)

    # 3: Cuttable Leafy Bush / Pot on Floor
    m3 = m0.copy()
    bush = _draw_grid([
        "....11111111....",
        "..114444444311..",
        ".14484443343321.",
        ".14844333443221.",
        "1444334443322221",
        "1433448433223221",
        "1334444332233221",
        "1333433322222211",
        "1322332233222111",
        "1222222332221211",
        ".12222222211121.",
        ".11222221111211.",
        "..112221111111..",
        "...1111111111...",
        "....11111111....",
        "................",
    ])
    m3 = np.where(bush > 0, bush, m3)
    meta.append(m3)

    # 4: Floor Switch OFF (Crimson diamond button)
    m4 = m0.copy()
    m4[2:14, 2:14] = 1
    m4[3:13, 3:13] = 6
    m4[4:12, 4:12] = 12
    m4[5:11, 5:11] = 14
    m4[6:10, 6:10] = 15
    meta.append(m4)

    # 5: Floor Switch ON (Glowing cyan pressed crystal)
    m5 = m0.copy()
    m5[2:14, 2:14] = 1
    m5[3:13, 3:13] = 9
    m5[4:12, 4:12] = 10
    m5[5:11, 5:11] = 11
    m5[6:10, 6:10] = 15
    meta.append(m5)

    # 6: Iron-Bound Locked Door with Golden Keyhole
    m6 = np.full((16, 16), 12, dtype=np.uint8)
    m6[0, :] = m6[15, :] = m6[:, 0] = m6[:, 15] = 1
    m6[1:15, 1:15] = 12
    m6[2:14, 2:14] = 5
    m6[3:13, 3:13] = 13
    m6[4:12, 4:12] = 12
    # Keyhole center
    m6[5:9, 6:10] = 14
    m6[6:8, 7:9] = 1
    m6[8:11, 7:9] = 1
    m6[1, 2:14] = 14
    m6[14, 2:14] = 1
    meta.append(m6)

    # 7: Steel Barred Gate
    m7 = m0.copy()
    m7[1:15, :] = 1
    m7[2:14, 1:15] = 2
    for bx in (2, 6, 10, 13):
        m7[1:15, bx] = 7
        m7[1:15, bx + 1] = 8
    m7[4:6, 1:15] = 6
    m7[10:12, 1:15] = 6
    m7[4, 1:15] = 15
    m7[10, 1:15] = 15
    meta.append(m7)

    # 8: Ornate Treasure Chest CLOSED
    m8 = m0.copy()
    m8[2:14, 1:15] = 1
    m8[3:13, 2:14] = 12
    m8[3:7, 2:14] = 13
    m8[3, 2:14] = 14
    m8[7, 2:14] = 1
    m8[6:10, 6:10] = 14
    m8[7:9, 7:9] = 15
    m8[3:13, 2] = 14
    m8[3:13, 13] = 14
    meta.append(m8)

    # 9: Treasure Chest OPEN
    m9 = m0.copy()
    m9[2:14, 1:15] = 1
    m9[3:7, 2:14] = 5
    m9[4:7, 3:13] = 1
    m9[7:13, 2:14] = 12
    m9[7, 2:14] = 14
    m9[8:12, 3:13] = 1
    m9[9:11, 6:10] = 13
    meta.append(m9)

    # 10: Glowing Brazier Torch / Pillar
    m10 = m0.copy()
    m10[2:14, 3:13] = 1
    m10[3:13, 4:12] = 6
    m10[3:12, 4:6] = 7
    m10[8:13, 4:12] = 5
    # Flame bowl on top
    m10[2:7, 5:11] = 14
    m10[3:6, 6:10] = 15
    m10[1:3, 7:9] = 14
    meta.append(m10)

    # 11: Ornate Sanctum Carpet Floor
    m11 = np.full((16, 16), 3, dtype=np.uint8)
    m11[1:15, 1:15] = 2
    m11[2:14, 2:14] = 3
    m11[0, :] = m11[15, :] = 12
    m11[6:10, 6:10] = 13
    m11[7:9, 7:9] = 14
    meta.append(m11)

    # 12: Cracked Bombable Stone Wall (wall block with jagged dark blast fissure!)
    m12 = m1.copy()
    for yy, xx in ((3, 6), (4, 7), (5, 7), (6, 8), (7, 9), (8, 8), (9, 7), (10, 8), (11, 9), (12, 10)):
        m12[yy, xx] = 1
        m12[yy, min(14, xx + 1)] = 1
    m12[6:10, 6:10] = np.where((m12[6:10, 6:10] == 1), 1, 5)
    meta.append(m12)

    # 13: Friendly Village Elder / Shopkeeper Altar (warm robe + gold trim on floor)
    m13 = m0.copy()
    m13[2:14, 3:13] = 1
    m13[3:8, 5:11] = 15   # bright hood / beard
    m13[5, 6] = m13[5, 9] = 1
    m13[8:13, 4:12] = 13  # golden sage robe
    m13[9:12, 6:10] = 14  # radiant sun emblem
    meta.append(m13)

    # Emit as vertical strip of 56 8x8 tiles (4 per metatile: TL, TR, BL, BR)
    blocks = []
    for m in meta:
        blocks.append(m[0:8, 0:8])
        blocks.append(m[0:8, 8:16])
        blocks.append(m[8:16, 0:8])
        blocks.append(m[8:16, 8:16])
    return np.vstack(blocks)


def build_bg_palettes():
    """Return 3 16-color BG theme palettes (overworld, dungeon, sanctum)."""
    # Indices 1..15:
    # 1=outline, 2..4=floor, 5..8=wall, 9..11=water/crystal, 12..14=wood/gold/fire, 15=white/glow
    overworld = _pal_bgr555([
        "101c14", "246834", "348c44", "58b454",  # 1..4 lush sunlit grass
        "284828", "3c6838", "588c48", "84b460",  # 5..8 forest hedges / stone
        "144078", "2070b8", "48c0f0",            # 9..11 turquoise moat water
        "683c18", "b07424", "f4bc34", "fff8d8",  # 12..15 chests, keys, highlights
    ])
    dungeon = _pal_bgr555([
        "101220", "242c40", "344058", "4c5c78",  # 1..4 cool slate flagstones
        "1c2438", "384864", "586c8c", "8098b8",  # 5..8 beveled dungeon walls
        "103868", "1c68a8", "48d0ff",            # 9..11 glowing crystal switches / pits
        "783814", "c87020", "f8b428", "fff4c0",  # 12..15 amber braziers & gold
    ])
    sanctum = _pal_bgr555([
        "140c1c", "301838", "482250", "68346c",  # 1..4 royal indigo/crimson temple
        "241430", "442854", "684478", "9870a8",  # 5..8 gilded temple pillars
        "183470", "2868c0", "58e0ff",            # 9..11 mystic energy
        "843418", "d08420", "f8d038", "ffffff",  # 12..15 blazing gold
    ])
    return [overworld, dungeon, sanctum]


def build_obj_sheet_and_palettes():
    """Return (128x256 indexed OBJ sheet for OBJ_SIZE8_L16, 128-entry OBJ CGRAM list)."""
    obj = np.zeros((256, 128), dtype=np.uint8)

    def put16(tile_id, arr16):
        tx = (tile_id % 16) * 8
        ty = (tile_id // 16) * 8
        obj[ty : ty + 16, tx : tx + 16] = arr16

    def put8(tile_id, arr8):
        tx = (tile_id % 16) * 8
        ty = (tile_id // 16) * 8
        obj[ty : ty + 8, tx : tx + 8] = arr8

    # Palette index convention for characters/items (1..15):
    # 1=outline, 2=dark tunic, 3=mid tunic, 4=bright tunic,
    # 5=skin shadow, 6=skin, 7=hair/gold dark, 8=hair/gold bright,
    # 9=shield/steel dark, 10=steel mid, 11=steel bright,
    # 12=boots/belt dark, 13=accent red/ruby, 14=bright gold/glow, 15=pure white

    hero_down0 = _draw_grid([
        ".....111111.....",
        "....13444431....",
        "...1344444431...",
        "...1788888871...",
        "...1766666671...",
        "...1616666161...",
        "....16666661....",
        "..11134444311...",
        ".19a1344443131..",
        ".1ab13c88c3161..",
        ".1ab134444311...",
        ".19a13333331....",
        "..1112211221....",
        "....1cc11cc1....",
        "....111..111....",
        "................",
    ])
    hero_down1 = _draw_grid([
        ".....111111.....",
        "....13444431....",
        "...1344444431...",
        "...1788888871...",
        "...1766666671...",
        "...1616666161...",
        "....16666661....",
        "..11134444311...",
        ".19a1344443161..",
        ".1ab13c88c311...",
        ".1ab13444431....",
        ".19a13333331....",
        "..1112211221....",
        "...1cc1..1cc1...",
        "...111....111...",
        "................",
    ])
    hero_up0 = _draw_grid([
        ".....111111.....",
        "....13444431....",
        "...1344444431...",
        "...1333333331...",
        "...1788888871...",
        "...1788888871...",
        "....17777771....",
        "...11344443111..",
        "..1313444431a91.",
        "..1613c88c31ba1.",
        "...113444431ba1.",
        "....13333331a91.",
        "....1221122111..",
        "....1cc11cc1....",
        "....111..111....",
        "................",
    ])
    hero_up1 = _draw_grid([
        ".....111111.....",
        "....13444431....",
        "...1344444431...",
        "...1333333331...",
        "...1788888871...",
        "...1788888871...",
        "....17777771....",
        "...11344443111..",
        "..1613444431a91.",
        "...113c88c31ba1.",
        "....13444431ba1.",
        "....13333331a91.",
        "....1221122111..",
        "...1cc1..1cc1...",
        "...111....111...",
        "................",
    ])
    hero_right0 = _draw_grid([
        "....111111......",
        "...13444431.....",
        "..1344444431....",
        "..1337888871....",
        "...177666661....",
        "...176661661....",
        "....1666661.....",
        "...134444311....",
        "...13444431a1...",
        "...13c88c31b1...",
        "...13444431b1...",
        "...13333331a1...",
        "....12212211....",
        "....1cc11cc1....",
        "....111..111....",
        "................",
    ])
    hero_right1 = _draw_grid([
        "....111111......",
        "...13444431.....",
        "..1344444431....",
        "..1337888871....",
        "...177666661....",
        "...176661661....",
        "....1666661.....",
        "...134444311....",
        "...13444431a1...",
        "...13c88c31b1...",
        "...13444431b1...",
        "...13333331a1...",
        "...1221..1221...",
        "..1cc1....1cc1..",
        "..111......111..",
        "................",
    ])

    # Sweeping gleaming sword slash arcs (horizontal & vertical)
    sword_h = _draw_grid([
        "......1111......",
        "....11bbbb11....",
        "..11bbffffbb1...",
        ".1bbff1111ffb1..",
        "1bf11......1fb1.",
        "1f1.11111111111.",
        "11.188ffffffffff",
        "...1c88888ffffff",
        "...188ffffffffff",
        "11.111111111111.",
        "1f1........1fb1.",
        "1bf11....11ffb1.",
        ".1bbffffffbb1...",
        "..11bbbbbb11....",
        "....111111......",
        "................",
    ])
    sword_v = sword_h.T.copy()

    # Emerald Slime (bouncy jiggle)
    slime0 = _draw_grid([
        "................",
        "................",
        ".....111111.....",
        "...1144444411...",
        "..144ff4444331..",
        ".144ff444443331.",
        ".14444444433321.",
        "1444114411333221",
        "14441f441f332221",
        "1344114411332221",
        "1333333333222221",
        "1233333322222221",
        ".12222222222221.",
        "..111111111111..",
        "................",
        "................",
    ])
    slime1 = _draw_grid([
        "................",
        "................",
        "................",
        "....11111111....",
        "..114444444411..",
        ".144ff444443331.",
        "144ff44444433221",
        "1444114411332221",
        "13441f441f332221",
        "1333113311222221",
        "1233333322222221",
        "1222222222222221",
        ".11111111111111.",
        "................",
        "................",
        "................",
    ])

    # Armored Crimson Darknut Knight
    knight0 = _draw_grid([
        ".....11ee11.....",
        "....1eeeeee1....",
        "...119aaaa911...",
        "..19aabbbbaa91..",
        "..19a111111a91..",
        "..19a1e11e1a91..",
        "...19aaaaaa91...",
        ".1119abbbba9111.",
        "1ea19aeeeea91b91",
        "1fa19abbbba91b91",
        "1ea19aaaaaa91b91",
        ".11199911999111.",
        "...1999119991...",
        "...1ccc11ccc1...",
        "...1111..1111...",
        "................",
    ])
    knight1 = np.roll(knight0, 1, axis=0)
    knight1[0, :] = 0

    # Hooded Archer / Octorok
    archer0 = _draw_grid([
        ".....111111.....",
        "....13444431....",
        "...1344444431...",
        "..134111111431..",
        "..1311e11e1131..",
        "..131111111131..",
        "...1344444431...",
        "..113488884311..",
        ".1c1344444431c1.",
        ".1c1334444331c1.",
        ".1c13333333311..",
        "..11223333221...",
        "...1221111221...",
        "...1cc1..1cc1...",
        "...111....111...",
        "................",
    ])
    archer1 = archer0.copy()
    archer1[8:11, 13:16] = 14

    # Spinning Golden Boomerang
    boom0 = _draw_grid([
        "................",
        "......111111....",
        "....1188eeee1...",
        "...188eefffe1...",
        "..188ee11111....",
        "..18ee1.........",
        ".18ee1..........",
        ".18ee1..........",
        ".18ee1..........",
        "..18ee1.........",
        "..188ee11111....",
        "...188eefffe1...",
        "....1188eeee1...",
        "......111111....",
        "................",
        "................",
    ])
    boom1 = np.rot90(boom0)

    # 32x32 Sunstone Guardian Boss (stitched from 4x 16x16 tiles: 64, 66, 96, 98)
    boss = np.zeros((32, 32), dtype=np.uint8)
    # Horned obsidian crown + broad armored shoulders + blazing ruby sunstone core!
    for yy in range(32):
        for xx in range(32):
            dx, dy = xx - 15.5, yy - 15.5
            r = (dx * dx + dy * dy) ** 0.5
            # Horns at top corners
            if yy < 9 and (abs(xx - 6) <= 2 or abs(xx - 25) <= 2):
                boss[yy, xx] = 14 if yy < 4 else 8
            elif 4 <= yy <= 27 and 3 <= xx <= 28 and r <= 14.5:
                if r >= 13.0:
                    boss[yy, xx] = 1
                elif r <= 4.2:
                    boss[yy, xx] = 15 if r <= 2.0 else (14 if r <= 3.2 else 13)
                elif abs(dy + 4) <= 2.0 and (abs(dx - 5) <= 2.0 or abs(dx + 5) <= 2.0):
                    boss[yy, xx] = 15 if abs(dy + 4) <= 1.0 else 14
                elif (yy in (10, 21) or xx in (8, 23)):
                    boss[yy, xx] = 8
                else:
                    boss[yy, xx] = 4 if dy < -2 else (3 if dy < 5 else 2)
    # Border outline cleanly
    boss[4:28, 3] = np.where(boss[4:28, 4] > 0, 1, 0)
    boss[4:28, 28] = np.where(boss[4:28, 27] > 0, 1, 0)

    # Pickups & Effects (16x16)
    key16 = _draw_grid([
        ".....111111.....",
        "....18eeee81....",
        "...18ef11fe81...",
        "...18ef11fe81...",
        "....18eeee81....",
        ".....11ee11.....",
        "......1ef1......",
        "......1ef1......",
        "......1ef111....",
        "......1efee1....",
        "......1ef111....",
        "......1ef111....",
        "......1efee1....",
        "......111111....",
        "................",
        "................",
    ])
    relic16 = _draw_grid([
        "......1111......",
        ".....1effe1.....",
        "..11.1effe1.11..",
        ".1ee11effe11ee1.",
        ".1effeffffeffe1.",
        ".1eeffddddffee1.",
        "..1eefddddfee1..",
        "..18eeeeeeee81..",
        "..188ffffff881..",
        "...188eeee881...",
        "...1188888811...",
        "....11111111....",
        "................",
        "................",
        "................",
        "................",
    ])
    blade16 = _draw_grid([
        "...........1111.",
        "..........1bfff1",
        ".........1bffb1.",
        "........1bffb1..",
        ".......1bffb1...",
        "......1bffb1....",
        ".....1bffb1.....",
        "..111bffb1......",
        ".18eebfb1.......",
        "..118ee1........",
        "...18ee81.......",
        "..1cc118e1......",
        ".1cc1..11.......",
        ".111............",
        "................",
        "................",
    ])
    exp16 = _draw_grid([
        ".......11.......",
        "..11..1ef1..11..",
        ".1ef1.1ff1.1fe1.",
        "..1ff11ff11ff1..",
        "...1ffffffff1...",
        ".111ffddddff111.",
        "1efffddddddfffe1",
        "1ffffddffddffff1",
        "1efffddddddfffe1",
        ".111ffddddff111.",
        "...1ffffffff1...",
        "..1ff11ff11ff1..",
        ".1ef1.1ff1.1fe1.",
        "..11..1ef1..11..",
        ".......11.......",
        "................",
    ])

    # 8x8 Projectiles & HUD Icons (tiles 100..107)
    heart8 = _draw_grid([
        ".11..11.",
        "1dd11dd1",
        "1dfddfd1",
        "1dddddd1",
        ".1dddd1.",
        "..1dd1..",
        "...11...",
        "........",
    ])
    rupee8 = _draw_grid([
        "...11...",
        "..14f1..",
        ".14ff41.",
        ".144431.",
        ".144331.",
        ".133321.",
        "..1321..",
        "...11...",
    ])
    arrow8 = _draw_grid([
        "...11...",
        "..1bf1..",
        ".1bfff1.",
        "111ee111",
        "...1e1..",
        "..1ce1..",
        ".1c1c1..",
        "........",
    ])
    fireball8 = _draw_grid([
        "..1111..",
        ".1deed1.",
        "1deffed1",
        "1effffe1",
        "1effffe1",
        "1deffed1",
        ".1deed1.",
        "..1111..",
    ])
    spark8 = _draw_grid([
        "...11...",
        ".1.1f1.1",
        "..1ff1..",
        "11ffff11",
        "11ffff11",
        "..1ff1..",
        ".1.1f1.1",
        "...11...",
    ])
    mkey8 = _draw_grid([
        "..1111..",
        ".1effe1.",
        ".1e11e1.",
        "..1ee1..",
        "...1e11.",
        "...1ee1.",
        "...1e11.",
        "...111..",
    ])
    mboom8 = _draw_grid([
        "..1111..",
        ".1effe1.",
        "1ee111..",
        "1e1.....",
        "1e1.....",
        "1ee111..",
        ".1effe1.",
        "..1111..",
    ])
    msword8 = _draw_grid([
        ".....111",
        "....1ff1",
        "...1fb1.",
        "..1fb1..",
        ".18e1...",
        "1c881...",
        "11.11...",
        "........",
    ])

    # Place 16x16 sprites into sheet
    put16(0, hero_down0)
    put16(2, hero_down1)
    put16(4, hero_up0)
    put16(6, hero_up1)
    put16(8, hero_right0)
    put16(10, hero_right1)
    put16(12, sword_h)
    put16(14, sword_v)

    put16(32, slime0)
    put16(34, slime1)
    put16(36, knight0)
    put16(38, knight1)
    put16(40, archer0)
    put16(42, archer1)
    put16(44, boom0)
    put16(46, boom1)

    put16(64, boss[0:16, 0:16])
    put16(66, boss[0:16, 16:32])
    put16(96, boss[16:32, 0:16])
    put16(98, boss[16:32, 16:32])
    put16(68, key16)
    put16(70, relic16)
    put16(72, blade16)
    put16(74, exp16)

    put8(100, heart8)
    put8(101, rupee8)
    put8(102, arrow8)
    put8(103, fireball8)
    put8(104, spark8)
    put8(105, mkey8)
    put8(106, mboom8)
    put8(107, msword8)

    # 8 OBJ palettes (CGRAM 128..255)
    pals = []
    # Pal 0: P1 Hero (emerald tunic, blonde hair, steel shield)
    pals.extend(_pal_bgr555([
        "101418", "185c28", "289c3c", "50d860",
        "c88858", "f8c494", "c07c18", "f8d038",
        "405878", "7898b8", "c0e0f8", "603418",
        "d82830", "f8c430", "ffffff",
    ]))
    # Pal 1: P2 Hero (royal azure tunic)
    pals.extend(_pal_bgr555([
        "101420", "184078", "286cc0", "50b0f8",
        "c88858", "f8c494", "a04820", "e88840",
        "405878", "7898b8", "c0e0f8", "583018",
        "e83048", "f8d038", "ffffff",
    ]))
    # Pal 2: Gold / Sword / Boomerang / Key / Relic
    pals.extend(_pal_bgr555([
        "141010", "5c3810", "9c6818", "d8a028",
        "c88858", "f8c494", "b06c14", "f8c830",
        "486888", "88b4d8", "d0f0ff", "683814",
        "e83030", "ffe048", "ffffff",
    ]))
    # Pal 3: Crimson Knight / Hearts / Fireballs
    pals.extend(_pal_bgr555([
        "180c14", "681420", "b02030", "e84048",
        "c88858", "f8c494", "985018", "f0a028",
        "3c445c", "6c7894", "b0c0dc", "502818",
        "e82838", "f8a828", "ffffff",
    ]))
    # Pal 4: Emerald Slime / Rupee
    pals.extend(_pal_bgr555([
        "0c1c14", "186c40", "28b060", "60f088",
        "c88858", "f8c494", "b07018", "f8c830",
        "306858", "58b090", "a0f8d8", "403018",
        "e83848", "f8e048", "ffffff",
    ]))
    # Pal 5: Violet Archer
    pals.extend(_pal_bgr555([
        "180c24", "4c2070", "7c38b0", "b468e8",
        "c88858", "f8c494", "a05c18", "f0b030",
        "484868", "8888b0", "d0d0f8", "683818",
        "e83848", "f8c838", "ffffff",
    ]))
    # Pal 6: Sunstone Guardian Boss (obsidian + gold + blazing ruby)
    pals.extend(_pal_bgr555([
        "100818", "28183c", "482c64", "744c98",
        "884030", "c06848", "a86814", "f4bc28",
        "403858", "786c98", "c0b8e0", "582c14",
        "e82038", "ff9820", "ffffff",
    ]))
    # Pal 7: Bright White/Gold Hit Flash
    pals.extend(_pal_bgr555([
        "282018", "e8d8a0", "f8f0c8", "ffffff",
        "fff8e0", "ffffff", "f8e080", "ffffff",
        "f0e8c0", "fff8d8", "ffffff", "e8c870",
        "fff098", "ffffff", "ffffff",
    ]))
    return obj, pals


def _rgb_to_bgr555(r, g, b):
    return (int(r) >> 3) | ((int(g) >> 3) << 5) | ((int(b) >> 3) << 10)


def _chroma_key_magenta_td(im):
    from PIL import Image
    arr = np.asarray(im.convert("RGBA"), dtype=np.int32).copy()
    r, g, b = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]
    is_bg = (r > 155) & (b > 155) & (g < 115) & ((r - g) > 70) & ((b - g) > 70)
    is_fringe = (r > 140) & (b > 140) & (g < 120) & ((r + b - 2 * g) > 125)
    mask = is_bg | is_fringe
    arr[mask, 3] = 0
    spill = (~mask) & ((r - g) > 55) & ((b - g) > 55) & (r > 110) & (b > 110)
    if np.any(spill):
        lum = (arr[spill, 0] * 3 + arr[spill, 1] * 6 + arr[spill, 2]) // 10
        arr[spill, 0] = np.minimum(arr[spill, 0], lum // 2)
        arr[spill, 1] = np.minimum(arr[spill, 1], lum // 2)
        arr[spill, 2] = np.minimum(arr[spill, 2], lum // 2)
    return Image.fromarray(arr.astype(np.uint8))


def _extract_td_cell(sheet_rgba, rows, cols, r_idx, c_idx, tw, th, pad=0):
    from PIL import Image
    W, H = sheet_rgba.size
    x0, x1 = (c_idx * W) // cols, ((c_idx + 1) * W) // cols
    y0, y1 = (r_idx * H) // rows, ((r_idx + 1) * H) // rows
    cell = sheet_rgba.crop((x0, y0, x1, y1))
    mx, my = max(2, cell.width // 40), max(2, cell.height // 40)
    cell = cell.crop((mx, my, cell.width - mx, cell.height - my))
    bbox = cell.getbbox()
    if not bbox:
        return np.zeros((th, tw, 4), dtype=np.uint8)
    cropped = cell.crop(bbox)
    aw, ah = max(1, tw - pad * 2), max(1, th - pad * 2)
    scale = min(aw / cropped.width, ah / cropped.height)
    nw = max(1, min(aw, int(round(cropped.width * scale))))
    nh = max(1, min(ah, int(round(cropped.height * scale))))
    c_arr = np.asarray(cropped, dtype=np.float32)
    a = c_arr[:, :, 3:4] / 255.0
    pm = np.concatenate([c_arr[:, :, :3] * a, c_arr[:, :, 3:4]], axis=2)
    pm_im = Image.fromarray(np.clip(pm, 0, 255).astype(np.uint8)).resize((nw, nh), Image.Resampling.LANCZOS)
    p_arr = np.asarray(pm_im, dtype=np.float32)
    keep = p_arr[:, :, 3] >= 104
    rgb = np.zeros((nh, nw, 3), dtype=np.uint8)
    if np.any(keep):
        rgb[keep] = np.clip(p_arr[keep, :3] * (255.0 / np.maximum(p_arr[keep, 3:4], 1.0)), 0, 255).astype(np.uint8)
    out = np.zeros((th, tw, 4), dtype=np.uint8)
    ox, oy = (tw - nw) // 2, (th - nh) // 2
    out[oy : oy + nh, ox : ox + nw, :3] = rgb
    out[oy : oy + nh, ox : ox + nw, 3] = np.where(keep, 255, 0)
    return out


def _quantize_rgba_group(arr_list, extra_colors=()):
    """Quantize RGBA arrays to a shared 15-color SNES palette (index 0=transparent, 1..15=colors)."""
    from PIL import Image
    pix = [a[a[:, :, 3] >= 128, :3] for a in arr_list if np.any(a[:, :, 3] >= 128)]
    n_med = max(1, 14 - len(extra_colors))
    if pix:
        strip = Image.fromarray(np.vstack(pix).reshape(1, -1, 3))
        q = strip.quantize(colors=n_med, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
        raw = q.getpalette()[: n_med * 3]
    else:  # every cell of the group is empty: nothing to quantize
        raw = []
    pal = [(16, 16, 24)]
    for i in range(0, len(raw), 3):
        pal.append((raw[i], raw[i + 1], raw[i + 2]))
    for c in extra_colors:
        pal.append(tuple(c))
    pal = [((r >> 3) * 255 // 31, (g >> 3) * 255 // 31, (b >> 3) * 255 // 31) for r, g, b in pal[:15]]
    while len(pal) < 15:
        pal.append((255, 255, 255))
    pal_np = np.array(pal, dtype=np.int32)
    out = []
    for a in arr_list:
        h, w, _ = a.shape
        m = a[:, :, 3] >= 128
        idx = np.zeros((h, w), dtype=np.uint8)
        if np.any(m):
            diff = a[m, :3].astype(np.int32)[:, None, :] - pal_np[None, :, :]
            d2 = diff[:, :, 0] ** 2 * 3 + diff[:, :, 1] ** 2 * 6 + diff[:, :, 2] ** 2 * 2
            idx[m] = np.argmin(d2, axis=1).astype(np.uint8) + 1
        out.append(idx)
    pal16 = [0] + [_rgb_to_bgr555(r, g, b) for r, g, b in pal]
    return pal16, pal, out


def _walk_bob(idx_arr):
    """Create a crisp 2nd walk frame by shifting upper body 1px up & subtly alternating feet."""
    f = idx_arr.copy()
    f[0:11, :] = idx_arr[1:12, :]
    f[12:16, :] = np.roll(idx_arr[12:16, :], 1, axis=1)
    return f


def build_bg_tiles_nb3(tileset_path):
    """Quantize a painted 4x3 (or 4x2) tileset PNG into 56 8x8 tiles + 3 themed 16-color palettes."""
    return pack_topdown_tiles(topdown_tiles_indexed(tileset_path))


def topdown_tiles_indexed(tileset_path):
    """High-colour step: contrast x1.16, cut, scale and quantize a painted tileset to one 15-colour palette."""
    from PIL import Image, ImageEnhance
    im = ImageEnhance.Contrast(Image.open(tileset_path).convert("RGB")).enhance(1.16)
    W, H = im.size
    is_4x2 = (W / max(1, H)) > 1.55

    if is_4x2:
        # 4x2 Desert Nomad Alchemist Temple tileset:
        # (0,0) sandstone floor, (0,1) lapis-gold temple wall, (0,2) oasis water, (0,3) clay spice-urns,
        # (1,0) basalt tomb floor, (1,1) gilded chest, (1,2) crystal switch pedestal, (1,3) cracked bombable wall!
        def crop_cell(r, c, trim=64):
            x0, x1 = (c * W) // 4, ((c + 1) * W) // 4
            y0, y1 = (r * H) // 2, ((r + 1) * H) // 2
            mx, my = max(1, (x1 - x0) // trim), max(1, (y1 - y0) // trim)
            return np.asarray(im.crop((x0 + mx, y0 + my, x1 - mx, y1 - my)).resize((16, 16), Image.Resampling.LANCZOS), dtype=np.uint8).copy()

        t_floor   = crop_cell(0, 0, trim=8)
        t_wall    = crop_cell(0, 1, trim=48)
        t_water   = crop_cell(0, 2, trim=48)
        t_urns    = crop_cell(0, 3, trim=48)
        t_tomb    = crop_cell(1, 0, trim=16)
        t_chest   = crop_cell(1, 1, trim=48)
        t_switch  = crop_cell(1, 2, trim=48)
        t_cracked = crop_cell(1, 3, trim=48)

        t_sw_off = t_switch.copy()
        is_blue = (t_sw_off[:, :, 2].astype(int) > t_sw_off[:, :, 0].astype(int) + 25)
        t_sw_off[is_blue] = np.clip(np.stack([t_sw_off[is_blue, 2], t_sw_off[is_blue, 1] // 2, t_sw_off[is_blue, 0]], axis=-1), 0, 255).astype(np.uint8)

        t_door = t_wall.copy()
        t_door[2:14, 2:14] = [78, 48, 22]
        t_door[3:13, 3:13] = [148, 102, 36]
        t_door[6:11, 6:10] = [248, 208, 72]
        t_door[7:10, 7:9]  = [24, 18, 14]

        t_gate = t_floor.copy()
        for bx in (2, 6, 10, 13):
            t_gate[1:15, bx : bx + 2] = [184, 156, 88]
        t_gate[4:6, 1:15] = [120, 96, 52]
        t_gate[10:12, 1:15] = [120, 96, 52]

        t_chest_open = t_chest.copy()
        t_chest_open[4:9, 4:12] = [28, 22, 18]

        t_brazier = t_floor.copy()
        t_brazier[3:13, 4:12] = [128, 86, 40]
        t_brazier[4:10, 5:11] = [248, 176, 48]
        t_brazier[5:8, 6:10]  = [255, 240, 144]

        tiles_rgb = [
            t_floor,      # 0: Sandstone floor
            t_wall,       # 1: Lapis-gold temple wall
            t_water,      # 2: Turquoise oasis water
            t_urns,       # 3: Cuttable clay spice-urns
            t_sw_off,     # 4: Crystal switch OFF (amber/ruby)
            t_switch,     # 5: Crystal switch ON (cerulean)
            t_door,       # 6: Locked bronze temple door
            t_gate,       # 7: Barred brass gate
            t_chest,      # 8: Gilded lapis treasure chest CLOSED
            t_chest_open, # 9: Treasure chest OPEN
            t_brazier,    # 10: Temple fire-brazier pillar
            t_tomb,       # 11: Sunken indigo-basalt floor
            t_cracked,    # 12: Real NB3 cracked sandstone bombable wall!
        ]
    else:
        tiles_rgb = []
        for r in range(3):
            for c in range(4):
                x0, x1 = (c * W) // 4, ((c + 1) * W) // 4
                y0, y1 = (r * H) // 3, ((r + 1) * H) // 3
                if r == 0 and c == 0:
                    mx, my = (x1 - x0) // 6, (y1 - y0) // 6
                else:
                    mx, my = max(1, (x1 - x0) // 64), max(1, (y1 - y0) // 64)
                cell = im.crop((x0 + mx, y0 + my, x1 - mx, y1 - my)).resize((16, 16), Image.Resampling.LANCZOS)
                arr = np.asarray(cell, dtype=np.uint8).copy()
                if (r, c) in ((0, 3), (1, 0), (1, 1), (2, 0), (2, 1), (2, 2)):
                    g0 = tiles_rgb[0]
                    arr[0, :] = g0[0, :]
                    arr[15, :] = g0[15, :]
                    arr[:, 0] = g0[:, 0]
                    arr[:, 15] = g0[:, 15]
                tiles_rgb.append(arr)

    # Quantize all tiles jointly onto a single cohesive 15-color overworld palette
    stack = np.vstack([t.reshape(-1, 3) for t in tiles_rgb])
    strip = Image.fromarray(stack.reshape(1, -1, 3))
    q = strip.quantize(colors=12, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    raw = q.getpalette()[: 12 * 3]
    ow_rgb = (
        [(18, 16, 16)]
        + [(raw[i], raw[i + 1], raw[i + 2]) for i in range(0, len(raw), 3)]
        + [(64, 216, 255), (255, 196, 48)]
    )
    ow_rgb = [((r >> 3) * 255 // 31, (g >> 3) * 255 // 31, (b >> 3) * 255 // 31) for r, g, b in ow_rgb[:15]]
    pal_np = np.array(ow_rgb, dtype=np.int32)

    frames = {}
    for name, t in zip(TILE_NAMES, tiles_rgb):
        diff = t.reshape(-1, 3).astype(np.int32)[:, None, :] - pal_np[None, :, :]
        d2 = diff[:, :, 0] ** 2 * 3 + diff[:, :, 1] ** 2 * 6 + diff[:, :, 2] ** 2 * 2
        frames[name] = (np.argmin(d2, axis=1).astype(np.uint8) + 1).reshape(16, 16)
    return Indexed(frames, {"tiles": ow_rgb})


def _regrade(rgb_list, mode):
    out = [0]
    for r, g, b in rgb_list:
        lum = (r * 3 + g * 6 + b) // 10
        is_sand = (r >= b + 16) and (g >= b + 6)
        is_stone = (abs(r - g) < 28) and (abs(g - b) < 34) and (r < 210)
        if mode == "overworld":
            nr, ng, nb = r, g, b
        elif mode == "dungeon":
            if is_sand:
                nr, ng, nb = int(lum * 0.44), int(lum * 0.56), min(255, int(lum * 0.92 + 16))
            elif is_stone:
                nr, ng, nb = int(r * 0.72), int(g * 0.82), min(255, int(b * 1.18 + 14))
            else:
                nr, ng, nb = r, g, b
        else:
            if is_sand:
                nr, ng, nb = min(255, int(lum * 0.86 + 16)), int(lum * 0.36), min(255, int(lum * 0.58 + 18))
            elif is_stone:
                nr, ng, nb = min(255, int(r * 0.90 + 10)), int(g * 0.62), min(255, int(b * 0.96 + 16))
            else:
                nr, ng, nb = r, g, b
        out.append(_rgb_to_bgr555(max(0, min(255, nr)), max(0, min(255, ng)), max(0, min(255, nb))))
    return out


def pack_topdown_tiles(ind):
    """14 16x16 metatiles as 56 8x8 tiles + the overworld, dungeon and sanctum BG palettes."""
    mapped = [ind.frames[name] for name in TILE_NAMES[:12]]
    blocks = []

    def add(m):
        blocks.extend([m[0:8, 0:8], m[0:8, 8:16], m[8:16, 0:8], m[8:16, 8:16]])

    for m in mapped:
        add(m)
    if "cracked" in ind.frames:
        add(ind.frames["cracked"])
    else:
        m12 = mapped[1].copy()
        for yy, xx in ((2, 6), (3, 7), (4, 7), (5, 8), (6, 9), (7, 8), (8, 7), (9, 8), (10, 9), (11, 10), (12, 9), (13, 10)):
            m12[yy, xx] = 1
            m12[yy, min(14, xx + 1)] = 1
        m12[7, 6] = m12[8, 6] = m12[5, 9] = m12[6, 10] = 1
        add(m12)

    if "pedestal" in ind.frames:
        add(ind.frames["pedestal"])
    else:
        # Metatile 13: Friendly Desert Alchemist Elder / Bomb Sage Pedestal
        m13 = mapped[0].copy()
        m13[2:14, 3:13] = 1
        m13[3:8, 5:11] = 14
        m13[5, 6] = m13[5, 9] = 1
        m13[8:13, 4:12] = 15
        m13[9:12, 6:10] = 14
        add(m13)

    rgb = ind.palettes["tiles"]
    theme_pals = [_regrade(rgb, "overworld")]
    for mode in ("dungeon", "sanctum"):
        given = ind.palettes.get(mode)
        theme_pals.append([0] + [_rgb_to_bgr555(*c) for c in given] if given else _regrade(rgb, mode))
    return np.vstack(blocks), theme_pals


def build_obj_sheet_and_palettes_nb3(sprites_path):
    """Quantize a 4x2 (Desert Nomad) or 4x3 painted sprite sheet PNG into OBJ_SIZE8_L16 sheet + 8 CGRAM palettes."""
    return pack_topdown_sprites(topdown_sprites_indexed(sprites_path))


def _hero_p2_rgb(hero_rgb, desert):
    out = []
    for r, g, b in hero_rgb:
        if desert and r > b + 28 and g > b + 12:
            out.append((int(r * 0.45), min(255, int(g * 1.15)), min(255, int(r * 0.92))))
        elif not desert and g > r + 15 and g > b + 10:
            out.append((r, int(g * 0.68), min(255, int(g * 1.15 + 24))))
        else:
            out.append((r, g, b))
    return out


def topdown_sprites_indexed(sprites_path):
    """High-colour step: key magenta, then fit, centre and quantize each cell of a painted 4x2 or 4x3 sheet."""
    from PIL import Image
    sheet = _chroma_key_magenta_td(Image.open(sprites_path))
    W, H = sheet.size
    frames, pals = {}, {}

    def group(name, cells, extra=()):
        _, pals[name], idx = _quantize_rgba_group([c for _, c in cells], extra_colors=extra)
        frames.update(zip([n for n, _ in cells], idx))

    if (W / max(1, H)) > 1.55:
        cell = lambda r, c, size, pad=0: _extract_td_cell(sheet, 2, 4, r, c, size, size, pad=pad)
        group("hero", [("hero_down", cell(0, 0, 16)), ("hero_up", cell(0, 1, 16)), ("hero_right", cell(0, 2, 16))])
        group("knight", [("knight", cell(1, 1, 16))], extra=[(232, 44, 56), (255, 168, 40), (255, 255, 255)])
        group("slime", [("slime", cell(1, 0, 16, pad=1))], extra=[(40, 196, 96), (248, 208, 64), (255, 255, 255)])
        group("archer", [("archer", cell(1, 2, 16))])
        group("boss", [("boss", cell(1, 3, 32))])
        pals["hero_p2"] = _hero_p2_rgb(pals["hero"], desert=True)
        return Indexed(frames, pals)

    cell = lambda r, c, size, pad=0: _extract_td_cell(sheet, 3, 4, r, c, size, size, pad=pad)
    group("hero", [("hero_down", cell(0, 0, 16)), ("hero_up", cell(0, 1, 16)), ("hero_right", cell(0, 2, 16))])
    group("items", [("boomerang", cell(1, 2, 16, pad=1)), ("key", cell(1, 3, 16, pad=1)),
                    ("relic", cell(2, 1, 16, pad=1)), ("sword", cell(2, 2, 16)), ("key_icon", cell(1, 3, 8)),
                    ("boomerang_icon", cell(1, 2, 8)), ("sword_icon", cell(2, 2, 8))])
    group("knight", [("knight", cell(1, 0, 16)), ("heart", cell(2, 3, 8))], extra=[(255, 168, 40), (255, 255, 255)])
    group("slime", [("slime", cell(0, 3, 16, pad=1))], extra=[(40, 196, 96), (120, 248, 160), (255, 255, 255)])
    group("archer", [("archer", cell(1, 1, 16))])
    group("boss", [("boss", cell(2, 0, 32))])
    pals["hero_p2"] = _hero_p2_rgb(pals["hero"], desert=False)
    return Indexed(frames, pals)


def pack_topdown_sprites(ind):
    """Pack the sheet's roles over the built-in sheet. A role left out keeps its built-in sprite; a palette
    group with no role given keeps its built-in palette."""
    obj, pals = build_obj_sheet_and_palettes()

    def put16(tile_id, arr16):
        tx = (tile_id % 16) * 8
        ty = (tile_id // 16) * 8
        obj[ty : ty + 16, tx : tx + 16] = arr16

    def put8(tile_id, arr8):
        tx = (tile_id % 16) * 8
        ty = (tile_id // 16) * 8
        obj[ty : ty + 8, tx : tx + 8] = arr8

    f = ind.frames
    words = lambda rgb: [0] + [_rgb_to_bgr555(*c) for c in rgb]
    slots = dict(hero=0, items=32, knight=48, slime=64, archer=80, boss=96)
    for group, at in slots.items():
        if ind.present(SPRITES, group):
            pals[at : at + 16] = words(ind.palettes[group])
    if ind.present(SPRITES, "hero"):
        p2 = ind.palettes.get("hero_p2")
        pals[16:32] = words(p2) if p2 else words(_hero_p2_rgb(ind.palettes["hero"], desert=False))
    for name, tile in (("hero_down", 0), ("hero_up", 4), ("hero_right", 8)):
        if name in f:
            put16(tile, f[name]); put16(tile + 2, _walk_bob(f[name]))
    if "boomerang" in f:
        put16(44, f["boomerang"]); put16(46, np.rot90(f["boomerang"], 1))
    if "key" in f:
        put16(68, f["key"])
    if "relic" in f:
        put16(70, f["relic"])
    if "sword" in f:
        put16(72, f["sword"])
        put16(14, f["sword"])
        put16(12, np.rot90(f["sword"], 3))
    for name, tile in (("key_icon", 105), ("boomerang_icon", 106), ("sword_icon", 107), ("heart", 100)):
        if name in f:
            put8(tile, f[name])
    if "knight" in f:
        put16(36, f["knight"]); put16(38, _walk_bob(f["knight"]))
    if "slime" in f:
        sl0 = f["slime"]
        sl1 = np.zeros_like(sl0)
        sl1[1:16, :] = sl0[0:15, :]
        put16(32, sl0); put16(34, sl1)
    if "archer" in f:
        put16(40, f["archer"]); put16(42, _walk_bob(f["archer"]))
    if "boss" in f:
        b32 = f["boss"]
        put16(64, b32[0:16, 0:16])
        put16(66, b32[0:16, 16:32])
        put16(96, b32[16:32, 0:16])
        put16(98, b32[16:32, 16:32])
    return obj, pals
