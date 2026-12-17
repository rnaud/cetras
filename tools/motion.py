"""Offline pose manifests, stable sprite indexing and native-size inspection."""

from functools import lru_cache
import hashlib
import io
import json
from pathlib import Path
import tempfile

import numpy as np
from PIL import Image

from pixels import Sheet
from contract import ACTION_CLIPS, ART, CLIPS, DETAILS, HEAVY_CLIPS, SPREAD_CLIPS, digest, merge, validate

# Preserve the original character IDs. Runtime slots 12 and 25 cache each
# player's selected body from ROM. The patrol profile streams most poses.
ORDER = (
    [("idle", 0)]
    + [("run", i) for i in range(8)]
    + [("jump", i) for i in range(3)]
    + [("win", 0), ("idle", 1), ("idle", 2), ("land", 0), ("win", 1)]
)

def extra_clips(game):
    actions = game["animation"].get("actions")
    if not actions:
        return {}
    low = actions.get("low", {}).get("p1", {})
    return {**ACTION_CLIPS, **(HEAVY_CLIPS if "heavy" in actions else {}),
            **(SPREAD_CLIPS if "spread" in actions else {}),
            **{k: 2 for k in ("low", "low_heavy", "low_spread") if k in low}}


def pose_order(game):
    return ORDER + [(key, i) for key, count in extra_clips(game).items() for i in range(count)]


def upright(clip):
    return not clip.startswith("low") and clip not in ("jump", "land", "win", "heavy_jump", "heavy_land", "spread_jump", "spread_land")


def clip_path(player, name, index):
    prefix = "actions.heavy." if name in HEAVY_CLIPS else "actions." if name in ACTION_CLIPS else ""
    if name in SPREAD_CLIPS:
        prefix = "actions.spread."
    if name.startswith("low"):
        prefix = "actions.low."
    return f"$.animation.{prefix}{player}.{name}[{index}]"


def pin(root, key):
    return digest(
        [
            hashlib.sha256((root / (key + ext)).read_bytes()).hexdigest()
            for ext in (".png", ".json")
        ]
    )


def unkey(im):
    rgba = np.array(im)
    r, g, b, a = rgba.transpose(2, 0, 1)
    a[(r > 185) & (g < 85) & (b > 185)] = 0
    return Image.fromarray(rgba)


def fit(cel, ax, ay, scale, height=32, scale_x=None, origin=16):
    sx = scale if scale_x is None else scale_x
    w, h = cel.size
    size = (round(w * sx), round(h * scale))
    if min(size) < 1 or size[0] > 32 or size[1] > height:
        raise ValueError(f"invalid 32x{height} sprite scale")
    left, top = origin - round(ax * sx), height - round(ay * scale)
    if origin != 16:
        # Half-column ties can round the anchor down and total width up.
        left = min(left, 32 - size[0])
    if min(left, top) < 0 or left + size[0] > 32 or top + size[1] > height:
        raise ValueError(f"anchor clips a 32x{height} sprite")
    out = Image.new("RGBA", (32, height))
    out.paste(cel.resize(size, Image.Resampling.LANCZOS), (left, top))
    return out


