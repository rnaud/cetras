"""Offline conversion of the Moon Tide artwork to indexed SNES layers."""
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image

from art import palette, words
from contract import digest
import ai


TARGET = dict(mode=2, raster=[256,224], display=[4,3], bg_tile=[8,8],
              colors_per_tile=15, skiff=dict(frames=3,cell=[96,64],fit=[78,64],objects=6),
              fish=dict(frames=3,cell=[32,32],fit=[32,24],objects=1))


def background(source):
    # Seed one ramp for each part of the illustration. Every 8x8 tile can
    # choose any ramp. Reserve color zero in each for transparent pixels.
    if source.width*3!=source.height*4:
        raise ValueError("harbor artwork must match the 4:3 display")
    rgb = np.asarray(source.convert("RGB").resize((256,224), Image.Resampling.LANCZOS))
    boxes = [(24,10,94,88), (86,8,165,88), (0,84,140,124), (175,20,202,92),
             (164,76,255,132), (0,130,95,190), (115,136,256,224), (180,126,256,173)]
    costs, indices, colors = [],[],[]
    for l,t,r,b in boxes:
        q = Image.fromarray(rgb[t:b,l:r]).quantize(15)
        pal = np.array(q.getpalette()[:45]).reshape(15,3)
        colors.extend([0]+palette(pal))
        inks = ((pal>>3)*255+15)//31
        err = np.stack([np.sum((rgb.astype(np.int32)-c)**2,axis=2) for c in inks],axis=2)
        costs.append(err.min(axis=2).reshape(28,8,32,8).sum(axis=(1,3)))
        indices.append(err.argmin(axis=2)+1)
    bank = np.argmin(costs,axis=0)
    chosen = np.repeat(np.repeat(bank,8,axis=0),8,axis=1)
    result = np.take_along_axis(np.stack(indices),chosen[None,:,:],axis=0)[0]
    return words(colors), (chosen*16+result).astype("uint8").tobytes()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def original(root, name, job):
    req = json.loads((root/"request.json").read_text())
    data = (root/"source.png").read_bytes()
    info = json.loads((root/"receipt.json").read_text())
    if req != job["request"] or info != dict(request_sha256=digest(req),model=ai.MODEL,source_sha256=sha(data)):
        raise ValueError(f"changed {name} artwork or request")
    with Image.open(root/"source.png") as image:
        rgb = image.convert("RGB")
        info.update(format=image.format,size=list(image.size),request=req)
    return rgb,info


