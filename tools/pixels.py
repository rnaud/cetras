"""Small text-authored, palette-indexed tiles and reusable pose parts."""
import hashlib
import json

import numpy as np
from PIL import Image

from contract import ART, RAMP, array, number, obj, string, validate

STAMP = obj(part=ART, x=number(0, 255), y=number(0, 223))
STAMP["properties"].update(nx=number(1, 256), ny=number(1, 224))
PIXELS = obj(
    version={"const": 1},
    palette=RAMP,
    parts=array(obj(name=ART, rows=array(string(r"^[.0-9a-f]{1,64}$"), 1, 64)), 1, 256),
    frames=array(obj(name=ART, width=number(1, 256), height=number(1, 224),
                     stamps=array(STAMP, 1, 1024)), 1, 128),
)


class Sheet:
    def __init__(self, path):
        raw = path.read_bytes()
        self.pin = hashlib.sha256(raw).hexdigest()
        spec = json.loads(raw)
        validate(spec, PIXELS, path.name)
        self.palette = spec["palette"]
        self.frames = {}
        parts = {}
        for i, part in enumerate(spec["parts"]):
            rows = part["rows"]
            if part["name"] in parts or len(set(map(len, rows))) != 1:
                raise ValueError(f"{path.name}.parts[{i}]: duplicate name or uneven rows")
            parts[part["name"]] = np.array(
                [[-1 if c == "." else int(c, 16) for c in row] for row in rows],
                dtype=np.int8,
            )
        for i, item in enumerate(spec["frames"]):
            label = f"{path.name}.frames[{i}]"
            name = item["name"]
            if name in self.frames:
                raise ValueError(f"{label}.name: duplicate frame")
            data = np.zeros((item["height"], item["width"]), dtype=np.uint8)
            for j, stamp in enumerate(item["stamps"]):
                where = f"{label}.stamps[{j}]"
                if stamp["part"] not in parts:
                    raise ValueError(f"{where}.part: unknown part")
                block = parts[stamp["part"]]
                y, x = stamp["y"], stamp["x"]
                ny, nx = stamp.get("ny", 1), stamp.get("nx", 1)
                h, w = block.shape[0] * ny, block.shape[1] * nx
                if y + h > data.shape[0] or x + w > data.shape[1]:
                    raise ValueError(f"{where}: stamp crosses frame edge")
                tile = np.tile(block, (ny, nx))
                region = data[y : y + h, x : x + w]
                region[tile >= 0] = tile[tile >= 0]
            if not data.any():
                raise ValueError(f"{label}: empty frame")
            self.frames[name] = data

    def rgba(self, frame):
        ramp = np.array([[0] * 4] + [list(bytes.fromhex(c)) + [255]
                                    for c in self.palette], dtype=np.uint8)
        return Image.fromarray(ramp[self.frames[frame]])
