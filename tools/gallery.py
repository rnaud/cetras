"""Compile a title-screen collection using existing atlas frames and the HUD font."""
import json

import numpy as np
from PIL import Image

import crew
from art import indexed, tiles, words, PANEL_CHARS
from contract import ART, array, obj, string

ENTRY = obj(name=string("^[A-Z0-9 ]{1,20}$"), detail=string("^[A-Z0-9 ]{1,22}$"),
            atlas=ART, frames=array(string("^[a-z0-9_]{1,48}$"), 1, 16))
SCHEMA = obj(map=ART, crew=array(ENTRY, 4, 4), vehicles=array(ENTRY, 6, 6), cards=array(ENTRY, 7, 7))
SCHEMA["properties"]["roster"] = crew.SCHEMA
SCHEMA["properties"]["postcards"] = {"enum": ["lifetime"]}
FRAME = 20*12*32
# Each clip segment holds up to four complete poses in a single LoROM bank.
BANKS = 16 + 6 + 7


def entries(spec):
    return spec["crew"] + spec["vehicles"] + spec["cards"]


def check(spec):
    for i, item in enumerate(entries(spec)):
        expected = 16 if i < 4 else 4 if 4 < i < 10 else 1
        if len(item["frames"]) != expected:
            raise ValueError(f"$.gallery: entry {i+1} requires {expected} frames")


def text(line, color=0x2000):
    return [color | (91 + PANEL_CHARS.index(ch)) for ch in line.center(22)]


def panels(spec):
    # The BG3 panel uses the existing results font. The 20x12 aperture
    # shows BG1 in front of a cutout in BG2. Outside it, tile zero is empty.
    panel = np.zeros((32, 32), dtype="<u2")
    # Leave a blank row between the album and the navigation legend.
    bottom = 25 if spec.get("postcards") == "lifetime" else 24
    panel[3:bottom+1, 4:28] = 0x207f
    panel[3, 5:27], panel[bottom, 5:27] = 0x242a, 0xa42a
    panel[4:bottom, 4], panel[4:bottom, 27] = 0x242b, 0x642b
    panel[3, 4], panel[3, 27], panel[bottom, 4], panel[bottom, 27] = 0x2429, 0x6429, 0xa429, 0xe429
    panel[7:19, 6:26] = 0
    if spec.get("postcards") == "lifetime":
        # Seven digits from ct_albumrow start at column 15.
        panel[21, 9:14] = [0x2000 | (91 + PANEL_CHARS.index(ch)) for ch in "ALBUM"]
    panel[bottom-2, 5:27] = text("LEFT RIGHT   Y RETURN", 0x2400)
    panel[bottom-1, 5:27] = text("UP DOWN   CATEGORY")
    photos = np.zeros_like(panel)
    photos[7:19, 6:26] = 0x0c00 | np.arange(1, 241).reshape(12, 20)
    labels = []
    for n, item in enumerate(entries(spec)):
        section = "CREW" if n < 4 else "GARAGE" if n < 10 else "POSTCARDS"
        hint = ("FIND 2 CARDS" if n == 2 else "FIND 4 CARDS") if n < 4 else (
            "DRIVE IN STORY" if n < 10 else "FIND THE BLUE DOOR")
        for locked in (False, True):
            labels += text(f"{section}   {n+1:02} OF 17", 0x2400)
            labels += text(item["name"])
            labels += text(hint if locked else item["detail"], 0x2400)
            labels += text("LOCKED", 0x2400) if locked else [0]*22
    return dict(gpanel=words(panel), gphotos=words(photos), glabels=words(labels))


def compile_gallery(root, spec):
    result = panels(spec)
    with Image.open(root/(spec["map"]+".png")) as source:
        paper = source.convert("RGBA").resize((256, 224), Image.Resampling.LANCZOS)
    (image,), paper_pal = indexed([paper])
    pixels = tiles(image)
    sky = np.zeros((32, 32), dtype="<u2")
    data = bytearray(32)
    for y in range(28):
        for x in range(32):
            if 3 <= y < 25 and 4 <= x < 28:
                continue
            start = (32*y+x)*32
            sky[y, x] = 0x0800 | (len(data)//32)
            data.extend(pixels[start:start+32])
    result.update(gpaper=bytes(data), gmap=words(sky), gink=words(paper_pal))
    colors = []
    bank = 0
    for item in entries(spec):
        sheet = root/item["atlas"]
        metadata = json.loads(sheet.with_suffix(".json").read_text())["frames"]
        poses = []
        with Image.open(sheet.with_suffix(".png")) as source:
            cells = []
            for name in item["frames"]:
                if not isinstance(metadata, dict) or name not in metadata:
                    raise ValueError(f"$.gallery: missing {sheet.name}.{name}")
                f = metadata[name]
                x, y, w, h = (f[k] for k in ("x","y","w","h"))
                if not (0 <= x < x+w <= source.width and 0 <= y < y+h <= source.height):
                    raise ValueError(f"$.gallery: {sheet.name}.{name} outside atlas")
                cell = source.crop((x, y, x+w, y+h)).convert("RGBA")
                cells.append(cell)
            # Use one scale for the complete clip, including its transparent gutter.
            scale = min(160/max(c.width for c in cells), 96/max(c.height for c in cells))
            for cell in cells:
                size = tuple(max(1, round(axis*scale)) for axis in cell.size)
                resized = cell.resize(size, Image.Resampling.NEAREST)
                canvas = Image.new("RGBA", (160, 96))
                canvas.paste(resized, ((160-resized.width)//2, (96-resized.height)//2))
                poses.append(canvas)
        mapped, palette = indexed(poses)
        colors.extend(palette)
        for start in range(0, len(mapped), 4):
            result[f"gpose{bank}"] = b"".join(tiles(img) for img in mapped[start:start+4])
            bank += 1
    result["gpal"] = words(colors)
    return result


def verify(blobs, spec):
    if any(blobs.get(name) != data for name, data in panels(spec).items()):
        raise ValueError("gallery frame or captions disagree with the campaign")
    sizes = dict(gpaper=369*32, gmap=2048, gink=32, gpal=17*32)
    for bank in range(BANKS):
        sizes[f"gpose{bank}"] = FRAME * (4 if bank < 22 and bank != 16 else 1)
    for name, size in sizes.items():
        if len(blobs.get(name, b"")) != size:
            raise ValueError(f"gallery {name}: expected {size} bytes")


def declarations():
    # A switch keeps every source bank-local. The boot stage owns every page.
    return ["static u8 *gallery_bank(u16 bank) {", "switch(bank) {"] + [
        f"case {i}: return ct_gpose{i};" for i in range(BANKS)
    ] + ["}", "return ct_gpose0;", "}"]
