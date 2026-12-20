"""Build reproducible, offline-verifiable CETRAS engine & starter kit archives."""
import hashlib
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parents[1]
FIXED_TIME = (2026, 1, 1, 0, 0, 0)

KIT_INCLUDES = (
    "CHANGELOG.md",
    "VERSION",
    "core",
    "kits",
    "LICENSE",
    "LICENSES.md",
    "README.md",
    "ROADMAP.md",
    "cetras",
    "requirements.txt",
    "engine",
    "skills",
    "templates",
    "tools",
    "docs/install.md",
    "docs/examples.md",
    "docs/demos.md",
    "docs/relay-linked.json",
    "docs/relay-library.json",
    "docs/vault-relocate.json",
)


def _iter_files(root):
    root = Path(root)
    seen = set()
    files = []
    for rel in KIT_INCLUDES:
        target = root / rel
        if not target.exists():
            continue
        if target.is_file():
            key = target.relative_to(root).as_posix()
            if key not in seen:
                seen.add(key)
                files.append((key, target))
        else:
            for p in sorted(target.rglob("*")):
                if not p.is_file():
                    continue
                if "__pycache__" in p.parts or p.suffix in (".pyc", ".pyo"):
                    continue
                if p.name == ".DS_Store":
                    continue
                # Keep graphics demo lab out of the lean MIT starter kit package.
                if "tools/lab" in p.relative_to(root).as_posix():
                    continue
                key = p.relative_to(root).as_posix()
                if key not in seen:
                    seen.add(key)
                    files.append((key, p))
    files.sort(key=lambda item: item[0])
    return files


def build_kit(output_zip, root=ROOT, prefix="cetras-kit"):
    """Write a deterministic zip archive (sorted entries, fixed timestamps) and return manifest."""
    output_zip = Path(output_zip)
    output_zip.parent.mkdir(parents=True, exist_ok=True)
    files = _iter_files(root)
    with zipfile.ZipFile(output_zip, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for rel, src in files:
            info = zipfile.ZipInfo(f"{prefix}/{rel}", date_time=FIXED_TIME)
            info.compress_type = zipfile.ZIP_DEFLATED
            mode = 0o755 if src.stat().st_mode & 0o111 else 0o644
            info.external_attr = (mode & 0xFFFF) << 16
            zf.writestr(info, src.read_bytes())
    raw = output_zip.read_bytes()
    return dict(
        ok=True,
        archive=str(output_zip),
        files=len(files),
        bytes=len(raw),
        sha256=hashlib.sha256(raw).hexdigest(),
        license="MIT",
        reproducible=True,
    )
