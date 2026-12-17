"""Prepare and cache reference-based Nano Banana 3 redraws independently of builds."""
from hashlib import sha256
from io import BytesIO
import json
import re

import numpy as np
from PIL import Image

import ai
from art import compile_art, canopy, hoist_tiles
from contract import digest, merge
from motion import ORDER, actor_frames, parse_candidate, pin
from pixels import Sheet


def png(image):
    out = BytesIO()
    image.save(out, format="PNG")
    return out.getvalue()


def grid(images, columns, width, height, zoom):
    if len(images) % columns:
        raise ValueError("incomplete reference sheet")
    out = Image.new("RGB", (columns * width, height * (len(images) // columns)), "#ff00ff")
    for i, image in enumerate(images):
        w, h = image.size
        if w > width or h > height:
            raise ValueError("reference cell overflow")
        out.paste(image, (width * (i % columns) + (width - w) // 2,
                          height * (i // columns) + (height - h) // 2), image)
    return out.resize((out.width * zoom, out.height * zoom), Image.Resampling.NEAREST)


def rgba(data, colors):
    palette = [[0, 0, 0, 0]] + [list(bytes.fromhex(c)) + [255] for c in colors]
    return Image.fromarray(np.asarray(palette, dtype=np.uint8)[data])


def obj_pixels(blobs):
    # Invert the SNES bitplane layout. This keeps references tied to the ROM art.
    packed = np.frombuffer(blobs["actors"], dtype=np.uint8).reshape(-1, 2, 8, 2)
    bits = np.unpackbits(packed.transpose(0, 2, 1, 3).reshape(-1, 8, 1, 4), axis=2)
    cells = (bits << np.arange(4)).sum(axis=3)
    return cells.reshape(32, 16, 8, 8).transpose(0, 2, 1, 3).reshape(256, 128)


def ramp(words):
    return [bytes(((int(c) >> s) & 31) * 255 // 31 for s in (0, 5, 10)).hex()
            for c in words]


def props(game, root, kind):
    blobs = compile_art(game, root)
    data = obj_pixels(blobs)
    colors = np.frombuffer(blobs["colors"], dtype="<u2")
    if kind == "vehicle":
        car = data[192:224, 64:128]
        return grid([rgba(car, ramp(colors[161:176]))], 1, 80, 48, 10)
    if kind == "platforms":
        images = []
        for material in ("awning", "timber"):
            panel = np.zeros((56, 256), dtype=np.uint8)
            palette = [0] * 128
            canopy(panel, palette, (0, 47, 128), material)
            start = 96 if material == "awning" else 112
            images.append(rgba(panel[:9, :48], ramp(palette[start+1:start+16])))
        deck = data[80:88, 96:120]
        if "hoist" not in blobs:
            data[80:88, 96:120] = 0
            hoist_tiles(data)
        images.append(rgba(np.hstack((deck, deck[:, ::-1])), ramp(colors[193:208])))
        return grid(images, 1, 60, 20, 14)
    cells = [rgba(data[y:y+8, x:x+8], ramp(colors[193:208]))
             for y in (224, 232) for x in range(32, 64, 8)]
    return grid(cells, 4, 16, 16, 16)


def reference(game, root, item):
    kind = item["kind"]
    if kind == "actor":
        player = item["player"]
        colors = game["palettes"][player]
        cells = [rgba(ids, colors) for ids in actor_frames(game, root, player)]
        # Three rows of six. The extra idle is a scale and consistency check.
        return grid(cells + [cells[0]], 6, 42, 56, 4)
    if kind in ("lamps", "backdrop"):
        key = game["art"][item["slot"]]
        source = Sheet(root / (key + ".pixels.json"))
        if kind == "lamps":
            cells = [source.rgba(k) for k in ("off", "on")]
            if item.get("markers"):
                blobs = compile_art(game, root)
                data = obj_pixels(blobs)
                palette = ramp(np.frombuffer(blobs["colors"], dtype="<u2")[193:208])
                marks = [rgba(data[y:y+8, x:x+8], palette)
                         for y, x in ((232, 32), (224, 32), (224, 40))]
                out = Image.new("RGB", (80, 52), "#ff00ff")
                out.paste(grid(cells, 2, 40, 40, 1), (0, 0))
                out.paste(grid(marks, 3, 24, 12, 1), (4, 40))
                return out.resize((1200, 780), Image.Resampling.NEAREST)
            return grid(cells, 2, 40, 40, 12)
        image = source.rgba("base")
        bg = Image.new("RGB", image.size, "#ff00ff")
        bg.paste(image, mask=image)
        return bg.resize((image.width * 4, image.height * 4), Image.Resampling.NEAREST)
    if kind in ("vehicle", "platforms", "icons"):
        return props(game, root, kind)
    raise ValueError("unknown redraw kind")


def plan(game, root, item):
    ref = png(reference(game, root, item))
    prompt = ("Redraw the supplied game art as polished original hand-pixelled 16-bit "
              "SNES production art. Keep its visual identity and exact layout. Crisp pixel "
              "clusters, readable silhouette and few colors. No lettering, watermark, "
              "grid lines, borders, blur, antialiasing or stray marks. " + item["direction"])
    if item["kind"] != "backdrop":
        prompt += (" Strictly flat pure #ff00ff magenta background in every empty pixel, "
                   "including gutters. No cast shadows. Keep generous space around every cell.")
    if item["kind"] == "actor":
        prompt += (" Exactly 18 individual full body sprites in SIX columns and THREE rows. "
                   "Match the reference pose by pose in this order: idle, run 1-5 / "
                   "run 6-8, ascending, airborne, descending / cheer, idle blink, idle breath, "
                   "crouched landing, second cheer, idle. Keep the same head size, face and "
                   "outfit. Face right throughout. Respect the compressed landing stance. "
                   "Palette: " + ", ".join(game["palettes"][item["player"]]) + ".")
    spec = dict(version=1, model=ai.MODEL, prompt=prompt, ratio=item["ratio"],
                reference_sha256=sha256(ref).hexdigest(), kind=item["kind"])
    return spec, ref


def stage_actor(game, root, item, folder, raw, token):
    """Build a proposed atlas from the 17 playable cells. Keep source art intact."""
    if item["kind"] != "actor":
        raise ValueError("--stage-actor needs an actor job")
    player = item["player"]
    original = actor_frames(game, root, player)
    palette = game["palettes"][player]
    spec = dict(grid=(6, 3), indices=list(range(len(ORDER))), player=player, clip="poses",
                height=original[0].shape[0], palette=palette,
                bounds=[rgba(frame, palette).getbbox() for frame in original])
    with Image.open(raw) as source:
        atlas, errors = parse_candidate(spec, source.convert("RGBA"))
    dest = folder / "candidate"
    dest.mkdir(exist_ok=True)
    name = "nb3_" + token[:20]
    ai._keep(dest / (name + ".png"), raw.read_bytes())
    ai._keep(dest / (name + ".json"), (json.dumps(atlas, indent=2) + "\n").encode())
    lock = pin(dest, name)
    actor = {}
    for i, (clip, index) in enumerate(ORDER):
        entries = actor.setdefault(clip, [None] * len(game["animation"][player][clip]))
        entries[index] = dict(atlas=name, frame=f"cell{i}", pin=lock)
    # Removing a historical manual overlay is part of the proposed edit only.
    if "details" in game["animation"][player]:
        actor["details"] = None
    patch = dict(animation={player: actor})
    trial = merge(game, patch)
    poses = actor_frames(trial, dest, player)
    for (clip, index), pose in zip(ORDER, poses):
        if clip in ("idle", "run") and np.count_nonzero(pose.any(axis=1)) < 38:
            raise ValueError(f"{player}.{clip}[{index}] below 38 occupied rows")
    sheet = grid([rgba(frame, palette) for frame in poses + [poses[0]]], 6, 42, 56, 4)
    ai._keep(folder / "review.png", png(sheet))
    ai._keep(dest / "patch.json", (json.dumps(patch, indent=2) + "\n").encode())
    return dict(directory=str(dest), patch=patch, palette_rmse=errors,
                review=str(folder / "review.png"), revision=digest(game))


def run(project, game, out=None, generate=None, recipes=None, stage_actor_job=None):
    """Stage proposals. One invocation may request at most one image."""
    manifest = json.loads((recipes or project / "redraw.json").read_text())
    if manifest.get("version") != 1 or not manifest.get("jobs"):
        raise ValueError("expected version 1 redraw jobs")
    jobs = manifest["jobs"]
    selected = generate if generate is not None else stage_actor_job
    if generate is not None and stage_actor_job is not None:
        raise ValueError("generation and staging are separate")
    if selected is not None and (selected not in jobs or out is None):
        raise ValueError("choose a listed job and --out")
    result = {}
    sent = False
    for name, item in jobs.items():
        if not re.fullmatch("[a-z][a-z0-9_]{0,47}", name):
            raise ValueError("invalid redraw job name")
        if selected is not None and name != selected:
            continue
        if not all(slot in game["art"] and game["art"][slot] == key
                   for slot, key in item.get("requires", {}).items()):
            raise ValueError(f"{name}: wrong district for reference")
        spec, ref = plan(game, project / "art", item)
        token = digest(spec)
        job = result[name] = dict(request=spec, request_sha256=token)
        if out is None:
            continue
        folder = out / (name + "-" + token[:20])
        folder.mkdir(parents=True, exist_ok=True)
        job["folder"] = str(folder)
        ai._keep(folder / "reference.png", ref)
        ai._keep(folder / "request.json", (json.dumps(spec, indent=2) + "\n").encode())
        raw = folder / "source.png"
        receipt = folder / "receipt.json"
        lock = folder / "pending"
        if receipt.exists() or raw.exists():
            if not receipt.is_file() or not raw.is_file():
                raise ValueError(f"{name}: incomplete cache, inspect before retrying")
            info = json.loads(receipt.read_text())
            if info != dict(source_sha256=sha256(raw.read_bytes()).hexdigest(),
                            request_sha256=token, model=ai.MODEL):
                raise ValueError(f"{name}: cached source or receipt changed")
            job.update(cached=True, **info)
        elif generate is not None:
            # Keep an ambiguous request locked after a timeout or interrupted write.
            with lock.open("x") as f:
                f.write(token)
            data = ai.request_image(spec, [ref])
            ai._keep(raw, data)
            info = dict(source_sha256=sha256(data).hexdigest(), request_sha256=token,
                        model=ai.MODEL)
            ai._keep(receipt, (json.dumps(info, indent=2) + "\n").encode())
            lock.unlink()
            sent = True
            job.update(cached=False, **info)
        if raw.exists():
            with Image.open(raw) as image:
                if image.format not in ("PNG", "JPEG", "WEBP") or max(image.size) > 4096:
                    raise ValueError("expected a single image up to 4096 pixels per side")
                image.verify()
        if stage_actor_job is not None:
            if not receipt.is_file():
                raise ValueError("no cached provider response for this reference")
            job["candidate"] = stage_actor(game, project / "art", item, folder, raw, token)
    return dict(jobs=result, sent=sent, accepted=False)