def loader(root, height=32):
    @lru_cache(None)
    def sheet(key):
        with Image.open(root / (key + ".png")) as im:
            image = im.convert("RGBA")
        return (
            image,
            json.loads((root / (key + ".json")).read_text())["frames"],
            pin(root, key),
        )

    def load(ref, low=False, reach=0):
        im, entries, hashcode = sheet(ref["atlas"])
        if "pin" in ref and ref["pin"] != hashcode:
            raise ValueError("sprite or atlas changed after staging")
        f = entries[ref["frame"]]
        x, y, w, h, ax, ay = [f[k] for k in ("x", "y", "w", "h", "ax", "ay")]
        crop = ref.get("crop_below_anchor", False)
        if not all(type(i) is int for i in (x, y, w, h, ax, ay)) or not (
            0 <= x < x + w <= im.width
            and 0 <= y < y + h <= im.height
            and 0 <= ax <= w
            and ay == h - int(crop)
            and ay > 0
            and (not crop or ref.get("pin"))
        ):
            raise ValueError("invalid atlas bounds or foot anchor")
        # Some source strides include a single row below the foot line.
        h = ay
        cel = im.crop((x, y, x + w, y + h))
        native = f.get("nativeHeight")
        if reach:
            if native is not None:
                raise ValueError("reach requires an unscaled source pose")
            # Put the foot nearer the trailing edge. The matching OAM shift
            # preserves its world position, including when facing left.
            origin = 16 - reach
            sx = min(0.7, origin / max(1, ax), (32 - origin) / max(1, w - ax))
            return fit(cel, ax, ay, height / h, height, sx, origin), False
        if native is not None:
            if (
                not ref.get("pin")
                or type(native) is not int
                or not 8 <= native <= height
            ):
                raise ValueError("staged sprite needs a pin and valid native height")
            return fit(unkey(cel), ax, ay, native / h, height), True
        if height == 48:
            # Fit height independently. The asymmetric reach of a long pose
            # must never pull the whole head down toward the shoulders.
            sy = min(0.75, (32 if low else height) / h)
            sx = min(sy * 6 / 7, 16 / max(ax, w - ax))
            return fit(cel, ax, ay, sy, height, sx), False
        if height == 40:
            # At 4:3 a pixel spans 7/6 as much width as height. Preserve the
            # foot anchor and allow extra room for asymmetric outstretched poses.
            # Preserve the web game's 52/64 stance ratio and the boot anchor.
            sy = min(0.625, (32 if low else height) / h, 32 * 7 / (6 * w))
            sx = min(sy * 6 / 7, 16 / max(ax, w - ax))
            return fit(cel, ax, ay, sy, height, sx), False
        return fit(cel, ax, ay, min(0.5, 32 / h, 32 / w)), False

    return load


def defaults(game, root):
    """Bootstrap both locks from the original 13-pose quantizer, once."""
    load = loader(root)
    anim = dict(version=1, idle_ticks=18, land_ticks=4, win_ticks=18)
    palettes = {}
    for p, key in zip(("p1", "p2"), game["art"]["players"]):

        def refs(*keys):
            return [dict(atlas=key, frame=name) for name in keys]

        actor = dict(
            idle=refs("base", "idle1", "idle2"),
            run=[
                dict(atlas=game["art"]["runs"], frame=key + "run" + str(i))
                for i in range(0, 16, 2)
            ],
            jump=refs("jump0", "jump1", "jump2"),
            land=refs("land"),
            win=refs("win0", "win1"),
        )
        data = np.concatenate(
            [np.asarray(load(actor[k][i])[0]).reshape(-1, 4) for k, i in ORDER[:13]]
        )
        pixels = data[data[:, 3] >= 110, :3]
        if not len(pixels):
            raise ValueError(f"$.animation.{p}: empty reference")
        rgb = (
            Image.fromarray(pixels[:, None, :])
            .quantize(15, method=Image.Quantize.MEDIANCUT)
            .getpalette()[:45]
        )
        rgb.extend([0] * (45 - len(rgb)))
        ramp = [bytes(rgb[i : i + 3]).hex() for i in range(0, 45, 3)]
        actor["source_palette"] = ramp
        palettes[p] = game.get("palettes", {}).get(p, ramp)
        anim[p] = actor
    return dict(animation=anim, palettes=palettes)


def colors(ramp):
    return np.frombuffer(bytes.fromhex("".join(ramp)), dtype=np.uint8).reshape(15, 3)


def map_pose(cel, ramp):
    raw = np.asarray(cel)
    mask = raw[:, :, 3] >= 110
    pix = raw[mask, :3].astype(np.int32)
    if len(pix) < 32:
        raise ValueError("empty or undersized silhouette")
    dif = pix[:, None, :] - colors(ramp)[None, :, :]
    ids = np.zeros(mask.shape, dtype=np.uint8)
    ids[mask] = np.argmin((dif * dif).sum(axis=2), axis=1) + 1
    if len(np.unique(ids[mask])) < 3:
        raise ValueError("fewer than three visible palette entries")
    if not mask[-1].any():
        raise ValueError("feet do not touch the baseline")
    return ids


