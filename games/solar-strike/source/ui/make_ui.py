#!/usr/bin/env python3
"""Draw Solar Strike's menu sheets: art/ui_frame.pixels.json (riveted brass
pipes, cog corners, a gear-rack ribbon, copper power cells) and
art/ui_font.pixels.json (a heavy two-pixel arcade face with a full dark outline
and brass banding). Hand-drawn in code; rerun to regenerate the sheets byte for
byte:

    python3 games/solar-strike/source/ui/make_ui.py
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
SOOT = (24, 12, 8)  # colour 1 everywhere: panel fill, outline and shadow
PALETTES = {
    "text": [SOOT, (214, 170, 104), (255, 244, 220)],       # brass, ivory
    "accent": [SOOT, (196, 96, 36), (252, 204, 80)],        # copper, brass gold
    "highlight": [SOOT, (232, 64, 24), (255, 224, 96)],     # furnace red, spark yellow
    "recess": [SOOT, (88, 52, 32), (255, 172, 40)],         # dark copper, amber charge
}
BACKDROP = (20, 10, 8)  # the screen behind the menus: forge soot


def rows(*lines):
    return np.array([[int(c) for c in line] for line in lines], dtype=np.uint8)


def frame():
    # HUD bars and headers: a riveted brass pipe (shine, body, shade, rivets).
    beam = rows("22222222", "33333333", "22222222", "12121212",
                "11111111", "11111111", "11111111", "11111111")
    pillar = beam.T.copy()
    # Corner: a quarter cog where the pipes meet.
    corner = rows("00022200", "02233320", "02322232", "23211123",
                  "23211122", "23211111", "02321111", "22211111")
    joint = rows("22222222", "33333333", "22322322", "12333321",
                 "11232111", "11232111", "11232111", "11232111")
    # Menu box: a brass rail with rivets, the side a copper pipe with collars.
    plaque_edge = rows("22222222", "33333333", "22222222", "11111111",
                       "13111131", "11111111", "11111111", "11111111")
    plaque_side = rows("23211111", "23211111", "33321111", "23211111",
                       "23211111", "23211111", "33321111", "23211111")
    plaque_corner = rows("00222222", "02333333", "23322222", "23211111",
                         "23213111", "23211111", "33321111", "23211111")
    frames = dict(
        corner=corner, beam=beam, pillar=pillar, joint=joint,
        # Prompt bar and clear strip edge: a gear rack, teeth up, on a brass band.
        ribbon=rows("00000000", "02200220", "23322332", "33333333",
                    "22222222", "11111111", "12111211", "11111111"),
        # Jewel: a small furnace-lit cog.
        jewel=rows("11211211", "12222221", "22333322", "12311321",
                   "12311321", "22333322", "12222221", "11211211"),
        # '.' on a panel line: a domed rivet.
        bullet=rows("11111111", "11111111", "11122111", "11233211",
                    "11232211", "11122111", "11111111", "11111111"),
        plaque_corner=plaque_corner, plaque_edge=plaque_edge, plaque_side=plaque_side,
        fill=np.ones((8, 8), dtype=np.uint8),
        # Gauge cells: upright copper capsules.
        cell_empty=rows("00000000", "00122100", "01211210", "01211210",
                        "01211210", "01211210", "00122100", "00000000"),
        cell_lit=rows("00000000", "00122100", "01233210", "01233210",
                      "01233210", "01222210", "00122100", "00000000"),
        socket=rows("00200200", "02222220", "22111122", "02122120",
                    "02122120", "22111122", "02222220", "00200200"),
        pip_socket=rows("00000000", "00020000", "00222200", "02211220",
                        "00211200", "00222200", "00020000", "00000000"),
    )
    pal = {k: v + [(0, 0, 0)] * 12 for k, v in PALETTES.items()}
    pal["backdrop"] = [BACKDROP] + [(0, 0, 0)] * 14
    return indexed_art.Indexed(frames, pal, set(pal))


# Letters that turn to solid blocks when their strokes are doubled get a
# hand-cut 6-pixel form instead (rows of the 6x7 letter).
HEAVY = {
    "M": ("110011", "111111", "111111", "110011", "110011", "110011", "110011"),
    "W": ("110011", "110011", "110011", "110011", "111111", "111111", "110011"),
    "N": ("110011", "111011", "111111", "110111", "110011", "110011", "110011"),
    "K": ("110011", "110110", "111100", "111000", "111100", "110110", "110011"),
    "X": ("110011", "110011", "011110", "001100", "011110", "110011", "110011"),
    "V": ("110011", "110011", "110011", "110011", "110011", "011110", "001100"),
    "Y": ("110011", "110011", "011110", "001100", "001100", "001100", "001100"),
    "Z": ("111111", "000011", "000110", "001100", "011000", "110000", "111111"),
    "A": ("011110", "110011", "110011", "111111", "110011", "110011", "110011"),
    "R": ("111110", "110011", "110011", "111110", "111100", "110110", "110011"),
    "Q": ("011110", "110011", "110011", "110011", "110111", "110110", "011011"),
    "G": ("011110", "110011", "110000", "110111", "110011", "110011", "011111"),
    "S": ("011111", "110000", "110000", "011110", "000011", "000011", "111110"),
    "2": ("011110", "110011", "000011", "001110", "011000", "110000", "111111"),
    "3": ("111110", "000011", "000011", "011110", "000011", "000011", "111110"),
    "4": ("000110", "001110", "011110", "110110", "111111", "000110", "000110"),
    "7": ("111111", "000011", "000110", "001100", "001100", "001100", "001100"),
    "-": ("000000", "000000", "000000", "111111", "000000", "000000", "000000"),
    ".": ("000000", "000000", "000000", "000000", "000000", "011000", "011000"),
}


def glyph(ch):
    """A heavy letter: the 5x7 base with every stroke two pixels wide (or a
    hand-cut form), banded ivory over brass, inside a full dark outline."""
    if ch in HEAVY:
        ink = np.array([[c == "1" for c in r] for r in HEAVY[ch]])
    else:
        bits = bytes.fromhex(art.FONT[ch])
        base = np.array([[bool(row & (16 >> i)) for i in range(5)] for row in bits])
        ink = np.zeros((7, 6), dtype=bool)
        ink[:, :5] |= base
        ink[:, 1:] |= base
    g = np.zeros((8, 8), dtype=np.uint8)
    for y in range(7):
        for x in range(6):
            if ink[y, x]:
                g[y, x + 1] = 3 if y < 3 else 2
    cell = g > 0
    pad = np.pad(cell, 1)
    edge = np.zeros_like(cell)
    for dy in range(3):
        for dx in range(3):
            edge |= pad[dy:dy + 8, dx:dx + 8]
    g[edge & ~cell] = 1
    return g


def font():
    frames = {ui_art._font_role(ch): glyph(ch) for ch in ui_art.FONT_CHARS}
    return indexed_art.Indexed(frames, {"text": PALETTES["text"] + [(0, 0, 0)] * 12}, {"text"})


if __name__ == "__main__":
    for ind, layout, name in ((frame(), ui_art.FRAME, "ui_frame"), (font(), ui_art.FONT, "ui_font")):
        png = indexed_art.write(ind, layout, OUT / f"{name}.pixels.json", force=True)
        print("wrote", OUT / f"{name}.pixels.json", png)
