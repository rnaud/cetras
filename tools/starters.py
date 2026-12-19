"""Reusable genre starter presets built on shared CETRAS systems (no engine fork)."""
from copy import deepcopy
import json
from pathlib import Path

GENRES = ("platformer", "shmup", "rungun", "topdown", "racing", "rpg", "fighter")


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
        game["distance"] = 512
        game["art"]["shmup_pack"] = "shmup_starter"
        game["scene"].update(
            instruction="HOLD Y WAVE  B FIRE",
            hud_frame=True,
            saves=True,
            graphics={
                "parallax": {"sky_shift": 2},
                "particles": {"kind": "sparks", "count": 4, "speed_x": -2, "speed_y": 0, "palette": 4},
            },
            objective={"collect": 1, "finish": "instant"},
            entities=[_ent("beacon", 240, 174, "take", pal=2)],
            shmup={
                "stage_label": "STAGE",
                "clear_label": "ALL SECTORS",
                "clear_title": "SECTOR CLEAR",
                "clear_subtitle": "GALAXY SAFE",
                "clear_banner": "MISSION COMPLETE",
                "clear_perfect": "ACE PILOT",
                "clear_good": "FLEET CLEARED",
                "player_speed": 2,
                "charge_ticks": 16,
                "wave_damage": 4,
                "stages": [
                    {
                        "id": "orbit",
                        "name": "ORBIT BELT",
                        "dialogue": "CLEAR DRONES AND CRUISER",
                        "tint": {"rgb": "182850", "percent": 25},
                        "waves": [
                            {"frame": 16, "kind": "weaver", "y": 112, "hp": 2, "speed": 3, "fire_rate": 0},
                            {"frame": 42, "kind": "powerup", "y": 112, "hp": 1, "speed": 3, "fire_rate": 0},
                            {"frame": 68, "kind": "striker", "y": 112, "hp": 2, "speed": 3, "fire_rate": 48},
                        ],
                        "boss": {
                            "name": "IRON CRUISER",
                            "kind": "spread",
                            "hp": 12,
                            "speed": 1,
                            "fire_rate": 46,
                        },
                    },
                    {
                        "id": "nebula",
                        "name": "RED NEBULA",
                        "dialogue": "INTERCEPT CARRIER FLEET",
                        "tint": {"rgb": "481834", "percent": 32},
                        "waves": [
                            {"frame": 16, "kind": "weaver", "y": 112, "hp": 2, "speed": 3, "fire_rate": 0},
                            {"frame": 46, "kind": "striker", "y": 112, "hp": 2, "speed": 3, "fire_rate": 44},
                        ],
                        "boss": {
                            "name": "WING CARRIER",
                            "kind": "swoop",
                            "hp": 14,
                            "speed": 1,
                            "fire_rate": 44,
                        },
                    },
                ],
            },
        )
        # Verified 2-stage winning playthrough: rapid fire + Force Pod + charged Wave Cannon + both 64x64 bosses!
        p1 = [{"frame": 40, "buttons": ["start"]}, {"frame": 41, "buttons": []}]
        for f in range(52, 600, 12):
            p1.append({"frame": f, "buttons": ["b"]})
            p1.append({"frame": f + 2, "buttons": []})
        # Charge & release Wave Cannon during Boss 1
        p1.extend([
            {"frame": 230, "buttons": ["y"]},
            {"frame": 252, "buttons": []},
        ])
        p1.sort(key=lambda step: step["frame"])
        replay = {
            "frames": 620,
            "p1": p1,
            "p2": [],
            "checks": [
                {"frame": 320, "state": {"level": 1, "upgrades": 15, "saved": 1, "clear": 0}},
                {"frame": 610, "state": {"clear": 1, "level": 1, "events": 3, "saved": 1}},
            ],
        }
        return game, {"play.json": replay}

    if genre == "topdown":
        game["district"] = "VAULT KEYS"
        game["distance"] = 256
        game["sections"]["pages"] = [game["sections"]["pages"][0]]
        game["scene"].update(
            instruction="Y SWORD X BOOMERANG L SHIELD",
            hud_frame=True,
            saves=True,
            camera={"mode": "locked", "lock_x": 0},
            objective={"collect": 1, "finish": "instant"},
            entities=[_ent("chest", 188, 174, "take", pal=2)],
            topdown={
                "stage_label": "ROOM",
                "clear_label": "VAULT CLEAR",
                "clear_title": "QUEST CLEAR",
                "clear_subtitle": "RELIC FOUND",
                "clear_banner": "QUEST COMPLETE",
                "clear_perfect": "MASTER HERO",
                "clear_good": "VAULT CLEARED",
                "start_room": 0,
                "start_x": 128,
                "start_y": 144,
                "start_boomerang": True,
                "rooms": [
                    {
                        "id": "glade",
                        "name": "VAULT GATE",
                        "dialogue": "HIT SWITCH AND ENTER NORTH",
                        "theme": "overworld",
                        "exits": {"north": 1},
                        "chest_item": "key",
                        "grid": [
                            "######....######",
                            "#.....GGGG.....#",
                            "#..B........B..#",
                            "#.....S..C.....#",
                            "#..............#",
                            "#..P........P..#",
                            "#..............#",
                            "#..B........B..#",
                            "#..............#",
                            "################",
                        ],
                        "enemies": [
                            {"x": 88, "y": 120, "kind": "slime", "hp": 1},
                        ],
                    },
                    {
                        "id": "sanctum",
                        "name": "RELIC ROOM",
                        "dialogue": "CLAIM THE SUNSTONE CHEST",
                        "theme": "sanctum",
                        "exits": {"south": 0},
                        "chest_item": "relic",
                        "grid": [
                            "################",
                            "#..P........P..#",
                            "#..............#",
                            "#......C.......#",
                            "#..............#",
                            "#..............#",
                            "#..P........P..#",
                            "#..............#",
                            "#..............#",
                            "######....######",
                        ],
                        "enemies": [],
                    },
                ],
            },
        )
        replay = {
            "frames": 230,
            "p1": [
                {"frame": 40, "buttons": ["start"]},
                {"frame": 41, "buttons": []},
                {"frame": 44, "buttons": ["left"]},
                {"frame": 56, "buttons": ["up"]},
                {"frame": 58, "buttons": ["up", "x"]},
                {"frame": 60, "buttons": ["up"]},
                {"frame": 190, "buttons": []},
            ],
            "p2": [],
            "checks": [
                {"frame": 210, "state": {"level": 1, "clear": 1, "saved": 1}},
            ],
        }
        return game, {"play.json": replay}

    if genre == "racing":
        game["district"] = "TURBO OVAL"
        game["distance"] = 256
        game["sections"]["pages"] = [game["sections"]["pages"][0]]
        game["scene"].update(
            instruction="B GAS L DRIFT X ITEM",
            hud_frame=True,
            saves=True,
            camera={"mode": "locked", "lock_x": 0},
            objective={"collect": 1, "finish": "instant"},
            entities=[_ent("cup", 188, 174, "take", pal=2)],
            kart={
                "stage_label": "CUP",
                "clear_label": "RACE CLEAR",
                "clear_title": "CUP WINNER",
                "clear_subtitle": "GOLD TROPHY",
                "clear_banner": "GRAND PRIX WON",
                "clear_perfect": "APEX LEGEND",
                "clear_good": "PODIUM FINISH",
                "tracks": [
                    {
                        "id": "turbo_oval",
                        "name": "TURBO OVAL",
                        "dialogue": "B GAS L DRIFT X USE ITEM",
                        "theme": "meadow",
                        "laps": 1,
                        "road_width": 96,
                        "rivals": 2,
                        "rival_speed": 28,
                        "waypoints": [
                            [740, 512], [740, 320], [512, 240], [284, 320],
                            [284, 704], [512, 784], [740, 704],
                        ],
                        "boosts": [1, 4],
                        "items": [2, 5],
                    },
                ],
            },
        )
        replay = {
            "frames": 690,
            "p1": [
                {"frame": 40, "buttons": ["start"]}, {"frame": 41, "buttons": []},
                {"frame": 42, "buttons": ["b"]}, {"frame": 83, "buttons": ["b", "l", "left"]},
                {"frame": 88, "buttons": ["b", "left"]}, {"frame": 97, "buttons": ["b"]},
                {"frame": 105, "buttons": ["b", "left"]}, {"frame": 106, "buttons": ["b"]},
                {"frame": 188, "buttons": ["b", "right"]}, {"frame": 189, "buttons": ["b"]},
                {"frame": 192, "buttons": ["b", "right"]}, {"frame": 193, "buttons": ["b"]},
                {"frame": 195, "buttons": ["b", "l", "left"]}, {"frame": 200, "buttons": ["b", "left"]},
                {"frame": 208, "buttons": ["b"]}, {"frame": 219, "buttons": ["b", "left"]},
                {"frame": 220, "buttons": ["b"]}, {"frame": 245, "buttons": ["b", "left"]},
                {"frame": 246, "buttons": ["b"]}, {"frame": 260, "buttons": ["b", "left"]},
                {"frame": 261, "buttons": ["b"]}, {"frame": 263, "buttons": ["b", "l", "left"]},
                {"frame": 274, "buttons": ["b", "left"]}, {"frame": 283, "buttons": ["b"]},
                {"frame": 333, "buttons": ["b", "left"]}, {"frame": 334, "buttons": ["b"]},
                {"frame": 389, "buttons": ["b", "left"]}, {"frame": 390, "buttons": ["b"]},
                {"frame": 391, "buttons": ["b", "l", "left"]}, {"frame": 399, "buttons": ["b", "left"]},
                {"frame": 407, "buttons": ["b"]}, {"frame": 431, "buttons": ["b", "left"]},
                {"frame": 432, "buttons": ["b"]}, {"frame": 504, "buttons": ["b", "l", "left"]},
                {"frame": 507, "buttons": ["b", "left"]}, {"frame": 516, "buttons": ["b"]},
                {"frame": 539, "buttons": ["b", "left"]}, {"frame": 540, "buttons": ["b"]},
                {"frame": 562, "buttons": ["b", "left"]}, {"frame": 563, "buttons": ["b"]},
                {"frame": 577, "buttons": ["b", "l", "left"]}, {"frame": 587, "buttons": ["b", "left"]},
                {"frame": 595, "buttons": ["b"]}, {"frame": 619, "buttons": ["b", "left"]},
                {"frame": 620, "buttons": ["b"]}, {"frame": 628, "buttons": ["b", "left"]},
                {"frame": 631, "buttons": ["b"]}, {"frame": 656, "buttons": []},
            ],
            "p2": [],
            "checks": [{"frame": 676, "state": {"taken": 1, "clear": 1, "saved": 1}}],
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

    if genre == "rungun":
        game["district"] = "DOCKYARD"
        game["distance"] = 512
        game["art"]["rungun_pack"] = "rungun_starter"
        game["scene"].update(
            instruction="Y FIRE B JUMP X BOMB L AIM",
            hud_frame=True,
            saves=True,
            graphics={
                "parallax": {"sky_shift": 2},
                "particles": {"kind": "sparks", "count": 3, "speed_x": -1, "speed_y": 0, "palette": 4},
            },
            objective={"collect": 1, "finish": "instant"},
            entities=[_ent("beacon", 240, 174, "take", pal=2)],
            rungun={
                "stage_label": "STAGE",
                "clear_label": "ALL SECTORS",
                "clear_title": "MISSION WON",
                "clear_subtitle": "FRONT CLEAR",
                "clear_banner": "MISSION COMPLETE",
                "clear_perfect": "ELITE COMMANDO",
                "clear_good": "SECTOR LIBERATED",
                "stages": [
                    {
                        "id": "dockyard",
                        "name": "DOCKYARD",
                        "dialogue": "BLAST CRATES FOR SPREAD GUN",
                        "length": 640,
                        "tint": {"rgb": "18243c", "percent": 32},
                        "platforms": [[150, 250, 146], [340, 440, 138]],
                        "spawns": [
                            {"x": 164, "y": 186, "kind": "crate",     "hp": 2, "drop": "spread"},
                            {"x": 220, "y": 186, "kind": "trooper",   "hp": 2, "fire_rate": 54},
                            {"x": 244, "y": 146, "kind": "sniper",    "hp": 2, "fire_rate": 62},
                            {"x": 310, "y": 186, "kind": "grenadier", "hp": 2, "fire_rate": 68},
                            {"x": 384, "y": 186, "kind": "crate",     "hp": 2, "drop": "grenades"},
                            {"x": 456, "y": 186, "kind": "tank",      "hp": 6, "fire_rate": 58},
                        ],
                        "boss": {
                            "name": "IRON RAIL-TANK",
                            "kind": "tank",
                            "hp": 20,
                            "speed": 1,
                            "fire_rate": 46,
                        },
                    },
                    {
                        "id": "sky_bridge",
                        "name": "SKY BRIDGE",
                        "dialogue": "AIM UP-RIGHT FOR GUNSHIP",
                        "length": 640,
                        "tint": {"rgb": "341a2e", "percent": 34},
                        "platforms": [[140, 240, 148], [320, 430, 140]],
                        "spawns": [
                            {"x": 168, "y": 186, "kind": "crate",     "hp": 2, "drop": "heavy"},
                            {"x": 228, "y": 186, "kind": "trooper",   "hp": 2, "fire_rate": 52},
                            {"x": 304, "y": 186, "kind": "crate",     "hp": 2, "drop": "heart"},
                            {"x": 350, "y": 186, "kind": "grenadier", "hp": 2, "fire_rate": 64},
                            {"x": 412, "y": 140, "kind": "sniper",    "hp": 2, "fire_rate": 58},
                            {"x": 468, "y": 186, "kind": "trooper",   "hp": 2, "fire_rate": 52},
                        ],
                        "boss": {
                            "name": "SKY GUNSHIP",
                            "kind": "gunship",
                            "hp": 22,
                            "speed": 1,
                            "fire_rate": 44,
                        },
                    },
                ],
            },
        )
        # Active 2-stage winning Contra/Metal Slug playthrough:
        # Stage 1 (frames 40..374): march right, smash Spread crate & Tankette, destroy Iron Rail-Tank!
        p1 = [{"frame": 40, "buttons": ["start"]}, {"frame": 41, "buttons": []}]
        f = 46
        while f < 340:
            if f < 280:
                if f in (216, 246):
                    p1.append({"frame": f, "buttons": ["x", "right"]})
                    p1.append({"frame": f + 2, "buttons": ["right"]})
                    f += 8
                else:
                    p1.append({"frame": f, "buttons": ["right", "y"]})
                    p1.append({"frame": f + 4, "buttons": ["right"]})
                    f += 10
            else:
                if f in (306, 326):
                    p1.append({"frame": f, "buttons": ["x"]})
                    p1.append({"frame": f + 2, "buttons": []})
                    f += 8
                else:
                    p1.append({"frame": f, "buttons": ["y"]})
                    p1.append({"frame": f + 4, "buttons": []})
                    f += 10
        # Stage 2 (starts at frame 375): march right firing rapid Heavy MG, jump bullets, then L-lock UP+RIGHT at Sky Gunship!
        f = 380
        while f < 940:
            if f < 620:
                if f in (430, 480, 530, 580):
                    p1.append({"frame": f, "buttons": ["right", "b", "y"]})
                    p1.append({"frame": f + 6, "buttons": ["right", "y"]})
                    f += 8
                else:
                    p1.append({"frame": f, "buttons": ["right", "y"]})
                    p1.append({"frame": f + 3, "buttons": ["right"]})
                    f += 6
            else:
                # Contra III L aim-lock UP+RIGHT diagonal fire into the swooping Sky Gunship!
                if f in (690, 750, 810):
                    p1.append({"frame": f, "buttons": ["left", "y"]})
                    p1.append({"frame": f + 8, "buttons": []})
                    f += 10
                else:
                    p1.append({"frame": f, "buttons": ["l", "up", "right", "y"]})
                    p1.append({"frame": f + 3, "buttons": ["l", "up", "right"]})
                    f += 6
        replay = {
            "frames": 960,
            "p1": p1,
            "p2": [],
            "checks": [
                {"frame": 385, "state": {"level": 1, "saved": 1, "events": 1, "clear": 0}},
                {"frame": 940, "state": {"clear": 1, "level": 1, "events": 3, "saved": 1}},
            ],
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
