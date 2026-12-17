"""Install a pinned, isolated CETRAS toolchain using only the Python standard library."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import runpy
import shutil
import stat
import subprocess
import sys
import tempfile
import zipfile

TOOLS = Path(__file__).resolve().parent
CACHE = Path(os.getenv("DEV_BUILD", TOOLS.parent / ".cache")).resolve()
LOCK = TOOLS / "dependencies.json"
ABI = "cp%d%d" % sys.version_info[:2]
HOST = platform.system().lower() + "_" + platform.machine().lower()
ABIS = ("cp39", "cp310", "cp311", "cp312")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(262144), b""):
            h.update(block)
    return h.hexdigest()


def plan(target, abi, video):
    pins = json.loads(LOCK.read_text())
    require(pins["version"] == 1, "unsupported dependency format")
    require(target in pins["targets"], f"unsupported host {target}, see docs/install.md")
    require(abi in ABIS, "use CPython 3.9 through 3.12")
    names = ["opensnes", "pvsneslib", "luna", "numpy-" + abi, "Pillow-" + abi]
    if video:
        names.append("imageio-ffmpeg-py3")
    return {name: pins["targets"][target][name] for name in names}


def run(args, **kwargs):
    result = subprocess.run(args, capture_output=True, text=True, timeout=240, **kwargs)
    if result.returncode:
        raise ValueError(f"{args[0]} failed: {(result.stdout + result.stderr)[-1000:]}")
    return result.stdout.strip()


def acquire(folder, item, offline):
    url, expected = item["url"], item["sha256"]
    name = url.rsplit("/", 1)[1]
    dest = folder / name
    require(not dest.is_symlink(), f"{name}: unexpected symbolic link")
    if dest.exists():
        require(sha(dest) == expected, f"{name}: cached SHA-256 mismatch in {folder}")
        return dest
    require(not offline, f"{name}: missing from offline downloads {folder}")
    folder.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=folder) as temp:
        part = Path(temp) / name
        run(["curl", "-q", "-fsSL", "--proto", "=https", "--retry", "2",
             "--connect-timeout", "15", "--max-time", "70", "-o", part, url])
        require(sha(part) == expected, f"{name}: downloaded SHA-256 mismatch")
        part.replace(dest)
    return dest


def unpack(archive, root, prefix):
    with zipfile.ZipFile(archive) as z:
        for entry in z.infolist():
            path = Path(entry.filename)
            mode = entry.external_attr >> 16
            require(path.parts and path.parts[0] == prefix and ".." not in path.parts
                    and not stat.S_ISLNK(mode), f"invalid {prefix} archive member {entry.filename}")
            if entry.is_dir():
                continue
            dest = root / path
            dest.parent.mkdir(parents=True, exist_ok=True)
            with z.open(entry) as src, dest.open("xb") as dst:
                shutil.copyfileobj(src, dst)
            dest.chmod(0o755 if mode & 0o111 else 0o644)


def binaries(root, video):
    paths = dict(open=root / "opensnes/bin/cc65816", pv=root / "pvsneslib/devkitsnes/bin/816-tcc",
                 luna=root / "opensnes/testing/bin/luna")
    if video:
        files = list((root / "python/imageio_ffmpeg/binaries").glob("ffmpeg-*"))
        require(len(files) == 1, "missing FFmpeg executable")
        paths["ffmpeg"] = files[0]
    for path in paths.values():
        require(path.is_file() and os.access(path, os.X_OK), f"missing executable {path}")
    return paths


def populate(root, files, video):
    for sdk in ("opensnes", "pvsneslib"):
        unpack(files[sdk], root, sdk)
    testing = root / "opensnes/testing"
    pin = sha(files["luna"]) + "  " + files["luna"].name
    require(pin in (testing / "luna.sha256").read_text().splitlines(),
            "Luna archive differs from the emulator pin inside OpenSNES")
    with zipfile.ZipFile(files["luna"]) as z:
        luna = testing / "bin/luna"
        luna.parent.mkdir(exist_ok=True)
        luna.write_bytes(z.read(files["luna"].stem + "/luna"))
        luna.chmod(0o755)
    wheels = [path for path in files.values() if path.suffix == ".whl"]
    env = dict(os.environ, PIP_CONFIG_FILE=os.devnull)
    run([sys.executable, "-I", "-B", "-m", "pip", "--isolated", "--disable-pip-version-check",
         "install", "--no-index", "--no-cache-dir", "--no-compile", "--only-binary=:all:",
         "--no-deps", "--target", root / "python", *wheels], env=env)
    run([sys.executable, "-I", "-B", "-S", "-c",
         "import sys; sys.path.insert(0,sys.argv[1]); import numpy; from PIL import Image",
         root / "python"])
    paths = binaries(root, video)
    if video:
        require("libx264" in run([paths["ffmpeg"], "-hide_banner", "-encoders"]),
                "video installation needs libx264")
    return run([paths["luna"], "--version"])


def fingerprint(root):
    hashes = {}
    for path in sorted(root.rglob("*")):
        require(not path.is_symlink(), f"unexpected symbolic link {path}")
        if path.is_file() and path != root / "receipt.json":
            hashes[str(path.relative_to(root))] = [sha(path), bool(path.stat().st_mode & 0o111)]
    return hashes


def configuration(target, abi, video):
    pins = plan(target, abi, video)
    return dict(version=1, target=target, abi=abi, video=video,
                artifacts={k: v["sha256"] for k, v in pins.items()})


def receipt(root, verify=False):
    data = json.loads((root / "receipt.json").read_text())
    config = data["configuration"]
    require(config == configuration(HOST, ABI, config["video"]),
            "active toolchain differs from host, Python or pins. Rerun tools/setup")
    binaries(root, config["video"])
    if verify:
        before, now = data["files"], fingerprint(root)
        drift = sorted(k for k in before.keys() | now.keys() if before.get(k) != now.get(k))
        require(not drift, f"installed files changed: {drift[:5]}")
    return data


def install(cache, config, files):
    store = cache / "managed"
    store.mkdir(parents=True, exist_ok=True)
    key = hashlib.sha256(json.dumps(config, sort_keys=True).encode()).hexdigest()[:20]
    dest = store / key
    with tempfile.TemporaryDirectory(dir=store) as temp:
        temp = Path(temp)
        if not dest.exists():
            stage = temp / "sdk"
            stage.mkdir()
            emulator = populate(stage, files, config["video"])
            data = dict(configuration=config, emulator=emulator, files=fingerprint(stage))
            (stage / "receipt.json").write_text(json.dumps(data, sort_keys=True))
            stage.rename(dest)
        data = receipt(dest, verify=True)
        require(config == data["configuration"], "unexpected toolchain profile")
        link = temp / "active"
        link.symlink_to(key)
        link.replace(store / "active")
    return data


def launch():
    root = (CACHE / "managed/active").resolve(strict=True)
    config = receipt(root)["configuration"]
    os.environ["DEV_BUILD"] = str(CACHE)
    os.environ.setdefault("OPENSNES", str(root / "opensnes"))
    os.environ.setdefault("PVSNESLIB_HOME", str(root / "pvsneslib"))
    if config["video"]:
        os.environ.setdefault("FFMPEG", str(binaries(root, True)["ffmpeg"]))
    # The launcher uses -I -S so neither user site packages nor PYTHONPATH
    # can supply a dependency behind the lock file's back.
    sys.path[:0] = [str(TOOLS), str(root / "python")]
    sys.argv = [str(TOOLS / "cli.py"), *sys.argv[2:]]
    runpy.run_path(sys.argv[0], run_name="__main__")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true", help="refuse missing downloads")
    parser.add_argument("--downloads", type=Path, default=CACHE / "downloads")
    parser.add_argument("--video", action="store_true", help="also install the pinned FFmpeg wheel")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--fetch-only", action="store_true", help="stage hashed artifacts without installing")
    group.add_argument("--verify", action="store_true", help="rehash the installed files offline")
    parser.add_argument("--target", help="cross-fetch darwin_arm64 or linux_x86_64")
    parser.add_argument("--abi", choices=ABIS, help="cross-fetch a different CPython version")
    a = parser.parse_args()
    require(a.fetch_only or not (a.target or a.abi), "--target and --abi require --fetch-only")
    if a.verify:
        data = receipt((CACHE / "managed/active").resolve(strict=True), verify=True)
        require(not a.video or data["configuration"]["video"], "video is not installed")
    else:
        target, abi = a.target or HOST, a.abi or ABI
        config = configuration(target, abi, a.video)
        if not a.fetch_only:
            require(sys.implementation.name == "cpython", "install with CPython")
            require(not any(c.isspace() for c in str(CACHE)), "use DEV_BUILD without spaces")
            require(shutil.which("make"), "install GNU Make first")
        files = {k: acquire(a.downloads.resolve(), v, a.offline)
                 for k, v in plan(target, abi, a.video).items()}
        if a.fetch_only:
            return dict(action="fetch", downloads=str(a.downloads.resolve()), **config)
        data = install(CACHE, config, files)
    return dict(action="verify" if a.verify else "install", cache=str(CACHE),
                emulator=data["emulator"], files=len(data["files"]), **data["configuration"])


if __name__ == "__main__":
    launching = sys.argv[1:2] == ["--launch"]
    result = dict(api=1, command="launch" if launching else "setup", ok=True)
    try:
        if launching:
            launch()
        else:
            result.update(main())
    except (OSError, ValueError, KeyError, TypeError, ImportError, zipfile.BadZipFile,
            subprocess.TimeoutExpired) as error:
        result.update(ok=False, error=str(error))
    print(json.dumps(result, separators=(",", ":")))
    sys.exit(0 if result["ok"] else 1)
