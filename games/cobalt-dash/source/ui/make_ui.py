#!/usr/bin/env python3
"""Draw Cobalt Dash's menu sheets: ui_frame (cut-crystal edges, sharp chamfered
corners, cyan and violet glow on deep indigo) and ui_font (a thin, slanted tech
face with square bowls and a drop shadow). Every pixel is placed by this script;
nothing is generated.

    python3 games/cobalt-dash/source/ui/make_ui.py

writes games/cobalt-dash/art/ui_frame.pixels.json and ui_font.pixels.json
(and their previews). Rerunning it rewrites them byte for byte.
"""
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "tools"))
import indexed_art  # noqa: E402
import ui_art  # noqa: E402

OUT = Path(__file__).resolve().parents[2] / "art"

INK = (10, 10, 38)  # colour 1 of every palette: strip fill and letter shadow
PALETTES = {
    "text": [INK, (112, 156, 236), (232, 250, 255)],
    "accent": [INK, (150, 92, 240), (120, 236, 255)],
    "highlight": [INK, (236, 96, 210), (255, 206, 250)],
    "recess": [INK, (46, 42, 104), (255, 204, 92)],
    # The title menu floats on the cavern's own deep teal under the banner.
    "backdrop": [(16, 30, 50)],
}


def rows(*lines):
    return np.array([[int(c) for c in line] for line in lines], dtype=np.uint8)


def frame():
    # Strip and bar edges: a row of crystal prisms, lit face (3) left, shade face (2) right.
    ribbon = rows("00000000",
                  "00003000",
                  "00033200",
                  "00333220",
                  "22222222",
                  "11111111",
                  "11111111",
                  "11111111")
    beam = rows("00000000",
                "33333333",
                "22222222",
                "11111111",
                "11111111",
                "11111111",
                "11111111",
                "11111111")
    pillar = beam.T.copy()
    # Sharp 45-degree cut corner.
    corner = rows("00000000",
                  "00003333",
                  "00032222",
                  "00321111",
                  "03211111",
                  "03211111",
                  "03211111",
                  "03211111")
    joint = beam.copy()
    joint[2:, 1], joint[2:, 2] = 3, 2
    # Menu box: a heavier faceted rim, outside in: glow, bright edge, facet, indigo.
    plaque_edge = rows("00000000",
                       "22222222",
                       "33333333",
                       "22122212",
                       "11111111",
                       "11111111",
                       "11111111",
                       "11111111")
    plaque_side = plaque_edge.T.copy()
    plaque_corner = rows("00000022",
                         "00000233",
                         "00002332",
                         "00023221",
                         "00232111",
                         "02321111",
                         "23211111",
                         "23111111")
    frames = dict(
        corner=corner, beam=beam, pillar=pillar, joint=joint, ribbon=ribbon,
        # A cut gem: lit upper-left facets, shaded lower-right.
        jewel=rows("11111111",
                   "11131111",
                   "11333111",
                   "13332211",
                   "11322111",
                   "11121111",
                   "11111111",
                   "11111111"),
        bullet=rows("11111111",
                    "11111111",
                    "11131111",
                    "11322111",
                    "11121111",
                    "11111111",
                    "11111111",
                    "11111111"),
        plaque_corner=plaque_corner, plaque_edge=plaque_edge, plaque_side=plaque_side,
        fill=np.ones((8, 8), dtype=np.uint8),
        # Gauge cells: slanted energy shards.
        cell_empty=rows("00000000",
                        "00022220",
                        "00211120",
                        "00211200",
                        "02111200",
                        "02112000",
                        "02222000",
                        "00000000"),
        cell_lit=rows("00000000",
                      "00022220",
                      "00233320",
                      "00233200",
                      "02333200",
                      "02332000",
                      "02222000",
                      "00000000"),
        socket=rows("00000000",
                    "02200220",
                    "21122112",
                    "21111112",
                    "02111120",
                    "00211200",
                    "00022000",
                    "00000000"),
        pip_socket=rows("00000000",
                        "00002000",
                        "00021200",
                        "00211120",
                        "00021200",
                        "00002000",
                        "00000000",
                        "00000000"),
    )
    pal = {k: v + [(0, 0, 0)] * (15 - len(v)) for k, v in PALETTES.items()}
    return indexed_art.Indexed(frames, pal, set(pal))


