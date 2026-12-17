"""Pack selectable 32x40 street actors into the existing head and body caches."""
from functools import lru_cache
import json

import numpy as np
from PIL import Image

from art import indexed, palette, tiles, words
from contract import ART, RAMP, array, obj, string, number
from motion import pin, pose_order

EXTRA = obj(actor=ART, strides=ART, jump=number(55, 80), bonus=number(0, 16), colors=RAMP)
SCHEMA = obj(atlas=ART, pin=string("^[0-9a-f]{64}$"), extras=array(EXTRA, 2, 2))
SIZES = dict(crewidle=2048, crewpal=256, crewlabels=256)
for i in (2, 3):
    SIZES.update({f"tops{i}":89*128, f"motion{i}":56*512, f"motionext{i}":32*512})


def labels(spec):
    # Two half rows per selection, with mirrored arrows around the name.
    rows = []
    for pad, ink in enumerate((0x2800, 0x2c00), 1):
        for actor in spec["crew"]:
            name = actor["name"]
            if len(name) > 8:
                raise ValueError("$.gallery.crew: selectable names must fit eight cells")
            row = [0, 0, ink | ord("P"), ink | ord(str(pad)), 0, 0x640f]
            row += [0x2000 | ord(c) if c != " " else 0 for c in name.center(8)]
            rows.extend(row + [0x240f, 0])
    return words(rows)


def alternate(root, game, config, actor):
    """Resize original cels using their pinned foot origins. Armed strides pair
    the source torso with the corresponding running or airborne legs."""
    atlas = config["atlas"]
    frames = json.loads((root/(atlas+".json")).read_text())["frames"]
    with Image.open(root/(atlas+".png")) as sheet:
        image = sheet.convert("RGBA")

    @lru_cache(None)
    def cell(key, low=False, reach=0):
        if key not in frames:
            raise ValueError(f"$.gallery.roster: missing {atlas}.{key}")
        f = frames[key]
        x,y,w,h,ax,ay = [f[k] for k in ("x","y","w","h","ax","ay")]
        if not (0 <= x < x+w <= image.width and 0 <= y < y+h <= image.height
                and 0 <= ax <= w and 0 < ay <= 84 and abs(ay-h) <= 8):
            raise ValueError(f"$.gallery.roster: invalid bounds for {key}")
        crop = image.crop((x,y,x+w,y+min(ay,h)))
        sy = min(0.61, (32 if low else 40)/ay)
        pivot = 16-reach
        sx = min(sy*6/7, pivot/max(1,ax), (32-pivot)/max(1,w-ax))
        size = (round(w*sx), round(crop.height*sy))
        left = min(32-size[0],pivot-round(ax*sx))
        dst = Image.new("RGBA",(32,40))
        dst.paste(crop.resize(size, Image.Resampling.LANCZOS), (left,40-round(ay*sy)))
        return dst

    def stride(n):
        return cell(actor["strides"]+str(n))

    def pose(kind, index):
        name = actor["actor"]
        weapon = "shotgun" if "spread" in kind else "heavy" if "heavy" in kind else "smg"
        prefix = name + weapon
        if kind.startswith("low"):
            return cell(prefix+"crouch"+str(index), True)
        action = kind.split("_")[-1]
        if action == "shoot":
            return cell(prefix+"shoot"+str(index), False, game["animation"]["actions"]["reach"])
        if action in ("win", "up"):
            return cell(prefix+action+str(index))
        if action == "land":
            return cell(name+"smgland")
        if action in ("run","fire","jump"):
            lower = stride((16,19,23)[index] if action == "jump" else index*2)
            if weapon == "smg" and action != "fire":
                return lower
            upper = cell(prefix+("shoot1" if action == "fire" else "base")).copy()
            upper.paste(lower.crop((0,25,32,40)), (0,25))
            return upper
        if action == "idle":
            return cell(prefix+"base")
        raise ValueError("unmapped crew pose " + kind)

    poses = [pose(k,n) for k,n in pose_order(game)]
    seated = poses[0].copy()
    seated.paste((0,0,0,0),(0,21,32,40))
    poses.insert(17,seated)
    ids, _ = indexed(poses)
    if len(ids) != 89 or any(not p.any() for p in ids) or len({p.tobytes() for p in ids[1:9]}) != 8:
        raise ValueError("incomplete selectable crew animation")
    return ids, words([0] + palette([bytes.fromhex(c) for c in actor['colors']]))


def second_color(palette):
    """A cooler uniform for a duplicate P2. Keep highlights and skin warm."""
    result = []
    for entry in np.frombuffer(palette,dtype="<u2"):
        v = int(entry)
        r,g,b = v & 31, (v >> 5) & 31, v >> 10
        if max(r,g,b) >= 6 and not (r >= 24 and g >= 15 and b < g):
            r,g,b = (b*3)//4, min(31, g+4), min(31, r+8)
        result.append(r | g << 5 | b << 10)
    return words(result)


def compile_crew(root, game, spec, blobs):
    roster = spec["roster"]
    if pin(root,roster["atlas"]) != roster["pin"]:
        raise ValueError("$.gallery.roster: pinned atlas changed")
    data = dict(crewlabels=labels(spec))
    colors = [blobs["colors"][256:288], blobs["colors"][288:320]]
    # The two resident neutral cells live in slots 0 and 13 of the OBJ sheet.
    def body(slot):
        start = (slot//4)*2048 + (slot%4)*128
        return b"".join(blobs["actors"][p:p+128] for p in range(start,start+2048,512))
    idle = [body(0),body(13)]
    for i, actor in enumerate(roster["extras"],2):
        poses, palette = alternate(root, game, roster, actor)
        colors.append(palette)
        data[f"tops{i}"] = b"".join(tiles(p[:8]) for p in poses)
        idle.append(tiles(poses[0][8:]))
        data[f"motion{i}"] = b"".join(tiles(p[8:]) for p in poses[1:57])
        data[f"motionext{i}"] = b"".join(tiles(p[8:]) for p in poses[57:])
    data["crewidle"] = b"".join(idle)
    data["crewpal"] = b"".join(colors + [second_color(row) for row in colors])
    return data


def verify(game, spec, blobs):
    if game["animation"]["height"] != 40 or not game.get("patrol",{}).get("specials"):
        raise ValueError("$.gallery.roster: needs the 40px patrol pose cache")
    if blobs.get("crewlabels") != labels(spec):
        raise ValueError("crew names disagree with gallery")
    for name, size in SIZES.items():
        if len(blobs.get(name,b"")) != size:
            raise ValueError(f"selectable crew {name}: expected {size} bytes")
    for i in (0,1):
        for key in ("motion","motionext","tops"):
            if len(blobs[key+str(i)]) != SIZES[key+"2"]:
                raise ValueError("incompatible selectable crew cache")
