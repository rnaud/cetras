#!/usr/bin/env python3
"""Draw IRON FRONT's menu sheets: art/ui_frame.pixels.json (olive steel plates with
rivets and yellow-black hazard stripes) and art/ui_font.pixels.json (a chunky
stencilled military face with a drop shadow).

Every pixel is placed by the code below; nothing is generated or traced. The
output is deterministic, so rerunning the script rewrites the same bytes:

    python3 games/iron-front/source/ui/make_ui.py
"""
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
GAME = HERE.parents[1]
sys.path.insert(0, str(GAME.parents[1] / "tools"))
import indexed_art  # noqa: E402
import ui_art  # noqa: E402

# Colour 1 is shared by every palette: the plates' gunmetal and the letters' shadow.
GUNMETAL = (34, 38, 32)
PALETTES = {
    "text": [GUNMETAL, (232, 184, 32), (236, 232, 208)],  # hazard yellow (stripes), bone letters
    "accent": [GUNMETAL, (100, 112, 56), (250, 210, 64)],  # olive steel, stencil yellow
    "highlight": [GUNMETAL, (176, 52, 28), (255, 132, 72)],  # signal red lamps and grades
    "recess": [GUNMETAL, (70, 78, 58), (124, 132, 104)],  # empty sockets and gauge slots
    "backdrop": [(8, 8, 8)],  # below the title banner: the shadow under the bridge
}


def grid(*lines):
    return np.array([[int(c) for c in line] for line in lines], dtype=np.uint8)


def rivet(t, y, x):
    """A screw head centred on (y, x): a bright glint in a dark ring."""
    t[y, x] = 3
    t[y - 1, x] = t[y + 1, x] = t[y, x - 1] = t[y, x + 1] = 1


def hazard(t, rows, phase=0):
    """Yellow-black diagonal stripes, 4 px wide, over `rows` (they repeat every 8 px)."""
    for y in rows:
        for x in range(8):
            t[y, x] = 3 if (x + y + phase) % 8 < 4 else 1


def from_profile(profile):
    """Edge (top), side (left) and corner (top-left) tiles whose rows, from the outside
    in, are `profile`."""
    edge = np.array([[profile[y]] * 8 for y in range(8)], dtype=np.uint8)
    corner = np.array([[profile[min(y, x)] for x in range(8)] for y in range(8)], dtype=np.uint8)
    return edge, corner


def chamfer(t):
    """Cut the outer corner at 45 degrees and outline the cut."""
    for y in range(8):
        for x in range(8):
            if x + y < 3:
                t[y, x] = 0
            elif x + y == 3:
                t[y, x] = 1


def frame():
    # Title plate: a thick olive steel band with a screw in every tile and a painted
    # yellow pinstripe on its inner edge.
    plate = [1, 2, 2, 2, 2, 2, 3, 1]
    plaque_edge, plaque_corner = from_profile(plate)
    rivet(plaque_edge, 3, 4)
    plaque_side = plaque_edge.T.copy()
    chamfer(plaque_corner)
    rivet(plaque_corner, 3, 3)

    # HUD bars and the debrief header: hazard tape between two olive lips.
    tape = [1, 2, 3, 3, 3, 3, 2, 1]
    beam, corner = from_profile(tape)
    hazard(beam, (2, 3, 4, 5))
    pillar = beam.T.copy()
    joint = beam.copy()
    joint[6:, 0:6] = np.array(tape[0:6], dtype=np.uint8)  # the divider runs down from the tape
    corner = np.full((8, 8), 2, dtype=np.uint8)  # a bolted olive corner block
    corner[0, :] = corner[:, 0] = corner[7, :] = corner[:, 7] = 1
    chamfer(corner)
    rivet(corner, 3, 3)

    # PRESS START bar: yellow-black hazard tape on a steel lip (text palette, 2 = yellow).
    ribbon = np.ones((8, 8), dtype=np.uint8)
    ribbon[0, :] = 0
    ribbon[1, :] = 3
    for y in (2, 3, 4, 5):
        for x in range(8):
            ribbon[y, x] = 2 if (x + y) % 8 < 4 else 1

    frames = dict(
        corner=corner, beam=beam, pillar=pillar, joint=joint, ribbon=ribbon,
        # A red warning lamp in a steel bezel.
        jewel=grid("11111111", "11122111", "11233211", "12233221",
                   "12222221", "11222211", "11122111", "11111111"),
        bullet=grid("11111111", "11111111", "11111111", "11111111",
                    "11111111", "11133111", "11133111", "11111111"),
        plaque_corner=plaque_corner, plaque_edge=plaque_edge, plaque_side=plaque_side,
        fill=np.ones((8, 8), dtype=np.uint8),
        # Gauge cells are rifle rounds: a dim empty round, a red live one.
        cell_empty=grid("00011000", "00122100", "00122100", "00122100",
                        "00122100", "00122100", "00111100", "00000000"),
        cell_lit=grid("00033000", "00333300", "00322200", "00322200",
                      "00322200", "00322200", "01111110", "00000000"),
        # The empty heart socket: a dim octagonal dog-tag plate.
        socket=grid("00000000", "00222200", "02311320", "02111120",
                    "02111120", "02311320", "00222200", "00000000"),
        pip_socket=grid("00000000", "00000000", "00222200", "02111120",
                        "02111120", "00222200", "00000000", "00000000"),
    )
    pal = {k: v + [(0, 0, 0)] * (15 - len(v)) for k, v in PALETTES.items()}
    return indexed_art.Indexed(frames, pal, set(pal))


