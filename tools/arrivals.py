"""Predict camera races offline and check specific entrances in a native replay."""
import convoy


def forecast(game, stage):
    """Project uninterrupted travel at nominal speeds, without contact or combat.

    Each interval covers first-step positions for any integer camera overshoot
    at the trigger, including the extra movement tick on every fourth frame.
    """
    clocks = convoy.countdowns(game, stage)
    rows = convoy.actors(game["patrol"])
    paths = convoy.routing(rows, clocks)
    result = []
    for i, row in enumerate(rows):
        motion = row.get("entry", row.get("descent"))
        if not motion or not row["source"]:
            continue
        fall = "descent" in row
        cue = paths["drop_cue" if fall else "patrol_cue"][i]
        start = max(cue, paths["post_open"][i], 0)
        if fall:
            left = right = row["x"] + ((142*motion["drift"]) >> 4)
        else:
            x = motion["start"]
            if x < row["x"]:
                left, right = x+1, min(row["x"], x+2)
            else:
                left, right = max(row["x"], x-2), x-1
        info = dict(source=row["source"], kind="descent" if fall else "entry",
                    authored_cue=motion["camera"], countdown_at=start, delay=motion["delay"])
        for key, speed in (("walk", 16*game["movement"]["speed"]),
                           ("ride", game["vehicle"]["speed16"])):
            # Any phase of a constant-speed sixteenth-pixel accumulator.
            distance = motion["delay"]*speed
            lo = start + distance//16
            hi = start + (distance+speed-1)//16
            if fall and row["source"] in clocks:
                edge = paths["patrol_cue"][i]
                lo, hi = max(lo, edge), max(hi, edge+(speed-1)//16)
            info[key] = dict(speed16=speed, first_x=[left-hi, right-lo],
                             behind=right-lo < -15)
        result.append(info)
    return result


def targets(bundle, requests):
    """Map a source key such as seine:27 to its physical one-based patrol row."""
    if not bundle or "convoy" not in bundle.stages[0][0].get("patrol", {}):
        raise ValueError("--require-actor needs a linked convoy campaign")
    keys = {}
    for i, (game, _) in enumerate(bundle.stages):
        district = bundle.source["spec"]["stages"][i]["id"]
        for n, row in enumerate(convoy.actors(game["patrol"]), 1):
            if row["source"]:
                keys[f"{district}:{row['source']}"] = (i+1, n)
    if requests == ["all"]:
        if not keys:
            raise ValueError("no scripted foot actors in campaign")
        return keys
    for key in requests:
        if key not in keys:
            raise ValueError(f"--require-actor {key}: expected DISTRICT:ID of a scripted foot actor")
    return {key:keys[key] for key in requests}


def observations(trace, targets):
    """Count matching display requests and check the following OAM snapshot.

    Ignore a clipped edge sliver for the acceptance gate. A whole body slot in
    OAM does not guarantee that the PPU had time to draw every tile on a line.
    """
    result = {}
    for key, (district, row) in targets.items():
        item = dict(row=row, requests=0, center_updates=0, oam_updates=0, recoil_updates=0,
                    first_request=None, first_oam=None, first_removed=None)
        for frame, tick in trace.items():
            if tick["district_no"] != district or tick.get("front_kind") or any(tick[k] for k in
                    ("title", "loading", "room", "boss", "clear", "paused")):
                continue
            if item["first_removed"] is None and tick["removed_rows"] & (1 << (row-1)):
                item["first_removed"] = frame
            slot = next((s for s in "abcde" if tick["patrol_"+s] == row), None)
            if slot is None:
                continue
            item["requests"] += 1
            x = tick["patrol_x_"+slot] - tick["camera"]
            if item["first_request"] is None:
                item["first_request"] = dict(frame=frame, x=x, pose=tick["state_"+slot])
            if not 0 <= x < 256:
                continue
            item["center_updates"] += 1
            after = trace.get(frame+1)
            if not after or after["district_no"] != district or after["loading"]:
                continue
            # An officer can lean by two pixels while issuing an order.
            drawn_x = after["patrol_left_"+slot]
            y = after["patrol_y_"+slot]
            lean = 2 if tick["state_"+slot] == 9 else 0
            if after["patrol_large_"+slot] and 0 <= y < 224 and abs(drawn_x+16-x) <= lean:
                item["oam_updates"] += 1
                if tick["state_"+slot] == 17:
                    item["recoil_updates"] += 1
                if item["first_oam"] is None:
                    item["first_oam"] = dict(frame=frame+1, left=drawn_x, top=y, slot=slot)
        item["ok"] = bool(item["oam_updates"])
        result[key] = item
    return result
