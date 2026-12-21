#!/usr/bin/env python3
"""Draw SUNKEN CROWN's menu sheets: art/ui_frame.pixels.json (a riveted brass pipe with
rounded, collared elbows for every bar and box edge, round brass portholes with teal
glass for the jewel and gauge cells, unlit portholes for the sockets) and
art/ui_font.pixels.json (a rounded nautical serif face, solid cream or gold with a brass
drop shadow and a navy outline).

The sheets are drawn by hand in code from a Nano Banana 3 exploration,
sunken-crown_ui_menu_a.png (model gemini-nano-banana-3, 2026-12-21; provenance and
prompt in ../../ART.md). The exploration is a reference to redraw from, not an input:
it is not read here, nothing is generated or traced, and every pixel is placed by the
code below. The output is deterministic, so rerunning the script rewrites the same bytes:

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

# Colour 1 is shared by every palette: the navy-teal panel fill (and the letters' outline).
# The colours are sampled from the exploration (see ART.md).
FILL = (27, 50, 68)  # #1b3244
BRASS_MID = (155, 117, 57)  # #9b7539
PALETTES = {
    "text": [FILL, BRASS_MID, (240, 234, 216)],  # brass, cream lettering and pipe shine
    "accent": [FILL, BRASS_MID, (240, 192, 80)],  # brass pipe and gold (START line, prompt)
    "highlight": [FILL, (202, 164, 90), (88, 200, 192)],  # porthole: bright brass ring, teal glass
    "recess": [FILL, (110, 84, 46), (40, 92, 108)],  # dark brass ring, unlit glass
    "backdrop": [(15, 32, 48)],  # #0f2030 below the title banner
}

# A brass pipe seen across its width, from the outside in: two transparent rows, the
# bright top highlight line, three rows of brass body, then the dark fill below it.
PIPE = [0, 0, 3, 2, 2, 2, 1, 1]


def grid(*lines):
    return np.array([[int(c) for c in line] for line in lines], dtype=np.uint8)


def band(profile):
    """A top edge whose rows, from the outside in, are `profile`."""
    return np.array([[profile[y]] * 8 for y in range(8)], dtype=np.uint8)


def elbow(profile):
    """A rounded top-left corner: `profile` bent around a quarter circle, so the pipe
    turns the corner as a smooth 90-degree elbow instead of meeting at a mitre."""
    t = np.zeros((8, 8), dtype=np.uint8)
    for y in range(8):
        for x in range(8):
            depth = 8 - math.hypot(7.5 - y, 7.5 - x)
            if depth >= 0:
                t[y, x] = profile[min(7, int(depth))]
    return t


def flange(t):
    """A collar ring across the elbow's bend: a bright band on the diagonal, standing
    one pixel proud of the pipe on the outside, with its shaded edge beside it."""
    t = t.copy()
    for k in (3, 4, 5, 6):
        t[k, k] = 3
    for k in (3, 4, 5):
        t[k + 1, k] = 2
    return t


def rivet(t, y, x):
    """A small bright rivet head in the middle of the pipe's brass body."""
    t[y, x : x + 2] = 3


def frame():
    # Every bar and box edge is the same brass pipe, so the HUD bars, the menu box and
    # the PRESS START bar join one another; corners are rounded elbows with a collar.
    pipe = band(PIPE)
    corner = flange(elbow(PIPE))

    # HUD bars: the pipe with a rivet in every tile.
    beam = pipe.copy()
    rivet(beam, 4, 5)
    pillar = beam.T.copy()
    pillar[:, 0:2] = 1  # a divider inside a bar sits on the fill, not on a see-through slit
    joint = beam.copy()  # a pipe tee down into the divider below
    joint[6:8, 2:6] = np.array(PIPE[2:6], dtype=np.uint8)
    joint[5, 2] = 3  # the tee's highlight runs up into the pipe

    # The menu box: the same pipe with a rivet, elbows with a collar at the corners.
    plaque_edge = pipe.copy()
    rivet(plaque_edge, 4, 3)
    plaque_side = plaque_edge.T.copy()
    plaque_corner = corner.copy()

    # PRESS START bar and the results strip (text palette: 2 brass, 3 cream shine): the
    # plain pipe.
    ribbon = pipe.copy()

    frames = dict(
        corner=corner, beam=beam, pillar=pillar, joint=joint, ribbon=ribbon,
        # A round brass porthole with teal glass.
        jewel=grid("11222211", "12211221", "22133122", "21333312",
                   "21333312", "22133122", "12211221", "11222211"),
        # '.' on a panel line: a round brass rivet sitting on the baseline.
        bullet=grid("11111111", "11111111", "11111111", "11111111",
                    "11133111", "11132111", "11122111", "11111111"),
        plaque_corner=plaque_corner, plaque_edge=plaque_edge, plaque_side=plaque_side,
        fill=np.ones((8, 8), dtype=np.uint8),
        # Gauge cells: small portholes, unlit and lit, on the bar's fill.
        cell_empty=grid("11111111", "11222211", "12333321", "12333321",
                        "12333321", "12333321", "11222211", "11111111"),
        cell_lit=grid("11111111", "11222211", "12333321", "12333321",
                      "12333321", "12333321", "11222211", "11111111"),
        # The empty heart socket: an unlit porthole.
        socket=grid("00000000", "00222200", "02333320", "02333320",
                    "02333320", "02333320", "00222200", "00000000"),
        pip_socket=grid("00000000", "00000000", "00222000", "02333200",
                        "02333200", "00222000", "00000000", "00000000"),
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
        # Solid letters in tone 3 (cream, or gold on the START line) with a brass drop
        # shadow one pixel down and right.
        shadow = np.zeros((8, 8), dtype=bool)
        shadow[1:, 1:] = ink[:-1, :-1]
        g[shadow & ~ink] = 2
        g[ink] = 3
        frames[ui_art._font_role(ch)] = g
    return indexed_art.Indexed(frames, {"text": PALETTES["text"] + [(0, 0, 0)] * 12}, {"text"})


if __name__ == "__main__":
    for ind, layout, name in ((frame(), ui_art.FRAME, "ui_frame"), (font(), ui_art.FONT, "ui_font")):
        out = GAME / "art" / f"{name}.pixels.json"
        indexed_art.write(ind, layout, out, force=True)
        print("wrote", out.relative_to(GAME.parents[1]))