# A chunky stencil face, 7x7 ink. The breaks in the bars are the stencil's bridges.
GLYPHS = {
    "A": [".##.##.", "##...##", "##...##", "###.###", "##...##", "##...##", "##...##"],
    "B": ["##.###.", "##...##", "##...##", "##.###.", "##...##", "##...##", "##.###."],
    "C": [".##.##.", "##...##", "##.....", "##.....", "##.....", "##...##", ".##.##."],
    "D": ["##.###.", "##...##", "##...##", "##...##", "##...##", "##...##", "##.###."],
    "E": ["##.####", "##.....", "##.....", "##.###.", "##.....", "##.....", "##.####"],
    "F": ["##.####", "##.....", "##.....", "##.###.", "##.....", "##.....", "##....."],
    "G": [".##.##.", "##...##", "##.....", "##..###", "##...##", "##...##", ".##.###"],
    "H": ["##...##", "##...##", "##...##", "###.###", "##...##", "##...##", "##...##"],
    "I": [".#####.", "..###..", "..###..", "..###..", "..###..", "..###..", ".#####."],
    "J": ["....###", ".....##", ".....##", ".....##", ".....##", "##...##", ".##.##."],
    "K": ["##...##", "##..##.", "##.##..", "##.##..", "##..##.", "##..##.", "##...##"],
    "L": ["##.....", "##.....", "##.....", "##.....", "##.....", "##.....", "##.####"],
    "M": ["##...##", "###.###", "##.#.##", "##.#.##", "##...##", "##...##", "##...##"],
    "N": ["##...##", "###..##", "##.#.##", "##.#.##", "##..###", "##...##", "##...##"],
    "O": [".##.##.", "##...##", "##...##", "##...##", "##...##", "##...##", ".##.##."],
    "P": ["##.###.", "##...##", "##...##", "##.###.", "##.....", "##.....", "##....."],
    "Q": [".##.##.", "##...##", "##...##", "##...##", "##.#.##", "##..##.", ".##.###"],
    "R": ["##.###.", "##...##", "##...##", "##.###.", "##..##.", "##...##", "##...##"],
    "S": [".##.###", "##.....", "##.....", ".#####.", ".....##", ".....##", "###.##."],
    "T": ["#######", "..###..", "..###..", "..###..", "..###..", "..###..", "..###.."],
    "U": ["##...##", "##...##", "##...##", "##...##", "##...##", "##...##", ".##.##."],
    "V": ["##...##", "##...##", "##...##", "##...##", ".##.##.", ".##.##.", "..###.."],
    "W": ["##...##", "##...##", "##...##", "##.#.##", "##.#.##", "###.###", "##...##"],
    "X": ["##...##", "##...##", ".##.##.", "..###..", ".##.##.", "##...##", "##...##"],
    "Y": ["##...##", "##...##", ".##.##.", "..###..", "..###..", "..###..", "..###.."],
    "Z": ["#######", "....###", "...###.", "..###..", ".###...", "###....", "#######"],
    "0": [".##.##.", "##..###", "##..###", "##.#.##", "###..##", "###..##", ".##.##."],
    "1": ["..###..", ".####..", "..###..", "..###..", "..###..", "..###..", ".#####."],
    "2": [".##.##.", "##...##", ".....##", "...###.", ".###...", "##.....", "##.####"],
    "3": ["###.##.", ".....##", ".....##", "..####.", ".....##", ".....##", "###.##."],
    "4": ["...###.", "..####.", ".##.##.", "##..##.", "###.###", "....##.", "....##."],
    "5": ["##.####", "##.....", "##.###.", ".....##", ".....##", "##...##", ".##.##."],
    "6": [".##.##.", "##.....", "##.....", "##.###.", "##...##", "##...##", ".##.##."],
    "7": ["###.###", ".....##", "....##.", "...##..", "..##...", "..##...", "..##..."],
    "8": [".##.##.", "##...##", "##...##", ".##.##.", "##...##", "##...##", ".##.##."],
    "9": [".##.##.", "##...##", "##...##", ".###.##", ".....##", ".....##", ".##.##."],
    "-": [".......", ".......", ".......", ".#####.", ".#####.", ".......", "......."],
    ".": [".......", ".......", ".......", ".......", ".......", "..##...", "..##..."],
}


def font():
    frames = {}
    for ch in ui_art.FONT_CHARS:
        ink = np.array([[c == "#" for c in row] + [False] for row in GLYPHS[ch]] + [[False] * 8])
        g = np.zeros((8, 8), dtype=np.uint8)
        # Drop shadow down and to the right: it spaces the letters and lifts them off
        # the stage art; panel lines leave it out and show the plate instead.
        for dy, dx in ((0, 1), (1, 0), (1, 1)):
            g[dy:, dx:][ink[: 8 - dy, : 8 - dx]] = 1
        g[ink] = 3  # flat stencil paint
        frames[ui_art._font_role(ch)] = g
    return indexed_art.Indexed(frames, {"text": PALETTES["text"] + [(0, 0, 0)] * 12}, {"text"})


if __name__ == "__main__":
    for ind, layout, name in ((frame(), ui_art.FRAME, "ui_frame"), (font(), ui_art.FONT, "ui_font")):
        out = GAME / "art" / f"{name}.pixels.json"
        indexed_art.write(ind, layout, out, force=True)
        print("wrote", out.relative_to(GAME.parents[1]))
