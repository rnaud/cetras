"""Offline art briefs, with explicit opt-in for paid text-to-image requests."""

import base64
from copy import deepcopy
from contract import digest, merge
import motion
from art import keyed_prop
import hashlib
import io
import json
import os
import re
import urllib.request
from pathlib import Path
from PIL import Image

MODEL = "gemini-nano-banana-3"


def project_key():
    """Read just one literal assignment, only on an uncached paid request."""
    path = Path.home() / "projects" / ".env"
    if path.is_file():
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            m = re.fullmatch(r"""\s*(?:export\s+)?GEMINI_API_KEY\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s#]*))\s*(?:#.*)?""", line)
            if m:
                value = next(group for group in m.groups() if group is not None)
                if value.strip():
                    return value.strip()
                break
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not key:
        raise ValueError("GEMINI_API_KEY missing from ~/projects/.env and environment")
    return key


SLOTS = {
    "sky": (
        "21:9",
        256,
        104,
        "Distant skyline and sky, horizon at the lower fifth. No street.",
    ),
    "street": (
        "21:9",
        256,
        104,
        "Front elevation of a continuous street. Solid magenta #ff00ff above the roofs for keying. Keep the roofs within the top fifth.",
    ),
    "ground": (
        "4:1",
        256,
        40,
        "A horizontal sidewalk along the top quarter and paving below. Straight overhead view.",
    ),
}


# Menu and HUD explorations (scene.menu, art.ui_frame, art.ui_font). The result is
# a reference to redraw from, never an art input: BG3 is 2bpp, so every sheet is
# reduced by hand or with `art quantize` (docs/kit-art.md §2.6).
UI_SLOTS = {
    "ui_menu": (
        "1:1",
        256,
        224,
        "A full-screen SNES title menu mock-up at 256x224: the title banner art fills the top"
        " half, and below it, on a plain dark ground, only a short menu of choices: 1 PLAYER,"
        " 2 PLAYERS and CONTINUE, with a small cursor beside the first. No button"
        " explanations, no other text, plenty of empty space.",
    ),
    "ui_clear": (
        "1:1",
        256,
        224,
        "A full-screen SNES victory screen mock-up at 256x224 over the game's scenery: a"
        " header plaque, a results box with a banner line, a result line and GRADE S, then a"
        " PRESS START TO REPLAY bar along the bottom.",
    ),
    "ui_frame": (
        "4:1",
        64,
        16,
        "A frame and ornament study sheet laid out on a strict 8x8 pixel grid: box corners,"
        " horizontal beams, vertical pillars, a joint, a ribbon edge, a jewel, a bullet and"
        " filled panel tiles, each shown on its own cell against flat black.",
    ),
    "ui_font": (
        "4:1",
        104,
        24,
        "A bitmap font specimen on a strict 8x8 pixel grid: the capital letters A to Z, the"
        " digits 0 to 9, a dash and a period, in three rows, light letters with a dark"
        " outline against flat black.",
    ),
}
UI_LIMITS = (
    " Hardware limits: Super Nintendo BG3, 2 bits per pixel, so every 8x8 tile uses one of"
    " four palettes of three colours plus transparent; all menu text is an 8x8 capital font;"
    " no gradients, anti-aliasing or soft shadows inside the menu, only hard pixel steps."
)
KIT_GENRES = dict(shmup="side-scrolling shoot-'em-up", rungun="run-and-gun action game",
                  topdown="top-down action adventure", kart="Mode 7 kart racer",
                  fighter="one-on-one fighting game", platformer="action platformer",
                  rpg="turn-based role-playing game")


