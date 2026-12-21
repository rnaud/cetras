#!/usr/bin/env python3
"""Draw Astral Loom's menu sheets: ui_frame (a midnight-blue storybook window
edged with thin gold filigree) and ui_font (a serif face, white over pale blue,
with a drop shadow). Every pixel is placed by this script; nothing is generated.

    python3 games/astral-loom/source/ui/make_ui.py

writes games/astral-loom/art/ui_frame.pixels.json and ui_font.pixels.json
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

NAVY = (14, 20, 70)  # colour 1 of every palette: window fill and letter shadow
PALETTES = {
    "text": [NAVY, (156, 184, 240), (252, 250, 255)],
    "accent": [NAVY, (190, 132, 44), (255, 222, 120)],
    "highlight": [NAVY, (96, 196, 236), (226, 248, 255)],
    "recess": [NAVY, (52, 66, 134), (255, 232, 128)],
    "backdrop": [(10, 10, 40)],
}


def rows(*lines):
    return np.array([[int(c) for c in line] for line in lines], dtype=np.uint8)


def frame():
    # Window edge, outside in: clear, bright gold rule, navy, fine dark-gold rule, navy.
    plaque_edge = rows("00000000",
                       "33333333",
                       "11111111",
                       "21212121",
                       "11111111",
                       "11111111",
                       "11111111",
                       "11111111")
    plaque_side = plaque_edge.T.copy()
    # Corner: the gold rule curls into a small scroll with a star bead in the bend.
    plaque_corner = rows("03300000",
                         "31130333",
                         "31313111",
                         "03113121",
                         "03311111",
                         "03211111",
                         "03111111",
                         "03211111")
    # HUD bars: a slimmer double rule.
    beam = rows("00000000",
                "33333333",
                "11111111",
                "22222222",
                "11111111",
                "11111111",
                "11111111",
                "11111111")
    pillar = beam.T.copy()
    # Bar corner: the outer rule curls back on itself.
    corner = rows("03300000",
                  "31133333",
                  "31311111",
                  "03112222",
                  "03121111",
                  "03121111",
                  "03121111",
                  "03121111")
    joint = beam.copy()
    joint[3:, 3] = 2
    joint[2, 2:5] = (2, 3, 2)
    frames = dict(
        corner=corner, beam=beam, pillar=pillar, joint=joint,
        # PRESS START bar and minimal strip edge: a thread with woven knots.
        ribbon=rows("00000000",
                    "33333333",
                    "11111111",
                    "21112111",
                    "11111111",
                    "11111111",
                    "11111111",
                    "11111111"),
        # Four-point star jewel.
        jewel=rows("11111111",
                   "11131111",
                   "11131111",
                   "13323311",
                   "11131111",
                   "11131111",
                   "11111111",
                   "11111111"),
        # Small gold lozenge for '.' on panels.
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
        # Gauge cells: little star-glass beads.
        cell_empty=rows("00000000",
                        "00222200",
                        "02111120",
                        "02111120",
                        "02111120",
                        "02111120",
                        "00222200",
                        "00000000"),
        cell_lit=rows("00000000",
                      "00222200",
                      "02333320",
                      "02332320",
                      "02323320",
                      "02333320",
                      "00222200",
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
                        "00020000",
                        "00212000",
                        "02111200",
                        "00212000",
                        "00020000",
                        "00000000",
                        "00000000"),
    )
    pal = {k: v + [(0, 0, 0)] * (15 - len(v)) for k, v in PALETTES.items()}
    return indexed_art.Indexed(frames, pal, set(pal))


# Serif glyphs drawn by hand where the 5x7 base needs more than added serifs.
OWN = {
    "A": ("..#..", ".#.#.", ".#.#.", "#...#", "#####", "#...#", "#...#"),
    "C": (".###.", "#...#", "#....", "#....", "#....", "#...#", ".###."),
    "G": (".###.", "#...#", "#....", "#..##", "#...#", "#...#", ".###."),
    "J": ("..###", "....#", "....#", "....#", "....#", "#...#", ".###."),
    "M": ("#...#", "##.##", "#.#.#", "#.#.#", "#...#", "#...#", "#...#"),
    "O": (".###.", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."),
    "Q": (".###.", "#...#", "#...#", "#...#", "#.#.#", "#..#.", ".##.#"),
    "S": (".####", "#....", "#....", ".###.", "....#", "....#", "####."),
    "W": ("#...#", "#...#", "#...#", "#.#.#", "#.#.#", "##.##", "#...#"),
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
        ink[0:7, 1:6] = g5
        if ch.isalpha():
            # Serifs: a stem that ends on the cap line or the baseline gets a foot each side.
            add = np.zeros_like(ink)
            for y in (0, 6):
                inward = 1 if y == 0 else -1
                for x in range(1, 6):
                    if not ink[y, x] or ink[y, x - 1] or ink[y, x + 1] or not ink[y + inward, x]:
                        continue
                    for sx in (x - 1, x + 1):
                        if 0 <= sx <= 6 and not ink[y + inward, sx]:
                            add[y, sx] = True
                # Arm ends: a cap-line or baseline stroke ends in a hairline tick.
                for x in range(1, 6):
                    if not ink[y, x] or ink[y + inward, x]:
                        continue
                    left, right = ink[y, x - 1], ink[y, x + 1]
                    run = ink[y, x - 2] if left else ink[y, x + 2]
                    if left != right and run:
                        add[y + inward, x] = True
            ink |= add
        g = np.zeros((8, 8), dtype=np.uint8)
        g[ink] = 2
        g[0:4][ink[0:4]] = 3  # white cap half over a pale-blue foot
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
