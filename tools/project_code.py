"""Snapshot trusted, project-local 65816 sources. Never invoke a project build script."""
import hashlib
import re

import resources_snes

NAME = re.compile(r"[a-z][a-z0-9_]{0,47}")
RESERVED = {"project", "gfx", "scene", "circuit", "campaign", "score", "patrol",
            "road", "finale", "wall", "progress", "specials", "vehicle", "feedback",
            "cadence", "snes", "hdr", "crt0", "game", "data"}


def files(root, suffixes):
    if root.is_symlink():
        raise ValueError(f"{root}: linked source directory")
    if not root.exists():
        return {}
    result = {}
    for path in sorted(root.iterdir()):
        if path.name.startswith("."):
            continue
        if (path.is_symlink() or not path.is_file() or path.suffix not in suffixes
                or not NAME.fullmatch(path.stem)):
            raise ValueError(f"{path}: expected a regular lowercase file in {suffixes}")
        result[path.name] = path.read_bytes()
    return result


def sources(project, game):
    src = files(project / "src", (".h", ".c", ".asm", ".inc"))
    entry = "main.c" if "native" in game else "hooks.h"
    if (src or "native" in game) and entry not in src:
        raise ValueError(f"missing src/{entry}")
    stems = set() if "native" in game else {"main"}
    for name in src:
        stem, ext = name.split(".")
        if stem in RESERVED or (ext in ("c", "asm") and stem in stems):
            raise ValueError(f"src/{name}: reserved or duplicate compilation unit")
        if ext in ("c", "asm"):
            stems.add(stem)
    return src


def assets(root):
    blobs = {}
    for name, data in files(root, (".bin",)).items():
        key = name[:-4]
        if key in ("sources", "resident_rows", "user", "game_wait") or not 1 <= len(data) <= 32768:
            raise ValueError(f"art/{name}: reserved name or outside 1..32768 bytes")
        blobs[key] = data
    return blobs


def hashes(src):
    return {name: hashlib.sha256(data).hexdigest() for name, data in src.items()}


def configure(d, game, src, sdk, banks):
    for name, data in src.items():
        (d / name).write_bytes(data)
    bare = "native" in game
    c = ["main.c"] + [k for k in src if k.endswith(".c") and k != "main.c"]
    asm = ["gfx.asm"] + [k for k in src if k.endswith(".asm")]
    if bare:
        header = []
        body = []
        for f in sorted(d.glob("*.bin")):
            k = f.stem
            header += [f"extern u8 ct_{k}[];", f"#define CT_{k.upper()}_SIZE {f.stat().st_size}"]
            body += [f'ASSET_SECTION "ct_{k}"', f'ct_{k}:', f'.incbin "{k}.bin"', '.ends']
        if "layout" in game["native"]:
            sizes = {f.stem: f.stat().st_size for f in d.glob("*.bin")}
            plan = resources_snes.plan(game["native"]["layout"], sizes)
            constants = resources_snes.constants(plan)
            header.extend(f"#define {name} {value}" for name, value in constants.items())
            (d / "project.inc").write_text("".join(
                f".define {name} {value}\n" for name, value in constants.items()))
        (d / "project.h").write_text("\n".join(header) + "\n")
        (d / "gfx.asm").write_text("\n".join(body) + "\n")
    else:
        with (d / "project.h").open("a") as header:
            header.write("#define HAS_PROJECT_HOOKS 1\n")
    (d / "Makefile").write_text(f"""OPENSNES := {sdk}
USE_FASTROM := 1
TARGET := game.sfc
ROM_BANKS := {banks}
ROM_NAME := {game['title']}
USE_LIB := 1
LIB_MODULES := console dma sprite input background audio hdma
CSRC := {' '.join(c)}
ASMSRC := {' '.join(asm)}
include $(OPENSNES)/make/common.mk
""")
