"""Extend a controller route using its recorded Start and clean-restart assertions."""
from contract import digest
from play import inputs


def extend(previous, stage):
    """Compose standard single-clear cases. Time zero is the input before the first step."""
    for case in (previous, stage):
        inputs(case)
        if "pcm" in case:
            raise ValueError("author audio windows again on the complete soundtrack")
    prior = {row["frame"]: row["state"] for row in previous["checks"]}
    starts = [n for n, state in prior.items() if state.get("loading") == 1]
    if not starts:
        raise ValueError("campaign needs a final loading=1 checkpoint")
    at = max(starts) - 1
    old = prior.get(at, {})
    number = old.get("district_no", 0)
    if (old.get("clear") != 1 or not 1 <= number < 7
            or old.get("completed") != (1 << number) - 1
            or not {"rescued_total", "album"} <= old.keys()
            or not any(e["frame"] == at and "start" in e["buttons"] for e in previous["p1"])):
        raise ValueError("check final district, clear, completed, album and rescued_total at Start")
    restart = [n for n, s in prior.items()
               if n > at + 1 and s.get("loading") == n - at and s.get("district_no") == 1
               and s.get("completed") == s.get("album") == s.get("rescued_total") == 0]
    if len(restart) != 1:
        raise ValueError("check the fresh campaign on the last loading update")
    ready = restart[0]
    players = prior[ready].get("players")
    if players not in (1, 2) or bool(stage["p2"]) != (players == 2):
        raise ValueError("keep the same number of players in the next case")
    if not stage["p1"]:
        raise ValueError("next case needs Start on pad 1")
    begin = stage["p1"][0]["frame"]
    shift = ready - begin
    result = {}
    for pad in ("p1", "p2"):
        pad_in = stage[pad]
        events = [e for e in previous[pad] if e["frame"] <= at]
        if events and events[-1]["buttons"]:
            events.append(dict(frame=at + 1, buttons=[]))
        if pad_in and (pad_in[0]["frame"] != begin or "start" not in pad_in[0]["buttons"]):
            raise ValueError(f"{pad}: start the district with all active controllers together")
        for i, event in enumerate(pad_in):
            if i and "start" in event["buttons"]:
                raise ValueError("next case must play directly through to results without Start")
            events.append(dict(frame=event["frame"] + shift,
                               buttons=[b for b in event["buttons"] if b != "start"]))
        result[pad] = events
    checks = [e for e in previous["checks"] if e["frame"] <= at + 1]
    checks.append(dict(frame=ready, state=dict(
        district_no=number + 1, loading=ready - at, players=players, clear=0, card=0, rescued=0,
        completed=old["completed"], album=old["album"], rescued_total=old["rescued_total"])))
    if not stage["checks"]:
        raise ValueError("next case needs a final clear checkpoint")
    end = stage["checks"][-1]
    final = end["state"]
    if final.get("clear") != 1 or not {"card", "rescued"} <= final.keys() or final["card"] > 1:
        raise ValueError("end the district with clear, card and rescued")
    for row in stage["checks"]:
        state = row["state"]
        if (not begin < row["frame"] <= end["frame"] or "district_no" in state
                or row is not end and state.get("clear")):
            raise ValueError("use a single district from the first playable update through one clear")
        checks.append(dict(frame=row["frame"] + shift, state=dict(state, district_no=number + 1)))
    # Keep the previous results dwell and the held-Start restart sequence.
    clears = [n for n, s in prior.items() if n < at and s.get("clear") == 1]
    if not clears or any(max(clears) < n < at for n in starts):
        raise ValueError("check the last clear before pressing Start")
    advance = end["frame"] + shift + (at - max(clears))
    checks.append(dict(frame=advance, state=dict(
        clear=1, district_no=number + 1, completed=(2 << number) - 1,
        album=old["album"] | final["card"] << number,
        rescued_total=old["rescued_total"] + final["rescued"])))
    for pad in ("p1", "p2"):
        events = result[pad]
        if events and events[-1]["frame"] >= advance:
            raise ValueError("stop district inputs before continuing from results")
        events.extend(dict(e, frame=e["frame"] + advance - at)
                      for e in previous[pad] if e["frame"] >= at)
    checks.extend(dict(e, frame=e["frame"] + advance - at)
                  for e in previous["checks"] if e["frame"] > at)
    result["checks"] = checks
    result["frames"] = previous["frames"] + advance - at
    inputs(result)
    return dict(case=result, case_sha256=digest(result), frame_offset=shift,
                first_update=ready + 1, continue_at=advance)
