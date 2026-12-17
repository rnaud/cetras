"""Reusable genre starter presets built on shared CETRAS systems (no engine fork)."""
from copy import deepcopy
import json
from pathlib import Path

GENRES = ("platformer", "shmup", "topdown", "racing", "rpg", "fighter")


def _base_scene(root):
    return json.loads((Path(root) / "templates/scene/game.json").read_text())


def _ent(eid, x, y, effect, frame="on", ticks=24, dx=0, dy=0, layer="team",
         hw=8, hh=8, pal=2, **extra):
    e = dict(
        id=eid, x=x, y=y,
        collider=dict(layer=layer, half_width=hw, half_height=hh),
        phases=[dict(ticks=ticks, dx=dx, dy=dy, frame=frame, effect=effect, palette=pal)],
    )
    e.update(extra)
    return e


def _patrol(eid, x, y, effect, dx, ticks=24, frame="off", pal=5, **extra):
    e = dict(
        id=eid, x=x, y=y,
        collider=dict(layer="team", half_width=8, half_height=8),
        phases=[
            dict(ticks=ticks, dx=dx, dy=0, frame=frame, effect=effect, palette=pal),
            dict(ticks=ticks, dx=-dx, dy=0, frame=frame, effect=effect, palette=pal),
        ],
    )
    e.update(extra)
    return e


