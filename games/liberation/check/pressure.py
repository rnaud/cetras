"""Verify archived sprite repair evidence offline. No ROM execution or rebuild."""
from hashlib import sha256
import json
from pathlib import Path
import sys

GAME = Path(__file__).resolve().parents[1]
ROOT = GAME.parents[1]
DOCS = ROOT / "docs/paris-pressure"
sys.path.insert(0, str(ROOT / "tools"))
from contract import digest, merge


def read(path):
    return json.loads(path.read_text())


def check(condition, message):
    if not condition:
        raise ValueError(message)


def replay(name):
    return read(ROOT / "docs/replays" / (name + ".json"))


def verify(folder, control, names):
    directory = DOCS / folder
    report = read(directory / "report.json")
    proposed = read(directory / "patch.json")
    check(report["ok"] and report["status"] == "verified" and not report["failures"], folder)
    check(proposed == dict(control, traffic_layer="bg2"), "unexpected patch change")
    base = read(GAME / "campaign.json")
    for key, patch in (("campaign_revision", control), ("proposed_revision", proposed)):
        check(report[key] == digest(merge(base, patch)), key)
    check(len(names) == len(report["before"]) == len(report["after"]), "case count")
    for index, name in enumerate(names):
        old, new = report["before"][index], report["after"][index]
        check(old["input_sha256"] == new["input_sha256"] == digest(replay(name)), name)
        check(not old["failures"] and not new["failures"] and new["strict"], name)
        check(old["skipped"] == new["skipped"] == 0 and not new["overflow"], name)
        for field in ("checks", "updates"):
            check(old[field] == new[field], field)
        # The journey hash includes the bike's sprite coordinates, which change on BG2.
        for field in ("clears", "transitions"):
            check(old["journey"][field] == new["journey"][field], field)
        check(old["hashes"]["telemetry"] == new["hashes"]["telemetry"], "telemetry")
        check(old["hashes"]["projected_objects"] == new["hashes"]["objects"], "objects")
        check(old["projected"] == new["sprites"], "sprite allocation")
        for key, limit in (("objects", 32), ("slivers", 34)):
            band = new["sprites"][key]
            check(band["peak"] <= limit and band["over_budget_frames"] == 0, key)
        audio = new["audio_comparison"]
        check(audio["ok"] and max(audio["relative_rms_error"]) <= 0.05, "audio")
        images = new.get("images", {})
        check(set(old["samples"]) == set(images), "image count")
        if old["overflow"]:
            check(images, "missing vehicle sample")
        for frame, image in images.items():
            png = directory / f"case-{index+1}" / f"frame_{int(frame):06d}.png"
            check(sha256(png.read_bytes()).hexdigest() == image["png_sha256"], str(png))
            check(image["ok"] and image["matched"] > image["best_alternative"], "alignment")
    return report


def main():
    rom = ROOT / "releases/paris-preview-0.14/LIBERATION-PARIS-1944.sfc"
    journal = read(GAME / "patches/paris-journal.json")
    full = verify("full", read(DOCS / "control.json"), ["charges-team", "charges-solo"])
    check(journal == read(DOCS / "full/patch.json"), "journal")
    check(sha256(rom.read_bytes()).hexdigest() == full["after_sha256"], "Paris ROM")
    for case, album in zip(full["after"], (127, 0)):
        clears = case["journey"]["clears"]
        check(len(clears) == 7 and clears[-1]["total"] == 39 and clears[-1]["album"] == album,
              "campaign result")
    old = verify("vintage", read(GAME / "patches/paris-arrivals.json"), ["traffic-montmartre"])
    for report, initial, end, count in ((full, 40, 32, 77), (old, 42, 34, 36)):
        before = report["before"][0]["sprites"]["slivers"]
        after = report["after"][0]["sprites"]["slivers"]
        check((before["peak"], after["peak"], before["over_budget_frames"]) ==
              (initial, end, count), "stress case")
    safe = read(DOCS / "within-budget.json")
    prefix = replay("charges-team")
    prefix["frames"] = 6185
    for key in ("checks", "p1", "p2"):
        prefix[key] = [e for e in prefix[key] if e["frame"] < prefix["frames"]]
    check(safe["before"][0]["input_sha256"] == digest(prefix), "control route")
    check(safe["ok"] and safe["status"] == "within_budget" and "patch" not in safe
          and safe["before_sha256"] == full["after_sha256"], "safe route")
    return dict(ok=True, rom_sha256=full["after_sha256"], verified_routes=3, safe_routes=1)


if __name__ == "__main__":
    try:
        print(json.dumps(main()))
    except (KeyError, OSError, TypeError, ValueError, IndexError) as error:
        print(json.dumps(dict(ok=False, error=str(error))))
        sys.exit(1)