def detail_ref(root, name):
    validate(name, ART, "details.asset")
    raw = (root / (name + ".json")).read_bytes()
    return dict(asset=name, sha256=hashlib.sha256(raw).hexdigest())


def detail_layers(root, ref, height):
    """Resolve named, palette-indexed layers offline. No extra hardware objects."""
    raw = (root / (ref["asset"] + ".json")).read_bytes()
    if hashlib.sha256(raw).hexdigest() != ref["sha256"]:
        raise ValueError("detail asset changed after staging")
    spec = json.loads(raw)
    validate(spec, DETAILS)
    parts = {}
    for i, part in enumerate(spec["parts"]):
        rows = part["rows"]
        name = part["name"]
        if (
            name in parts
            or len(set(map(len, rows))) != 1
            or not any(r.strip(".") for r in rows)
        ):
            raise ValueError(f"parts[{i}]: duplicate name, uneven or empty rows")
        # -1 keeps the underlying pixel, 0 clears it, 1..15 are hardware colors.
        parts[name] = np.array(
            [[-1 if c == "." else int(c, 16) for c in row] for row in rows],
            dtype=np.int8,
        )
    by_frame = {}
    for i, item in enumerate(spec["placements"]):
        key = item["atlas"], item["frame"]
        if key in by_frame:
            raise ValueError(f"placements[{i}]: duplicate frame")
        by_frame[key] = []
        for j, layer in enumerate(item["layers"]):
            where = f"placements[{i}].layers[{j}]"
            if layer["part"] not in parts:
                raise ValueError(f"{where}: unknown part {layer['part']}")
            data = parts[layer["part"]]
            y, x = item["y"] + layer["dy"], item["x"] + layer["dx"]
            h, w = data.shape
            if x < 0 or y < 0 or x + w > 32 or y + h > spec["height"]:
                raise ValueError(f"{where}: clips a {spec['height']}-pixel cell")
            if height == 48 and spec["height"] == 40:
                # Scale the locked indexed details around the foot pivot.
                # Use the same sampling grid for all overlapping layers.
                left, right = (16 + round((v - 16) * 1.2) for v in (x, x + w))
                top, bottom = (round(v * 1.2) for v in (y, y + h))
                if right - left > 32:
                    raise ValueError(f"{where}: clips the 48-pixel pose")
                xx = np.floor((np.arange(left, right) + 0.5 - 16) / 1.2 + 16).astype(int)
                yy = np.floor((np.arange(top, bottom) + 0.5) / 1.2).astype(int)
                data = data[np.ix_(yy - y, xx - x)]
                x, y = max(0, min(left, 32 - data.shape[1])), top
            by_frame[key].append((x, y, data))
    return by_frame if height == spec["height"] or (height, spec["height"]) == (48, 40) else {}