def build_preset(root, genre, title):
    game = _base_scene(root)
    game["title"] = title

    if genre == "platformer":
        game["district"] = "SKY STEPS"
        game["sections"]["pages"][0]["platforms"] = [[110, 182, 164]]
        game["sections"]["pages"][1]["platforms"] = [[70, 154, 162]]
        game["scene"].update(
            instruction="STOMP FOES AND GRAB COINS",
            rules={"immunity_ticks": 45, "hazard_damage": 1, "stomp_bounce": 54},
            graphics={"parallax": {"sky_shift": 2}, "transition": {"fade_ticks": 8},
                      "particles": {"kind": "snow", "count": 3, "speed_x": 0, "speed_y": 1, "palette": 4}},
            objective={"collect": 2, "finish": "exit", "require": ["hopper"]},
            entities=[
                _ent("coin1", 104, 174, "take", pal=2),
                _patrol("hopper", 196, 174, "stomp", -1, ticks=16, pal=5),
                _ent("coin2", 310, 174, "take", pal=2, after="hopper"),
            ],
        )
        replay = {
            "frames": 260,
            "p1": [
                {"frame": 40, "buttons": ["start"]},
                {"frame": 41, "buttons": ["right"]},
                {"frame": 85, "buttons": ["right", "b"]},
                {"frame": 86, "buttons": ["right"]},
            ],
            "p2": [],
            "checks": [{"frame": 250, "state": {"clear": 0, "hearts": 2}}],
        }
        return game, {"play.json": replay}

    if genre == "shmup":
        game["district"] = "STAR SWEEP"
        game["distance"] = 256
        game["sections"]["pages"] = [game["sections"]["pages"][0]]
        game["scene"].update(
            instruction="PRESS Y TO FIRE AT WAVES",
            camera={"mode": "locked", "lock_x": 0},
            combat={"enabled": True},
            graphics={"particles": {"kind": "sparks", "count": 4, "speed_x": -2, "speed_y": 0, "palette": 4}},
            objective={"collect": 1, "finish": "instant"},
            entities=[
                _ent("scout", 148, 174, "stomp", frame="off", pal=5, counts=True),
                _ent("wing", 210, 174, "stomp", frame="off", pal=3, after="scout"),
            ],
        )
        replay = {
            "frames": 110,
            "p1": [
                {"frame": 40, "buttons": ["start"]},
                {"frame": 42, "buttons": ["y"]},
                {"frame": 43, "buttons": []},
            ],
            "p2": [],
            "checks": [{"frame": 90, "state": {"shots_fired": 1, "taken": 1, "clear": 1}}],
        }
        return game, {"play.json": replay}

    if genre == "topdown":
        game["district"] = "VAULT KEYS"
        game["distance"] = 256
        game["sections"]["pages"] = [game["sections"]["pages"][0]]
        game["scene"].update(
            instruction="HIT SWITCH TO OPEN GATE",
            camera={"mode": "locked", "lock_x": 0},
            objective={"collect": 1, "finish": "instant"},
            entities=[
                _ent("switch", 88, 174, "trigger", pal=4),
                _ent("gate", 140, 174, "hurt", frame="off", pal=3, until="switch"),
                _ent("chest", 188, 174, "take", pal=2, after="switch"),
            ],
        )
        replay = {
            "frames": 150,
            "p1": [
                {"frame": 40, "buttons": ["start"]},
                {"frame": 41, "buttons": ["right"]},
            ],
            "p2": [],
            "checks": [{"frame": 135, "state": {"events": 5, "taken": 1, "clear": 1}}],
        }
        return game, {"play.json": replay}

    if genre == "racing":
        game["district"] = "TURBO LANE"
        game["movement"]["speed"] = 3
        game["scene"].update(
            instruction="GRAB BOOST AND RACE EXIT",
            rules={"immunity_ticks": 30, "hazard_damage": 1, "stomp_bounce": 40},
            objective={"collect": 1, "finish": "exit"},
            entities=[
                _ent("turbo", 96, 174, "take", pal=4, grants="speed"),
                _patrol("cone", 240, 174, "hurt", -1, ticks=16, pal=3),
            ],
        )
        replay = {
            "frames": 240,
            "p1": [
                {"frame": 40, "buttons": ["start"]},
                {"frame": 41, "buttons": ["right"]},
                {"frame": 76, "buttons": ["right", "b"]},
                {"frame": 77, "buttons": ["right"]},
            ],
            "p2": [],
            "checks": [{"frame": 210, "state": {"upgrades": 1, "taken": 1, "clear": 1}}],
        }
        return game, {"play.json": replay}

    if genre == "rpg":
        game["district"] = "RELIC QUEST"
        game["scene"].update(
            instruction="COLLECT RELICS AND SAVE",
            saves=True,
            combat={"enabled": True},
            objective={"collect": 1, "finish": "instant"},
            entities=[_ent("orb", 104, 174, "take", pal=2, grants="shot")],
            levels=[
                {
                    "id": "glade",
                    "name": "GLADE",
                    "dialogue": "CLAIM THE BLAST RELIC",
                    "objective": {"collect": 1, "finish": "instant"},
                    "entities": [_ent("orb", 104, 174, "take", pal=2, grants="shot")],
                },
                {
                    "id": "keep",
                    "name": "KEEP",
                    "dialogue": "DEFEAT THE GUARDIAN",
                    "objective": {"collect": 1, "finish": "instant"},
                    "entities": [_ent("guardian", 148, 174, "stomp", frame="off", pal=5, counts=True)],
                },
            ],
        )
        replay = {
            "frames": 180,
            "p1": [
                {"frame": 40, "buttons": ["start"]},
                {"frame": 41, "buttons": ["right"]},
                {"frame": 90, "buttons": ["y"]},
                {"frame": 91, "buttons": []},
            ],
            "p2": [],
            "checks": [{"frame": 160, "state": {"level": 1, "upgrades": 8, "saved": 1, "clear": 1}}],
        }
        return game, {"play.json": replay}

    if genre == "fighter":
        game["district"] = "RING DUEL"
        game["distance"] = 256
        game["sections"]["pages"] = [game["sections"]["pages"][0]]
        game["scene"].update(
            instruction="DEFEAT RIVAL WITH Y OR B",
            camera={"mode": "locked", "lock_x": 0},
            rules={"immunity_ticks": 24, "hazard_damage": 1, "stomp_bounce": 52},
            combat={"enabled": True},
            objective={"collect": 0, "finish": "instant", "require": ["rival"]},
            entities=[
                _ent("rival", 156, 174, "stomp", frame="off", pal=5),
            ],
        )
        replay = {
            "frames": 110,
            "p1": [
                {"frame": 40, "buttons": ["start"]},
                {"frame": 42, "buttons": ["y"]},
                {"frame": 43, "buttons": []},
            ],
            "p2": [],
            "checks": [{"frame": 90, "state": {"events": 1, "clear": 1}}],
        }
        return game, {"play.json": replay}

    raise ValueError(f"unknown genre starter {genre}")
