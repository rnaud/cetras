"""Short, independent counterexamples to a win. Probe the same ROM with fresh input."""
import json
import struct

import native
from play import inputs

FIELDS = ("scene mode tick phase gaps paused pad notes saved left_ship right_ship pad2 "
          "stars state age wins rounds losses score best chain misses grade meter "
          "action position target ghost precise linked").split()


def cases(number, route):
    # Each comparison starts with a new cartridge. Indices in expected are
    # wall ticks from the initial B press, including any paused ticks.
    start = 40

    def trial(name, moves, expected, other=None):
        def events(changes):
            return [dict(frame=start+t, buttons=buttons.split())
                    for t, buttons in sorted(changes.items()) if t <= max(expected)]
        replay = dict(frames=start+max(expected)+3, checks=[],
                      p1=events({0:"b", 1:"", **moves}), p2=events(other or {}))
        return name, replay, expected

    def line(i):
        return {v["frame"]-130:" ".join(v["buttons"]) for v in route(i)["p1"]
                if v["frame"] >= 130}

    taps = {t+offset:button for t in range(12,960,12)
            for offset,button in enumerate(("b",""))}
    yield trial("fixed twelve-tick pulse", taps, {959:dict(state=3, wins=0, losses=1, age=960)})

    if number == 0:
        yield trial("buffer before landing", {38:"b",39:"",52:"b",53:""},
                    {53:dict(position=0),62:dict(position=9),84:dict(stars=0, misses=1)})
        yield trial("no automatic bounce", {42:"b"},
                    {51:dict(position=33),84:dict(position=0, misses=1)})
    elif number == 1:
        yield trial("wrong bend", {5:"left",32:""}, {84:dict(target=201, misses=1)})
        yield trial("hold the first line", {5:"right",32:""},
                    {84:dict(grade=2, stars=1),180:dict(grade=0, stars=1, misses=1, chain=0)})
        yield trial("slide", {5:"right b",32:""}, {84:dict(position=200, grade=2)})
        yield trial("ghost respects pause", {**line(1),425:"start",426:"",437:"start",438:""},
                    {424:dict(age=25, ghost=174),434:dict(age=25, ghost=174),
                     444:dict(age=33, ghost=195)})
    elif number == 2:
        yield trial("premature release", {6:"b",60:""}, {60:dict(misses=1, stars=0)})
        yield trial("lost trophy", {6:"b"}, {103:dict(misses=1, stars=0)})
        yield trial("two sizes", line(2), {68:dict(grade=1, score=5),
                                           172:dict(grade=3, score=21)})
    elif number == 3:
        yield trial("out of frame", {15:"b",38:""}, {38:dict(misses=1)})
        yield trial("edge of frame", {30:"b",54:""}, {54:dict(grade=1, score=5)})
        yield trial("quick snap", {62:"b",64:""}, {64:dict(grade=1, stars=1, position=213)})
    elif number == 4:
        yield trial("racing route fails", line(1), {270:dict(stars=0, misses=3)})
        yield trial("jet without hover", {**line(4),158:""}, {174:dict(stars=1, misses=1)})
        yield trial("tank runs dry", {**line(4),130:"b"}, {174:dict(meter=44, misses=1)})
    elif number == 5:
        yield trial("short", {2:"b"}, {42:dict(position=53, action=2, misses=1)})
        yield trial("overshoot", {17:"b"}, {60:dict(position=91, action=3, misses=1)})
        yield trial("tap at station", {28:"b",29:""}, {48:dict(position=122, stars=0)})
    elif number == 6:
        yield trial("wrong lane", {16:"right",17:"left"}, {17:dict(stars=0, misses=1)})
        yield trial("held lane", {16:"left"}, {56:dict(stars=1, chain=0, misses=1)})
        yield trial("pause before beat", {10:"start",11:"",22:"start",23:"",28:"left"},
                    {20:dict(age=10, paused=1, notes=1),27:dict(age=16, notes=1),
                     28:dict(age=17, position=16, grade=2, notes=2)})
    elif number == 7:
        yield trial("one pixel wide", {8:"right",22:""},
                    {104:dict(position=156, target=176, misses=1)})
        yield trial("inside", {8:"right",23:""},
                    {104:dict(position=158, grade=1),116:dict(phase=116)})
        yield trial("boost", line(7), {104:dict(grade=2),116:dict(phase=128, age=117)})
    elif number == 8:
        yield trial("hidden", {10:"left",34:"",40:"b"}, {40:dict(action=1, misses=1)})
        yield trial("normal sunlight", line(8), {60:dict(target=57, grade=2)})
        yield trial("fast sunlight", {10:"left r",34:"r",60:"b"},
                    {60:dict(target=42, position=56, misses=1)})
    else:
        yield trial("automatic wingman", line(9), {170:dict(linked=0, stars=3, wins=1)})
        yield trial("tap cannot link", {1:"down",14:"",20:"b",21:""},
                    {21:dict(misses=1, stars=0)})
        yield trial("partner breaks formation", {1:"down",14:"",20:"b",55:""},
                    {30:dict(meter=8),40:dict(meter=8),52:dict(meter=20),
                     55:dict(stars=1, linked=1)}, {1:"up",12:"",24:"up",33:"",37:"down",46:""})


def measure(folder, number, route, symbol):
    sym = folder / "game.sym"
    results = []
    for name, replay, expected in cases(number, route):
        native.run([native.LUNA, "state", folder/"game.sfc", "--until-frame", str(replay["frames"]),
                    "--no-render", "--peek-at", symbol(sym, "WaitForVBlank"),
                    "--peek", symbol(sym, "probe")+f":{2*len(FIELDS):x}",
                    "--peek-at-out", folder/"hits.csv", "--out", folder/"state.json",
                    *inputs(replay)])
        rows = json.loads((folder/"state.json").read_text())["peek_hits"]
        start = replay["p1"][0]["frame"]
        observed = {}
        baseline = next((row for row in rows if row["frame"] == start), None)
        if baseline is None:
            raise ValueError(f"{name}: missing start frame")
        baseline_notes = struct.unpack_from("<H", bytes.fromhex(
            baseline["peeks"][0]["bytes_hex"]), FIELDS.index("notes")*2)[0]
        for row in rows:
            tick = row["frame"]-start-1
            if tick in expected:
                values = struct.unpack(f"<{len(FIELDS)}H", bytes.fromhex(row["peeks"][0]["bytes_hex"]))
                data = dict(zip(FIELDS, values))
                data["notes"] -= baseline_notes
                observed[tick] = {key:data[key] for key in expected[tick]}
                if data["gaps"]:
                    observed[tick]["gaps"] = data["gaps"]
        results.append(dict(name=name, replay=replay, expected=expected,
                            observed=observed, ok=expected == observed))
    return dict(trials=results, ok=all(row["ok"] for row in results))
