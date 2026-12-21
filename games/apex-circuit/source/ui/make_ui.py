#!/usr/bin/env python3
"""Draw Apex Circuit's menu sheets: art/ui_frame.pixels.json (checkered-flag
edges, red-and-cream kerb sides, start-light jewels) and art/ui_font.pixels.json
(an oblique racing face with a drop shadow). Hand-drawn in code; rerun to
regenerate the sheets byte for byte:

    python3 games/apex-circuit/source/ui/make_ui.py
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
ASPHALT = (26, 22, 30)  # colour 1 everywhere: panel fill, outline and shadow
PALETTES = {
    "text": [ASPHALT, (176, 172, 168), (252, 248, 236)],      # grey, cream
    "accent": [ASPHALT, (236, 48, 36), (248, 236, 214)],     # racing red, flag cream
    "highlight": [ASPHALT, (232, 140, 16), (255, 222, 96)],  # amber, start-light yellow
    "recess": [ASPHALT, (74, 66, 76), (110, 214, 64)],       # dark rubber, green light
}
BACKDROP = (30, 16, 22)  # the screen behind the menus: dark pit-lane maroon


def rows(*lines):
    return np.array([[int(c) for c in line] for line in lines], dtype=np.uint8)


def frame():
    # Menu box: a two-row checkered flag strip over a red stripe, then the fill.
    plaque_edge = rows("31313131", "31313131", "13131313", "13131313",
                       "22222222", "11111111", "11111111", "11111111")
    # Sides are track kerbs: red and cream diagonal blocks, rolling inward.
    plaque_side = rows("33221111", "32221111", "22231111", "22331111",
                       "23321111", "33321111", "33221111", "32221111")
    plaque_corner = rows("00313131", "03313131", "31131313", "13131313",
                         "22222222", "33221111", "32221111", "22231111")
    # HUD bars and header: a speed-striped beam (cream line, red band, dark).
    beam = rows("33333333", "11111111", "22222222", "22222222",
                "11111111", "11111111", "11111111", "11111111")
    pillar = beam.T.copy()
    corner = rows("00033333", "00311111", "03122222", "31222222",
                  "31221111", "31211111", "31211111", "31211111")
    joint = rows("33333333", "11111111", "22222222", "22222222",
                 "12211111", "12211111", "12211111", "12211111")
    frames = dict(
        corner=corner, beam=beam, pillar=pillar, joint=joint,
        # Prompt bar edge: a chequered ribbon in the text greys.
        ribbon=rows("00000000", "11111111", "31313131", "13131313",
                    "31313131", "11111111", "22222222", "11111111"),
        # A start light: amber ring, yellow lamp.
        jewel=rows("11111111", "11222211", "12333321", "12333321",
                   "12333321", "12333321", "11222211", "11111111"),
        # '.' on a panel line: a small speed chevron.
        bullet=rows("11111111", "11311111", "11131111", "11113111",
                    "11131111", "11311111", "11111111", "11111111"),
        plaque_corner=plaque_corner, plaque_edge=plaque_edge, plaque_side=plaque_side,
        fill=np.ones((8, 8), dtype=np.uint8),
        # Gauge cells lean forward like the font.
        cell_empty=rows("00000000", "00022220", "00211120", "00211200",
                        "02111200", "02112000", "02222000", "00000000"),
        cell_lit=rows("00000000", "00022220", "00233320", "00233200",
                      "02333200", "02332000", "02222000", "00000000"),
        socket=rows("00000000", "00222200", "02111120", "21122112",
                    "21122112", "02111120", "00222200", "00000000"),
        pip_socket=rows("00000000", "00000000", "00222000", "02111200",
                        "02111200", "00222000", "00000000", "00000000"),
    )
    pal = {k: v + [(0, 0, 0)] * 12 for k, v in PALETTES.items()}
    pal["backdrop"] = [BACKDROP] + [(0, 0, 0)] * 14
    return indexed_art.Indexed(frames, pal, set(pal))


def glyph(ch):
    """Oblique racing letter: the 5x7 base leant forward (top rows shifted right),
    a bright upper half and a darker lower half, and a heavy shadow to the right
    and below so the letters hold up over the banner and the stage art."""
    bits = bytes.fromhex(art.FONT[ch])
    g = np.zeros((8, 8), dtype=np.uint8)
    lean = (2, 2, 1, 1, 1, 0, 0)
    for y, row in enumerate(bits):
        for i in range(5):
            if row & (16 >> i):
                g[y, i + lean[y]] = 3 if y < 4 else 2
    ink = g > 0
    shadow = np.zeros_like(ink)
    shadow[1:, 1:] |= ink[:-1, :-1]
    shadow[:, 1:] |= ink[:, :-1]
    shadow[1:, :] |= ink[:-1, :]
    g[shadow & ~ink] = 1
    return g


def font():
    frames = {ui_art._font_role(ch): glyph(ch) for ch in ui_art.FONT_CHARS}
    return indexed_art.Indexed(frames, {"text": PALETTES["text"] + [(0, 0, 0)] * 12}, {"text"})


if __name__ == "__main__":
    for ind, layout, name in ((frame(), ui_art.FRAME, "ui_frame"), (font(), ui_art.FONT, "ui_font")):
        png = indexed_art.write(ind, layout, OUT / f"{name}.pixels.json", force=True)
        print("wrote", OUT / f"{name}.pixels.json", png)
