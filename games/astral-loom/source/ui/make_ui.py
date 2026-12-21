#!/usr/bin/env python3
"""Draw Astral Loom's menu sheets: ui_frame (a classic 16-bit JRPG navy window
with a thin silver double rule and silver filigree scroll corners) and ui_font
(the game's serif capitals, recoloured white and silver over the navy).

The pieces are drawn by hand, pixel by pixel, in this script FROM a Nano Banana 3
exploration, astral-loom_ui_menu_b.png (direction "Classic 16-bit JRPG navy window
with silver filigree corners"; provenance in games/astral-loom/ART.md). The
exploration is a reference only: it is not read here, and no image is generated
when this script or the build runs.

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

NAVY = (25, 36, 64)  # colour 1 of every palette: window fill, outline and letter shadow
SILVER = (216, 220, 232)
PALETTES = {
    "text": [NAVY, (196, 202, 216), (244, 246, 255)],
    "accent": [NAVY, (156, 163, 180), SILVER],
    "highlight": [NAVY, (176, 128, 48), (232, 192, 96)],
    "recess": [NAVY, (109, 114, 125), SILVER],
    "backdrop": [(12, 16, 34)],
}


def rows(*lines):
    return np.array([[int(c) for c in line] for line in lines], dtype=np.uint8)


def frame():
    # Window edge, outside in: navy outline, bright silver rule, navy, mid-silver rule, fill.
    plaque_edge = rows("11111111",
                       "33333333",
                       "11111111",
                       "22222222",
                       "11111111",
                       "11111111",
                       "11111111",
                       "11111111")
    plaque_side = plaque_edge.T.copy()
    # Corner: the bright rule ties a small loop at the corner and the inner rule
    # curls in as a filigree scroll.
    plaque_corner = rows("03331111",
                         "31113333",
                         "31311111",
                         "31313322",
                         "13131131",
                         "13131313",
                         "13113313",
                         "13121111")
    # HUD bars, the RPG windows and the PRESS START bar: the same double rule.
    beam = plaque_edge.copy()
    pillar = beam.T.copy()
    # Bar corner: the two rules rounded, the inner one curling in as a smaller scroll.
    corner = rows("00011111",
                  "00133333",
                  "01311111",
                  "13113322",
                  "13131131",
                  "13131313",
                  "13113313",
                  "13121111")
    joint = beam.copy()
    joint[3:, 3] = 2
    joint[3, 2:5] = (2, 2, 2)
    frames = dict(
        corner=corner, beam=beam, pillar=pillar, joint=joint,
        # PRESS START bar edge and battle divider: a thin silver rule.
        ribbon=rows("11111111",
                    "33333333",
                    "11111111",
                    "21212121",
                    "11111111",
                    "11111111",
                    "11111111",
                    "11111111"),
        # Small five-point gold star.
        jewel=rows("11131111",
                   "11131111",
                   "33333331",
                   "12333211",
                   "11323111",
                   "13212311",
                   "11111111",
                   "11111111"),
        # Small silver dot for '.' on panels.
        bullet=rows("11111111",
                    "11111111",
                    "11111111",
                    "11121111",
                    "11232111",
                    "11121111",
                    "11111111",
                    "11111111"),
        plaque_corner=plaque_corner, plaque_edge=plaque_edge, plaque_side=plaque_side,
        fill=np.ones((8, 8), dtype=np.uint8),
        # Gauge cells: small beads, a slate ring when empty and bright silver when lit.
        cell_empty=rows("11111111",
                        "11222111",
                        "12111211",
                        "12111211",
                        "12111211",
                        "11222111",
                        "11111111",
                        "11111111"),
        cell_lit=rows("11111111",
                      "11333111",
                      "13333311",
                      "13333211",
                      "13332211",
                      "11222111",
                      "11111111",
                      "11111111"),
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
        g[0:4][ink[0:4]] = 3  # bright cap half over a silver foot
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
