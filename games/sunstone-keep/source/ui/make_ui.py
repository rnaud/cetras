#!/usr/bin/env python3
"""Draw Sunstone Keep's menu sheets: ui_frame (a lapis-lazuli cartouche: double gold
rules on a lapis-blue field, gold rosettes and bosses at the corners and a gold scarab
jewel) and ui_font (heavy chiselled capitals, recoloured: ivory on lapis with a dark
edge).

The look is redrawn by hand, pixel by pixel, from a Nano Banana 3 exploration,
`sunstone-keep_ui_menu_c.png` ("Lapis lazuli and gold cartouche border with scarab
corners"; provenance in games/sunstone-keep/ART.md). The exploration is only a
reference: it is not read here, and nothing is generated when this runs or when
the game builds.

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

# Colours sampled from the exploration.
LAPIS = (41, 65, 113)        # 294171, colour 1 of every palette: the cartouche's field
LAPIS_DEEP = (29, 44, 85)    # 1d2c55
LAPIS_FLECK = (107, 121, 149)  # 6b7995
GOLD = (208, 166, 103)       # d0a667
GOLD_HI = (240, 208, 128)    # f0d080
BRONZE = (143, 97, 54)       # 8f6136
UMBER = (59, 37, 34)         # 3b2522, the dark gap between the gold rules
IVORY = (248, 236, 200)      # the "white" lines, warmed so the bar's rules read as pale gold

PALETTES = {
    # Panel letters: ivory ink (2) with a dark umber lower-right edge (3). The edge must be
    # dark: the font cuts the slash of its 0 and the counters of B, 8 and the like in 3.
    "text": [LAPIS, IVORY, UMBER],
    # Frames and the START line: gold (2) and the dark umber gap (3).
    "accent": [LAPIS, GOLD, UMBER],
    # Scarab jewels, lit gauge beads and highlighted words: pale gold over bronze.
    "highlight": [LAPIS, GOLD_HI, BRONZE],
    # Sockets, empty beads and unowned item icons: cut into the lapis.
    "recess": [LAPIS, LAPIS_DEEP, LAPIS_FLECK],
    # Dark brown under the banner, behind the cartouche.
    "backdrop": [(42, 28, 24)],
}


def rows(*lines):
    return np.array([[int(c) for c in line] for line in lines], dtype=np.uint8)


def frame():
    # Menu box (accent): umber outline, gold rule, umber gap, gold rule, then lapis.
    # Opaque, because the clear screen's box sits over the room.
    plaque_edge = rows("33333333",
                       "22222222",
                       "33333333",
                       "22222222",
                       "11111111",
                       "11111111",
                       "11111111",
                       "11111111")
    plaque_side = plaque_edge.T.copy()
    # Box corner: the two rules mitre, and a small gold rosette sits inside them.
    plaque_corner = rows("03333333",
                         "32222222",
                         "32333333",
                         "32322222",
                         "32321111",
                         "32321121",
                         "32321232",
                         "32321121")
    # HUD bars: gold rule, umber gap, gold rule, umber shadow, then lapis. Opaque,
    # because the kit's other layers show through BG3 there.
    beam = rows("22222222",
                "33333333",
                "22222222",
                "33333333",
                "11111111",
                "11111111",
                "11111111",
                "11111111")
    pillar = beam.T.copy()
    # Bar corner (the screen's corners): a square gold boss, umber-ringed with a gold eye.
    # The rules run into its umber rim, so the gold HUD rules and the bar's ivory ones
    # both end cleanly on it.
    corner = rows("22222223",
                  "23333323",
                  "23222323",
                  "23232323",
                  "23222323",
                  "23333323",
                  "22222223",
                  "33333333")
    # A divider (pillar) meeting the top rule: its umber gap opens into the rule's gap.
    joint = rows("22222222",
                 "33333333",
                 "23222222",
                 "23233333",
                 "23231111",
                 "23231111",
                 "23231111",
                 "23231111")
    frames = dict(
        corner=corner, beam=beam, pillar=pillar, joint=joint,
        # PRESS START and dialogue bar edge (text palette): the same double rule, its
        # lines in ivory (the text palette holds no gold), over a lapis band studded with
        # small ivory stars.
        ribbon=rows("22222222",
                    "33333333",
                    "22222222",
                    "33333333",
                    "11111111",
                    "11121111",
                    "11111111",
                    "11111111"),
        # Gold scarab: head, pronotum, wing cases split down the middle, six legs.
        jewel=rows("11122111",
                   "31233213",
                   "13222231",
                   "11333311",
                   "32233223",
                   "12233221",
                   "31233213",
                   "11222211"),
        # A small gold diamond.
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
        # Gauge beads: an empty lapis bead cut into the field, a lit gold one.
        cell_empty=rows("00000000",
                        "00222200",
                        "02311120",
                        "02311120",
                        "02111120",
                        "02111120",
                        "00222200",
                        "00000000"),
        cell_lit=rows("00000000",
                      "00333300",
                      "03222230",
                      "03222330",
                      "03223330",
                      "03233330",
                      "00333300",
                      "00000000"),
        # Heart socket behind the sprite hearts: a heart cut into the lapis, opaque so the
        # HUD bar shows no holes around the hearts.
        socket=rows("11111111",
                    "12211221",
                    "22222223",
                    "22222223",
                    "12222231",
                    "11222311",
                    "11123111",
                    "11111111"),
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
        g[ink] = 2  # the letter
        lit = np.zeros_like(ink)
        lit[1:, 1:] = ink[:-1, :-1]
        g[lit & ~ink] = 3  # its dark lower-right edge
        frames[ui_art._font_role(ch)] = g
    pal = PALETTES["text"] + [(0, 0, 0)] * 12
    return indexed_art.Indexed(frames, {"text": pal}, {"text"})


if __name__ == "__main__":
    for ind, layout, name in ((frame(), ui_art.FRAME, "ui_frame"), (font(), ui_art.FONT, "ui_font")):
        png = indexed_art.write(ind, layout, OUT / f"{name}.pixels.json", force=True)
        print("wrote", OUT / f"{name}.pixels.json", png)