def actor_frames(game, root, p, applied=None, *, actions=False):
    load = loader(root, game["animation"].get("height", 32))
    actor = game["animation"][p]
    height = game["animation"].get("height", 32)

    @lru_cache(None)
    def indexed_sheet(key):
        path = root / (key + ".pixels.json")
        if not path.exists():
            return None
        if (root / (key + ".png")).exists():
            raise ValueError("ambiguous indexed and PNG sources")
        return Sheet(path)

    layers = {}
    if "details" in actor:
        try:
            layers = detail_layers(
                root, actor["details"], game["animation"].get("height", 32)
            )
        except (OSError, ValueError) as exc:
            raise ValueError(f"$.animation.{p}.details: {exc}") from exc
    out = []
    for name, index in (pose_order(game) if actions else ORDER):
        action = name not in CLIPS
        path = clip_path(p, name, index)
        try:
            source = actor
            reach = 0
            if action:
                group = game["animation"]["actions"]
                source = group[p] if name in ACTION_CLIPS else group[name.split("_")[0]][p]
                if name in ("shoot", "heavy_shoot", "spread_shoot"):
                    reach = group.get("reach", 0)
            ref = source[name][index]
            sheet = indexed_sheet(ref["atlas"])
            if sheet is not None:
                if reach:
                    raise ValueError("reach requires an unscaled source pose")
                if "crop_below_anchor" in ref:
                    raise ValueError("indexed pose already has native bounds")
                if "pin" in ref and ref["pin"] != sheet.pin:
                    raise ValueError("indexed pose changed after staging")
                ids = sheet.frames[ref["frame"]].copy()
                if ids.shape != (height, 32) or not ids[-1].any():
                    raise ValueError(f"expected 32x{height} pose with a foot anchor")
                if np.count_nonzero(ids) < 32 or len(np.unique(ids[ids > 0])) < 3:
                    raise ValueError("undersized or flat indexed pose")
            else:
                cell, native = load(ref, name.startswith("low"), reach)
                ids = map_pose(
                    cell, game["palettes"][p] if native else actor["source_palette"]
                )
            parts = layers.get((ref["atlas"], ref["frame"]), [])
            if reach and parts:
                raise ValueError("reach cannot relocate fixed detail layers")
            for x, y, block in parts:
                h, w = block.shape
                region = ids[y : y + h, x : x + w]
                mask = block >= 0
                region[mask] = block[mask]
            if name.startswith("low") and (ids[:-32].any() or not ids[-1].any()):
                raise ValueError("low pose must fit the bottom 32 rows")
            if action:
                # Retain the accepted cap and face from the same stride phase.
                # The upward gesture crosses the head, so keep that source intact.
                rows = group[p].get("head_rows", 0)
                if height == 48:
                    rows = round(rows * 1.2)
                if rows and name not in ("up", "heavy_up", "spread_up") and upright(name):
                    running = name in ("fire", "heavy_run", "heavy_fire", "spread_run", "spread_fire")
                    head = out[index + 1 if running else 0][:rows]
                    if reach and head[:, :reach].any():
                        raise ValueError("reach clips the trailing edge of the head")
                    ids[:rows, :32 - reach] = head[:, reach:]
                    if reach:
                        ids[:rows, 32 - reach:] = 0
                if upright(name) and np.count_nonzero(ids.any(axis=1)) < 38:
                    raise ValueError("action requires at least 38 visible rows")
            if (parts or action) and (
                not ids[-1].any()
                or np.count_nonzero(ids) < 32
                or len(np.unique(ids[ids > 0])) < 3
            ):
                raise ValueError("details erased silhouette, colors or foot anchor")
            if applied is not None:
                applied.append(len(parts))
            out.append(ids)
        except (ValueError, KeyError, IndexError, OSError, TypeError) as exc:
            raise ValueError(f"{path}: {exc}") from exc
    return out


def framing(game, root, min_upright=None):
    """Measure indexed art before any occlusion, screen clipping or CRT overscan."""
    if "animation" not in game:
        raise ValueError("$.animation: framing requires an animation manifest")
    if min_upright is not None and not 1 <= min_upright <= 224:
        raise ValueError("--min-upright must be within 1..224")
    players, failures = {}, []
    for player in ("p1", "p2"):
        poses = []
        for (clip, index), data in zip(pose_order(game), actor_frames(game, root, player, actions=True)):
            y, x = np.nonzero(data)
            width = int(x.max() - x.min() + 1)
            height = int(y.max() - y.min() + 1)
            rows = int(np.count_nonzero(data.any(axis=1)))
            poses.append(
                dict(
                    clip=clip,
                    index=index,
                    width=width,
                    height=height,
                    visible_rows=rows,
                    opaque_pixels=len(y),
                    screen_width_pct=round(100 * width / 256, 2),
                    screen_height_pct=round(100 * height / 224, 2),
                )
            )
            if min_upright and upright(clip) and rows < min_upright:
                failures.append(
                    dict(path=clip_path(player, clip, index), visible_rows=rows)
                )
        players[player] = poses
    return dict(
        ok=not failures,
        revision=digest(game),
        raster=[256, 224],
        display_aspect=[4, 3],
        min_upright=min_upright,
        players=players,
        failures=failures,
    )


