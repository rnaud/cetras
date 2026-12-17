"""Replay released samples, keeping both SNES high-resolution subpixels."""
import hashlib
import json
from pathlib import Path
import tempfile

import numpy as np
from PIL import Image

from native import LUNA, run
from play import inputs


def resolution(scene):
    return ["--native-res"] if scene.get("mode") in (5,6) else []


def verify(rgb, row, frame):
    """Match archival Luna hashes in 5-bit colour before converting to 8-bit."""
    expected = row.get("pixels",{}).get(str(frame))
    size = list(rgb.shape[1::-1])
    measured = dict(size=size,sha256=hashlib.sha256(rgb.tobytes()).hexdigest())
    check = measured["sha256"]
    if resolution(row):
        if size!=[512,448]:
            raise ValueError("expected 512x448 high-resolution output")
        if row.get("ppu",{}).get("setini",0)&1:
            raise ValueError("interlaced capture needs separate field checks")
        if not np.array_equal(rgb[::2],rgb[1::2]):
            raise ValueError("non-interlaced scanline pairs differ")
        left,right = rgb[::2,::2],rgb[::2,1::2]
        measured["different_pairs"] = int(np.count_nonzero(np.any(left!=right,axis=2)))
        if row.get("capture_size")==[256,224]:
            values = ((left>>3)+(right>>3))>>1
            folded = (values<<3)|(values>>2)
            check = measured["folded_sha256"] = hashlib.sha256(folded.tobytes()).hexdigest()
    elif size!=[256,224]:
        raise ValueError("expected standard 256x224 output")
    if expected and check!=expected:
        raise ValueError(f"{row['id']} frame {frame} differs from the tested replay")
    return measured


def capture(package,scene,dest):
    from .reel import checked_rom
    if dest.exists():
        raise ValueError("choose a new capture directory")
    doc = json.loads((package/"report.json").read_text())
    rows = [s for s in doc["scenes"] if scene in ("all",s["id"])]
    if not doc.get("ok") or not rows:
        raise ValueError("capture needs a tested release containing the selected scene")
    dest.parent.mkdir(parents=True,exist_ok=True)
    result = dict(version=1,emulator=run([LUNA,"--version"]).strip(),scenes=[])
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        stage = Path(tmp)/"samples"
        for row in rows:
            name = row["id"]
            rom = checked_rom(package,row)
            frames = sorted(int(k) for k in row["pixels"])
            if not frames or row["still_frame"] not in frames or rom.name!=name+".sfc":
                raise ValueError("missing release samples or unexpected scene ID")
            folder = stage/name
            folder.mkdir(parents=True)
            args = [arg for n in frames for arg in ("--screenshot-frames",f"{n}..{n}")]
            run([LUNA,"state",rom,"--until-frame",str(row["replay"]["frames"]),
                 *resolution(row),*args,"--screenshot-dir",folder,"--out",Path(tmp)/"state.json",
                 *inputs(row["replay"])])
            samples = {}
            for n in frames:
                with Image.open(folder/f"frame_{n:06d}.png") as image:
                    samples[n] = verify(np.asarray(image.convert("RGB")),row,n)
            if resolution(row) and not any(s["different_pairs"] for s in samples.values()):
                raise ValueError("no distinct horizontal samples across the replay")
            result["scenes"].append(dict(id=name,mode=row["mode"],rom=row["cartridge"]["sha256"],
                                         still=row["still_frame"],samples=samples))
        (stage/"report.json").write_text(json.dumps(result,indent=2)+"\n")
        stage.rename(dest)
    return dict(ok=True,report=str(dest/"report.json"),scenes=[
        dict(id=row["id"],verified=len(row["samples"]),
             still=str(dest/row["id"]/f"frame_{row['still']:06d}.png"),
             **row["samples"][row["still"]]) for row in result["scenes"]])
