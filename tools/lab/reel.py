"""Make a 4:3 film strip from native video and the audio in the ten cartridges."""
import json
import numpy as np
from PIL import Image
from pathlib import Path
import tempfile

from native import LUNA, run, inspect_rom
from play import inputs
from .capture import resolution, verify
from review import RATE, DISPLAY, video, require_encoder


def checked_rom(package, row):
    rom = package / row["rom"]
    if not row["ok"] or rom.parent != package or inspect_rom(rom) != row["cartridge"]:
        raise ValueError("demo differs from manifest")
    return rom


def comparison(reference, scenes):
    earlier = json.loads((reference/"report.json").read_text())
    if not earlier["ok"]:
        raise ValueError("comparison requires a tested reference")
    pairs = {}
    for scene in scenes:
        old = next((s for s in earlier["scenes"] if s["id"]==scene["id"]),None)
        if not old or old["replay"] != scene["replay"]:
            raise ValueError(f"{scene['id']}: reference requires the same controller replay")
        pairs[scene["id"]] = checked_rom(reference, old), old
    return pairs


def differences(folder, start, length, old, new):
    """Compare lossless emulator output before resampling or encoding."""
    def pixels(which, row, frame):
        with Image.open(folder/which/f"frame_{frame:06d}.png") as im:
            rgb = np.asarray(im.convert("RGB"))
            verify(rgb,row,frame)
            return rgb
    changes = []
    for frame in range(start,start+length):
        a,b = pixels("before",old,frame),pixels("frames",new,frame)
        if a.shape != b.shape:
            raise ValueError("native reference geometry changed")
        changes.append(int(np.count_nonzero(np.any(a!=b,axis=2))))
    return dict(scene=new["id"],left=old["cartridge"]["sha256"],right=new["cartridge"]["sha256"],
                first=start,frames=length,changed_frames=sum(c>0 for c in changes),
                mean_changed_pixels=round(sum(changes)/length,2),
                most_changed_frame=start+changes.index(max(changes)),max_changed_pixels=max(changes),
                same_events=old.get("events")==new.get("events"))


def record(package, dest, reference=None):
    if dest.exists():
        raise ValueError("choose a new .mp4 path")
    if dest.suffix != ".mp4":
        raise ValueError("expected .mp4 path")
    report = json.loads((package / "report.json").read_text())
    if not report["ok"] or not report["scenes"]:
        raise ValueError("requires tested demo ROMs")
    ffmpeg = require_encoder()
    dest.parent.mkdir(parents=True, exist_ok=True)
    start, total = (137 if report.get("version", 1) >= 4 else 115), 0
    order = ["orbit", "night", "swell", "gold", "drift", "fault", "scope", "wave", "iris", "spark", "vector"]
    scenes = sorted(report["scenes"], key=lambda item: order.index(item["id"]))
    baseline = comparison(reference, scenes) if reference else {}
    measurements = []
    with tempfile.TemporaryDirectory(dir=dest.parent) as temp:
        folder = Path(temp)
        segments = []
        for i, s in enumerate(scenes):
            case = s["replay"]
            length = 252
            if report.get("version", 1) >= 3:
                # Cut on the final award before the scores return. The 0.3
                # reel retains its results and the driver's best-run ghost.
                end = s["events"][-1]["frame"]
                if s["id"]=="vector":
                    end += 68
                if report["version"] == 3:
                    end = case["frames"] if s["id"] == "night" else end + 46
                length = min(end, case["frames"]) - start
            total += length
            rom = checked_rom(package,s)
            with tempfile.TemporaryDirectory(dir=folder) as raw:
                d = Path(raw)
                run([LUNA,"state",rom,"--until-frame",str(case["frames"]),*resolution(s),
                     "--screenshot-frames",f"{start}..{start+length-1}","--screenshot-dir",d/"frames",
                     "--audio-out",d/"audio.wav","--out",d/"state.json",*inputs(case)])
                name = f"scene{i}.mp4"
                stream = ["-threads","1","-framerate",RATE,"-start_number",str(start),"-i"]
                sources = [*stream,d/"frames/frame_%06d.png"]
                filters = ["-vf","scale=1024:896:flags=neighbor,"+DISPLAY]
                if reference:
                    prior, old = baseline[s["id"]]
                    run([LUNA,"state",prior,"--until-frame",str(case["frames"]),*resolution(old),
                         "--screenshot-frames",f"{start}..{start+length-1}",
                         "--screenshot-dir",d/"before","--out",d/"prior.json",*inputs(case)])
                    measurements.append(differences(d,start,length,old,s))
                    sources = [*stream,d/"before/frame_%06d.png",*sources]
                    filters = ["-filter_complex",
                               "[0:v][1:v]hstack,scale=1792:672:flags=neighbor,setsar=1[pair]",
                               "-map","[pair]","-map","2:a"]
                video([*sources,"-ss",str((start-1)/float(RATE)),"-i",d/"audio.wav",*filters,
                       "-af",f"volume=2,afade=t=in:d=0.04,afade=t=out:st={length/float(RATE)-.1}:d=0.09",
                       "-shortest","-c:a","aac","-b:a","160k"], folder/name)
                segments.append(f"file '{name}'")
        (folder/"list.txt").write_text("\n".join(segments)+"\n")
        run([ffmpeg,"-nostdin","-v","error","-f","concat","-safe","1","-i",folder/"list.txt",
             "-c","copy","-movflags","+faststart",folder/"showcase.mp4"])
        (folder/"showcase.mp4").rename(dest)
    extra = {"comparisons": measurements, "audio": "right"} if reference else {}
    return dict(**extra, path=str(dest), frames=total, fps=float(RATE),
                aspect=[8,3] if reference else [4,3],
                scenes=[s["id"] for s in scenes], replays=[s["replay"] for s in scenes])
