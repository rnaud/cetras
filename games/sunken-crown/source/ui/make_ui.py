#!/usr/bin/env python3
"""Draw SUNKEN CROWN's menu sheets: art/ui_frame.pixels.json (brass pipes and porthole
frames with rounded elbows, foam-crested wave ribbons with bubbles, coral pearls and
verdigris sockets) and art/ui_font.pixels.json (a rounded nautical serif face, foam
over sea-glass, with a navy outline).

Every pixel is placed by the code below; nothing is generated or traced. The
output is deterministic, so rerunning the script rewrites the same bytes:

    python3 games/sunken-crown/source/ui/make_ui.py
"""
import math
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
GAME = HERE.parents[1]
sys.path.insert(0, str(GAME.parents[1] / "tools"))
import indexed_art  # noqa: E402
import ui_art  # noqa: E402

# Colour 1 is shared by every palette: the deep-water panel fill and the letters' outline.
ABYSS = (10, 30, 50)
PALETTES = {
    "text": [ABYSS, (112, 200, 184), (232, 252, 240)],  # sea-glass and foam
    "accent": [ABYSS, (200, 136, 48), (255, 222, 128)],  # brass and its shine
    "highlight": [ABYSS, (224, 88, 80), (255, 184, 152)],  # coral
    "recess": [ABYSS, (40, 104, 96), (96, 168, 140)],  # verdigris
    "backdrop": [(4, 26, 40)],  # below the title banner: the deep water
}


def grid(*lines):
    return np.array([[int(c) for c in line] for line in lines], dtype=np.uint8)


def band(profile):
    """A top edge whose rows, from the outside in, are `profile`."""
    return np.array([[profile[y]] * 8 for y in range(8)], dtype=np.uint8)


def elbow(profile):
    """A rounded top-left corner: `profile` bent around a quarter circle, so pipes and
    rings turn the corner smoothly instead of meeting at a mitre."""
    t = np.zeros((8, 8), dtype=np.uint8)
    for y in range(8):
        for x in range(8):
            depth = 8 - math.hypot(7.5 - y, 7.5 - x)
            if depth >= 0:
                t[y, x] = profile[min(7, int(depth))]
    return t


def bolt(t, y, x):
    """A brass bolt head: shine above, shadow below."""
    t[y, x] = 3
    t[y + 1, x] = 1


def frame():
    # HUD bars: a brass pipe (rows 1-3) with a coupling ring in every tile.
    pipe = [1, 3, 2, 2, 1, 1, 1, 1]
    beam = band(pipe)
    beam[0:5, 6] = [1, 3, 3, 3, 1]
    beam[1:4, 7] = 1
    pillar = beam.T.copy()
    joint = beam.copy()
    joint[4:, 1:5] = np.array(pipe[0:4], dtype=np.uint8)  # a pipe tee down into the divider
    joint[4, 1:5] = 2
    corner = elbow(pipe)

    # Title and results frames: a porthole ring, a brass band with bolts and a thin
    # inner brass line, rounded at the corners.
    ring = [1, 3, 2, 2, 1, 2, 1, 1]
    plaque_edge = band(ring)
    bolt(plaque_edge, 2, 3)
    plaque_side = plaque_edge.T.copy()
    plaque_corner = elbow(ring)
    bolt(plaque_corner, 4, 4)

    # PRESS START bar and the results strip: a foam-crested wave with a rising bubble
    # (text palette: 2 sea-glass, 3 foam).
    crest = [4, 3, 3, 3, 4, 5, 5, 5]  # the wave's top row at each column
    ribbon = np.ones((8, 8), dtype=np.uint8)
    for x, top in enumerate(crest):
        ribbon[: top - 1, x] = 0
        ribbon[top - 1, x] = 1
        ribbon[top, x] = 3
        ribbon[top + 1 : top + 3, x] = 2
    ribbon[0:3, 5:8] = grid("030", "303", "030")  # a rising bubble

    frames = dict(
        corner=corner, beam=beam, pillar=pillar, joint=joint, ribbon=ribbon,
        # A coral pearl.
        jewel=grid("11111111", "11122111", "11233211", "12233221",
                   "12222221", "11222211", "11122111", "11111111"),
        bullet=grid("11111111", "11111111", "11111111", "11111111",
                    "11111111", "11121111", "11232111", "11121111"),
        plaque_corner=plaque_corner, plaque_edge=plaque_edge, plaque_side=plaque_side,
        fill=np.ones((8, 8), dtype=np.uint8),
        # Gauge cells: an empty verdigris bubble, a coral pearl.
        cell_empty=grid("00000000", "00222200", "02311120", "02111120",
                        "02111120", "02111120", "00222200", "00000000"),
        cell_lit=grid("00000000", "00222200", "02332220", "02322220",
                      "02222220", "02222220", "00222200", "00000000"),
        # The empty heart socket: a verdigris porthole with four bolts.
        socket=grid("00000000", "00232200", "02111120", "03111130",
                    "02111120", "02111120", "00232200", "00000000"),
        pip_socket=grid("00000000", "00000000", "00222000", "02111200",
                        "02111200", "00222000", "00000000", "00000000"),
    )
    pal = {k: v + [(0, 0, 0)] * (15 - len(v)) for k, v in PALETTES.items()}
    return indexed_art.Indexed(frames, pal, set(pal))


