"""Controller-route simulation and synthesis for CETRAS scene projects."""
import json
from pathlib import Path

import play
import scene
import scene_world


def _plan_level_inputs(game, lv, start_frame, speed, jump, gravity, has_combat):
    """Synthesize deterministic P1 controller inputs for one scene level."""
    p1 = []
    if start_frame == 40:
        p1.append({"frame": 40, "buttons": ["start"]})
    t = start_frame + 1
    x = 40
    # Estimate jump duration and horizontal travel distance during a full arc.
    jump_ticks = max(20, int(round(2 * jump / max(1, gravity))))
    half_air = jump_ticks // 2
    dist = lv["distance"]
    entities = sorted(lv["entities"], key=lambda e: e["x"])

    # Compute key x positions of hazards to jump over vs stomp targets.
    hazards = []
    stomps = []
    for e in entities:
        effs = {p["effect"] for p in e["phases"]}
        if "hurt" in effs and not e.get("until"):
            hazards.append(e["x"])
        elif "stomp" in effs:
            stomps.append(e["x"])

    max_x = dist - 16
    if lv["objective"]["finish"] == "instant" and entities:
        max_x = min(dist - 16, max(e["x"] for e in entities) + 24)

    # Walk right, scheduling jumps before hazards / stomps or shots when combat is enabled.
    p1.append({"frame": t, "buttons": ["right"]})
    cur_t = t
    cur_x = x
    shot_frames = set()
    jump_frames = set()

    for sx in stomps:
        if has_combat:
            # Fire when ~70px left of the enemy.
            fire_x = max(cur_x + 4, sx - 72)
            fire_t = cur_t + max(1, (fire_x - cur_x) // max(1, speed))
            shot_frames.add(fire_t)
        else:
            # Jump ~3/4 of jump arc before enemy so descent stomps it.
            lead_px = int(speed * (jump_ticks * 0.72))
            jt = cur_t + max(1, (sx - lead_px - cur_x) // max(1, speed))
            jump_frames.add(jt)

    for hx in hazards:
        # Jump half an arc before hazard so apex clears it cleanly.
        lead_px = int(speed * half_air)
        jt = cur_t + max(1, (hx - lead_px - cur_x) // max(1, speed))
        jump_frames.add(jt)

    events = sorted(set(jump_frames) | set(shot_frames))
    for f in events:
        btns = ["right"]
        if f in jump_frames:
            btns.append("b")
        if f in shot_frames:
            btns.append("y")
        p1.append({"frame": f, "buttons": btns})
        p1.append({"frame": f + 1, "buttons": ["right"]})

    travel_ticks = max(40, (max_x - cur_x) // max(1, speed) + 45)
    return p1, cur_t + travel_ticks


def synthesize(game, rom, max_attempts=3):
    """Synthesize and verify a winning controller route against the compiled native ROM."""
    if "scene" not in game:
        raise ValueError("simulate currently supports scene projects")
    mv = game["movement"]
    speed = mv["speed"]
    jump = mv["jump"]
    gravity = mv["gravity"]
    levels = scene_world.resolve_levels(game) if scene_world.has_world(game) else [
        dict(
            id="main",
            name=game.get("district", "MAIN")[:11],
            distance=game["distance"],
            objective=game["scene"]["objective"],
            entities=scene.resolve(game["scene"]),
        )
    ]
    combat_always = bool(game["scene"].get("combat", {}).get("enabled", False))
    attempts = []

    for offset in (0, -6, 6)[:max_attempts]:
        p1 = []
        cursor = 40
        has_combat = combat_always
        for idx, lv in enumerate(levels):
            seg, next_cursor = _plan_level_inputs(
                game, lv, cursor, speed, jump, gravity, has_combat
            )
            if offset and idx == 0:
                seg = [
                    dict(row, frame=max(41, row["frame"] + offset))
                    if "b" in row["buttons"] or "y" in row["buttons"]
                    else row
                    for row in seg
                ]
            p1.extend(seg)
            if any(e.get("grants") == "shot" for e in lv["entities"]):
                has_combat = True
            if any(e.get("grants") == "speed" for e in lv["entities"]):
                speed += 1
            if any(e.get("grants") == "jump" for e in lv["entities"]):
                jump += 14
            cursor = next_cursor

        # Deduplicate/sort p1 frames cleanly.
        merged = {}
        for row in p1:
            merged[row["frame"]] = sorted(set(row["buttons"]))
        script = [{"frame": f, "buttons": b} for f, b in sorted(merged.items())]
        total_frames = max(120, cursor + 30)
        probe_case = {"frames": total_frames, "p1": script, "p2": [], "checks": []}
        res = play.replay(rom, probe_case, trace=True)
        trace = res["trace"]
        clear_frame = next((f for f in sorted(trace) if trace[f].get("clear") == 1), None)
        attempts.append(dict(offset=offset, frames=total_frames, clear_frame=clear_frame, skipped=res["skipped"]))
        if clear_frame is not None and not res["skipped"]:
            check_frame = min(total_frames - 1, clear_frame + 5)
            st = trace[check_frame]
            verified_case = {
                "frames": check_frame + 10,
                "p1": [row for row in script if row["frame"] < check_frame + 10],
                "p2": [],
                "checks": [
                    {
                        "frame": check_frame,
                        "state": {
                            "clear": 1,
                            "taken": st["taken"],
                            "events": st["events"],
                            "hearts": st["hearts"],
                        },
                    }
                ],
            }
            verify_res = play.replay(rom, verified_case)
            if not verify_res["failures"] and not verify_res["skipped"]:
                return dict(
                    ok=True,
                    clear_frame=clear_frame,
                    attempts=attempts,
                    replay=verified_case,
                    result=verify_res,
                )
    return dict(ok=False, error="could not synthesize a winning route within attempt budget", attempts=attempts)
