"""Persistent project art bible and offline SNES asset acceptance pipeline."""
from hashlib import sha256
import json
from pathlib import Path

import numpy as np
from PIL import Image

import pixels

BIBLE_FILE = "art-bible.json"
MAX_4BPP_COLORS = 15


def file_sha256(path):
    return sha256(Path(path).read_bytes()).hexdigest()


def inspect_asset(path, expected_width=None, expected_height=None, max_colors=MAX_4BPP_COLORS):
    """Offline check of pixel dimensions, 4bpp SNES palette limits and tile count."""
    p = Path(path)
    if not p.is_file():
        raise FileNotFoundError(f"missing art file {p}")
    if p.name.endswith(".pixels.json"):
        sheet = pixels.Sheet(p)
        count = len(sheet.palette)
        if count > max_colors:
            raise ValueError(f"{p.name}: {count} palette entries exceed SNES 4bpp limit ({max_colors})")
        first = next(iter(sheet.frames.values()))
        h, w = first.shape
        return dict(
            file=str(p),
            format="pixels.json",
            width=int(w),
            height=int(h),
            frames=len(sheet.frames),
            opaque_colors=count,
            max_colors=max_colors,
            palette=list(sheet.palette),
            sha256=sheet.pin,
        )
    img = Image.open(p).convert("RGBA")
    w, h = img.size
    if expected_width is not None and w != expected_width:
        raise ValueError(f"{p.name}: width {w} != expected {expected_width}")
    if expected_height is not None and h != expected_height:
        raise ValueError(f"{p.name}: height {h} != expected {expected_height}")
    if w % 8 or h % 8:
        raise ValueError(f"{p.name}: dimensions {w}x{h} must be multiples of 8 pixels for SNES tiles")
    arr = np.asarray(img)
    opaque = arr[arr[:, :, 3] >= 128][:, :3]
    colors = np.unique(opaque.reshape(-1, 3), axis=0) if len(opaque) else np.empty((0, 3), dtype=np.uint8)
    count = int(len(colors))
    if count > max_colors:
        raise ValueError(f"{p.name}: {count} opaque colors exceed SNES 4bpp limit ({max_colors})")
    palette_hex = [f"{int(r):02x}{int(g):02x}{int(b):02x}" for r, g, b in colors]
    return dict(
        file=str(p),
        format="png",
        width=w,
        height=h,
        tiles=(w // 8) * (h // 8),
        bytes_4bpp=((w // 8) * (h // 8)) * 32,
        opaque_colors=count,
        max_colors=max_colors,
        palette=palette_hex,
        sha256=file_sha256(p),
    )


def discover_art(project):
    art_dir = Path(project) / "art"
    found = {}
    if not art_dir.is_dir():
        return found
    for p in sorted(art_dir.iterdir()):
        if not p.is_file():
            continue
        if p.name.endswith(".pixels.json"):
            found[p.name[:-len(".pixels.json")]] = f"art/{p.name}"
        elif p.suffix == ".png":
            found[p.stem] = f"art/{p.name}"
    return found


def init_bible(project, style="16-bit SNES pixel art, crisp silhouettes, high-contrast 4bpp palettes"):
    project = Path(project)
    game = json.loads((project / "game.json").read_text())
    bible_path = project / BIBLE_FILE
    bible = dict(
        version=1,
        project=game.get("title", project.name.upper()),
        generator="Nano Banana 3 (optional, external, never run during offline acceptance)",
        style=style,
        proportions=dict(hero_px="32x40", tile_px="8x8", object_px="32x32"),
        palette_budget=dict(mode="4bpp", max_opaque_colors=MAX_4BPP_COLORS, transparent_index=0),
        poses=["idle", "run", "jump", "land", "win"],
        references=[],
        assets={},
    )
    for name, rel in discover_art(project).items():
        info = inspect_asset(project / rel)
        bible["assets"][name] = dict(
            source=rel,
            width=info["width"],
            height=info["height"],
            max_colors=MAX_4BPP_COLORS,
            status="pending",
            accepted_sha256=None,
        )
    bible_path.write_text(json.dumps(bible, indent=2) + "\n")
    return dict(ok=True, bible=str(bible_path), assets=len(bible["assets"]), offline=True)


def accept_asset(project, name, reference=None):
    """Offline acceptance gate: validate palette/tile constraints and pin SHA-256 provenance."""
    project = Path(project)
    bible_path = project / BIBLE_FILE
    if not bible_path.is_file():
        raise FileNotFoundError(f"missing {bible_path}; run art-bible --init first")
    bible = json.loads(bible_path.read_text())
    assets = bible.setdefault("assets", {})
    entry = assets.get(name)
    if entry is None:
        discovered = discover_art(project)
        if name not in discovered:
            raise ValueError(f"unknown art asset {name}")
        entry = dict(source=discovered[name], max_colors=MAX_4BPP_COLORS)
        assets[name] = entry
    src = project / entry["source"]
    info = inspect_asset(
        src,
        expected_width=entry.get("width"),
        expected_height=entry.get("height"),
        max_colors=entry.get("max_colors", MAX_4BPP_COLORS),
    )
    entry.update(
        width=info["width"],
        height=info["height"],
        opaque_colors=info["opaque_colors"],
        status="accepted",
        accepted_sha256=info["sha256"],
    )
    if "tiles" in info:
        entry["tiles"] = info["tiles"]
        entry["bytes_4bpp"] = info["bytes_4bpp"]
    if reference is not None:
        ref_path = Path(reference)
        ref_hash = file_sha256(ref_path)
        entry["reference_sha256"] = ref_hash
        if not any(r.get("sha256") == ref_hash for r in bible.setdefault("references", [])):
            bible["references"].append(dict(file=ref_path.name, sha256=ref_hash))
    bible_path.write_text(json.dumps(bible, indent=2) + "\n")
    return dict(ok=True, asset=name, offline=True, inspection=info)


def verify_bible(project):
    """Verify all accepted assets in art-bible.json match disk bytes and SNES 4bpp rules."""
    project = Path(project)
    bible_path = project / BIBLE_FILE
    if not bible_path.is_file():
        raise FileNotFoundError(f"missing {bible_path}")
    bible = json.loads(bible_path.read_text())
    checked = {}
    failures = []
    for name, entry in bible.get("assets", {}).items():
        if entry.get("status") != "accepted":
            continue
        src = project / entry["source"]
        try:
            info = inspect_asset(
                src,
                expected_width=entry.get("width"),
                expected_height=entry.get("height"),
                max_colors=entry.get("max_colors", MAX_4BPP_COLORS),
            )
            if info["sha256"] != entry.get("accepted_sha256"):
                failures.append(f"{name}: SHA-256 drift (expected {entry.get('accepted_sha256')}, got {info['sha256']})")
            checked[name] = info
        except (OSError, ValueError) as exc:
            failures.append(f"{name}: {exc}")
    return dict(ok=not failures, offline=True, bible=str(bible_path),
                accepted=len(checked), failures=failures, assets=checked)