# A rounded serif face, 6x7 ink: soft bowls, bracketed feet on the straight letters.
GLYPHS = {
    "A": [".####.", "##..##", "##..##", "######", "##..##", "##..##", "##..##"],
    "B": ["#####.", ".##.##", ".##.##", ".####.", ".##.##", ".##.##", "#####."],
    "C": [".####.", "##..##", "##....", "##....", "##....", "##..##", ".####."],
    "D": ["####..", ".##.#.", ".##.##", ".##.##", ".##.##", ".##.#.", "####.."],
    "E": ["######", ".##..#", ".##...", ".####.", ".##...", ".##..#", "######"],
    "F": ["######", ".##..#", ".##...", ".####.", ".##...", ".##...", "####.."],
    "G": [".####.", "##..##", "##....", "##.###", "##..##", "##..##", ".#####"],
    "H": ["##..##", "##..##", "##..##", "######", "##..##", "##..##", "##..##"],
    "I": [".####.", "..##..", "..##..", "..##..", "..##..", "..##..", ".####."],
    "J": ["..####", "...##.", "...##.", "...##.", "...##.", "##.##.", ".###.."],
    "K": ["##..##", "##.##.", "####..", "###...", "####..", "##.##.", "##..##"],
    "L": ["####..", ".##...", ".##...", ".##...", ".##...", ".##..#", "######"],
    "M": ["##..##", "######", "######", "##..##", "##..##", "##..##", "##..##"],
    "N": ["##..##", "###.##", "######", "##.###", "##..##", "##..##", "##..##"],
    "O": [".####.", "##..##", "##..##", "##..##", "##..##", "##..##", ".####."],
    "P": ["#####.", ".##.##", ".##.##", ".####.", ".##...", ".##...", "####.."],
    "Q": [".####.", "##..##", "##..##", "##..##", "##.###", ".####.", "....##"],
    "R": ["#####.", ".##.##", ".##.##", ".####.", ".##.##", ".##.##", "###.##"],
    "S": [".####.", "##..##", "##....", ".####.", "....##", "##..##", ".####."],
    "T": ["######", "#.##.#", "..##..", "..##..", "..##..", "..##..", ".####."],
    "U": ["##..##", "##..##", "##..##", "##..##", "##..##", "##..##", ".####."],
    "V": ["##..##", "##..##", "##..##", "##..##", "##..##", ".####.", "..##.."],
    "W": ["##..##", "##..##", "##..##", "##..##", "######", "######", ".#..#."],
    "X": ["##..##", "##..##", ".####.", "..##..", ".####.", "##..##", "##..##"],
    "Y": ["##..##", "##..##", "##..##", ".####.", "..##..", "..##..", ".####."],
    "Z": ["######", "#...##", "...##.", "..##..", ".##...", "##...#", "######"],
    "0": [".####.", "##..##", "##.###", "######", "###.##", "##..##", ".####."],
    "1": ["..##..", ".###..", "..##..", "..##..", "..##..", "..##..", ".####."],
    "2": [".####.", "##..##", "....##", "..###.", ".##...", "##...#", "######"],
    "3": [".####.", "##..##", "....##", "..###.", "....##", "##..##", ".####."],
    "4": ["...##.", "..###.", ".####.", "##.##.", "######", "...##.", "..####"],
    "5": ["######", "##....", "#####.", "....##", "....##", "##..##", ".####."],
    "6": [".####.", "##....", "##....", "#####.", "##..##", "##..##", ".####."],
    "7": ["######", "#...##", "...##.", "..##..", "..##..", "..##..", "..##.."],
    "8": [".####.", "##..##", "##..##", ".####.", "##..##", "##..##", ".####."],
    "9": [".####.", "##..##", "##..##", ".#####", "....##", "....##", ".####."],
    "-": ["......", "......", "......", ".####.", "......", "......", "......"],
    ".": ["......", "......", "......", "......", "......", "..##..", "..##.."],
}


def font():
    frames = {}
    for ch in ui_art.FONT_CHARS:
        ink = np.zeros((8, 8), dtype=bool)
        ink[0:7, 1:7] = [[c == "#" for c in row] for row in GLYPHS[ch]]
        g = np.zeros((8, 8), dtype=np.uint8)
        near = np.zeros((10, 10), dtype=bool)
        for dy in (0, 1, 2):
            for dx in (0, 1, 2):
                near[dy : dy + 8, dx : dx + 8] |= ink
        g[near[1:9, 1:9]] = 1  # a navy outline all round
        # Foam on the upper three rows, sea-glass below: light falling from the surface.
        g[ink] = 2
        g[0:3][ink[0:3]] = 3
        frames[ui_art._font_role(ch)] = g
    return indexed_art.Indexed(frames, {"text": PALETTES["text"] + [(0, 0, 0)] * 12}, {"text"})


if __name__ == "__main__":
    for ind, layout, name in ((frame(), ui_art.FRAME, "ui_frame"), (font(), ui_art.FONT, "ui_font")):
        out = GAME / "art" / f"{name}.pixels.json"
        indexed_art.write(ind, layout, out, force=True)
        print("wrote", out.relative_to(GAME.parents[1]))