def ui_brief(game, slot, direction, model):
    """A menu or HUD exploration brief. The title banner, when there is one, goes with the
    request as a reference image so the menu matches its palette and ornament."""
    ratio, w, h, notes = UI_SLOTS[slot]
    kit = next((k for k in KIT_GENRES if k in game.get("scene", {})), None)
    genre = KIT_GENRES.get(kit, "16-bit action game")
    article = "an" if genre[0] in "aeiou" else "a"
    prompt = (
        f"Original Super Nintendo menu art for {game['title']}, {article} {genre}. {direction}. {notes}"
        f"{UI_LIMITS} Crisp pixel art at 1:1 pixel scale, a limited palette taken from the"
        " reference banner, no logos of real companies, no photo realism."
    )
    refs = [game["art"]["title_banner"]] if "title_banner" in game.get("art", {}) else []
    return dict(slot=slot, model=model, target=[w, h], prompt=prompt, ratio=ratio, references=refs)


def brief(game, slot, direction, model, root=None, section=None, prop=None):
    if not re.fullmatch("[A-Za-z0-9._-]+", model):
        raise ValueError("invalid model id")
    if not direction.strip():
        raise ValueError("supply the scene description with --direction")
    if slot in UI_SLOTS:
        if section is not None or prop is not None:
            raise ValueError("--section and --prop are for scenery")
        return ui_brief(game, slot, direction, model)
    if slot == "scenery":
        route = game.get("sections", {}).get("pages", [])
        if section is None or not 0 <= section < len(route):
            raise ValueError("supply a valid zero-based --section index")
        page = route[section]
        if prop is None or not 0 <= prop < len(page["scenery"]):
            raise ValueError(
                f"$.sections.pages[{section}].scenery: supply a valid zero-based --prop index"
            )
        item = page["scenery"][prop]
        entries = json.loads((root / (item["atlas"] + ".json")).read_text())["frames"]
        source = entries[
            int(item["frame"]) if isinstance(entries, list) else item["frame"]
        ]
        w = item["width"]
        h = source.get("nativeHeight", round(w * source["h"] / source["w"]))
        if not 1 <= h <= item["bottom"] - 80:
            raise ValueError("invalid target height")
        ratios = ["1:1", "2:3", "3:2", "3:4", "4:3", "9:16", "16:9"]

        def error(r):
            a, b = map(int, r.split(":"))
            return abs(a / b - w / h)

        prompt = (
            f"One original 16-bit side-view scenery prop for {game['district']}, {page['name']}. "
            f"{direction}. Fits a {w}x{h} pixel box, bottom aligned. Fill the frame with a single complete silhouette. "
            "Use solid magenta #ff00ff outside the silhouette. Orthographic front view, strong outlines, "
            "a limited palette with consistent highlights from upper left. No floor, letters, UI or border."
        )
        return dict(
            slot=slot,
            model=model,
            target=[w, h],
            prompt=prompt,
            ratio=min(ratios, key=error),
            section=section,
            prop=prop,
            revision=digest(game),
            placement=item,
        )
    if section is not None or prop is not None:
        raise ValueError("--section and --prop are for scenery")
    ratio, w, h, notes = SLOTS[slot]
    if "briefs" in game["art"]:
        notes = game["art"]["briefs"][slot]
    if slot == "street":
        h -= game["art"].get("street_inset", 0)
        if game["art"].get("street_repeat") == "panorama":
            w, ratio = 512, "4:1"
            notes += (
                f" Compose two connected screens on a {w}x{h} grid, with a continuous"
                " roofline and tall ground-floor doors. Keep the middle join unobtrusive."
            )
    if slot == "street" and "sections" in game:
        if game["art"].get("street_repeat") == "mirror":
            notes += " The engine mirrors this surface on alternating screens and adds all props and platforms. Avoid landmarks."
        else:
            notes += " Leave the lower facade free of props or awnings. The engine adds each section's platforms and scenery."
    elif slot == "street":
        left, right, y = game["awning"]
        notes += (
            f" Add an awning spanning x={left}..{right}, y={y - 80} on a {w}x{h} grid."
        )
    prompt = (
        f"Create one original seamless side-scrolling 16-bit game background for {game['district']}. "
        f"{direction}. {notes} Match both horizontal edges. Orthographic, strong shapes, "
        "limited color ramps, crisp pixels. No actors, cars, UI, logos, borders or letters."
    )
    return dict(slot=slot, model=model, target=[w, h], prompt=prompt, ratio=ratio)


