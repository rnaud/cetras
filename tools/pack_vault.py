"""Offline packing of existing Circuit assets for the native starter."""
from pathlib import Path
import json
from art import compile_art, palette, tiles, words
from pixels import Sheet


def pack(root):
    circuit = root / "templates/circuit"
    game = json.loads((circuit / "game.json").read_text())
    kit = compile_art(game, circuit / "art")
    deck = Sheet(circuit / "art/deck.pixels.json")
    data = deck.frames["base"]
    # Tile zero is blank. Store the original deck trim and masonry as two pairs.
    kit["deck"] = bytes(32) + tiles(data[5:13, :16]) + tiles(data[13:21, :16])
    pal = words(palette([bytes.fromhex(c) for c in deck.palette]))
    kit["colors"] = kit["colors"][:130] + pal + kit["colors"][160:]
    return {k: kit[k] for k in ("deck", "actors", "colors", "tops0", "hud", "tone", "sky", "skymap")}


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[1]
    for name, data in pack(root).items():
        (root / "templates/native/art" / (name + ".bin")).write_bytes(data)