def native_rgba(data, ramp):
    # Expand the same 5-bit palette components that are sent to the PPU.
    rgb = colors(ramp) >> 3
    palette = np.zeros((16, 4), dtype=np.uint8)
    palette[1:, :3] = (rgb << 3) | (rgb >> 2)
    palette[1:, 3] = 255
    return Image.fromarray(palette[data])


def describe(game, root, p, review, details=None, indices=False):
    patch = {} if "animation" in game else defaults(game, root)
    if details:
        patch = merge(patch, {"animation": {p: {"details": detail_ref(root, details)}}})
    active = merge(game, patch)
    applied = []
    poses = actor_frames(active, root, p, applied, actions=True)
    if details and not any(applied):
        raise ValueError("no details match this player's height and source poses")
    ramp = active["palettes"][p]
    frames = []
    # Native indexed review, one row per clip with a visible baseline.
    height = poses[0].shape[0]
    clips = dict(CLIPS)
    clips.update(extra_clips(active))
    sheet = Image.new("RGBA", (8 * 36, len(clips) * (height + 4)), (22, 27, 45, 255))
    for row, name in enumerate(clips):
        for i in range(clips[name]):
            n = pose_order(active).index((name, i))
            data = poses[n]
            im = native_rgba(data, ramp)
            x, y = i * 36 + 2, row * (height + 4) + 1
            sheet.alpha_composite(im, (x, y))
            sheet.paste((183, 148, 88, 255), (x, y + height, x + 32, y + height + 1))
            frames.append(
                dict(
                    clip=name,
                    index=i,
                    id=n + int(name not in CLIPS),
                    detail_layers=applied[n],
                    bounds=list(im.getbbox()),
                    baseline=height,
                    footprint=np.flatnonzero(data[-1]).tolist(),
                    colors=len(np.unique(data)) - 1,
                    indexed_sha256=hashlib.sha256(data.tobytes()).hexdigest(),
                )
            )
            if indices:
                frames[-1]["rows"] = [
                    "".join(format(v, "x") for v in line) for line in data
                ]
    review.mkdir(parents=True, exist_ok=True)
    out = Path(tempfile.mkdtemp(prefix="motion-" + p + "-", dir=review))
    sheet.save(out / "native.png")
    sheet.resize((sheet.width * 4, sheet.height * 4), Image.Resampling.NEAREST).save(
        out / "zoom.png"
    )
    sheets = {}
    for clip in CLIPS:
        _, images = references(active, root, p, clip, None)
        candidate = out / (clip + ".png")
        candidate.write_bytes(images[1])
        sheets[clip] = str(candidate)
    if patch:
        (out / "animation.json").write_text(json.dumps(patch, indent=2) + "\n")
    return dict(
        revision=digest(game),
        player=p,
        palette=ramp,
        frames=frames,
        sheet=str(out / "native.png"),
        references=sheets,
        zoom=str(out / "zoom.png"),
        patch=str(out / "animation.json") if patch else None,
    )