def request_image(spec, references=()):
    if spec["model"] != MODEL:
        raise ValueError(f"image generation requires {MODEL}")
    key = project_key()
    parts = [{"text": spec["prompt"]}]
    for image in references:
        parts.append(
            {
                "inlineData": {
                    "mimeType": "image/png",
                    "data": base64.b64encode(image).decode("ascii"),
                }
            }
        )
    payload = {
        "contents": [{"role": "user", "parts": parts}],
        "generationConfig": {
            "responseModalities": ["IMAGE"],
            "imageConfig": {"aspectRatio": spec["ratio"]},
        },
    }
    request = urllib.request.Request(
        "https://generativelanguage.googleapis.com/v1beta/models/"
        + spec["model"]
        + ":generateContent",
        data=json.dumps(payload).encode(),
        headers={"x-goog-api-key": key, "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=180) as response:
        reply = json.load(response)
    parts = reply.get("candidates", [{}])[0].get("content", {}).get("parts", [])
    img = next((p["inlineData"] for p in parts if "inlineData" in p), None)
    if not img:
        raise ValueError("model returned no image")
    data = base64.b64decode(img["data"], validate=True)
    return data


def reference_png(root, name):
    """PNG bytes of an art input, NAME.png, for a request's reference image."""
    path = root / (name + ".png")
    if not path.is_file():
        raise ValueError(f"reference art {name}.png not found in {root}")
    return path.read_bytes()


def generate(spec, root, game=None):
    scenery = spec["slot"] == "scenery"
    if scenery and (game is None or spec["revision"] != digest(game)):
        raise ValueError("stale scenery request, refresh the brief")
    name = (
        spec["slot"]
        + "_"
        + hashlib.sha256(json.dumps(spec, sort_keys=True).encode()).hexdigest()[:16]
    )
    path = root / (name + ".png")
    cached = path.is_file()
    if not cached:
        refs = [reference_png(root, ref) for ref in spec.get("references", ())]
        data = request_image(spec, refs)
        with Image.open(io.BytesIO(data)) as source:
            if source.format not in ("PNG", "JPEG", "WEBP"):
                raise ValueError("unsupported generated asset format")
            if scenery:
                keyed_prop(source.convert("RGBA"))
            with path.open("xb") as out:
                source.convert("RGBA").save(out, format="PNG")
        path.with_suffix(".prompt.json").write_text(json.dumps(spec, indent=2) + "\n")
    if spec["slot"] in UI_SLOTS:
        # An exploration: nothing in game.json points at it. Redraw the exact sheets from it.
        return dict(asset=str(path), cached=cached, patch={},
                    sha256=hashlib.sha256(path.read_bytes()).hexdigest())
    if scenery:
        with Image.open(path) as image:
            keyed_prop(image.convert("RGBA"))
            frame = dict(
                x=0,
                y=0,
                w=image.width,
                h=image.height,
                nativeHeight=spec["target"][1],
                key="magenta",
            )
        metadata = path.with_suffix(".json")
        atlas = {"frames": {"base": frame}}
        if not metadata.exists():
            with metadata.open("x") as file:
                json.dump(atlas, file, indent=2)
        elif json.loads(metadata.read_text()) != atlas:
            raise ValueError("candidate atlas metadata mismatch")
        pages = deepcopy(game["sections"]["pages"])
        pages[spec["section"]]["scenery"][spec["prop"]].update(atlas=name, frame="base")
        patch = {"sections": {"pages": pages}}
    else:
        patch = {"art": {spec["slot"]: name}}
        crop = spec["slot"] + "_crop"
        if game and crop in game["art"]:
            # The generated replacement already fills the whole target grid.
            patch["art"][crop] = None
        if game and spec["slot"] == "street" and "street_bands" in game["art"]:
            patch["art"]["street_bands"] = None
    return dict(
        asset=str(path),
        cached=cached,
        patch=patch,
        sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
    )


def pose_brief(game, root, p, clip, index, direction, model):
    if not re.fullmatch("[A-Za-z0-9._-]+", model) or not direction.strip():
        raise ValueError("invalid model or empty direction")
    direction = direction.strip().rstrip(".")
    spec, _ = motion.references(game, root, p, clip, index)
    x, y = spec["grid"]
    ratio = {1: "1:1", 2: "16:9", 3: "21:9"}[x // y]
    prompt = (
        f"Original 16-bit character sprite sheet. {direction}. First image is the character identity. "
        f"Second is the {clip} motion and framing reference. Match every pose in order, facing right. "
        f"Return only {x} columns by {y} rows of equally sized cells. One distinct pose per cell, "
        "same costume and scale, feet aligned. Leave a clear gutter on all sides. Transparent or pure "
        "magenta #ff00ff background, no scenery, shadows, labels or grid lines. "
        "Use this locked palette " + ", ".join(spec["palette"]) + "."
    )
    return dict(spec, slot="pose", model=model, prompt=prompt, ratio=ratio)


def _keep(path, content):
    if path.exists():
        if path.read_bytes() != content:
            raise ValueError(f"refusing to overwrite altered candidate {path.name}")
    else:
        with path.open("xb") as out:
            out.write(content)


def stage_pose(spec, root, game, local=None):
    """Generation, untrusted source validation and acceptance are separate steps."""
    p, clip = spec["player"], spec["clip"]
    indices = spec["indices"]
    current, images = motion.references(
        game, root, p, clip, indices[0] if len(indices) == 1 else None
    )
    if any(spec[k] != v for k, v in current.items()):
        raise ValueError("stale pose request, refresh its references")
    request = dict(spec, origin="import" if local else "provider")
    if local:
        data = local.read_bytes()
        request["import_sha256"] = hashlib.sha256(data).hexdigest()
    name = "pose_" + digest(request)[:24]
    path = root / (name + ".png")
    record = root / (name + ".prompt.json")
    cached = record.exists()
    if cached:
        meta = json.loads(record.read_text())
        if meta["request"] != request:
            raise ValueError("candidate request mismatch")
        raw = (root / (name + ".source")).read_bytes()
        if hashlib.sha256(raw).hexdigest() != meta["source_sha256"]:
            raise ValueError("cached pose source changed")
    else:
        raw = data if local else request_image(spec, images)
        # Keep even a rejected paid response so a retry cannot silently incur another charge.
        meta = dict(request=request, source_sha256=hashlib.sha256(raw).hexdigest())
        _keep(root / (name + ".source"), raw)
        _keep(record, (json.dumps(meta, indent=2) + "\n").encode())
    with Image.open(io.BytesIO(raw)) as source:
        if source.format not in ("PNG", "WEBP", "JPEG") or (
            local and source.format != "PNG"
        ):
            raise ValueError("expected a PNG import or a supported provider image")
        if max(source.size) > 4096 or getattr(source, "n_frames", 1) != 1:
            raise ValueError("expected a single pose sheet up to 4096 pixels per side")
        rgba = source.convert("RGBA")
        atlas, errors = motion.parse_candidate(spec, rgba)
        buffer = io.BytesIO()
        rgba.save(buffer, format="PNG")
    _keep(path, buffer.getvalue())
    _keep(path.with_suffix(".json"), (json.dumps(atlas, indent=2) + "\n").encode())
    lock = motion.pin(root, name)
    changed = deepcopy(game["animation"][p][clip])
    for i in indices:
        changed[i] = dict(atlas=name, frame=f"cell{i}", pin=lock)
    patch = {"animation": {p: {clip: changed}}}
    motion.actor_frames(merge(game, patch), root, p)
    patch_file = root / (name + ".patch.json")
    _keep(patch_file, (json.dumps(patch, indent=2) + "\n").encode())
    return dict(
        revision=spec["revision"],
        asset=str(path),
        provenance=str(record),
        cached=cached,
        sent=not local and not cached,
        patch=patch,
        patch_file=str(patch_file),
        palette_rmse=errors,
        pin=lock,
    )