def actors(source):
    """Key before shrinking. Filter premultiplied color to avoid pink fringes."""
    if source.size != (1248,832):
        raise ValueError("review sprite crop coordinates before staging another layout")
    frames, ramps = [], []
    for row, (box,size,cell) in enumerate([((7,70,409,356),(78,64),(96,64)),
                                          ((17,501,399,753),(32,24),(32,32))]):
        rgba = []
        for i in range(3):
            l,t,r,b = box
            rgb = np.asarray(source.crop((l+i*416,t,r+i*416,b)),dtype=int)
            red,green,blue = rgb.transpose(2,0,1)
            key = (red-green>68) & (blue-green>60) & (blue>130)
            cut = np.dstack([rgb,(~key)*255]).astype("uint8")
            resized = Image.fromarray(cut).resize(size,Image.Resampling.LANCZOS)
            canvas = Image.new("RGBA",cell)
            canvas.paste(resized,((cell[0]-size[0])//2,(cell[1]-size[1])//2))
            rgba.append(np.asarray(canvas))
        data = np.stack(rgba)
        mask = data[:,:,:,3]>=117
        visible = data[:,:,:,:3][mask]
        quantized = Image.fromarray(visible[:,None,:]).quantize(15)
        ramps.extend([0]+palette(np.asarray(quantized.getpalette()[:45]).reshape(15,3)))
        indices = np.zeros(mask.shape,dtype='uint8')
        indices[mask] = np.asarray(quantized).flatten()+1
        if len({frame.tobytes() for frame in indices})!=3:
            raise ValueError("duplicate animation frames after quantization")
        frames.extend(indices)
    return words(ramps), b"".join(frame.tobytes() for frame in frames)


def stage(root, dest):
    from .paint import prepare
    jobs = prepare(root)["jobs"]
    if dest.exists():
        raise ValueError("choose a new staging directory")
    manifest = dict(version=1,scene="swell",sources={},files={},target=TARGET)
    data = {}
    for name,convert in (("harbor",background),("skiff",actors)):
        job = jobs[name]
        if not job.get("cached"):
            raise ValueError(f"missing cached {name}")
        image,info = original(Path(job["folder"]),name,job)
        manifest["sources"][name] = info
        data[name+".pal"],data[name+".idx"] = convert(image)
    dest.mkdir(parents=True)
    for name,blob in data.items():
        ai._keep(dest/name,blob)
        manifest["files"][name] = sha(blob)
    ai._keep(dest/"pack.json",(json.dumps(manifest,indent=2)+"\n").encode())
    return dict(folder=str(dest),manifest=manifest)


def read(root):
    manifest = json.loads((root/"pack.json").read_text())
    if manifest.get("version")!=1 or manifest.get("scene")!="swell":
        raise ValueError("expected a Moon Tide version 1 art pack")
    if manifest.get("target") != TARGET:
        raise ValueError("unexpected target dimensions for the Moon Tide ROM")
    for name in ("harbor","skiff"):
        source = manifest["sources"][name]
        if (source["model"] != ai.MODEL or source["request"]["model"] != ai.MODEL
                or digest(source["request"]) != source["request_sha256"]):
            raise ValueError("changed Nano Banana 3 provenance")
    data = {}
    for name,size in (("harbor.pal",256),("harbor.idx",256*224),("skiff.pal",64),
                      ("skiff.idx",3*(96*64+32*32))):
        blob = (root/name).read_bytes()
        if len(blob)!=size or sha(blob)!=manifest["files"][name]:
            raise ValueError(f"changed art pack file {name}")
        data[name] = blob
    if max(data["skiff.idx"])>15 or max(data["harbor.idx"])>127:
        raise ValueError("palette index outside SNES budget")
    if not all(b&15 for b in data["harbor.idx"]):
        raise ValueError("transparent hole in the painted background")
    if any(max(np.frombuffer(data[name],dtype="<u2"))>32767 for name in ("harbor.pal","skiff.pal")):
        raise ValueError("expected BGR555")
    return manifest,data


def planes(data):
    indexed = np.frombuffer(data["harbor.idx"],dtype="uint8").reshape(224,256)
    banks = indexed>>4
    if not np.array_equal(banks,banks[::8,::8].repeat(8,0).repeat(8,1)):
        raise ValueError("multiple palettes inside one background tile")
    for water in [True,False]:
        pixels = indexed&15
        if water:
            pixels[:136] = 0
            # The vertical offset can expose a few extra lines at the bottom.
            # Repeat the final tile row in the map without consuming new CHR.
            yield np.vstack([pixels,pixels[-8:]]),np.vstack([banks[::8,::8],banks[-8::8,::8]])
        else:
            pixels[144:] = 0
            yield pixels,banks[::8,::8]


def sheet(data,base):
    atlas = np.zeros((256,128),dtype="uint8")
    atlas[:128] = base
    poses = np.frombuffer(data["skiff.idx"],dtype="uint8")
    for y,pose in zip((128,192,64),poses[:18432].reshape(3,64,96)):
        atlas[y:y+64,:96] = pose
    for y,fish in zip((128,160,192),poses[18432:].reshape(3,32,32)):
        atlas[y:y+32,96:] = fish
    # Derive the reflection from the actual hull and lantern. The top edge
    # intersects the skiff, so water breaks across its last few pixel rows.
    boat = poses[:6144].reshape(64,96)
    for j,(x,y) in enumerate(((96,64),(96,96),(96,224))):
        atlas[y:y+32,x:x+32] = reflection(boat)[:,j*32:j*32+32]
    # 8-pixel stretches of fishing line. Flip X for a negative slope.
    atlas[8:16,:72] = 0
    for step in range(9):
        for row in range(8):
            atlas[8+row,step*8+(row*step+2)//8] = 5
    return atlas


def reflection(boat):
    # Sample the same head-on waterline in all three poses. Compress vertically
    # with distance. Break the image into streaks instead of a second solid boat.
    y,x = np.indices((32,96))
    u = x + np.rint((1+y/7)*np.sin(y*1.85+.04*x)+np.sin(.18*x+.65*y)).astype(int)
    v = np.clip(62-(y*7//4),0,63)
    mirror = boat[v,u.clip(0,95)].copy()
    holes = (np.sin(.33*x+2.1*y)+np.cos(.12*x-.83*y) < y/16-1.3)
    mirror[holes | (y%7==5)] = 0
    # The reflected lantern is warmer and stretches further than the wood.
    glint = (abs(u-19)<(2+(y%3))) & (y>4) & (y%4!=0)
    mirror[glint] = np.where(y[glint]%3==0,1,3)
    # Thin curls of foam hide the bottom edge of the boat.
    crest = np.abs(y-3-np.rint(np.sin(x*.26)+np.sin(x*.62)))<1
    mirror[crest & (x>9) & (x<87) & (np.sin(.34*x)>-.5)] = 4
    return mirror


def night_inks(data):
    # Object palettes 4..7 can participate in SNES colour math. The boat uses
    # palette 1, keeping the above-water actor opaque even at the waterline.
    raw = np.frombuffer(data["skiff.pal"],dtype="<u2").astype(int)
    rgb = np.stack([(raw>>s&31)*8 for s in (0,5,10)],axis=1)
    boat = rgb[:16]
    shade = (1-boat.max(axis=1,keepdims=True)/255)**1.3
    lit = boat*(1-shade*np.array([.78,.42,.30]))+shade*np.array([0,3,33])
    submerged = rgb[16:]*[1.31,1.21,1.24]+[0,15,15]
    mirror = lit*[.68,.55,.73]+[0,8,13]
    mirror[1:5] = [[255,231,137],[164,154,126],[238,135,56],[182,236,242]]
    def pack(row):
        row = row.clip(0,255).astype(int)
        row[0] = 0
        return palette(row)
    return pack(lit),pack(submerged),pack(mirror),pack(rgb[16:])
