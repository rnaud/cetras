"""Check every campaign update, including frames between scripted assertions."""
from contract import digest


def measure(trace, plan):
    stages = plan["stages"]
    duration = plan["load_frames"]
    phase = number = mode = 0
    tour = plan.get("tour")
    prior_end = prior_gallery = checkpoint = 0
    album = cleared = saved = 0
    results, loads = [], []
    previous = None
    title = request = 0
    players = 1
    # JSON keys are strings. Restore chronological order before hashing or comparing.
    frames = sorted((int(key), value) for key, value in trace.items())
    if not frames:
        raise ValueError("empty campaign trace")
    for frame, state in frames:
        def expect(key, wanted):
            if state.get(key) != wanted:
                raise ValueError(f"frame {frame}: {key} expected {wanted}, got {state.get(key)}")

        if previous is not None and frame != previous + 1:
            raise ValueError(f"frame {frame}: nonconsecutive campaign updates")
        previous = frame
        # A street defeat returns to the one-player title. Joining again is optional.
        if state["players"] not in (1, 2):
            raise ValueError(f"frame {frame}: invalid player count")
        if players == 2 and not (state.get("title") and
                                 ((not phase and not state["loading"]) or request == 5)):
            expect("players", 2)
        players = state["players"]
        if not phase and state["loading"]:
            request = state.get("route_request", 0)
            if request:
                if request == 5 and tour and (prior_end or prior_gallery):
                    mode = 0
                elif request == 4 and tour and title and state["run_mode"] in (1, 2):
                    mode = state["run_mode"]
                    checkpoint = state["saved_clear"]
                    expect("run_points", 0)
                    expect("run_end", 0)
                elif not title or request not in (1, 2, 3):
                    raise ValueError(f"frame {frame}: invalid title selection")
                if request == 1:
                    expect("practice", 1)
                    if not 1 <= state["route_choice"] <= len(stages):
                        raise ValueError(f"frame {frame}: invalid practice district")
                elif request == 3:
                    expect("route_choice", 0)
                    if not number and not state["practice"]:
                        raise ValueError(f"frame {frame}: unexpected story restart")
                elif request == 2 and not state["saved_clear"]:
                    raise ValueError(f"frame {frame}: missing checkpoint")
            elif not cleared & (1 << number):
                raise ValueError(f"frame {frame}: loading before district clear")
            phase = 1
            duration = plan["load_frames"] + (tour["rush_load_frames"] if mode == 2 else 0)
            loads.append(dict(start=frame, district=number + 1,
                              players=players if request else results[-1]["players"]))
            if request:
                loads[-1]["selection"] = {1: "practice", 2: "resume", 3: "story",
                                          4: "rush" if mode == 2 else "arcade", 5: "gallery" if prior_gallery else "title"}[request]
        expect("loading", phase)
        if phase:
            # A second pad can start directly from the title. Until the
            # first render of the new district the old title probes still
            # describe one actor. Ordinary transitions must keep both pads.
            if request and phase == 3:
                loads[-1]["players"] = players
            expect("players", loads[-1]["players"])
            if phase == 2:
                if request == 1:
                    number = state["route_choice"] - 1
                    album = cleared = saved = 0
                elif request in (3, 4, 5):
                    expect("practice", 0)
                    number = 0
                elif request == 2:
                    cleared = state["saved_clear"]
                    number = cleared.bit_length() % len(stages)
                    album, saved = state["album"], state["rescued_total"]
                    if cleared & (cleared + 1) or album & ~cleared:
                        raise ValueError(f"frame {frame}: invalid checkpoint")
                else:
                    number = (number + 1) % len(stages)
                if number == 0:
                    album = cleared = saved = 0
            # Phases 1 and 2 retain the previous render's district-local probes.
            if phase >= 3:
                expect("boss", int(mode == 2))
                expect("camera", tour["arenas"][number] if mode == 2 else 0)
                if request == 5:
                    expect("title", 1)
                for field in ("clear", "card", "grade", "ticks", "rescued", "rescue_mask",
                              "paused", "driver", "passenger", "riders"):
                    expect(field, 0)
                expect("hearts", 3)
            if phase == duration:
                loads[-1].update(end=frame, destination=number + 1)
                phase = 0
            else:
                phase += 1
        elif state["clear"]:
            if not cleared & (1 << number):
                if mode == 2:
                    expect("rescued", 0)
                    expect("card", 0)
                elif not 1 <= state["rescued"] <= 8:
                    raise ValueError(f"frame {frame}: invalid rescue count")
                expect("rescue_mask", (1 << state["rescued"]) - 1)
                if state["card"] not in (0, 1):
                    raise ValueError(f"frame {frame}: invalid postcard flag")
                cleared |= 1 << number
                saved += state["rescued"]
                album |= state["card"] << number
                results.append(dict(frame=frame, district=number + 1, players=state["players"],
                                    rescued=state["rescued"], album=album, total=saved))
            expect("grade", 3 if state["card"] else 2)
            expect("rescued", results[-1]["rescued"])
            expect("card", (album >> number) & 1)
            expect("players", results[-1]["players"])
        elif cleared & (1 << number):
            raise ValueError(f"frame {frame}: results ended without a district change")
        if tour:
            if request != 5 or state["loading"] != 1:
                expect("run_mode", mode)
            if mode:
                expect("saved_clear", checkpoint)
                expect("practice", 0)
                if not state["loading"]:
                    if mode == 2:
                        for key in ("rescued", "card", "rescue_mask", "rescued_total", "album"):
                            expect(key, 0)
                        expect("camera", tour["arenas"][number])
                        if not state["boss"]:
                            raise ValueError(f"frame {frame}: missing Rush encounter")
                    if state["clear"]:
                        expect("run_end", 2 if number + 1 == len(stages) else 0)
                    elif state["run_end"] and (state["run_end"] != 1 or
                            (state["hearts"] and not (state.get("front_kind") and not state["front_lives"]))):
                        raise ValueError(f"frame {frame}: unearned defeat")
            prior_end = state["run_end"]
        if plan.get("gallery"):
            prior_gallery = state["gallery_entry"]
            if prior_gallery and (not state["title"] or mode or state["loading"] or prior_gallery > 17):
                raise ValueError(f"frame {frame}: unexpected gallery entry")
        title = state.get("title", 0)
        expect("district_no", number + 1)
        expect("completed", cleared)
        expect("album", album)
        expect("rescued_total", saved)
    return dict(trace_sha256=digest(frames), clears=results, transitions=loads)
