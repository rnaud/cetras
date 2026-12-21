"""Original MIT procedural Mode 7 racetrack, Mode 1 horizon, and OAM kart compiler.

`kart_sprites` and `kart_pylons` have two routes (see indexed_art.py):
`<name>.pixels.json` is packed exactly; `<name>.png` is keyed, scaled and its
kart colours classified into the team index layout (`kart_*_indexed`). Both
end in `pack_kart_actors`.
"""

import math
import numpy as np

from indexed_art import Backdrop, Indexed, Layout, Picture, Role, load_backdrop, tile_overflow

SPRITES = Layout("kart_sprites", 32, 32, 4, 2, (
    Role("kart", 0, 0, 32, 32, "team"),
    Role("kart_left", 0, 1, 32, 32, "team"),
    Role("kart_right", 0, 2, 32, 32, "team"),
    Role("kart_spin", 0, 3, 32, 32, "team"),
    Role("kart_mid", 1, 0, 16, 16, "team"),
    Role("kart_turn", 1, 0, 16, 16, "team", x=16),
    Role("kart_far", 1, 1, 16, 16, "team"),
    Role("cube", 1, 2, 16, 16, "items"),
    Role("orb", 1, 3, 16, 16, "items"),
), extra_palettes=("team1", "team2", "team3"),
    note="One drawing serves all four teams; only the palette changes. `team` is team 0 (the player); "
         "`team1`..`team3` (optional) default to the built-in colourways, which assume the index layout "
         "1-3 dark to bronze, 4-6 livery, 7-8 brass, 11-12 and 15 exhaust glow.")
PYLONS = Layout("kart_pylons", 32, 32, 2, 1, (
    Role("pylon", 0, 0, 32, 32, "pylons"),
    Role("buoy", 0, 1, 16, 16, "pylons"),
), note="Replaces the trackside trees (both 32 px slots and the 16 px tree).")