# Square tech letters, 5 x 7, the top-left corner cut and the bottom-right squared.
GLYPHS = {
    "A": (".####", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"),
    "B": ("####.", "#...#", "#...#", "####.", "#...#", "#...#", "####."),
    "C": (".####", "#....", "#....", "#....", "#....", "#....", "#####"),
    "D": ("####.", "#...#", "#...#", "#...#", "#...#", "#...#", "####."),
    "E": (".####", "#....", "#....", "####.", "#....", "#....", "#####"),
    "F": (".####", "#....", "#....", "####.", "#....", "#....", "#...."),
    "G": (".####", "#....", "#....", "#..##", "#...#", "#...#", "#####"),
    "H": ("#...#", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"),
    "I": ("#####", "..#..", "..#..", "..#..", "..#..", "..#..", "#####"),
    "J": ("....#", "....#", "....#", "....#", "....#", "#...#", "####."),
    "K": ("#...#", "#..#.", "#.#..", "##...", "#.#..", "#..#.", "#...#"),
    "L": ("#....", "#....", "#....", "#....", "#....", "#....", "#####"),
    "M": ("##.##", "#.#.#", "#.#.#", "#...#", "#...#", "#...#", "#...#"),
    "N": ("#...#", "##..#", "#.#.#", "#..##", "#...#", "#...#", "#...#"),
    "O": (".####", "#...#", "#...#", "#...#", "#...#", "#...#", "####."),
    "P": ("####.", "#...#", "#...#", "####.", "#....", "#....", "#...."),
    "Q": (".####", "#...#", "#...#", "#...#", "#.#.#", "#..#.", "###.#"),
    "R": ("####.", "#...#", "#...#", "####.", "#..#.", "#...#", "#...#"),
    "S": (".####", "#....", "#....", ".###.", "....#", "....#", "####."),
    "T": ("#####", "..#..", "..#..", "..#..", "..#..", "..#..", "..#.."),
    "U": ("#...#", "#...#", "#...#", "#...#", "#...#", "#...#", "####."),
    "V": ("#...#", "#...#", "#...#", "#...#", "#..#.", "#.#..", "##..."),
    "W": ("#...#", "#...#", "#...#", "#.#.#", "#.#.#", "#.#.#", ".#.#."),
    "X": ("#...#", "#...#", ".#.#.", "..#..", ".#.#.", "#...#", "#...#"),
    "Y": ("#...#", "#...#", "#...#", ".####", "....#", "....#", "####."),
    "Z": ("#####", "....#", "...#.", "..#..", ".#...", "#....", "#####"),
    "0": (".####", "#..##", "#.#.#", "##..#", "#...#", "#...#", "####."),
    "1": ("..#..", ".##..", "..#..", "..#..", "..#..", "..#..", ".###."),
    "2": ("####.", "....#", "....#", ".###.", "#....", "#....", "#####"),
    "3": ("####.", "....#", "....#", ".###.", "....#", "....#", "####."),
    "4": ("#...#", "#...#", "#...#", "#####", "....#", "....#", "....#"),
    "5": ("#####", "#....", "#....", "####.", "....#", "....#", "####."),
    "6": (".####", "#....", "#....", "####.", "#...#", "#...#", "####."),
    "7": ("#####", "....#", "....#", "...#.", "..#..", "..#..", "..#.."),
    "8": (".###.", "#...#", "#...#", ".###.", "#...#", "#...#", ".###."),
    "9": (".####", "#...#", "#...#", ".####", "....#", "....#", "####."),
    "-": (".....", ".....", ".....", ".####", ".....", ".....", "....."),
    ".": (".....", ".....", ".....", ".....", ".....", ".....", ".#..."),
}
SLANT = (2, 2, 1, 1, 1, 0, 0)  # rightward shift of each row: the letters lean into the dash


def font():
    frames = {}
    for ch in ui_art.FONT_CHARS:
        ink = np.zeros((8, 8), dtype=bool)
        for y, line in enumerate(GLYPHS[ch]):
            for x, c in enumerate(line):
                if c == "#":
                    ink[y, x + SLANT[y]] = True
        g = np.zeros((8, 8), dtype=np.uint8)
        g[ink] = 2
        g[0:4][ink[0:4]] = 3  # ice-white cap half over a glowing foot
        shadow = np.zeros_like(ink)
        shadow[1:, 1:] = ink[:-1, :-1]
        g[shadow & ~ink] = 1
        frames[ui_art._font_role(ch)] = g
    pal = PALETTES["text"] + [(0, 0, 0)] * 12
    return indexed_art.Indexed(frames, {"text": pal}, {"text"})


if __name__ == "__main__":
    for ind, layout, name in ((frame(), ui_art.FRAME, "ui_frame"), (font(), ui_art.FONT, "ui_font")):
        png = indexed_art.write(ind, layout, OUT / f"{name}.pixels.json", force=True)
        print("wrote", OUT / f"{name}.pixels.json", png)
