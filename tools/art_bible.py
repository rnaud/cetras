"""Persistent project art bible and offline SNES asset acceptance pipeline.

Each asset is checked by what the build does with it:

- `indexed`: a `.pixels.json` sheet, or a PNG already within SNES 4bpp limits
  (at most 15 opaque colours, 8-pixel multiples). These are held to those
  limits exactly.
- `illustration`: a PNG the build reads and quantizes into SNES palettes and
  tiles (kit sprite sheets, title banners, HUD portraits, skies). Its source
  colour count doesn't matter; the check is that the project's art compiles
  and fits CGRAM.
- `source`: a PNG the build of game.json doesn't read (material for an offline
  pack, or art used only by a patch). It is pinned by hash for provenance.
"""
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


class BuildReport:
    """Compile the project's art once and record which files the build reads."""

    def __init__(self, project):
        from PIL import Image as PILImage
        import art
        project = Path(project).resolve()
        self.read = set()
        self.error = None
        self.cgram_bytes = None
        self.compiled_bytes = None
        original = PILImage.open

        def record(fp, *args, **kwargs):
            try:
                self.read.add(Path(fp).resolve())
            except TypeError:
                pass
            return original(fp, *args, **kwargs)

        PILImage.open = record
        try:
            game = json.loads((project / "game.json").read_text())
            blobs = art.compile_art(game, project / "art")
            self.cgram_bytes = len(blobs.get("colors", b""))
            self.compiled_bytes = sum(len(v) for v in blobs.values() if isinstance(v, (bytes, bytearray)))
            if self.cgram_bytes > 512:
                self.error = f"compiled palettes use {self.cgram_bytes} bytes; CGRAM holds 512"
        except Exception as exc:  # any compile failure means nothing can be judged by the build
            self.error = f"{type(exc).__name__}: {exc}"
        finally:
            PILImage.open = original

    def reads(self, path):
        return Path(path).resolve() in self.read


def inspect_illustration(path, report):
    p = Path(path)
    if report.error:
        raise ValueError(f"{p.name}: the project's art doesn't compile, so it can't be checked: {report.error}")
    with Image.open(p) as im:
        img = im.convert("RGBA")
    arr = np.asarray(img)
    opaque = arr[arr[:, :, 3] >= 128][:, :3]
    count = int(len(np.unique(opaque.reshape(-1, 3), axis=0))) if len(opaque) else 0
    return dict(file=str(p), format="png", kind="illustration", width=img.size[0], height=img.size[1],
                source_colors=count, quantized_by="build", compiled_cgram_bytes=report.cgram_bytes,
                sha256=file_sha256(p))


def inspect_source(path):
    p = Path(path)
    with Image.open(p) as im:
        w, h = im.size
    return dict(file=str(p), format="png", kind="source", width=w, height=h, ships=False,
                note="not read when building game.json; pinned for provenance only",
                sha256=file_sha256(p))


def classify(project, rel, report):
    """Inspect one asset by how the build uses it. Returns the inspection."""
    path = Path(project) / rel
    if rel.endswith(".pixels.json"):
        return dict(inspect_asset(path), kind="indexed")
    try:
        return dict(inspect_asset(path), kind="indexed")
    except ValueError:
        if report.error is not None:
            raise
        if report.reads(path):
            return inspect_illustration(path, report)
        return inspect_source(path)