def _word_rgb(word):
    """The 8-bit colour that packs back to this BGR555 word."""
    return tuple(((word >> sh) & 31) * 255 // 31 for sh in (0, 5, 10))


def _bgr555(r, g, b):
    return ((b >> 3) << 10) | ((g >> 3) << 5) | (r >> 3)


def _pal_words(rgb_list):
    return [_bgr555(r, g, b) for r, g, b in rgb_list]


def _tiles_4bpp(index):
    height, width = index.shape
    t = index.reshape(height // 8, 8, width // 8, 8).transpose(0, 2, 1, 3)
    p = np.packbits(t[..., None] >> np.arange(4) & 1, axis=3)
    return p.reshape(-1, 8, 2, 2).transpose(0, 2, 1, 3).tobytes()


# Theme palettes:
#   CGRAM 16..63  -> Mode 7 8bpp racetrack (48 colors, never touching BG3 HUD 0..15!)
#   CGRAM 64..111 -> Mode 1 BG2 horizon sky & scenery (BG palettes 4, 5, 6)
THEMES = {
    "meadow": {
        # 16..23: Lush checkered emerald grass & wildflowers
        "grass": [
            (28, 112, 44), (36, 134, 52), (48, 158, 62), (66, 180, 74),
            (22, 88, 36), (118, 200, 88), (242, 224, 96), (250, 250, 240),
        ],
        # 24..31: Crisp slate tarmac & center stripe
        "road": [
            (46, 52, 64), (58, 66, 80), (70, 78, 94), (86, 94, 110),
            (36, 40, 50), (140, 148, 162), (224, 228, 236), (255, 255, 255),
        ],
        # 32..39: Red & white racing rumble curbs
        "curb": [
            (184, 26, 32), (224, 42, 48), (252, 88, 84), (228, 228, 236),
            (252, 252, 255), (140, 24, 28), (190, 174, 136), (148, 132, 98),
        ],
        # 40..47: Turbo boost chevrons (gold/cyan) & finish checkerboard
        "boost": [
            (255, 212, 32), (255, 244, 128), (248, 136, 20), (56, 224, 255),
            (168, 248, 255), (24, 28, 36), (244, 246, 252), (220, 44, 44),
        ],
        # 48..55: Trackside safety walls & pond/infield accent
        "wall": [
            (38, 88, 184), (72, 132, 228), (220, 232, 252), (24, 46, 98),
            (32, 128, 208), (64, 168, 240), (128, 212, 255), (22, 74, 132),
        ],
        # 56..63: Gravel shoulder & turn markers
        "apron": [
            (176, 152, 108), (204, 180, 132), (144, 122, 84), (114, 96, 66),
            (248, 200, 48), (224, 68, 42), (48, 168, 72), (250, 250, 255),
        ],
        # Mode 1 BG2 Horizon (Pal 4 = sky/clouds, Pal 5 = distant Alps, Pal 6 = pine treeline)
        "sky_pal": [
            (40, 112, 216), (48, 124, 224), (64, 144, 234), (88, 168, 244),
            (120, 192, 252), (156, 214, 255), (196, 234, 255), (232, 246, 255),
            (252, 254, 255), (212, 224, 242), (174, 196, 228), (138, 170, 216),
            (255, 244, 168), (255, 220, 96), (96, 176, 244), (36, 96, 192),
        ],
        "mtn_pal": [
            (40, 112, 216), (52, 76, 124), (72, 98, 150), (96, 124, 176),
            (124, 152, 198), (160, 184, 220), (208, 224, 244), (246, 250, 255),
            (44, 64, 104), (62, 88, 134), (84, 112, 158), (142, 168, 208),
            (184, 204, 232), (230, 240, 252), (76, 134, 96), (52, 106, 72),
        ],
        "tree_pal": [
            (40, 112, 216), (18, 62, 34), (26, 86, 44), (38, 114, 56),
            (54, 144, 68), (76, 174, 82), (108, 200, 96), (148, 222, 116),
            (88, 56, 34), (122, 80, 48), (158, 110, 68), (22, 74, 38),
            (32, 98, 48), (48, 128, 62), (216, 48, 52), (248, 248, 252),
        ],
    },
    "canyon": {
        "grass": [
            (172, 92, 46), (196, 112, 58), (218, 134, 74), (236, 158, 94),
            (136, 68, 34), (156, 82, 42), (244, 192, 124), (112, 56, 28),
        ],
        "road": [
            (54, 46, 54), (68, 58, 66), (84, 72, 80), (102, 88, 96),
            (40, 34, 42), (162, 142, 132), (244, 212, 136), (255, 244, 196),
        ],
        "curb": [
            (204, 56, 28), (240, 88, 36), (255, 136, 64), (248, 224, 168),
            (255, 246, 216), (148, 38, 20), (196, 128, 68), (154, 92, 46),
        ],
        "boost": [
            (255, 220, 40), (255, 250, 148), (255, 120, 24), (64, 232, 255),
            (180, 250, 255), (32, 24, 28), (252, 244, 232), (224, 48, 32),
        ],
        "wall": [
            (160, 64, 32), (204, 92, 44), (248, 212, 148), (104, 40, 22),
            (126, 56, 30), (180, 88, 44), (228, 144, 80), (88, 34, 18),
        ],
        "apron": [
            (196, 136, 78), (222, 164, 102), (162, 104, 56), (128, 78, 40),
            (255, 208, 56), (232, 64, 32), (76, 152, 72), (255, 244, 212),
        ],
        "sky_pal": [
            (72, 32, 88), (104, 42, 92), (142, 56, 86), (182, 76, 74),
            (218, 108, 64), (244, 146, 64), (255, 184, 80), (255, 220, 118),
            (255, 244, 184), (248, 194, 132), (218, 142, 104), (176, 94, 92),
            (255, 248, 192), (255, 212, 84), (232, 124, 68), (88, 36, 86),
        ],
        "mtn_pal": [
            (72, 32, 88), (94, 44, 48), (124, 58, 48), (156, 74, 48),
            (190, 96, 52), (222, 126, 64), (248, 168, 88), (255, 212, 132),
            (72, 32, 38), (108, 50, 44), (142, 66, 46), (176, 88, 50),
            (212, 118, 60), (242, 158, 84), (132, 76, 42), (96, 50, 32),
        ],
        "tree_pal": [
            (72, 32, 88), (68, 30, 24), (96, 42, 28), (128, 58, 34),
            (164, 78, 40), (198, 104, 50), (228, 136, 66), (248, 174, 96),
            (44, 96, 48), (64, 132, 62), (92, 168, 78), (80, 36, 26),
            (112, 50, 32), (148, 68, 38), (236, 68, 32), (252, 232, 184),
        ],
    },
    "starlight": {
        "grass": [
            (14, 16, 42), (20, 24, 60), (28, 34, 82), (44, 52, 114),
            (8, 10, 26), (72, 84, 164), (148, 224, 255), (248, 250, 255),
        ],
        "road": [
            (28, 32, 66), (38, 44, 88), (52, 62, 116), (74, 88, 148),
            (18, 22, 48), (112, 168, 244), (188, 236, 255), (255, 255, 255),
        ],
        "curb": [
            (220, 44, 168), (252, 76, 204), (255, 142, 232), (48, 224, 255),
            (164, 248, 255), (144, 26, 112), (92, 68, 168), (58, 44, 116),
        ],
        "boost": [
            (48, 248, 255), (188, 255, 255), (255, 224, 48), (255, 92, 220),
            (255, 180, 248), (18, 20, 44), (240, 248, 255), (255, 64, 176),
        ],
        "wall": [
            (84, 44, 176), (132, 68, 236), (172, 240, 255), (42, 24, 96),
            (36, 112, 204), (64, 176, 248), (148, 232, 255), (22, 44, 112),
        ],
        "apron": [
            (44, 38, 92), (62, 54, 124), (30, 26, 68), (20, 18, 48),
            (255, 224, 64), (255, 64, 184), (48, 232, 196), (248, 252, 255),
        ],
        "sky_pal": [
            (6, 8, 24), (10, 12, 34), (16, 20, 50), (24, 28, 70),
            (34, 38, 94), (48, 48, 122), (68, 56, 152), (96, 68, 180),
            (255, 255, 255), (164, 232, 255), (104, 196, 255), (248, 136, 232),
            (255, 236, 132), (88, 248, 220), (148, 92, 212), (12, 14, 38),
        ],
        "mtn_pal": [
            (6, 8, 24), (24, 24, 64), (36, 36, 92), (52, 48, 124),
            (72, 64, 156), (104, 84, 192), (148, 124, 232), (204, 184, 255),
            (18, 22, 52), (32, 44, 96), (48, 74, 144), (64, 124, 196),
            (92, 188, 240), (168, 240, 255), (212, 72, 188), (144, 40, 132),
        ],
        "tree_pal": [
            (6, 8, 24), (18, 20, 52), (28, 32, 76), (42, 48, 108),
            (58, 68, 142), (76, 96, 180), (96, 142, 220), (132, 204, 255),
            (164, 48, 152), (224, 72, 196), (255, 136, 232), (26, 30, 68),
            (40, 44, 98), (56, 66, 136), (56, 240, 255), (255, 244, 148),
        ],
    },
    # --- Dieselpunk Sky-Skiff Mode 7 Circuit Themes ---
    "cloud_arch": {
        # 16..23: Sunlit billowy cloud-sea below the brass sky-bridge (zero green grass!)
        "grass": [
            (132, 168, 212), (164, 196, 232), (204, 224, 244), (242, 244, 238),
            (102, 138, 188), (228, 214, 184), (252, 236, 196), (255, 252, 244),
        ],
        # 24..31: Riveted steel-slate sky-bridge deck & warm brass center dashes
        "road": [
            (44, 52, 68), (56, 66, 86), (72, 84, 106), (92, 104, 126),
            (30, 36, 48), (144, 122, 82), (232, 188, 92), (255, 232, 148),
        ],
        # 32..39: Burnished brass & electric-cyan sky-conduit edge rails
        "curb": [
            (176, 118, 36), (220, 158, 52), (252, 208, 96), (44, 196, 228),
            (144, 244, 255), (120, 76, 22), (188, 156, 104), (136, 108, 68),
        ],
        # 40..47: Turbo boost chevrons (gold/cyan) & finish checkerboard
        "boost": [
            (255, 212, 40), (255, 246, 140), (248, 136, 24), (48, 228, 255),
            (168, 250, 255), (26, 30, 42), (244, 238, 220), (228, 84, 44),
        ],
        # 48..55: Glowing cerulean cloud-rift & brass turbine intake core
        "wall": [
            (56, 118, 192), (88, 158, 228), (196, 232, 255), (36, 76, 142),
            (48, 144, 216), (96, 192, 244), (168, 232, 255), (32, 92, 156),
        ],
        # 56..63: Riveted bronze catwalk grating flanking the sky-bridge
        "apron": [
            (142, 104, 58), (178, 134, 78), (104, 74, 40), (76, 54, 28),
            (248, 204, 68), (56, 220, 248), (196, 154, 92), (252, 244, 220),
        ],
        "sky_pal": [(40, 112, 216)] * 16,
        "mtn_pal": [(40, 112, 216)] * 16,
        "tree_pal": [(40, 112, 216)] * 16,
    },
    "rust_mesa": {
        # 16..23: Deep terracotta & iron-rust canyon basin
        "grass": [
            (156, 74, 40), (184, 94, 52), (212, 118, 66), (234, 148, 88),
            (116, 52, 28), (138, 64, 34), (244, 184, 116), (92, 40, 22),
        ],
        # 24..31: Hammered dark-iron viaduct deck & glowing amber dashes
        "road": [
            (48, 40, 46), (62, 52, 58), (78, 66, 74), (98, 84, 92),
            (32, 26, 32), (164, 120, 72), (248, 196, 92), (255, 236, 168),
        ],
        # 32..39: Oxidized copper & hazard-amber chevron rails
        "curb": [
            (196, 76, 28), (236, 108, 36), (255, 158, 68), (244, 208, 112),
            (255, 242, 188), (136, 48, 18), (176, 108, 56), (128, 74, 38),
        ],
        "boost": [
            (255, 220, 40), (255, 250, 148), (255, 120, 24), (64, 232, 255),
            (180, 250, 255), (32, 24, 28), (252, 244, 224), (224, 56, 32),
        ],
        "wall": [
            (144, 54, 28), (188, 80, 40), (244, 196, 132), (96, 36, 20),
            (120, 48, 24), (168, 78, 40), (224, 134, 72), (76, 28, 16),
        ],
        "apron": [
            (168, 104, 56), (200, 132, 74), (128, 76, 40), (96, 56, 28),
            (255, 208, 56), (232, 72, 32), (72, 188, 176), (255, 240, 204),
        ],
        "sky_pal": [(72, 32, 88)] * 16,
        "mtn_pal": [(72, 32, 88)] * 16,
        "tree_pal": [(72, 32, 88)] * 16,
    },
    "aether_peak": {
        # 16..23: Midnight starry aether void & nebula currents
        "grass": [
            (12, 14, 38), (18, 22, 56), (28, 36, 84), (48, 62, 128),
            (6, 8, 22), (76, 98, 182), (124, 232, 255), (248, 252, 255),
        ],
        # 24..31: Polished obsidian-indigo crystal skyway & cyan center strip
        "road": [
            (24, 30, 62), (34, 42, 84), (48, 60, 114), (70, 86, 146),
            (14, 18, 42), (76, 172, 232), (144, 236, 255), (240, 252, 255),
        ],
        # 32..39: Gold-trimmed electric-cyan & amethyst aether conduit rails
        "curb": [
            (188, 56, 184), (236, 88, 224), (255, 164, 244), (44, 224, 255),
            (164, 250, 255), (124, 32, 128), (108, 84, 188), (68, 52, 132),
        ],
        "boost": [
            (48, 248, 255), (188, 255, 255), (255, 224, 48), (255, 92, 220),
            (255, 180, 248), (18, 20, 44), (240, 248, 255), (255, 72, 184),
        ],
        "wall": [
            (76, 40, 168), (124, 68, 232), (172, 244, 255), (38, 22, 92),
            (36, 118, 212), (68, 182, 252), (156, 236, 255), (20, 42, 108),
        ],
        "apron": [
            (48, 42, 98), (72, 62, 138), (32, 28, 72), (20, 18, 50),
            (255, 224, 64), (255, 76, 196), (52, 236, 212), (248, 252, 255),
        ],
        "sky_pal": [(6, 8, 24)] * 16,
        "mtn_pal": [(6, 8, 24)] * 16,
        "tree_pal": [(6, 8, 24)] * 16,
    },
}


def build_m7_tileset():
    """Build 256 crisp 8x8 8bpp Mode 7 tiles (16,384 bytes) using CGRAM indices 16..63."""
    tiles = np.full((256, 8, 8), 16, dtype=np.uint8)

    # 0..3: Checkered off-road turf (light/dark meadow grass, sand dunes, star grid)
    tiles[0][:] = 16
    tiles[0][0::2, 0::2] = 17
    tiles[0][1::2, 1::2] = 17
    tiles[1][:] = 17
    tiles[1][0::2, 1::2] = 18
    tiles[1][3, 3] = 19
    tiles[2][:] = 16
    tiles[2][2, 2] = 22
    tiles[2][5, 6] = 23
    tiles[2][6, 2] = 21
    tiles[3][:] = 20
    tiles[3][1:7, 1:7] = 16
    tiles[3][3:5, 3:5] = 18

    # 4..7: Scenic infield water/crater/circuit tiles
    tiles[4][:] = 52
    tiles[4][2, 1:6] = 53
    tiles[4][5, 2:7] = 54
    tiles[5][:] = 53
    tiles[5][1, 2:5] = 54
    tiles[5][6, 1:4] = 52

    # 16..23: Clean smooth asphalt tarmac & dashed center lane lines (zero distant sparkle!)
    for t in range(16, 24):
        tiles[t][:] = 24
        tiles[t][0::4, 0::4] = 25
        tiles[t][2::4, 2::4] = 25
    # 17: subtle darker tire-groove tarmac
    tiles[17][:] = 28
    tiles[17][1::4, 1::4] = 24
    # 18: crisp horizontal white dashed center line
    tiles[18][3:5, 1:7] = 31
    # 19: crisp vertical white dashed center line
    tiles[19][1:7, 3:5] = 31
    # 20: diagonal NE-SW center dash
    for i in range(1, 7):
        tiles[20][7 - i, i] = 31
    # 21: diagonal NW-SE center dash
    for i in range(1, 7):
        tiles[21][i, i] = 31

    # 32..35: Crisp Start/Finish Checkerboard tiles (high visibility in Mode 7!)
    for y in range(8):
        for x in range(8):
            tiles[32][y, x] = 46 if ((x // 4) ^ (y // 4)) == 0 else 45
            tiles[33][y, x] = 46 if ((x // 2) ^ (y // 2)) == 0 else 45
    tiles[34][:] = tiles[32]
    tiles[34][0:2, :] = 47
    tiles[34][6:8, :] = 47
    tiles[35][:] = tiles[32]
    tiles[35][:, 0:2] = 47
    tiles[35][:, 6:8] = 47

    # 48..51: Bold single-chevron Turbo Boost Pads (clean thick gold arrow on dark tarmac — zero moire!)
    chev_n = [
        "00000000",
        "00033000",
        "00333300",
        "03333330",
        "33322333",
        "33200233",
        "22000022",
        "00000000",
    ]
    cmap = {"0": 28, "1": 42, "2": 40, "3": 41}
    base = np.zeros((8, 8), dtype=np.uint8)
    for y, row in enumerate(chev_n):
        for x, ch in enumerate(row):
            base[y, x] = cmap[ch]
    tiles[48] = base                 # North
    tiles[49] = np.rot90(base, 3)    # East
    tiles[50] = np.rot90(base, 2)    # South
    tiles[51] = np.rot90(base, 1)    # West

    # 64..71: Clean solid Red & White Rumble Curbs (zero dark outline aliasing!)
    tiles[64][:] = 33
    tiles[64][:, 4:8] = 36
    tiles[65][:] = 36
    tiles[65][0:4, :] = 33
    tiles[66][:] = 33  # solid red / neon-magenta curb block
    tiles[66][1:7, 1:7] = 32
    tiles[67][:] = 36  # solid white / neon-cyan curb block
    tiles[67][1:7, 1:7] = 35

    # 80..83: Striped outer safety barrier walls
    tiles[80][:] = 48
    tiles[80][0:4, 0:4] = 49
    tiles[80][4:8, 4:8] = 50
    tiles[80][0, :] = 50
    tiles[80][7, :] = 51
    tiles[81][:] = 50
    tiles[81][2:6, 2:6] = 48
    tiles[81][0, :] = 49
    tiles[81][7, :] = 51

    # 96..103: Gravel shoulder / dirt apron
    tiles[96][:] = 56
    tiles[96][0::2, 0::2] = 57
    tiles[96][1::2, 1::2] = 58
    tiles[96][5, 2] = 59

    # 104..127: Dieselpunk Sky-Bridge, Cloud-Sea / Nebula Void & Riveted Brass Apron tiles!
    # 104..106: Soft sweeping cloud-bank / canyon strata / nebula current tiles (low-frequency, zero shimmer)
    tiles[104][:] = 16
    tiles[104][0:4, :] = 17
    tiles[104][1:3, 1:7] = 18
    tiles[105][:] = 17
    tiles[105][2:6, 1:7] = 18
    tiles[105][3:5, 2:6] = 19
    tiles[106][:] = 20
    tiles[106][2:6, 2:6] = 16
    tiles[106][3, 3] = 22
    tiles[106][5, 5] = 23

    # 112..117: Riveted steel/iron sky-bridge deck plates + glowing center dashes
    for t in range(112, 118):
        tiles[t][:] = 24
        tiles[t][0, :] = 28
        tiles[t][:, 0] = 28
        tiles[t][1, 1] = 26
        tiles[t][1, 6] = 26
        tiles[t][6, 1] = 26
        tiles[t][6, 6] = 26
    tiles[113][:] = 25
    tiles[113][0, :] = 24
    tiles[113][:, 0] = 24
    tiles[113][2:6, 2:6] = 24
    tiles[114][3:5, 1:7] = 30  # Horizontal brass/cyan guide stripe
    tiles[114][4, 2:6] = 31
    tiles[115][1:7, 3:5] = 30  # Vertical brass/cyan guide stripe
    tiles[115][2:6, 4] = 31

    # 120..121: Burnished brass & electric-cyan glowing energy conduit curbs
    tiles[120][:] = 33
    tiles[120][0, :] = 37
    tiles[120][7, :] = 37
    tiles[120][2:6, 2:6] = 34
    tiles[121][:] = 35
    tiles[121][0, :] = 32
    tiles[121][7, :] = 32
    tiles[121][2:6, 2:6] = 36

    # 124: Riveted bronze catwalk grating apron
    tiles[124][:] = 56
    tiles[124][0, :] = 59
    tiles[124][4, :] = 59
    tiles[124][:, 0] = 58
    tiles[124][:, 4] = 58
    tiles[124][2, 2] = 57
    tiles[124][6, 6] = 57

    return tiles.tobytes()


def _catmull_rom_closed(waypoints, samples_per_seg=32):
    pts = [tuple(p) for p in waypoints]
    n = len(pts)
    out = []
    for i in range(n):
        p0 = pts[(i - 1) % n]
        p1 = pts[i]
        p2 = pts[(i + 1) % n]
        p3 = pts[(i + 2) % n]
        for s in range(samples_per_seg):
            t = s / samples_per_seg
            t2 = t * t
            t3 = t2 * t
            x = 0.5 * (
                (2 * p1[0])
                + (-p0[0] + p2[0]) * t
                + (2 * p0[0] - 5 * p1[0] + 4 * p2[0] - p3[0]) * t2
                + (-p0[0] + 3 * p1[0] - 3 * p2[0] + p3[0]) * t3
            )
            y = 0.5 * (
                (2 * p1[1])
                + (-p0[1] + p2[1]) * t
                + (2 * p0[1] - 5 * p1[1] + 4 * p2[1] - p3[1]) * t2
                + (-p0[1] + 3 * p1[1] - 3 * p2[1] + p3[1]) * t3
            )
            out.append((x, y, i + t))
    return out


def compile_track(track):
    """Rasterize one circuit into a 128x128 Mode 7 tilemap, 64x64 surface grid, and props."""
    wps = track["waypoints"]
    road_half = track.get("road_width", 76) * 0.5
    curb_outer = road_half + 10.0
    apron_outer = curb_outer + 12.0
    boost_wps = set(track.get("boosts", []))
    item_wps = set(track.get("items", []))

    samples = _catmull_rom_closed(wps, samples_per_seg=24)
    sx = np.array([p[0] for p in samples], dtype=np.float32)
    sy = np.array([p[1] for p in samples], dtype=np.float32)
    sp = np.array([p[2] for p in samples], dtype=np.float32)
    # Tangents for boost chevron direction & start-line perpendicular
    dx = np.roll(sx, -1) - np.roll(sx, 1)
    dy = np.roll(sy, -1) - np.roll(sy, 1)
    n_wps = len(wps)

    # Evaluate distance from every 128x128 tile center (8x8 world px per tile)
    gy, gx = np.mgrid[0:128, 0:128]
    wx = gx.astype(np.float32) * 8.0 + 4.0
    wy = gy.astype(np.float32) * 8.0 + 4.0

    min_d2 = np.full((128, 128), 1e12, dtype=np.float32)
    best_idx = np.zeros((128, 128), dtype=np.int32)
    # Chunked vectorized distance search over spline samples (fast!)
    chunk = 64
    for start in range(0, len(samples), chunk):
        cx = sx[start : start + chunk][:, None, None]
        cy = sy[start : start + chunk][:, None, None]
        d2 = (wx[None, :, :] - cx) ** 2 + (wy[None, :, :] - cy) ** 2
        local_min = np.argmin(d2, axis=0)
        local_d2 = np.take_along_axis(d2, local_min[None, :, :], axis=0)[0]
        better = local_d2 < min_d2
        min_d2[better] = local_d2[better]
        best_idx[better] = start + local_min[better]

    dist = np.sqrt(min_d2)
    best_p = sp[best_idx]
    best_dx = dx[best_idx]
    best_dy = dy[best_idx]

    # Build 128x128 Mode 7 tilemap
    sky_deck = track.get("theme") in ("cloud_arch", "rust_mesa", "aether_peak")
    tmap = np.zeros((128, 128), dtype=np.uint8)
    # Checkered grass base or sweeping cloud-sea/nebula strata
    checker = ((gx // 4) ^ (gy // 4)) & 1
    if sky_deck:
        tmap[:] = np.where(checker == 0, 104, 105)
        speckle = ((gx * 37 + gy * 73) & 31) == 7
        tmap[speckle] = 106
    else:
        tmap[:] = np.where(checker == 0, 0, 1)
        speckle = ((gx * 37 + gy * 73) & 31) == 7
        tmap[speckle] = 2
    # Scenic infield water pond / canyon core / nebula core around world center if far from road
    center_d = np.sqrt((wx - 512.0) ** 2 + (wy - 512.0) ** 2)
    tmap[(center_d < 78.0) & (dist > apron_outer + 24.0)] = 4
    tmap[(center_d < 54.0) & (dist > apron_outer + 24.0)] = 5

    # Gravel apron / riveted bronze catwalk outside curbs
    apron = (dist <= apron_outer) & (dist > curb_outer)
    tmap[apron] = 124 if sky_deck else 96

    # Alternating rumble curbs / glowing conduit rails
    curb = (dist <= curb_outer) & (dist > road_half)
    stripe = (np.floor(best_p * 8.0).astype(np.int32)) & 1
    tmap[curb] = np.where(stripe[curb] == 0, 120 if sky_deck else 66, 121 if sky_deck else 67)

    # Road surface (asphalt or riveted sky-bridge deck plates)
    road = dist <= road_half
    if sky_deck:
        tmap[road] = np.where(((gx + gy) & 1) == 0, 112, 113)[road]
    else:
        tmap[road] = np.where(((gx + gy) & 3) == 0, 17, 16)[road]

    # Center dashed stripe along spine of road
    center = dist <= 5.5
    dash = (np.floor(best_p * 12.0).astype(np.int32)) & 1
    horiz = np.abs(best_dx) >= np.abs(best_dy)
    tmap[center & (dash == 0) & horiz] = 114 if sky_deck else 18
    tmap[center & (dash == 0) & (~horiz)] = 115 if sky_deck else 19

    # Boost chevron pads placed at specified waypoint indices
    boost_mask = np.zeros((128, 128), dtype=bool)
    for bwp in boost_wps:
        if 0 <= bwp < n_wps:
            # Segment near waypoint bwp
            near_wp = (np.abs(best_p - bwp) < 0.22) | (np.abs(best_p - (bwp + n_wps)) < 0.22)
            pad = (dist <= road_half * 0.52) & near_wp
            boost_mask |= pad
            # Pick chevron direction from tangent at waypoint bwp
            widx = (bwp * 24) % len(samples)
            tdx, tdy = float(dx[widx]), float(dy[widx])
            if abs(tdx) >= abs(tdy):
                btile = 49 if tdx >= 0 else 51
            else:
                btile = 50 if tdy >= 0 else 48
            tmap[pad] = btile

    # Start / Finish checkered gantry strip across waypoint 0!
    w0x, w0y = float(wps[0][0]), float(wps[0][1])
    t0x, t0y = float(dx[0]), float(dy[0])
    tlen = max(1.0, math.hypot(t0x, t0y))
    ux, uy = t0x / tlen, t0y / tlen
    along0 = (wx - w0x) * ux + (wy - w0y) * uy
    finish_mask = road & (np.abs(along0) <= 10.0) & (np.hypot(wx - w0x, wy - w0y) <= road_half + 12.0)
    tmap[finish_mask] = 32

    # Outer safety barrier wall around edges of 1024x1024 world
    wall_mask = (gx < 4) | (gx >= 124) | (gy < 4) | (gy >= 124)
    tmap[wall_mask] = np.where(((gx + gy) & 1) == 0, 80, 81)[wall_mask]

    # Downsample to 64x64 surface physics grid (16x16 world px per cell):
    #   0=offroad, 1=road, 2=curb, 3=boost, 4=finish, 5=wall
    surf128 = np.zeros((128, 128), dtype=np.uint8)
    surf128[curb] = 2
    surf128[road] = 1
    surf128[boost_mask] = 3
    surf128[finish_mask] = 4
    surf128[wall_mask] = 5
    # Priority max over each 2x2 tile block so boosts/finish/walls never get missed
    surf64 = surf128.reshape(64, 2, 64, 2).max(axis=(1, 3)).astype(np.uint8)

    # Item box world positions at specified item waypoints (spread 2 boxes or 1 center box)
    item_coords = []
    for iwp in sorted(item_wps):
        if 0 <= iwp < n_wps:
            item_coords.append((int(wps[iwp][0]), int(wps[iwp][1])))

    # Place 8 scenic trackside props (trees/spires/pylons) cleanly outside the curbs
    props = []
    step = max(1, len(samples) // 8)
    for k in range(8):
        idx = (k * step + step // 2) % len(samples)
        px0, py0 = float(sx[idx]), float(sy[idx])
        tdx, tdy = float(dx[idx]), float(dy[idx])
        tl = max(1.0, math.hypot(tdx, tdy))
        nx, ny = -tdy / tl, tdx / tl
        side = 1.0 if (k & 1) == 0 else -1.0
        ox = int(max(48, min(976, px0 + nx * side * (curb_outer + 26.0))))
        oy = int(max(48, min(976, py0 + ny * side * (curb_outer + 26.0))))
        # Only place if actually off-road (not overlapping another bend of the track!)
        if surf64[oy >> 4, ox >> 4] == 0:
            props.append((ox, oy))
        else:
            ox2 = int(max(48, min(976, px0 - nx * side * (curb_outer + 26.0))))
            oy2 = int(max(48, min(976, py0 - ny * side * (curb_outer + 26.0))))
            props.append((ox2, oy2))

    # Starting heading angle (0..255, where 0=North(0,-1), 64=East(+1,0), 128=South, 192=West)
    start_rad = math.atan2(t0x, -t0y)
    start_ang = int(round(start_rad * 256.0 / (2.0 * math.pi))) & 255

    return {
        "m7map": tmap.tobytes(),
        "surf": surf64.tobytes(),
        "items": item_coords[:6],
        "props": props[:8],
        "start_ang": start_ang,
    }


HORIZON = Backdrop(
    "horizon", ((256, 48), (128, 48), (256, 80)), bands=(("horizon", 0, 80),),
    extra_palettes=("canyon", "starlight"),
    note="One frame (`base` or the only frame). 256x48 is the band below the HUD; its top 16 rows are "
         "doubled to fill the 32 rows behind the HUD. 128x48 is mirrored to 256x48 first. 256x80 is "
         "drawn exactly, HUD rows included. At most 125 unique 8x8 tiles (H-flips shared). Palette "
         "`horizon` (BG palette 4); `canyon` and `starlight` (optional) replace the regrades used by "
         "those themes when no track has its own horizon.")
HORIZON_TILES = 125


def _horizon_regrade(rgb, mode):
    r, g, b = rgb
    if mode == "meadow":
        return (r, g, b)
    if mode == "canyon":
        # Warm desert sunset regrading preserving full NB3 luminance detail!
        nr = min(255, int(r * 0.95 + g * 0.35 + 32))
        ng = min(255, int(r * 0.45 + g * 0.55 + b * 0.10))
        nb = min(255, int(b * 0.42 + r * 0.15))
        return (nr, ng, nb)
    # starlight: deep twilight indigo + glowing cyan/violet highlights
    lum = (r * 3 + g * 5 + b * 2) // 10
    nr = min(255, int(lum * 0.42 + (64 if lum > 170 else 0)))
    ng = min(255, int(lum * 0.55 + (56 if lum > 150 else 0)))
    nb = min(255, int(lum * 0.95 + 48))
    return (nr, ng, nb)


def _horizon_rows(data):
    """A horizon frame as the full 256x80 picture the kit shows."""
    if data.shape[1] == 128:
        data = np.hstack((data, data[:, ::-1]))
    if data.shape[0] == 48:
        data = np.vstack((np.repeat(data[0:16, :], 2, axis=0), data))
    return data


def horizon_indexed(horizon_path):
    """High-colour step: resize a panorama to a 128x48 half, mirror it to 256x48 and reduce it to 15
    colours. Past 125 unique tiles a tile repeats its left neighbour; the picture returned is what
    the kit shows."""
    from PIL import Image

    im = Image.open(horizon_path).convert("RGB")
    half = im.resize((128, 48), Image.Resampling.LANCZOS)
    strip = Image.new("RGB", (256, 48))
    strip.paste(half, (0, 0))
    strip.paste(half.transpose(Image.Transpose.FLIP_LEFT_RIGHT), (128, 0))
    # 15 colours in BG palette 4 (CGRAM 64..79); index 0 is the backdrop.
    q = strip.quantize(colors=15, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    pal_flat = list(q.getpalette()[:45])
    pal_flat.extend([0] * (45 - len(pal_flat)))
    rgb_pal = [(pal_flat[i], pal_flat[i + 1], pal_flat[i + 2]) for i in range(0, 45, 3)]
    img = _horizon_rows(np.asarray(q, dtype=np.uint8) + 1)  # 1..15

    seen, stored = {bytes(64)}, 0
    for ty in range(10):
        for tx in range(32):
            cell = img[ty * 8 : ty * 8 + 8, tx * 8 : tx * 8 + 8]
            if cell.tobytes() in seen:
                continue
            if stored >= HORIZON_TILES:
                cell[:] = img[ty * 8 : ty * 8 + 8, tx * 8 - 8 : tx * 8] if tx else 0
                continue
            stored += 1
            seen.update((cell.tobytes(), cell[:, ::-1].tobytes()))
    frame = img[32:] if np.array_equal(img[:32], np.repeat(img[32:48], 2, axis=0)) else img
    return Picture(dict(base=frame), dict(horizon=rgb_pal))


def pack_horizon(pic, path=None):
    """Horizon tiles, map and theme palettes from a picture (exact)."""
    img = _horizon_rows(pic.frames["base"])
    raw = _tiles_4bpp(img)
    patterns = [bytes(32)]
    known = {patterns[0]: 0}
    rev = bytes(int(f"{b:08b}"[::-1], 2) for b in range(256))
    nt = np.zeros((32, 32), dtype=np.uint16)
    for ty in range(10):
        for tx in range(32):
            off = (ty * 32 + tx) * 32
            tile = raw[off : off + 32]
            if tile not in known:
                n = len(patterns)
                patterns.append(tile)
                known[tile] = n
                known.setdefault(tile.translate(rev), n | 0x4000)
            nt[ty, tx] = known[tile] | (4 << 10)
    if len(patterns) - 1 > HORIZON_TILES:
        raise tile_overflow(path, "horizon", len(patterns) - 1, HORIZON_TILES, "H-flips shared")
    nt_bytes = np.asarray(nt, dtype="<u2").tobytes()
    skymap = nt_bytes + nt_bytes
    sky_bytes = b"".join(patterns).ljust(4096, b"\0")[:4096]
    # meadow keeps the colours; canyon and starlight regrade them unless the sheet names its own.
    base = [tuple(c) for c in pic.palettes["horizon"]]
    theme_sky_pals = {}
    for mode in ("meadow", "canyon", "starlight"):
        given = pic.palettes.get(mode) if mode != "meadow" else None
        cols = [(0, 0, 0)] + ([tuple(c) for c in given] if given else [_horizon_regrade(c, mode) for c in base])
        theme_sky_pals[mode] = _pal_words(cols)
    return sky_bytes, skymap, theme_sky_pals


def build_horizon_sky(horizon_path=None):
    """Build seamless 256x80 Mode 1 BG2 360-deg horizon: NAME.pixels.json exactly, NAME.png through
    `horizon_indexed`, or the procedural sky when there is no file."""
    if horizon_path is not None:
        if str(horizon_path).endswith(".pixels.json"):
            return pack_horizon(load_backdrop(horizon_path, HORIZON), horizon_path)
        return pack_horizon(horizon_indexed(horizon_path), horizon_path)
    W, H = 256, 80
    img = np.zeros((H, W), dtype=np.uint8)
    pal_grid = np.full((10, 32), 4, dtype=np.uint8)

    for y in range(H):
        if y < 32:
            img[y, :] = 1
        elif y < 44:
            img[y, :] = 3
        elif y < 56:
            img[y, :] = 5
        else:
            img[y, :] = 7

    for y in range(28, 52):
        for x in range(184, 208):
            d = math.hypot(x - 196, y - 40)
            if d < 8.5:
                img[y, x] = 12 if d < 5.5 else 13

    clouds = [(44, 42, 22, 6), (124, 38, 26, 6)]
    for cx, cy, rx, ry in clouds:
        for y in range(max(0, cy - ry), min(H, cy + ry + 1)):
            for x in range(cx - rx, cx + rx + 1):
                u = ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2
                if u <= 1.0:
                    px = x & 255
                    img[y, px] = 8 if y < cy else (9 if y < cy + 2 else 10)

    mtn_h = np.zeros(W, dtype=np.int32)
    for x in range(W):
        th = x * 2.0 * math.pi / W
        h = 12 + 6 * math.sin(th * 2.0 + 0.4) + 4 * math.sin(th * 5.0 + 1.8) + 2 * math.cos(th * 9.0)
        mtn_h[x] = int(max(5, min(20, h)))
    for x in range(W):
        top = 64 - mtn_h[x]
        for y in range(top, 64):
            dy = y - top
            c = 13 if dy < 3 else (12 if dy < 7 else (11 if dy < 12 and ((x + y) & 3) else (10 if dy < 12 else (8 if (x & 7) < 4 else 9))))
            img[y, x] = c
            pal_grid[y // 8, x // 8] = 5

    pal_grid[8:10, :] = 6
    for x in range(W):
        th = x * 2.0 * math.pi / W
        th_h = int(9 + 4 * math.sin(th * 8.0) + 2 * math.cos(th * 16.0))
        top = 80 - th_h
        for y in range(top, 80):
            dy = y - top
            img[y, x] = 6 if dy < 2 else (4 if dy < 6 else (2 if (x & 3) else 3))

    img[0:32, :] = 1
    pal_grid[0:4, :] = 4

    raw = _tiles_4bpp(img)
    patterns = [bytes(32)]
    known = {patterns[0]: 0}
    nt = np.zeros((32, 32), dtype=np.uint16)

    for ty in range(10):
        for tx in range(32):
            off = (ty * 32 + tx) * 32
            tile = raw[off : off + 32]
            if tile not in known:
                if len(patterns) >= 127:
                    tid = int(nt[ty, max(0, tx - 1)] & 0x3FF)
                    nt[ty, tx] = tid | (int(pal_grid[ty, tx]) << 10)
                    continue
                known[tile] = len(patterns)
                patterns.append(tile)
            nt[ty, tx] = known[tile] | (int(pal_grid[ty, tx]) << 10)

    nt_bytes = np.asarray(nt, dtype="<u2").tobytes()
    skymap = nt_bytes + nt_bytes
    sky_bytes = b"".join(patterns).ljust(4096, b"\0")[:4096]
    return sky_bytes, skymap, None


def _draw_kart_32(turn=0):
    """Draw crisp 32x32 SNES rear-view racing kart (turn: 0=straight, 1=slight right, 2=hard drift, 3=spin)."""
    g = np.zeros((32, 32), dtype=np.uint8)
    # Palette indices:
    # 1=dark outline, 2=tire rubber, 3=tire highlight, 4=dark body, 5=mid body, 6=bright body,
    # 7=white stripe/glint, 8=chrome exhaust, 9=gold visor/badge, 10=helmet dark, 11=helmet mid,
    # 12=helmet bright, 13=shadow under kart, 14=orange tail lamp, 15=bright white highlight
    def rect(x0, y0, x1, y1, c):
        g[max(0, y0) : min(32, y1), max(0, x0) : min(32, x1)] = c

    shift = 0 if turn == 0 else (2 if turn == 1 else (4 if turn == 2 else 0))

    # Ground shadow oval
    rect(4, 27, 28, 30, 13)
    rect(6, 26, 26, 31, 13)

    if turn == 3:
        # Side/angled spinout view
        rect(6, 18, 26, 27, 1)
        rect(7, 19, 25, 26, 5)
        rect(8, 20, 24, 23, 6)
        rect(10, 20, 22, 22, 7)
        rect(5, 22, 10, 29, 2)
        rect(22, 22, 27, 29, 2)
        rect(6, 23, 9, 26, 3)
        rect(23, 23, 26, 26, 3)
        rect(11, 8, 21, 19, 1)
        rect(12, 9, 20, 18, 11)
        rect(13, 10, 19, 13, 12)
        rect(13, 14, 19, 16, 9)
        return g

    # Wide rear rubber tires (left & right)
    lx = 2 + (1 if turn == 2 else 0)
    rx = 24 + (1 if turn == 2 else 0)
    rect(lx, 18, lx + 6, 29, 1)
    rect(lx + 1, 19, lx + 5, 28, 2)
    rect(lx + 1, 20, lx + 4, 23, 3)
    rect(lx + 2, 24, lx + 4, 27, 3)

    rect(rx, 18, rx + 6, 29, 1)
    rect(rx + 1, 19, rx + 5, 28, 2)
    rect(rx + 1, 20, rx + 4, 23, 3)
    rect(rx + 2, 24, rx + 4, 27, 3)

    # Rear chassis & sculpted sidepods
    cx0 = 7 + (shift // 2)
    cx1 = 25 + (shift // 2)
    rect(cx0, 15, cx1, 27, 1)
    rect(cx0 + 1, 16, cx1 - 1, 26, 4)
    rect(cx0 + 2, 16, cx1 - 2, 23, 5)
    rect(cx0 + 3, 17, cx1 - 3, 21, 6)
    # Racing center white stripe
    mid = (cx0 + cx1) // 2
    rect(mid - 2, 16, mid + 2, 25, 7)
    rect(mid - 1, 17, mid + 1, 22, 15)

    # Rear spoiler wing!
    rect(5 + shift // 2, 12, 27 + shift // 2, 16, 1)
    rect(6 + shift // 2, 13, 26 + shift // 2, 15, 6)
    rect(8 + shift // 2, 13, 24 + shift // 2, 14, 7)

    # Twin chrome exhaust pipes + glowing brake/tail lights
    rect(mid - 6, 23, mid - 3, 27, 1)
    rect(mid - 5, 24, mid - 4, 26, 8)
    rect(mid + 3, 23, mid + 6, 27, 1)
    rect(mid + 4, 24, mid + 5, 26, 8)
    rect(cx0 + 1, 21, cx0 + 3, 23, 14)
    rect(cx1 - 3, 21, cx1 - 1, 23, 14)

    # Driver shoulders & gleaming racing helmet (shifts slightly into the turn!)
    hx = 11 + shift
    rect(hx - 1, 10, hx + 11, 15, 1)
    rect(hx, 11, hx + 10, 14, 5)
    rect(hx + 1, 3, hx + 9, 12, 1)
    rect(hx + 2, 4, hx + 8, 11, 11)
    rect(hx + 3, 4, hx + 7, 7, 12)
    rect(hx + 4, 5, hx + 6, 6, 15)
    # Racing stripe down back of helmet & visor peek on turns
    rect(hx + 4, 7, hx + 6, 11, 7)
    if turn >= 1:
        rect(hx + 7, 6, hx + 9, 9, 9)

    return g


def _draw_kart_16(turn=0):
    """Draw crisp 16x16 mid-distance kart."""
    g = np.zeros((16, 16), dtype=np.uint8)
    sh = 1 if turn else 0
    g[13:15, 2:14] = 13
    g[8:14, 1:4] = 2
    g[9:11, 2:3] = 3
    g[8:14, 12:15] = 2
    g[9:11, 13:14] = 3
    g[7:13, 3:13] = 1
    g[8:12, 4:12] = 5
    g[8:10, 5:11] = 6
    g[8:12, 7:9] = 7
    g[6:8, 3:13] = 6
    g[2:7, 5 + sh : 11 + sh] = 1
    g[3:6, 6 + sh : 10 + sh] = 11
    g[3:5, 7 + sh : 9 + sh] = 15
    return g


def _draw_kart_far():
    """Draw compact 10x8 distant kart centered inside a 16x16 OAM slot."""
    g = np.zeros((16, 16), dtype=np.uint8)
    g[12:14, 4:12] = 13
    g[9:13, 3:5] = 2
    g[9:13, 11:13] = 2
    g[8:12, 5:11] = 5
    g[8:10, 6:10] = 6
    g[6:9, 6:10] = 11
    g[6:7, 7:9] = 15
    return g


def _draw_tree_32():
    """32x32 lush trackside cypress / pylon / canyon spire."""
    g = np.zeros((32, 32), dtype=np.uint8)
    # Shadow + trunk
    g[28:31, 8:24] = 1
    g[21:29, 13:19] = 9
    g[21:29, 14:17] = 10
    # Layered leafy canopy
    for y in range(2, 23):
        hw = int(3 + (y - 2) * 0.55) if y < 18 else int(11 - (y - 18) * 1.4)
        hw = max(2, min(12, hw))
        x0, x1 = 16 - hw, 16 + hw
        g[y, x0:x1] = 1
        g[y, x0 + 1 : x1 - 1] = 3 if y > 14 else (5 if y > 7 else 6)
        g[y, x0 + 2 : min(x1 - 2, 16)] = 6 if y > 10 else 7
    return g


def _draw_tree_16():
    g = np.zeros((16, 16), dtype=np.uint8)
    g[14:16, 4:12] = 1
    g[10:15, 6:10] = 9
    for y in range(1, 11):
        hw = max(1, min(6, 1 + y // 2))
        g[y, 8 - hw : 8 + hw] = 3
        g[y, 8 - hw + 1 : 8 + hw - 1] = 5
        g[y, 8 - hw + 1 : 8] = 6
    return g


def _draw_flame_32():
    """32x32 bright turbo afterburner flame cone."""
    g = np.zeros((32, 32), dtype=np.uint8)
    for y in range(6, 28):
        hw = max(1, int(10 - abs(y - 16) * 0.85))
        g[y, 16 - hw : 16 + hw] = 11
        if hw > 2:
            g[y, 16 - hw + 2 : 16 + hw - 2] = 9
        if hw > 4:
            g[y, 16 - hw + 4 : 16 + hw - 4] = 7
        if hw > 6:
            g[y, 16 - hw + 6 : 16 + hw - 6] = 15
    return g


def _draw_item_box_16():
    """16x16 glowing prism '?' Item Cube."""
    g = np.zeros((16, 16), dtype=np.uint8)
    g[1:15, 1:15] = 1
    g[2:14, 2:14] = 9
    g[3:13, 3:13] = 6
    g[2:4, 2:14] = 15
    g[2:14, 2:4] = 12
    # Crisp '?' symbol in center
    q = [
        "00111100",
        "01100110",
        "00000110",
        "00011100",
        "00011000",
        "00000000",
        "00011000",
        "00011000",
    ]
    for y, row in enumerate(q):
        for x, ch in enumerate(row):
            if ch == "1":
                g[4 + y, 4 + x] = 15
    return g


def _draw_shell_16():
    """16x16 emerald/crimson racing shell projectile."""
    g = np.zeros((16, 16), dtype=np.uint8)
    for y in range(3, 14):
        for x in range(2, 14):
            d = math.hypot(x - 7.5, y - 8.5)
            if d <= 5.8:
                g[y, x] = 1
            if d <= 4.8:
                g[y, x] = 5 if y < 10 else 15
            if d <= 3.6 and y < 10:
                g[y, x] = 6
            if d <= 2.2 and y < 8 and x < 8:
                g[y, x] = 15
    g[11:13, 3:13] = 15
    return g


def _draw_nitro_16():
    """16x16 golden nitro turbo lightning/mushroom icon."""
    g = np.zeros((16, 16), dtype=np.uint8)
    bolt = [
        "0000011110000000",
        "0000123321000000",
        "0001234432100000",
        "0012344321000000",
        "0123443211111000",
        "0123444444321000",
        "0011112344321000",
        "0000012343210000",
        "0000123432100000",
        "0001234321000000",
        "0012343210000000",
        "0012332100000000",
        "0001221000000000",
        "0000110000000000",
    ]
    cm = {"0": 0, "1": 1, "2": 11, "3": 9, "4": 15}
    for y, row in enumerate(bolt):
        for x, ch in enumerate(row):
            g[1 + y, x] = cm[ch]
    return g


def _draw_dust_16():
    g = np.zeros((16, 16), dtype=np.uint8)
    for cx, cy, r in ((6, 9, 4.2), (10, 8, 3.8), (8, 6, 3.5)):
        for y in range(16):
            for x in range(16):
                d = math.hypot(x - cx, y - cy)
                if d < r:
                    g[y, x] = 15 if d < r * 0.5 else (12 if d < r * 0.8 else 9)
    return g


def _draw_star_16():
    g = np.zeros((16, 16), dtype=np.uint8)
    for y in range(2, 14):
        for x in range(2, 14):
            dx, dy = abs(x - 7.5), abs(y - 7.5)
            if dx + dy < 5.5 or (dx < 1.5 and dy < 6.5) or (dy < 1.5 and dx < 6.5):
                g[y, x] = 15 if dx + dy < 2.8 else 9
    return g


def _draw_trophy_32():
    g = np.zeros((32, 32), dtype=np.uint8)
    g[4:17, 7:25] = 1
    g[5:16, 8:24] = 9
    g[5:14, 10:15] = 15
    g[6:12, 4:8] = 9
    g[6:12, 24:28] = 9
    g[17:24, 13:19] = 1
    g[17:24, 14:18] = 9
    g[24:29, 8:24] = 1
    g[25:28, 9:23] = 11
    g[25:26, 10:22] = 15
    return g


def _stamp_minimaps(obj, tracks):
    """Draw crisp 32x32 Mode 7 track loop outlines at OBJ tiles 192, 196, 200, 204 + 4x4 blip dot at tile 164."""
    # Tile 164 (y=80..96, x=32..48): crisp 5x5 outlined glowing racer blip centered at (2, 2)
    blip = np.zeros((16, 16), dtype=np.uint8)
    blip[0:5, 1:4] = 1
    blip[1:4, 0:5] = 1
    blip[1:4, 1:4] = 6
    blip[2, 2] = 15
    obj[80:96, 32:48] = blip
    if not tracks:
        return
    for idx, trk in enumerate(tracks[:4]):
        mm = np.zeros((32, 32), dtype=np.uint8)
        samples = _catmull_rom_closed(trk["waypoints"], samples_per_seg=24)
        # First pass: dark ink outline (index 1) around 1px road spine
        pts = [(max(1, min(30, int(x) >> 5)), max(1, min(30, int(y) >> 5))) for x, y, _ in samples]
        for px, py in pts:
            mm[max(0, py - 1) : min(32, py + 2), max(0, px - 1) : min(32, px + 2)] = 1
        # Second pass: bright white road spine (index 15)
        for px, py in pts:
            mm[py, px] = 15
        # Gold start/finish tick at waypoint 0 (index 9)
        sx0, sy0 = max(1, min(30, int(trk["waypoints"][0][0]) >> 5)), max(1, min(30, int(trk["waypoints"][0][1]) >> 5))
        mm[max(0, sy0 - 1) : min(32, sy0 + 2), max(0, sx0 - 1) : min(32, sx0 + 2)] = 9
        obj[96:128, idx * 32 : (idx + 1) * 32] = mm


def build_kart_actors(tracks=None):
    """Build 128x256 4bpp OAM sheet (OBJ_SIZE16_L32) + 8 sprite palettes (CGRAM 128..255)."""
    obj = np.zeros((256, 128), dtype=np.uint8)

    # Row 0..3 (y=0..31): 32x32 Kart poses (tiles 0, 4, 8, 12)
    obj[0:32, 0:32] = _draw_kart_32(0)
    obj[0:32, 32:64] = _draw_kart_32(1)
    obj[0:32, 64:96] = _draw_kart_32(2)
    obj[0:32, 96:128] = _draw_kart_32(3)

    # Row 4..7 (y=32..63): 32x32 Props & Effects (tiles 64, 68, 72, 76)
    obj[32:64, 0:32] = _draw_tree_32()
    obj[32:64, 32:64] = _draw_flame_32()
    obj[32:64, 64:96] = _draw_trophy_32()
    obj[32:64, 96:128] = _draw_tree_32()

    # Row 8..9 (y=64..79): 16x16 Mid/Far Karts & Items (tiles 128, 130, 132, 134, 136, 138, 140, 142)
    obj[64:80, 0:16] = _draw_kart_16(0)
    obj[64:80, 16:32] = _draw_kart_16(1)
    obj[64:80, 32:48] = _draw_kart_far()
    obj[64:80, 48:64] = _draw_item_box_16()
    obj[64:80, 64:80] = _draw_shell_16()
    obj[64:80, 80:96] = _draw_nitro_16()
    obj[64:80, 96:112] = _draw_dust_16()
    obj[64:80, 112:128] = _draw_tree_16()

    # Row 10..11 (y=80..95): Extra 16x16 icons (tiles 160, 162)
    obj[80:96, 0:16] = _draw_star_16()
    obj[80:96, 16:32] = _draw_shell_16()

    def kart_pal(dark, mid, bright, hdark, hmid, hbright):
        return _pal_words([
            (0, 0, 0),
            (18, 18, 28),      # 1 outline
            (38, 42, 52),      # 2 tire rubber
            (92, 98, 114),     # 3 tire highlight
            dark,              # 4 dark body
            mid,               # 5 mid body
            bright,            # 6 bright body
            (240, 244, 252),   # 7 white stripe
            (168, 180, 198),   # 8 chrome exhaust
            (255, 208, 44),    # 9 gold visor/badge
            hdark,             # 10 helmet dark
            hmid,              # 11 helmet mid
            hbright,           # 12 helmet bright
            (24, 28, 36),      # 13 shadow
            (255, 96, 32),     # 14 tail lamps
            (255, 255, 255),   # 15 specular white
        ])

    pals = []
    # Pal 0: Player Crimson Racer
    pals.extend(kart_pal((136, 18, 28), (212, 34, 44), (252, 82, 76), (172, 24, 34), (232, 48, 52), (255, 132, 120)))
    # Pal 1: Rival 1 Cobalt Blue Racer
    pals.extend(kart_pal((22, 56, 144), (40, 108, 224), (96, 168, 255), (28, 72, 172), (56, 132, 244), (144, 208, 255)))
    # Pal 2: Rival 2 Emerald Green Racer
    pals.extend(kart_pal((20, 104, 48), (38, 168, 76), (92, 228, 124), (24, 124, 58), (56, 196, 94), (148, 248, 168)))
    # Pal 3: Rival 3 Solar Gold Racer
    pals.extend(kart_pal((160, 96, 16), (228, 160, 24), (255, 218, 76), (184, 118, 20), (244, 188, 44), (255, 240, 136)))
    # Pal 4: Turbo Flame / Drift Sparks / Nitro
    pals.extend(_pal_words([
        (0, 0, 0), (48, 18, 12), (96, 32, 16), (144, 48, 20),
        (196, 68, 24), (236, 104, 24), (255, 152, 32), (255, 216, 64),
        (255, 184, 44), (255, 228, 84), (224, 84, 24), (248, 112, 28),
        (255, 244, 164), (36, 20, 16), (255, 72, 24), (255, 255, 248),
    ]))
    # Pal 5: '?' Item Cube / Emerald Shell / Trophy
    pals.extend(_pal_words([
        (0, 0, 0), (20, 24, 44), (28, 112, 60), (44, 152, 84),
        (48, 184, 96), (56, 208, 112), (108, 244, 156), (255, 224, 72),
        (232, 180, 40), (255, 204, 48), (196, 136, 24), (240, 164, 32),
        (148, 244, 255), (28, 32, 52), (255, 84, 84), (255, 255, 255),
    ]))
    # Pal 6: Trackside Trees / Pylons / Arch
    pals.extend(_pal_words([
        (0, 0, 0), (16, 36, 24), (22, 64, 36), (32, 96, 48),
        (46, 132, 62), (66, 168, 76), (96, 204, 96), (144, 232, 124),
        (76, 48, 28), (108, 72, 42), (148, 102, 62), (196, 148, 92),
        (240, 212, 148), (20, 28, 24), (232, 56, 48), (252, 252, 255),
    ]))
    # Pal 7: Smoke / Dust / Spinout Stars
    pals.extend(_pal_words([
        (0, 0, 0), (44, 48, 60), (84, 90, 106), (112, 118, 136),
        (140, 146, 164), (168, 174, 192), (196, 202, 216), (224, 228, 240),
        (184, 168, 128), (255, 224, 84), (216, 196, 148), (236, 224, 188),
        (236, 240, 248), (48, 52, 64), (255, 164, 48), (255, 255, 255),
    ]))

    _stamp_minimaps(obj, tracks)
    return obj, pals


def _chroma_key_magenta_kt(im):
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


def _extract_kt_cell(sheet_rgba, rows, cols, r_idx, c_idx, tw, th, pad=0, align_bottom=False):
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
    keep = p_arr[:, :, 3] >= 108
    rgb = np.zeros((nh, nw, 3), dtype=np.uint8)
    if np.any(keep):
        rgb[keep] = np.clip(p_arr[keep, :3] * (255.0 / np.maximum(p_arr[keep, 3:4], 1.0)), 0, 255).astype(np.uint8)
    out = np.zeros((th, tw, 4), dtype=np.uint8)
    ox = (tw - nw) // 2
    oy = (th - pad - nh) if align_bottom else ((th - nh) // 2)
    out[oy : oy + nh, ox : ox + nw, :3] = rgb
    out[oy : oy + nh, ox : ox + nw, 3] = np.where(keep, 255, 0)
    return out


def _map_nb3_kart_to_team_indices(rgba_arr):
    """Map Dieselpunk Brass/Crimson Sky-Skiff RGBA into team-recolorable kart_pal indices (1..15)
    while preserving glowing turquoise plasma jet-exhaust (indices 11..13) and brass trim!"""
    h, w, _ = rgba_arr.shape
    out = np.zeros((h, w), dtype=np.uint8)
    r = rgba_arr[:, :, 0].astype(np.int32)
    g = rgba_arr[:, :, 1].astype(np.int32)
    b = rgba_arr[:, :, 2].astype(np.int32)
    a = rgba_arr[:, :, 3]
    lum = (r * 3 + g * 6 + b) // 10
    is_red = (r - g > 30) & (r - b > 30) & (r > 70)
    is_cyan = (b > r + 24) & (g > r + 18) & (b > 110)
    for y in range(h):
        for x in range(w):
            if a[y, x] < 128:
                continue
            if is_cyan[y, x]:
                # Glowing turquoise twin-turbine plasma exhaust!
                out[y, x] = 15 if lum[y, x] > 218 else (12 if lum[y, x] > 165 else 11)
            elif is_red[y, x]:
                # Team livery fuselage panels (recolors Crimson/Cobalt/Emerald/Gold across OAM pals 0..3!)
                if r[y, x] < 140:
                    out[y, x] = 4
                elif r[y, x] < 200:
                    out[y, x] = 5
                else:
                    out[y, x] = 6
            else:
                L = lum[y, x]
                if L < 34:
                    out[y, x] = 1   # crisp ink outline
                elif L < 72:
                    out[y, x] = 2   # dark leather / turbine grille
                elif L < 122:
                    out[y, x] = 3   # antique bronze shadow
                elif L < 178:
                    out[y, x] = 8   # brushed brass wing-fins
                elif L < 224:
                    out[y, x] = 7   # sunlit cream-brass highlight
                else:
                    out[y, x] = 15  # bright specular highlight
    return out


def _quantize_kt_group(arr_list):
    from PIL import Image
    pix = [a[a[:, :, 3] >= 128, :3] for a in arr_list if np.any(a[:, :, 3] >= 128)]
    if pix:
        strip = Image.fromarray(np.vstack(pix).reshape(1, -1, 3))
        q = strip.quantize(colors=14, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
        raw = q.getpalette()[: 14 * 3]
    else:  # every cell of the group is empty: nothing to quantize
        raw = []
    pal = [(18, 18, 28)] + [(raw[i], raw[i + 1], raw[i + 2]) for i in range(0, len(raw), 3)]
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
    return _pal_words([(0, 0, 0)] + pal), out, pal


def build_kart_actors_nb3(sprites_path, tracks=None, pylons_path=None):
    """Quantize a painted 4x2 kart sprite sheet (+ optional 2x1 pylon sheet)."""
    return pack_kart_actors(kart_sprites_indexed(sprites_path, tracks=tracks),
                            kart_pylons_indexed(pylons_path) if pylons_path is not None else None, tracks=tracks)


def _team_rgb(tracks=None):
    """The four built-in team palettes, with the brass fins and exhaust glow used for drawn karts."""
    _, pals = build_kart_actors(tracks=tracks)
    out = []
    for p_i in range(4):
        words = list(pals[p_i * 16 : p_i * 16 + 16])
        words[11] = _bgr555(36, 188, 224)
        words[12] = _bgr555(132, 248, 255)
        words[8] = _bgr555(204, 152, 68)  # brushed brass stabilizer fins
        out.append([_word_rgb(w) for w in words[1:]])
    return out


def kart_sprites_indexed(sprites_path, tracks=None):
    """High-colour step: key magenta, fit each cell and classify kart colours into team indices."""
    from PIL import Image
    sheet = _chroma_key_magenta_kt(Image.open(sprites_path))
    team = lambda r, c, size, pad=0: _map_nb3_kart_to_team_indices(
        _extract_kt_cell(sheet, 2, 4, r, c, size, size, pad=pad, align_bottom=True))
    frames = dict(kart=team(0, 0, 32), kart_left=team(0, 1, 32), kart_right=team(0, 2, 32), kart_spin=team(0, 3, 32),
                  kart_mid=team(1, 0, 16), kart_turn=team(0, 1, 16), kart_far=team(1, 1, 16, pad=2))
    cube16 = _extract_kt_cell(sheet, 2, 4, 1, 2, 16, 16, pad=0)
    emp16 = _extract_kt_cell(sheet, 2, 4, 1, 3, 16, 16, pad=0)
    _, (frames["cube"], frames["orb"]), items = _quantize_kt_group([cube16, emp16])
    t0, t1, t2, t3 = _team_rgb(tracks)
    return Indexed(frames, dict(team=t0, team1=t1, team2=t2, team3=t3, items=items))


def kart_pylons_indexed(pylons_path):
    """High-colour step for the optional 2x1 pylon sheet."""
    from PIL import Image
    psheet = _chroma_key_magenta_kt(Image.open(pylons_path))
    pyl32 = _extract_kt_cell(psheet, 1, 2, 0, 0, 32, 32, pad=0, align_bottom=True)
    pyl16 = _extract_kt_cell(psheet, 1, 2, 0, 1, 16, 16, pad=0, align_bottom=True)
    _, (p32, p16), pal = _quantize_kt_group([pyl32, pyl16])
    return Indexed(dict(pylon=p32, buoy=p16), dict(pylons=pal))


KART_SLOTS = dict(kart=(0, 0), kart_left=(0, 32), kart_right=(0, 64), kart_spin=(0, 96),
                  kart_mid=(64, 0), kart_turn=(64, 16), kart_far=(64, 32))
# The kit's turn slots all lean right and are mirrored in OAM for a left turn
# (kits/kart/kart.c): (0, 32) is the steering lean, (0, 64) the drift lean and
# (64, 16) the 16 px turning kart. A drawn sheet gives a bank-left and a
# bank-right pose, so the bank-left drawings are stored mirrored: steering
# left then shows the drawing as painted, steering right its mirror.
KART_MIRRORED = ("kart_left", "kart_turn")


def pack_kart_actors(sprites=None, pylons=None, tracks=None):
    """Pack drawn karts, items and pylons over the built-in actors. A role left out keeps its built-in
    sprite; a palette group with no role given keeps its built-in palette."""
    obj, pals = build_kart_actors(tracks=tracks)
    words = lambda rgb: [0] + _pal_words(rgb)
    if sprites is not None and sprites.present(SPRITES, "team"):
        builtin = _team_rgb(tracks)
        for name in sprites.present(SPRITES, "team"):
            y, x = KART_SLOTS[name]
            data = sprites.frames[name]
            if name in KART_MIRRORED:
                data = data[:, ::-1]
            obj[y : y + data.shape[0], x : x + data.shape[1]] = data
        for p_i, name in enumerate(("team", "team1", "team2", "team3")):
            pals[p_i * 16 : p_i * 16 + 16] = words(sprites.palettes.get(name, builtin[p_i]))
    if sprites is not None and sprites.present(SPRITES, "items"):
        if "cube" in sprites.frames:
            obj[64:80, 48:64] = sprites.frames["cube"]
        if "orb" in sprites.frames:
            obj[64:80, 64:80] = sprites.frames["orb"]
            obj[80:96, 16:32] = sprites.frames["orb"]
        pals[80:96] = words(sprites.palettes["items"])
    if pylons is not None and pylons.present(PYLONS, "pylons"):
        if "pylon" in pylons.frames:
            obj[32:64, 0:32] = pylons.frames["pylon"]
            obj[32:64, 96:128] = pylons.frames["pylon"]
        if "buoy" in pylons.frames:
            obj[64:80, 112:128] = pylons.frames["buoy"]
        pals[96:112] = words(pylons.palettes["pylons"])
    return obj, pals


def build_theme_cgram(theme_name, hud_colors16, nb3_sky_pals=None):
    """Build 128-word BG CGRAM (0..127) for one track theme, preserving HUD 0..15."""
    t = THEMES[theme_name]
    bg = [0] * 128
    bg[0:16] = list(hud_colors16)
    bg[16:24] = _pal_words(t["grass"])
    bg[24:32] = _pal_words(t["road"])
    bg[32:40] = _pal_words(t["curb"])
    bg[40:48] = _pal_words(t["boost"])
    bg[48:56] = _pal_words(t["wall"])
    bg[56:64] = _pal_words(t["apron"])
    if nb3_sky_pals and theme_name in nb3_sky_pals:
        sky_w = nb3_sky_pals[theme_name]
        bg[64:80] = sky_w
        bg[80:96] = sky_w
        bg[96:112] = sky_w
        bg[112:128] = sky_w
    else:
        sky_w = _pal_words(t["sky_pal"])
        mtn_w = _pal_words(t["mtn_pal"])
        tree_w = _pal_words(t["tree_pal"])
        mtn_w[3] = sky_w[3]
        mtn_w[5] = sky_w[5]
        mtn_w[7] = sky_w[7]
        tree_w[7] = sky_w[7]
        bg[64:80] = sky_w
        bg[80:96] = mtn_w
        bg[96:112] = tree_w
        bg[112:128] = sky_w
    return bg
