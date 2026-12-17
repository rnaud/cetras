"""A fillable, ROM-bound checklist for observations on a physical console."""
from datetime import date

from contract import obj, string, validate

COMMON = {
    "cold_boot": "Power on from cold. Confirm a responsive title screen.",
    "reset": "Reset during play. Start again and check for stale state.",
    "display": "Inspect HUD, scene edges and 4:3 character proportions on the display.",
    "solo": "Move, jump, turn and pause with pad 1. Resume and finish the route.",
    "coop": "Join with pad 2, overlap, split heights, then finish with both players.",
    "sound": "Listen for music, action cues, clipping and silence after pauses.",
    "timing": "Check busy co-op scenes for slowdown, flicker and missing graphics.",
    "restart": "Check the results and use Start to replay from a clean state.",
}


def checklist(report):
    checks = COMMON.copy()
    if "native" in report:
        for key in ("solo", "coop"):
            checks.pop(key)
        checks["controls"] = "Exercise the project controls, objectives and all supported controllers."
        checks["video"] = "Check project-specific PPU effects, transitions and screen edges."
        if report["native"]["audio"] == "silent":
            checks["sound"] = "Check that the cartridge stays silent."
        return checks
    if "campaign" in report:
        checks["progress"] = "At each results screen check the album, then continue with both pads."
        checks["district_change"] = (
            "Check scenery, prompts, audio and controls after each change. Watch for stale sprites."
        )
        checks["restart"] = "Finish the last district. Hold Start across the restart and check a fresh album."
        campaign = report["campaign"]
        if "gallery" in campaign:
            checks.update(
                gallery="Press A and cycle crew, garage and cards. Check for torn animation or wrong captions.",
                gallery_exit="Return with Y, B, A and Start. Launch Story, practice, Arcade and Boss Rush.",
                garage="Board a vehicle in Story. Reset and reopen the garage. Check that practice adds no ride.",
                story_save="Use a spare save. Clear two districts with cards. Reboot and resume with X + Start.",
                cards="Check the two-card and four-card crew unlocks. Verify all seven cards on the complete ending.",
            )
            if campaign["gallery"].get("postcards") == "lifetime":
                checks["lifetime_album"] = (
                    "Use a copy of an old save. Start a new Story and miss the first card. Reboot. "
                    "Check the old unlocks under A and the new run's cards on the title."
                )
            if "roster" in campaign["gallery"]:
                checks["crew"] = (
                    "On each pad use Left and Right to change heroes. Try matching heroes, a late join, "
                    "Marcel's jump and Camille's speed. Check colors after the first district change."
                )
            if "tour" in campaign:
                checks.update(
                    high_scores="Set Arcade and Boss Rush records. Reboot and check both scores and Story progress.",
                    boss_rush="Spend a guard with X. Check the count, the shield marker and the next fight.",
                )
            if "banner" in report.get("rom_assets", {}):
                checks["marquee"] = (
                    "Check faces, logo, both cursor arrows and bottom controls at 4:3. Look for leftover tiles on Start."
                )
                checks["misses"] = (
                    "On pause or results read MISS. Record the count before and after co-op driving and boss attacks."
                )
        for i, district in enumerate(report["districts"], 1):
            for key, prompt in checklist(district).items():
                if key not in COMMON:
                    checks[f"district_{i}_{key}"] = district["stage_id"] + " · " + prompt
        return checks
    if "scene" in report:
        checks["entities"] = "Trigger objects with both pads. Lose, retry and verify the objective resets."
    elif "circuit" in report:
        checks["switches"] = "Share one switch, operate two different switches and reset."
    else:
        checks["rescue"] = "Miss a civilian, return, rescue them and cross the gate."
    if "room" in report:
        checks["room"] = "Collect the postcard and return. Recheck the street and music."
    if report.get("animation", {}).get("poses_per_player") == 18:
        checks["vehicle"] = "Board together, reverse and have the passenger take over."
    if "hoist" in report:
        checks["hoist"] = "Ride down together, split up and rescue from the high scaffold."
    if "finale" in report:
        checks["finale"] = "Lose in the arena, retry and clear. Check restoration and results."
    return checks


SETUP = ("model", "cartridge", "firmware", "controllers", "display", "connection")


def schema(checks):
    observation = obj(result={"enum": ["pass", "fail", "untested"]}, notes=string(r"[\s\S]*"))
    return obj(
        version={"const": 1},
        rom_sha256=string(r"[0-9a-f]{64}"),
        tested_on=string(r"[0-9]{4}-[0-9]{2}-[0-9]{2}"),
        system={"enum": ["original_ntsc_snes"]},
        setup=obj(**{key: string(r"[\s\S]*\S[\s\S]*") for key in SETUP}),
        observations=obj(**{key: observation for key in checks}),
    )


def review(report, record=None):
    checks = checklist(report)
    if record is None:
        blank = dict(version=1, rom_sha256=report["sha256"], tested_on="", system="",
                     setup=dict.fromkeys(SETUP, ""),
                     observations={key: dict(result="untested", notes="") for key in checks})
        return dict(status="pending", template=blank, checks=checks, schema=schema(checks))
    validate(record, schema(checks))
    if record["rom_sha256"] != report["sha256"]:
        raise ValueError("$.rom_sha256: record belongs to a different cartridge image")
    if date.fromisoformat(record["tested_on"]) > date.today():
        raise ValueError("$.tested_on: observation date is in the future")
    outcomes = {result: [] for result in ("pass", "fail", "untested")}
    for key, observation in record["observations"].items():
        result = observation["result"]
        if result == "fail" and not observation["notes"].strip():
            raise ValueError(f"$.observations.{key}.notes: describe the failure and input sequence")
        outcomes[result].append(key)
    if outcomes["fail"]:
        status = "reported_failure"
    elif outcomes["untested"]:
        status = "partial" if outcomes["pass"] else "pending"
    else:
        status = "reported_pass"
    return dict(ok=status == "reported_pass", status=status, outcomes=outcomes,
                evidence="operator observations", record=record)
