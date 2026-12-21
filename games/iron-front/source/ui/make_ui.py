#!/usr/bin/env python3
"""Draw IRON FRONT's menu sheets: art/ui_frame.pixels.json (riveted olive-drab armour
plate with weld beads, bolted corners and yellow-black hazard tape) and
art/ui_font.pixels.json (a chunky stencilled military face with a dark drop shadow).

The sheets are hand-drawn in code from a Nano Banana 3 exploration, option A
(`iron-front_ui_menu_a.png`, model gemini-nano-banana-3, 2026-12-21; provenance in
ART.md). The exploration was only looked at: no pixel of it is copied, traced or
quantized, and nothing is generated when this script or a build runs. Every pixel
is placed by the code below and the output is deterministic, so rerunning the
script rewrites the same bytes:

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

# Colour 1 is shared by every palette: the olive-drab armour plate that fills every
# panel line, box and bar. Index 2 is each palette's dark (outlines, seams, the
# letters' shadow) and index 3 its bright.
OLIVE = (88, 88, 64)
PALETTES = {
    "text": [OLIVE, (16, 14, 11), (244, 220, 140)],  # near-black, cream letters and hazard tape
    "accent": [OLIVE, (24, 22, 14), (240, 176, 32)],  # plate outlines and seams, hazard yellow
    "highlight": [OLIVE, (40, 40, 30), (200, 200, 176)],  # bright steel bolt heads
    "recess": [OLIVE, (60, 60, 44), (132, 132, 114)],  # dark seam olive, plate light: empty slots
    "backdrop": [(9, 10, 9)],  # below the title banner: hazard-tape black
}


def grid(*lines):
    return np.array([[int(c) for c in line] for line in lines], dtype=np.uint8)


def hazard(t, rows, cols=range(8), lit=3, dark=2):
    """Yellow-black stripes at 45 degrees, 4 px wide; they repeat every 8 px, so
    neighbouring tiles join."""
    for y in rows:
        for x in cols:
            t[y, x] = lit if (x + y) % 8 < 4 else dark


def rivet(t, y, x):
    """A round 4x4 rivet head with its top-left corner at (y, x): a dark rim, a bright
    glint top left and the plate's olive dome."""
    t[y:y + 4, x:x + 4] = grid("1221", "2312", "2112", "1221")


def bolt_plate():
    """A bolted corner plate: dark rim, olive plate, a square bolt head in the middle."""
    return grid("22222222",
                "21111112",
                "21222212",
                "21231212",
                "21211212",
                "21222212",
                "21111112",
                "22222222")


def shade(ink):
    """Font shading: ink in 3, a drop shadow down and to the right in 2."""
    g = np.zeros((8, 8), dtype=np.uint8)
    for dy, dx in ((0, 1), (1, 0), (1, 1)):
        g[dy:, dx:][ink[: 8 - dy, : 8 - dx]] = 2
    g[ink] = 3
    return g


def ink_of(rows):
    """7x7 '#' art in the top-left of an 8x8 cell."""
    return np.array([[c == "#" for c in row] + [False] for row in rows] + [[False] * 8])


def frame():
    # The menu box. Its sides are plate seams: a dark outline either side of an olive
    # strip with a rivet in every tile. Its top and bottom edges are the plate's lip
    # with a weld bead along the inside; its corners are bolted plates.
    plaque_side = np.ones((8, 8), dtype=np.uint8)
    plaque_side[:, 0] = plaque_side[:, 7] = 2
    rivet(plaque_side, 2, 2)
    plaque_edge = grid("22222222",
                       "11111111",
                       "12211221",  # the weld bead: a chain of beads, two to a tile
                       "23122312",
                       "21122112",
                       "12211221",
                       "11111111",
                       "22222222")
    plaque_corner = bolt_plate()

    # HUD header and PRESS START bar ends: the same riveted seam, bolted corner plates;
    # where a divider meets the header's edge, another bolted plate.
    pillar = plaque_side.copy()
    beam = plaque_side.T.copy()
    corner = bolt_plate()
    joint = bolt_plate()

    # PRESS START bar and minimal clear strip: hazard tape between two dark lines
    # (text palette: 3 is the cream-yellow tape, 2 the black).
    ribbon = np.ones((8, 8), dtype=np.uint8)
    ribbon[0, :] = ribbon[6, :] = 2
    hazard(ribbon, range(1, 6))

    # The panel '.' is a small yellow arrow cursor, shaded like the letters.
    arrow = shade(ink_of(["#......", "##.....", "###....", "####...", "###....", "##.....", "#......"]))
    bullet = np.where(arrow == 0, 1, arrow).astype(np.uint8)
    bullet = np.roll(bullet, 1, axis=1)
    bullet[:, 0] = 1

    # A dashed divider: '-' on a panel line, four on and four off, shadowed.
    dash = np.ones((8, 8), dtype=np.uint8)
    dash[3, 2:6] = 3
    dash[4, 3:7] = 2
    dash[3, 6] = 2

    frames = dict(
        corner=corner, beam=beam, pillar=pillar, joint=joint, ribbon=ribbon,
        # A big hex bolt head in bright steel, lit from the top left.
        jewel=grid("11111111",
                   "11222211",
                   "12333321",
                   "23331132",
                   "23311112",
                   "12311121",
                   "11222211",
                   "11111111"),
        dash=dash, bullet=bullet,
        plaque_corner=plaque_corner, plaque_edge=plaque_edge, plaque_side=plaque_side,
        fill=np.ones((8, 8), dtype=np.uint8),
        # Gauge cells are armour-plate segments: a dark empty slot, a lit steel plate.
        cell_empty=grid("00000000", "11111110", "12222210", "12111210",
                        "12111210", "12222210", "11111110", "00000000"),
        cell_lit=grid("00000000", "11111110", "13333210", "13111210",
                      "13111210", "12222210", "11111110", "00000000"),
        # The empty heart socket: an empty rivet hole in a dim plate.
        socket=grid("00000000", "01111110", "01222210", "02133120",
                    "02133120", "01222210", "01111110", "00000000"),
        pip_socket=grid("00000000", "00000000", "00122100", "01233210",
                        "01233210", "00122100", "00000000", "00000000"),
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
    # Flat stencil paint (3) with a drop shadow down and to the right (2). Tone 2 is
    # every palette's dark, so the shadow outlines the letters on the olive plate as
    # well as over the stage art.
    frames = {ui_art._font_role(ch): shade(ink_of(GLYPHS[ch])) for ch in ui_art.FONT_CHARS}
    return indexed_art.Indexed(frames, {"text": PALETTES["text"] + [(0, 0, 0)] * 12}, {"text"})


if __name__ == "__main__":
    for ind, layout, name in ((frame(), ui_art.FRAME, "ui_frame"), (font(), ui_art.FONT, "ui_font")):
        out = GAME / "art" / f"{name}.pixels.json"
        indexed_art.write(ind, layout, out, force=True)
        print("wrote", out.relative_to(GAME.parents[1]))
