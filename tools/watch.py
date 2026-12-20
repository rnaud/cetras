"""Rebuild and replay a project whenever its files change.

`./cetras watch --project P` polls game.json, art/, replays/ and src/ (no
file-system notification library). On the first pass and after every change
it runs `./cetras replay --capture` on the chosen replay, which validates the
project, builds the ROM and plays the inputs, then copies the last frame to a
stable PNG path an image viewer can keep open. Each cycle prints one JSON line.

With --emulator CMD the watcher also restarts CMD ROM after every good build.
--once runs a single cycle; --cycles N stops after N cycles (for tests). Stop
it with Ctrl-C; the CLI then prints a closing summary line.
"""

import hashlib
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WATCHED = ("game.json", "art", "replays", "src")

# Gets past a title screen into play: press Start, then hold right for a while.
DEFAULT_CASE = {
    "frames": 300,
    "p1": [
        {"frame": 25, "buttons": ["start"]},
        {"frame": 28, "buttons": []},
        {"frame": 90, "buttons": ["right"]},
        {"frame": 200, "buttons": []},
    ],
    "p2": [],
    "checks": [],
}


def snapshot(project):
    """{relative path: (mtime_ns, size)} for every watched file."""
    found = {}
    for name in WATCHED:
        path = project / name
        files = [path] if path.is_file() else sorted(p for p in path.rglob("*") if p.is_file()) if path.is_dir() else []
        for f in files:
            if any(part.startswith(".") for part in f.relative_to(project).parts):
                continue
            st = f.stat()
            found[str(f.relative_to(project))] = (st.st_mtime_ns, st.st_size)
    return found


def changes(before, after):
    """Sorted paths added, removed or modified between two snapshots."""
    return sorted(k for k in set(before) | set(after) if before.get(k) != after.get(k))


def short_case(replay, frames):
    """The replay to run each cycle, cut to `frames` when given. A cut replay
    drops its checks and invariants past the cut, which no longer apply."""
    case = json.loads(Path(replay).read_text()) if replay else json.loads(json.dumps(DEFAULT_CASE))
    if frames and frames < case["frames"]:
        case["frames"] = frames
        for side in ("p1", "p2"):
            case[side] = [e for e in case.get(side, []) if e["frame"] < frames]
        case["checks"] = [c for c in case.get("checks", []) if c["frame"] < frames]
        case.pop("max_wait_scanline", None)
    return case


def cycle(project, case_path, capture, debug, cetras):
    """Validate, build and replay once. Returns the cycle's report."""
    command = [cetras, "replay", "--project", str(project), "--capture", str(case_path)]
    if debug:
        command.insert(2, "--debug")
    started = time.monotonic()
    proc = subprocess.run(command, capture_output=True, text=True)
    seconds = round(time.monotonic() - started, 2)
    try:
        result = json.loads(proc.stdout.strip().splitlines()[-1])
    except (IndexError, json.JSONDecodeError):
        return dict(ok=False, seconds=seconds, error=(proc.stderr or proc.stdout).strip()[-2000:])
    report = dict(ok=bool(result.get("ok")), seconds=seconds)
    for key in ("sha256", "rom", "error", "failures", "max_wait_scanline", "cpu_active_pct"):
        if result.get(key) not in (None, []):
            report[key] = result[key]
    shot = result.get("screenshot")
    if shot and Path(shot).is_file():
        capture.parent.mkdir(parents=True, exist_ok=True)
        tmp = capture.with_suffix(".tmp.png")
        shutil.copyfile(shot, tmp)
        tmp.replace(capture)  # atomic, so a viewer never reads half a file
        report["capture"] = str(capture)
    return report


def watch(project, replay=None, frames=None, capture=None, debug=False, emulator=None,
          interval=0.5, cycles=None, out=sys.stdout, cetras=None):
    project = Path(project).resolve()
    if not (project / "game.json").is_file():
        raise ValueError(f"no game.json in {project}")
    cetras = cetras or str(ROOT / "cetras")
    # Keyed by the project's full path too, so two checkouts of a project with
    # the same directory name don't overwrite each other's capture.
    tag = hashlib.sha1(str(project).encode()).hexdigest()[:8]
    capture = Path(capture) if capture else ROOT / ".cache" / "watch" / f"{project.name}-{tag}.png"
    state_dir = capture.parent
    state_dir.mkdir(parents=True, exist_ok=True)
    case_path = state_dir / (project.name + ".case.json")
    running = None
    seen = None
    done = 0
    last = None
    try:
        while cycles is None or done < cycles:
            now = snapshot(project)
            if seen is not None and not changes(seen, now):
                time.sleep(interval)
                continue
            changed = changes(seen or {}, now) if seen is not None else []
            # Let an editor finish writing a burst of files before building.
            if seen is not None:
                time.sleep(interval)
                now = snapshot(project)
            seen = now
            try:
                case_path.write_text(json.dumps(short_case(replay, frames)))
                report = cycle(project, case_path, capture, debug, cetras)
            except (OSError, ValueError, KeyError) as error:
                report = dict(ok=False, error=str(error))
            done += 1
            report = dict(cycle=done, changed=changed, **report)
            last = report
            if emulator and report.get("rom"):
                if running and running.poll() is None:
                    running.terminate()
                    running.wait(timeout=5)
                running = subprocess.Popen([*emulator.split(), report["rom"]])
                report["emulator_pid"] = running.pid
            print(json.dumps(report, separators=(",", ":")), file=out, flush=True)
    except KeyboardInterrupt:
        pass
    return dict(cycles=done, last_ok=bool(last and last["ok"]), capture=str(capture))