def references(game, root, p, clip, index):
    if "animation" not in game:
        raise ValueError(
            "bootstrap the manifest with cetras animation and apply it first"
        )
    if not p or not clip:
        raise ValueError("pose requires --player and --clip")
    if index is not None and not 0 <= index < CLIPS[clip]:
        raise ValueError(f"$.animation.{p}.{clip}: invalid --index")
    ids = [index] if index is not None else list(range(CLIPS[clip]))
    cols = min(4, len(ids))
    rows = len(ids) // cols
    frames = actor_frames(game, root, p)
    ramp = game["palettes"][p]

    def png(im):
        buffer = io.BytesIO()
        im.resize((im.width * 4, im.height * 4), Image.Resampling.NEAREST).save(
            buffer, format="PNG"
        )
        return buffer.getvalue()

    def grid(items, width, height):
        cell = frames[0].shape[0] + 8
        margin = (cell - 32) // 2
        out = Image.new("RGBA", (cell * width, cell * height))
        for i, n in enumerate(items):
            out.alpha_composite(
                native_rgba(frames[n], ramp),
                (margin + cell * (i % width), 4 + cell * (i // width)),
            )
        return png(out)

    slots = [ORDER.index((clip, i)) for i in ids]
    images = [grid([0], 1, 1), grid(slots, cols, rows)]
    bounds = [list(native_rgba(frames[n], ramp).getbbox()) for n in slots]
    return dict(
        player=p,
        clip=clip,
        indices=ids,
        grid=[cols, rows],
        height=frames[0].shape[0],
        bounds=bounds,
        revision=digest(game),
        palette=ramp,
        reference_sha256=[hashlib.sha256(data).hexdigest() for data in images],
    ), images


def parse_candidate(spec, source):
    """Store only crop and anchor metadata. Keep the actual provider image unmodified."""
    cols, rows = spec["grid"]
    width, height = source.size
    if width < cols * 24 or height < rows * 24 or max(width, height) > 4096:
        raise ValueError(
            "pose sheet requires at least 24px per cell and at most 4096px per side"
        )
    entries = {}
    hashes = set()
    errors = []
    for i, idx in enumerate(spec["indices"]):
        path = f"$.animation.{spec['player']}.{spec['clip']}[{idx}]"
        row, col = divmod(i, cols)
        x, y = round(col * width / cols), round(row * height / rows)
        cell = unkey(
            source.crop(
                (
                    x,
                    y,
                    round((col + 1) * width / cols),
                    round((row + 1) * height / rows),
                )
            )
        )
        box = cell.getchannel("A").point(lambda a: 255 if a >= 110 else 0).getbbox()
        if not box:
            raise ValueError(f"{path}: missing silhouette")
        left, top, right, bottom = box
        if left < 1 or top < 1 or right >= cell.width or bottom >= cell.height:
            raise ValueError(f"{path}: leave a transparent gutter around each cell")
        w, h = right - left, bottom - top
        a0, b0, a1, b1 = spec["bounds"][i]
        target = b1 - b0
        expected = a1 - a0
        size = round(w * target / h)
        if h < cell.height * 0.4 or not 0.70 * expected <= size <= 1.30 * expected:
            raise ValueError(
                f"{path}: silhouette scale or aspect differs from reference"
            )
        # Keep the original pose's anatomical root, including asymmetric silhouettes.
        ax = round(w * (16 - a0) / expected)
        try:
            fitted = fit(cell.crop(box), ax, h, target / h, spec.get("height", 32))
            data = map_pose(fitted, spec["palette"])
        except ValueError as exc:
            raise ValueError(f"{path}: {exc}") from exc
        visible = data != 0
        delta = (
            np.asarray(fitted)[visible, :3].astype(np.int32)
            - colors(spec["palette"])[data[visible] - 1]
        )
        error = float(np.sqrt((delta**2).mean()))
        if error > 48:
            raise ValueError(f"{path}: palette error {error:.1f} exceeds 48 RGB levels")
        errors.append(round(error, 2))
        sha = hashlib.sha256(data.tobytes()).hexdigest()
        if sha in hashes:
            raise ValueError(f"{path}: duplicate indexed pose")
        hashes.add(sha)
        entries[f"cell{idx}"] = dict(
            x=x + left, y=y + top, w=w, h=h, ax=ax, ay=h, nativeHeight=target
        )
    return dict(frames=entries), errors


def runtime_frames(game, root, player):
    frames = actor_frames(game, root, player, actions=True)
    if "vehicle" in game:
        # Reuse each costume at full scale, stopping at the door sill.
        seated = frames[0].copy()
        seated[len(seated) - 19:] = 0
        frames.insert(len(ORDER), seated)
    return frames


def reload_at(trace, frame):
    """Mirror prepare_scroll's full reload, including its two blank frames.

    Compare the street camera even inside a room. The rendered pose at the
    end of frame N belongs to CPU tick N-2.
    """
    for tick in (frame - 2, frame - 3):
        a, b = trace.get(tick - 1, {}), trace.get(tick, {})
        if "street_camera" in a and "street_camera" in b:
            if a["street_camera"] // 8 > b["street_camera"] // 8 + 1:
                return True
    return False


def pixel_checks(game, root, trace, folder, selected, roster=None):
    """Compare clipped actor silhouettes against the emulator's actual BGR555 pixels.
    Apply P1 occlusion before comparing P2. Report nonstandard palettes separately.
    """
    frames = [runtime_frames(game, root, p) for p in ("p1", "p2")]
    ramps = [colors(game["palettes"][p]) >> 3 for p in ("p1","p2")]
    if roster:
        import crew
        from art import palette, words
        for actor in roster["extras"]:
            frames.append(crew.alternate(root,game,roster,actor)[0])
            ramps.append(colors(actor["colors"]) >> 3)
        clones = []
        for ramp in ramps:
            packed = words([0] + palette((ramp << 3).tolist()))
            tint = np.frombuffer(crew.second_color(packed), dtype="<u2")[1:]
            clones.append(np.stack([tint & 31, (tint >> 5) & 31, tint >> 10], axis=1))
    records = []
    skipped = []
    for n in sorted(selected):
        tick, display = trace.get(n - 2), trace.get(n - 1)
        if any(t and t.get("loading") for t in (tick, display)):
            skipped.append(dict(frame=n, reason="district change"))
            continue
        if reload_at(trace, n):
            with Image.open(folder / f"frame_{n:06d}.png") as im:
                if not im.convert("RGB").getbbox():
                    skipped.append(
                        dict(frame=n, reason="forced blank during street reload")
                    )
                    continue
        if not tick or not display or tick["transition"] or not tick["ticks"]:
            skipped.append(dict(frame=n, reason="startup or room transition"))
            continue
        with Image.open(folder / f"frame_{n:06d}.png") as im:
            output = np.asarray(im.convert("RGB")) >> 3
        used = np.zeros(output.shape[:2], dtype=bool)
        for i in range(tick["players"]):
            suffix = str(i + 1)
            pose = tick["frame" + suffix]
            actor = tick["hero"+suffix]-1 if roster else i
            ids = frames[actor][pose]
            if display["obj_flip" + suffix]:
                ids = ids[:, ::-1]
            yy, xx = np.nonzero(ids)
            pix = ids[yy, xx]
            xx += tick.get("draw" + suffix, tick["x" + suffix]) - tick["camera"] - 16
            yy += tick["y" + suffix] - ids.shape[0]
            inside = (xx >= 0) & (xx < 256) & (yy >= 0) & (yy < 224)
            yy, xx, pix = yy[inside], xx[inside], pix[inside]
            mask = ~used[yy, xx]
            used[yy, xx] = True
            if display["obj_palette" + suffix] != i or not mask.any():
                skipped.append(
                    dict(frame=n, player=i + 1, reason="alternate palette or hidden")
                )
                continue
            duplicate = roster and i and tick["hero1"] == tick["hero2"]
            expected = (clones if duplicate else ramps)[actor][pix[mask]-1]
            actual = output[yy[mask], xx[mask]]
            mismatch = int(np.any(expected != actual, axis=1).sum())
            records.append(
                dict(
                    frame=n,
                    player=i + 1,
                    pose=pose,
                    pixels=len(actual),
                    mismatch=mismatch,
                )
            )
    return dict(
        samples=records,
        skipped=skipped,
        pixels=sum(r["pixels"] for r in records),
        mismatch=sum(r["mismatch"] for r in records),
    )
