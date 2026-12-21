#!/usr/bin/env python3
"""Draw Cobalt Dash's menu sheets: ui_frame (frosted ice glass: a chunky pale-ice rim
with a navy outline, rounded corners and short icicles, on a frosted steel-blue fill)
and ui_font (the game's thin, slanted tech capitals, now one ice-white tone over a navy
drop shadow).

The sheets are drawn by hand in this script, pixel by pixel, FROM a Nano Banana 3
exploration: `cobalt-dash_ui_menu_b.png` (model `gemini-nano-banana-3`, generated
2026-12-21T16:16:28Z from the reference image `art/title_banner_nb3.png`, direction
"Frosted ice glass with icicles hanging from the top edge", SHA-256
4834f4cde8f475db9e4861c6c22fd37cf9f63ead97bae3cba0624b9f1b052f9a; ART.md has the full
prompt). The exploration is a reference for the look, not an art input: nothing here
reads it, and no generation runs during builds.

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

FROST = (59, 102, 134)    # colour 1 of every palette: the frosted-glass fill (3b6686)
NAVY = (14, 21, 39)       # outline and letter shadow (0e1527)
ICE = (170, 202, 213)     # the pale-ice rim (aacad5)
WHITE = (232, 248, 255)   # ice highlight and letters (e8f8ff)
PALETTES = {
    # Letters are tone 3 over a tone-2 shadow, so tone 2 is dark wherever words are drawn.
    "text": [FROST, NAVY, WHITE],
    "accent": [FROST, NAVY, ICE],
    # The game's violet crystal survives only here: jewels, lit gauge cells, the phase tower.
    "highlight": [FROST, (154, 92, 240), WHITE],
    "recess": [FROST, (43, 71, 96), (117, 156, 177)],
    # The menu sits on the night navy under the banner, which doubles as the rim's outline.
    "backdrop": [(13, 21, 40)],
}


def rows(*lines):
    return np.array([[int(c) for c in line] for line in lines], dtype=np.uint8)


def frame():
    # Bars (PRESS START, clear strip, HUD bars): an ice slab edge two pixels in from the
    # cell's outer side, navy outline, a two-pixel light band, a navy inner line.
    ribbon = rows("00000000",
                  "00000000",
                  "22222222",
                  "33333333",
                  "33333333",
                  "22222222",
                  "11111111",
                  "11111111")
    beam = ribbon.copy()
    pillar = beam.T.copy()
    # Rounded slab end, matching the beam's rows on the right and the pillar's columns below.
    corner = rows("00000000",
                  "00000000",
                  "00002222",
                  "00023333",
                  "00233333",
                  "00233222",
                  "00233211",
                  "00233211")
    joint = beam.copy()
    joint[5:, 2:6] = pillar[5:, 2:6]
    # Menu box: a chunky rim along the cell's outer edge with icicles dripping inwards.
    plaque_edge = rows("22222222",
                       "33333333",
                       "33333333",
                       "33333333",
                       "23332232",
                       "11332131",
                       "11321111",
                       "11111111")
    plaque_side = rows("23332111",
                       "23332111",
                       "23332111",
                       "23332111",
                       "23332111",
                       "23332111",
                       "23332111",
                       "23332111")
    plaque_corner = rows("00022222",
                         "00233333",
                         "02333333",
                         "23333333",
                         "23332232",
                         "23332131",
                         "23332111",
                         "23332111")
    frames = dict(
        corner=corner, beam=beam, pillar=pillar, joint=joint, ribbon=ribbon,
        # An ice crystal: white lit facets, violet shade.
        jewel=rows("11111111",
                   "11131111",
                   "11332111",
                   "13332211",
                   "11322111",
                   "11121111",
                   "11111111",
                   "11111111"),
        # A frost dot, on the letters' baseline.
        bullet=rows("11111111",
                    "11111111",
                    "11111111",
                    "11111111",
                    "11331111",
                    "11332111",
                    "11122111",
                    "11111111"),
        plaque_corner=plaque_corner, plaque_edge=plaque_edge, plaque_side=plaque_side,
        fill=np.ones((8, 8), dtype=np.uint8),
        # Gauge cells: ice shards, dull frost when empty, lit white and violet when full.
        cell_empty=rows("00000000",
                        "00002000",
                        "00023200",
                        "00231200",
                        "02311200",
                        "02112000",
                        "00220000",
                        "00000000"),
        cell_lit=rows("00000000",
                      "00002000",
                      "00023200",
                      "00233200",
                      "02333200",
                      "02332000",
                      "00220000",
                      "00000000"),
        socket=rows("00000000",
                    "03300330",
                    "32233223",
                    "32222223",
                    "03222230",
                    "00322300",
                    "00033000",
                    "00000000"),
        pip_socket=rows("00000000",
                        "00003000",
                        "00032300",
                        "00322230",
                        "00032300",
                        "00003000",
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
        g[ink] = 3  # one ice-white tone
        # The navy drop shadow is tone 2, not 1: panel letters keep only tones 2 and 3
        # over the fill (colour 1 is the frosted fill itself), so tone 2 carries the shadow.
        shadow = np.zeros_like(ink)
        shadow[1:, 1:] = ink[:-1, :-1]
        g[shadow & ~ink] = 2
        frames[ui_art._font_role(ch)] = g
    pal = PALETTES["text"] + [(0, 0, 0)] * 12
    return indexed_art.Indexed(frames, {"text": pal}, {"text"})


if __name__ == "__main__":
    for ind, layout, name in ((frame(), ui_art.FRAME, "ui_frame"), (font(), ui_art.FONT, "ui_font")):
        png = indexed_art.write(ind, layout, OUT / f"{name}.pixels.json", force=True)
        print("wrote", OUT / f"{name}.pixels.json", png)
