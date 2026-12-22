#!/usr/bin/env python3
"""Make each showcase game's full-screen title (art/title_screen.png, 256x224) from its title painting.

The painting is cropped to 4:3, the shape a 256x224 picture has on a TV, and reduced. The bottom
fades toward a dark colour from the same world, so the choices of scene.menu.title stand on a calm
ground. Rerun after changing a painting or a row of SCREENS; the output is committed and builds
only read that. Usage: python3 tools/title_screens.py [game ...]
"""
from pathlib import Path
import sys

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
PAINTING = "art/title_banner_nb3.png"
# game: (painting, dark colour, first line of the fade, line where it is full, strength 0..1)
SCREENS = {
    "sunken-crown": ("reference/title_banner.png", "041424", 128, 176, 0.72),
    "iron-front": (PAINTING, "100c10", 160, 184, 0.62),
    "sunstone-keep": (PAINTING, "241008", 128, 176, 0.80),
    "apex-circuit": (PAINTING, "2c1838", 128, 184, 0.80),
    "solar-strike": (PAINTING, "080818", 136, 176, 0.80),
    "cobalt-dash": (PAINTING, "040c18", 128, 176, 0.75),
    "astral-loom": (PAINTING, "0c0c28", 128, 176, 0.75),
}


def screen(path, dark, start, full, strength):
    with Image.open(path) as im:
        im = im.convert("RGB")
    width = round(im.height * 4 / 3)
    x = (im.width - width) // 2
    im = im.crop((x, 0, x + width, im.height)).resize((256, 224), Image.Resampling.LANCZOS)
    fade = np.clip((np.arange(224) - start) / (full - start), 0, 1)[:, None, None] * strength
    ground = np.array([int(dark[i : i + 2], 16) for i in (0, 2, 4)])
    return Image.fromarray(np.rint(np.asarray(im) * (1 - fade) + ground * fade).astype(np.uint8))


def main(games):
    for game in games or SCREENS:
        painting, *look = SCREENS[game]
        out = ROOT / "games" / game / "art/title_screen.png"
        screen(ROOT / "games" / game / painting, *look).save(out, optimize=True)
        print(out.relative_to(ROOT))


if __name__ == "__main__":
    main(sys.argv[1:])