def check_entry(project, entry, report):
    """Re-check an accepted entry with the kind it was accepted as."""
    src = Path(project) / entry["source"]
    kind = entry.get("kind", "indexed")
    if kind == "illustration":
        info = inspect_illustration(src, report)
        if not report.reads(src):
            raise ValueError("accepted as an illustration, but the build no longer reads it")
        return info
    if kind == "source":
        if not src.is_file():
            raise FileNotFoundError(f"missing art file {src}")
        return inspect_source(src)
    return dict(inspect_asset(src, expected_width=entry.get("width"), expected_height=entry.get("height"),
                              max_colors=entry.get("max_colors", MAX_4BPP_COLORS)), kind="indexed")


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
    report = BuildReport(project)
    kinds = {}
    for name, rel in discover_art(project).items():
        info = classify(project, rel, report)
        kinds[info["kind"]] = kinds.get(info["kind"], 0) + 1
        bible["assets"][name] = dict(
            source=rel,
            kind=info["kind"],
            width=info["width"],
            height=info["height"],
            max_colors=MAX_4BPP_COLORS if info["kind"] == "indexed" else None,
            status="pending",
            accepted_sha256=None,
        )
    bible_path.write_text(json.dumps(bible, indent=2) + "\n")
    return dict(ok=True, bible=str(bible_path), assets=len(bible["assets"]), kinds=kinds,
                build=dict(ok=report.error is None, error=report.error, cgram_bytes=report.cgram_bytes),
                offline=True)


def accept_asset(project, name, reference=None):
    """Offline acceptance gate: check an asset by how the build uses it and pin
    its SHA-256. `name` "all" accepts every discovered asset."""
    project = Path(project)
    bible_path = project / BIBLE_FILE
    if not bible_path.is_file():
        raise FileNotFoundError(f"missing {bible_path}; run art-bible --init first")
    bible = json.loads(bible_path.read_text())
    assets = bible.setdefault("assets", {})
    discovered = discover_art(project)
    names = sorted(set(assets) | set(discovered)) if name == "all" else [name]
    report = BuildReport(project)
    accepted = {}
    for n in names:
        entry = assets.get(n)
        if entry is None:
            if n not in discovered:
                raise ValueError(f"unknown art asset {n}")
            entry = dict(source=discovered[n])
            assets[n] = entry
        info = classify(project, entry["source"], report)
        entry.update(
            kind=info["kind"],
            width=info["width"],
            height=info["height"],
            max_colors=MAX_4BPP_COLORS if info["kind"] == "indexed" else None,
            status="accepted",
            accepted_sha256=info["sha256"],
        )
        if "opaque_colors" in info:
            entry["opaque_colors"] = info["opaque_colors"]
        if "tiles" in info:
            entry["tiles"] = info["tiles"]
            entry["bytes_4bpp"] = info["bytes_4bpp"]
        accepted[n] = info
    if reference is not None:
        ref_path = Path(reference)
        ref_hash = file_sha256(ref_path)
        for n in names:
            assets[n]["reference_sha256"] = ref_hash
        if not any(r.get("sha256") == ref_hash for r in bible.setdefault("references", [])):
            bible["references"].append(dict(file=ref_path.name, sha256=ref_hash))
    bible_path.write_text(json.dumps(bible, indent=2) + "\n")
    if name != "all":
        return dict(ok=True, asset=name, offline=True, inspection=accepted[name])
    return dict(ok=True, asset="all", offline=True, accepted=len(accepted),
                kinds={k: sum(1 for i in accepted.values() if i["kind"] == k) for k in ("indexed", "illustration", "source")})


def verify_bible(project):
    """Verify all accepted assets in art-bible.json match disk bytes and SNES 4bpp rules."""
    project = Path(project)
    bible_path = project / BIBLE_FILE
    if not bible_path.is_file():
        raise FileNotFoundError(f"missing {bible_path}")
    bible = json.loads(bible_path.read_text())
    checked = {}
    failures = []
    report = None
    for name, entry in bible.get("assets", {}).items():
        if entry.get("status") != "accepted":
            continue
        if entry.get("kind") == "illustration" and report is None:
            report = BuildReport(project)
        try:
            info = check_entry(project, entry, report)
            if info["sha256"] != entry.get("accepted_sha256"):
                failures.append(f"{name}: SHA-256 drift (expected {entry.get('accepted_sha256')}, got {info['sha256']})")
            checked[name] = info
        except (OSError, ValueError) as exc:
            failures.append(f"{name}: {exc}")
    return dict(ok=not failures, offline=True, bible=str(bible_path),
                accepted=len(checked), failures=failures, assets=checked)
