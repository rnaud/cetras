#!/usr/bin/env python3
"""Draw Sunstone Keep's menu sheets: ui_frame (carved sandstone tablets with a
gold inlay border, terracotta grooves and sun-disc glyphs in the corners) and
ui_font (heavy chiselled capitals cut into the stone, each with a lit lower
edge). Every pixel is placed by this script; nothing is generated.

    python3 games/sunstone-keep/source/ui/make_ui.py

writes games/sunstone-keep/art/ui_frame.pixels.json and ui_font.pixels.json
(and their previews). Rerunning it rewrites them byte for byte.
"""
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "tools"))
import art  # noqa: E402
import indexed_art  # noqa: E402
import ui_art  # noqa: E402

OUT = Path(__file__).resolve().parents[2] / "art"

SAND = (218, 176, 116)  # colour 1 of every palette: the tablet's face
PALETTES = {
    "text": [SAND, (84, 42, 22), (255, 240, 200)],
    "accent": [SAND, (156, 56, 30), (255, 210, 72)],
    "highlight": [SAND, (24, 104, 116), (120, 226, 214)],
    "recess": [SAND, (164, 116, 66), (255, 210, 72)],
    # Dark umber under the banner, so the pale tablet stands out like a stele.
    "backdrop": [(46, 26, 18)],
}


def rows(*lines):
    return np.array([[int(c) for c in line] for line in lines], dtype=np.uint8)


def frame():
    # Tablet rim, outside in: terracotta edge, gold inlay, sand, carved groove, sand.
    plaque_edge = rows("22222222",
                       "33333333",
                       "11111111",
                       "21221221",
                       "11111111",
                       "11111111",
                       "11111111",
                       "11111111")
    plaque_side = plaque_edge.T.copy()
    # Corner: a cut-off stone corner holding a small gold sun disc.
    plaque_corner = rows("00222222",
                         "02333333",
                         "23311111",
                         "23132321",
                         "23133311",
                         "23123211",
                         "23111111",
                         "23211111")
    # HUD bars: the same stone, thinner rim.
    beam = rows("22222222",
                "33333333",
                "11111111",
                "22222222",
                "11111111",
                "11111111",
                "11111111",
                "11111111")
    pillar = beam.T.copy()
    corner = rows("00222222",
                  "02333333",
                  "23311111",
                  "23122222",
                  "23121111",
                  "23121111",
                  "23121111",
                  "23121111")
    joint = beam.copy()
    joint[3:, 3] = 2
    joint[2, 2:5] = (3, 3, 3)
    frames = dict(
        corner=corner, beam=beam, pillar=pillar, joint=joint,
        # Frieze for the PRESS START bar: carved step pyramids in a band of stone.
        ribbon=rows("22222222",
                    "33333333",
                    "11112111",
                    "11123211",
                    "11233321",
                    "12333332",
                    "22222222",
                    "11111111"),
        # Sun glyph: a gold disc with four rays.
        jewel=rows("11131111",
                   "11111111",
                   "31232131",
                   "11333111",
                   "11232111",
                   "11111111",
                   "11131111",
                   "11111111"),
        bullet=rows("11111111",
                    "11111111",
                    "11121111",
                    "11232111",
                    "11121111",
                    "11111111",
                    "11111111",
                    "11111111"),
        plaque_corner=plaque_corner, plaque_edge=plaque_edge, plaque_side=plaque_side,
        fill=np.ones((8, 8), dtype=np.uint8),
        # Gauge cells: carved slots, filled with turquoise when lit.
        cell_empty=rows("00000000",
                        "02222220",
                        "02111130",
                        "02111130",
                        "02111130",
                        "02111130",
                        "03333330",
                        "00000000"),
        cell_lit=rows("00000000",
                      "02222220",
                      "02333320",
                      "02332320",
                      "02323320",
                      "02333320",
                      "02222220",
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
                        "00222000",
                        "02111200",
                        "02111300",
                        "02113300",
                        "00333000",
                        "00000000",
                        "00000000"),
    )
    pal = {k: v + [(0, 0, 0)] * (15 - len(v)) for k, v in PALETTES.items()}
    return indexed_art.Indexed(frames, pal, set(pal))


# Letters the chisel cuts differently from the 5 x 7 base.
OWN = {
    "C": (".####", "#....", "#....", "#....", "#....", "#....", ".####"),
    "G": (".####", "#....", "#....", "#..##", "#...#", "#...#", ".####"),
    "M": ("#...#", "##.##", "#.#.#", "#...#", "#...#", "#...#", "#...#"),
    "W": ("#...#", "#...#", "#...#", "#...#", "#.#.#", "##.##", "#...#"),
}


def base(ch):
    if ch in OWN:
        return np.array([[c == "#" for c in r] for r in OWN[ch]])
    bits = bytes.fromhex(art.FONT[ch])
    return np.array([[bool(r & (16 >> i)) for i in range(5)] for r in bits])


def font():
    frames = {}
    for ch in ui_art.FONT_CHARS:
        g5 = base(ch)
        ink = np.zeros((8, 8), dtype=bool)
        for y in range(7):
            for x in range(5):
                if g5[y, x]:
                    # Heavy verticals, hairline horizontals: each pixel cut two wide.
                    ink[y, x] = ink[y, x + 1] = True
        if ch.isalpha():
            # Chisel cuts: a stem that ends on the cap line is sliced off at its top-left,
            # one that ends on the baseline at its bottom-right, so the stems taper like
            # letters struck with a flat chisel.
            for x in range(0, 5):
                lone = lambda y: (ink[y, x] and ink[y, x + 1] and not (x > 0 and ink[y, x - 1])
                                  and not (x < 5 and ink[y, x + 2]))
                if lone(0) and ink[1, x] and ink[1, x + 1]:
                    ink[0, x] = False
                if lone(6) and ink[5, x] and ink[5, x + 1]:
                    ink[6, x + 1] = False
        g = np.zeros((8, 8), dtype=np.uint8)
        g[ink] = 2  # the cut, in shadow
        lit = np.zeros_like(ink)
        lit[1:, 1:] = ink[:-1, :-1]
        g[lit & ~ink] = 3  # sunlight on the cut's lower-right wall
        frames[ui_art._font_role(ch)] = g
    pal = PALETTES["text"] + [(0, 0, 0)] * 12
    return indexed_art.Indexed(frames, {"text": pal}, {"text"})


if __name__ == "__main__":
    for ind, layout, name in ((frame(), ui_art.FRAME, "ui_frame"), (font(), ui_art.FONT, "ui_font")):
        png = indexed_art.write(ind, layout, OUT / f"{name}.pixels.json", force=True)
        print("wrote", OUT / f"{name}.pixels.json", png)
