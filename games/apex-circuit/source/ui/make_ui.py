#!/usr/bin/env python3
"""Draw Apex Circuit's menu sheets: art/ui_frame.pixels.json (a brass-rimmed
scoreboard box with riveted corner plates, brass rails lined with square LED
blocks for the PRESS START bar and HUD bars, lit LED lamps) and
art/ui_font.pixels.json (an orange-and-cream LED dot-matrix face).

Hand-drawn pixel by pixel in code FROM a Nano Banana 3 exploration: the title
menu mock-up `apex-circuit_ui_menu_c.png` ("Pit-lane LED scoreboard with orange
dot-matrix lettering"; ART.md records its provenance). The exploration is only
a reference that was read by eye; nothing here reads it or generates anything.
Rerun to regenerate both sheets and their previews byte for byte:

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
# Colour 1 everywhere: the scoreboard's dark leather-brown fill, the letters'
# shadow and the outline of every piece.
LEATHER = (56, 40, 24)
BRASS = (192, 140, 80)  # brass rim, and the dim glow between LED dots
PALETTES = {
    "text": [LEATHER, BRASS, (255, 240, 208)],                # brass glow, cream LEDs
    "accent": [LEATHER, BRASS, (255, 154, 48)],               # brass, orange LEDs
    "highlight": [LEATHER, (216, 104, 32), (255, 208, 120)],  # lit lamp: orange, hot amber
    "recess": [LEATHER, (82, 43, 26), (128, 72, 40)],         # unlit LEDs
}
BACKDROP = (24, 16, 8)  # the screen behind the menus: the near-black LED panel


def rows(*lines):
    return np.array([[int(c) for c in line] for line in lines], dtype=np.uint8)


def frame():
    # Menu box: a brass rim (an orange-lit outer edge over two rows of brass)
    # round a leather fill, with a square riveted plate in each corner.
    plaque_edge = rows("11111111", "33333333", "22222222", "22222222",
                       "11111111", "11111111", "11111111", "11111111")
    plaque_side = plaque_edge.T.copy()
    plaque_corner = rows("11111111", "13333333", "13222212", "13232212",
                         "13222211", "13222211", "13111111", "13221111")
    # PRESS START bar edge: a brass rule over a row of square LED blocks, every
    # other one lit. The HUD bars and header use the same rail (beam) in the
    # accent palette, so they meet the corners the same way.
    ribbon = rows("11111111", "22222222", "11111111", "12221222",
                  "12321222", "12221222", "11111111", "11111111")
    beam = ribbon.copy()
    # Bar ends and HUD dividers: a plain brass rule down the side.
    pillar = rows(*["12111111"] * 8)
    joint = beam.copy()
    joint[6:] = pillar[6:]
    # Corner: the two rules meet, with one lit lamp where the LED row starts.
    corner = rows("11111111", "12222222", "12111111", "12112221",
                  "12112321", "12112221", "12111111", "12111111")
    frames = dict(
        corner=corner, beam=beam, pillar=pillar, joint=joint, ribbon=ribbon,
        # A lit LED lamp: hot amber core in an orange square.
        jewel=rows("11111111", "11111111", "11222211", "11233211",
                   "11233211", "11222211", "11111111", "11111111"),
        # '.' on a panel line: one square LED.
        bullet=rows("11111111", "11111111", "11222111", "11232111",
                    "11222111", "11111111", "11111111", "11111111"),
        plaque_corner=plaque_corner, plaque_edge=plaque_edge, plaque_side=plaque_side,
        fill=np.ones((8, 8), dtype=np.uint8),
        # Gauge cells: one LED segment, dark when off, lit when on.
        cell_empty=rows("00000000", "01111110", "01222210", "01222210",
                        "01222210", "01222210", "01111110", "00000000"),
        cell_lit=rows("00000000", "01111110", "01222210", "01233210",
                      "01233210", "01222210", "01111110", "00000000"),
        socket=rows("00000000", "01111110", "12222221", "12333221",
                    "12322221", "12222221", "01111110", "00000000"),
        pip_socket=rows("00000000", "00000000", "00111100", "01222210",
                        "01232210", "01222210", "00111100", "00000000"),
    )
    pal = {k: v + [(0, 0, 0)] * 12 for k, v in PALETTES.items()}
    pal["backdrop"] = [BACKDROP] + [(0, 0, 0)] * 14
    return indexed_art.Indexed(frames, pal, set(pal))


def glyph(ch):
    """LED dot-matrix letter: the upright 5x7 base, lit as separate lamps. Dots on
    a checkerboard are bright cores (3); a dot between them in the middle of a
    straight run is dimmed to a brass glow (2), so strokes read as rows of
    lamps, while corners, stroke ends and diagonal steps stay bright and keep
    letters like D and O apart. A dark outline round every dot keeps the
    letters legible over the sky and the track."""
    bits = bytes.fromhex(art.FONT[ch])
    ink = np.zeros((8, 8), dtype=bool)
    for y, row in enumerate(bits):
        for i in range(5):
            if row & (16 >> i):
                ink[y, i + 1] = True
    lit = lambda y, x: 0 <= y < 8 and 0 <= x < 8 and ink[y, x]
    g = np.zeros((8, 8), dtype=np.uint8)
    for y in range(8):
        for x in range(8):
            if ink[y, x]:
                mid_run = (lit(y, x - 1) and lit(y, x + 1)) or (lit(y - 1, x) and lit(y + 1, x))
                g[y, x] = 2 if (x + y) % 2 and mid_run else 3
    outline = np.zeros_like(ink)  # every pixel next to a dot (the top row has none above it)
    for y in range(8):
        for x in range(8):
            outline[y, x] = any(lit(y + dy, x + dx) for dy in (-1, 0, 1) for dx in (-1, 0, 1))
    g[outline & ~ink] = 1
    return g


def font():
    frames = {ui_art._font_role(ch): glyph(ch) for ch in ui_art.FONT_CHARS}
    return indexed_art.Indexed(frames, {"text": PALETTES["text"] + [(0, 0, 0)] * 12}, {"text"})


if __name__ == "__main__":
    for ind, layout, name in ((frame(), ui_art.FRAME, "ui_frame"), (font(), ui_art.FONT, "ui_font")):
        png = indexed_art.write(ind, layout, OUT / f"{name}.pixels.json", force=True)
        print("wrote", OUT / f"{name}.pixels.json", png)
