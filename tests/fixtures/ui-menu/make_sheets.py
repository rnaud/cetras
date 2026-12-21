#!/usr/bin/env python3
"""Draw the example menu sheets in this folder: ui_frame (a rounded double-line
neon frame) and ui_font (bold outlined letters). They are exact .pixels.json
sheets, so this script is only how they were made; edit the sheets by hand
or rerun it after changing the drawing below.

    python3 tests/fixtures/ui-menu/make_sheets.py
"""
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools"))
import art  # noqa: E402
import indexed_art  # noqa: E402
import ui_art  # noqa: E402

HERE = Path(__file__).resolve().parent
PLUM = (40, 16, 64)  # colour 1 of every palette: the panel fill and the letters' outline
PALETTES = {
    "text": [PLUM, (150, 130, 210), (248, 240, 255)],
    "accent": [PLUM, (220, 60, 160), (255, 190, 230)],
    "highlight": [PLUM, (40, 180, 190), (180, 255, 240)],
    "recess": [PLUM, (90, 60, 120), (255, 210, 80)],
}


def framed(profile, round_=True):
    """Edge, side and top-left corner tiles for a border whose rows, from the outside in,
    are `profile` (8 indices)."""
    edge = np.array([[profile[y]] * 8 for y in range(8)], dtype=np.uint8)
    side = edge.T.copy()
    corner = np.array([[profile[min(y, x)] for x in range(8)] for y in range(8)], dtype=np.uint8)
    if round_:
        for y in range(8):
            for x in range(8):
                if x + y < 2:
                    corner[y, x] = 0
                elif x + y == 2 and profile[0] == 1:
                    corner[y, x] = profile[1]
    return edge, side, corner


def rows(*lines):
    return np.array([[int(c) for c in line] for line in lines], dtype=np.uint8)


def frame():
    beam, pillar, corner = framed([1, 3, 2, 1, 1, 1, 1, 1])
    plaque_edge, plaque_side, plaque_corner = framed([1, 3, 1, 2, 1, 1, 1, 1])
    joint = beam.copy()
    joint[3:, 1], joint[3:, 2] = 3, 2
    frames = dict(
        corner=corner, beam=beam, pillar=pillar, joint=joint,
        ribbon=rows("00000000", "11111111", "33333333", "11111111",
                    "13131313", "11111111", "11111111", "11111111"),
        jewel=rows("11111111", "11131111", "11323111", "13222311",
                   "11323111", "11131111", "11111111", "11111111"),
        bullet=rows("11111111", "11131111", "11232111", "13323311",
                    "11232111", "11131111", "11111111", "11111111"),
        plaque_corner=plaque_corner, plaque_edge=plaque_edge, plaque_side=plaque_side,
        fill=np.ones((8, 8), dtype=np.uint8),
        cell_empty=rows("00000000", "02222220", "02111120", "02111120",
                        "02111120", "02111120", "02222220", "00000000"),
        cell_lit=rows("00000000", "02222220", "02333320", "02333320",
                      "02333320", "02333320", "02222220", "00000000"),
        socket=rows("00000000", "02200220", "21122112", "21111112",
                    "02111120", "00211200", "00022000", "00000000"),
        pip_socket=rows("00000000", "00000000", "00222000", "02111200",
                        "02111200", "00222000", "00000000", "00000000"),
    )
    pal = {k: v + [(0, 0, 0)] * 12 for k, v in PALETTES.items()}
    return indexed_art.Indexed(frames, pal, set(pal))


def font():
    frames = {}
    for ch in ui_art.FONT_CHARS:
        bits = bytes.fromhex(art.FONT[ch])
        g = np.zeros((8, 8), dtype=np.uint8)
        for y, row in enumerate(bits):
            for i in range(5):
                if row & (16 >> i):
                    g[y, 1 + i] = g[y, 2 + i] = 3 if y < 4 else 2  # bold, two-tone
        ink = np.pad(g > 0, 1)
        near = np.zeros_like(ink)
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                near |= np.roll(np.roll(ink, dy, 0), dx, 1)
        g[(near & ~ink)[1:9, 1:9]] = 1  # outline
        frames[ui_art._font_role(ch)] = g
    return indexed_art.Indexed(frames, {"text": PALETTES["text"] + [(0, 0, 0)] * 12}, {"text"})


if __name__ == "__main__":
    for ind, layout, name in ((frame(), ui_art.FRAME, "ui_frame"), (font(), ui_art.FONT, "ui_font")):
        png = indexed_art.write(ind, layout, HERE / f"{name}.pixels.json", force=True)
        print("wrote", HERE / f"{name}.pixels.json", png)
