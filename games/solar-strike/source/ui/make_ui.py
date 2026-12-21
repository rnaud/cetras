#!/usr/bin/env python3
"""Draw Solar Strike's menu sheets: art/ui_frame.pixels.json (a cathedral
stained-glass window: bronze lead came with a gold inner line, gold square
bosses at the corners, a rayed gold sun rose, gold rivets and small glass-pane
gauge cells) and art/ui_font.pixels.json (a heavy two-pixel arcade face with a
full dark outline, banded light over mid).

The sheets are hand-drawn pixel by pixel in this script, redrawn from a Nano
Banana 3 menu exploration (`solar-strike_ui_menu_c.png`, "Celestial
stained-glass window with lead lines and a sun rose"; ART.md records its
provenance). The exploration is a reference only: nothing here reads it, and no
image generation runs during builds. Rerun to regenerate the sheets byte for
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
# Colours sampled from the exploration. Colour 1 is the same in every palette:
# the near-black navy panel fill, which is also the dark lead and the outline.
NAVY = (23, 26, 38)                                         # #171a26
PALETTES = {
    "text": [NAVY, (164, 156, 200), (220, 212, 240)],       # dusk lavender, lavender white
    "accent": [NAVY, (168, 132, 78), (232, 200, 120)],      # bronze came, gold
    "highlight": [NAVY, (192, 72, 112), (240, 184, 72)],    # rose glass, amber sun
    "recess": [NAVY, (92, 70, 50), (42, 58, 138)],          # dark bronze lead, deep blue glass
}
BACKDROP = (14, 15, 24)  # #0e0f18: the night behind the window


def rows(*lines):
    return np.array([[int(c) for c in line] for line in lines], dtype=np.uint8)


def frame():
    # The came profile, outside in: dark lead, two rows of bronze, a dark seam,
    # the gold inner line, then the dark navy fill.
    edge = rows("11111111", "22222222", "22222222", "11111111",
                "33333333", "11111111", "11111111", "11111111")
    side = edge.T.copy()
    # Corner: a gold square boss (bronze centre) riveted where the cames meet;
    # the gold inner line turns the corner beneath it.
    boss = rows("11111111", "13331222", "13231222", "13331111",
                "12213333", "12213111", "12213111", "12213111")
    # A divider meeting the top edge: the gold line drops into a side came.
    joint = rows("11111111", "22222222", "22222222", "11111111",
                 "33333333", "12213111", "12213111", "12213111")
    frames = dict(
        corner=boss, beam=edge, pillar=side, joint=joint,
        # PRESS START bar and clear strip edge, in the text palette: a lead came
        # with a pewter sheen and small glints, over a dark band.
        ribbon=rows("11111111", "22222222", "23222322", "11111111",
                    "22222222", "11111111", "11111111", "11111111"),
        # Jewel: the sun rose, a gold heart ringed with rose glass and eight
        # gold rays, 7x7 so that it never touches a letter below it.
        jewel=rows("11131111", "13121311", "11232111", "32333231",
                   "11232111", "13121311", "11131111", "11111111"),
        # '.' on a panel line: a gold rivet.
        bullet=rows("11111111", "11111111", "11122111", "11233211",
                    "11233211", "11122111", "11111111", "11111111"),
        plaque_corner=boss, plaque_edge=edge, plaque_side=side,
        fill=np.ones((8, 8), dtype=np.uint8),
        # Gauge cells: small leaded glass panes, dark when empty (recess: bronze
        # lead, a blue glint), lit amber over rose (highlight).
        cell_empty=rows("00000000", "02222220", "02131120", "02311120",
                        "02111120", "02111120", "02222220", "00000000"),
        cell_lit=rows("00000000", "01111110", "01333310", "01333310",
                      "01322310", "01222210", "01111110", "00000000"),
        # Heart socket: a leaded quatrefoil of blue glass.
        socket=rows("00022000", "02233220", "02311320", "23111132",
                    "23111132", "02311320", "02233220", "00022000"),
        # Goal pip socket: a small leaded diamond.
        pip_socket=rows("00000000", "00022000", "00233200", "02311320",
                        "02311320", "00233200", "00022000", "00000000"),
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
    hand-cut form), banded light (tone 3) over mid (tone 2), inside a full dark
    outline. The palette the map picks gives the colours."""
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
