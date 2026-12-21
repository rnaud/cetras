"""Reusable genre starter presets built on shared CETRAS systems (no engine fork)."""
from copy import deepcopy
import json
from pathlib import Path

from contract import drop_kit_unread

# The art keys each starter's kit reads beyond the shared backdrops, title
# banner and HUD portrait (docs/kit-art.md).
KIT_ART = {
    "platformer": ("platformer_sprites", "platformer_tiles"),
    "shmup": ("shmup_pack",),
    "rungun": ("rungun_pack",),
    "topdown": ("topdown_sprites", "topdown_tiles"),
    "racing": ("kart_sprites", "kart_pylons", "horizon"),
    "rpg": ("rpg_tiles", "rpg_overworld", "rpg_battle_sprites", "rpg_battle_bg"),
    "fighter": ("fighter_sprites",),
}


def _title_menu(items=(("start", None), ("coop", None), ("continue", None))):
    """scene.menu for a title that offers these choices, in a box so they read over the stage."""
    return {"title": {"layout": "panel", "items": [{"action": a, **({"label": name} if name else {})} for a, name in items]}}


def art_notes(genre, game):
    """ART.md for a new genre starter: where its art comes from and what to
    replace before it ships."""
    art = game.get("art", {})
    used = ", ".join(f"`{k}` = {v}" for k, v in sorted(art.items()))
    own = [k for k in KIT_ART[genre] if k not in art]
    lines = [
        f"# Art in this {genre} starter",
        "",
        f"The project names these sheets in `game.json`: {used}, and `robot` as its",
        "animation atlas. They are CETRAS's original indexed starter art, copied into `art/`.",
    ]
    if own:
        lines += ["", "The kit draws everything else from its built-in art until you add "
                  + ", ".join(f"`art.{k}`" for k in own) + "."]
    lines += ["", "Formats and sizes: docs/kit-art.md. A showcase game needs its own",
              "illustrated title banner (`art.title_banner`), HUD and art (AGENTS.md); record",
              "where each piece came from, for example in this file."]
    return "\n".join(lines) + "\n"


def _guards(budget, hearts=True):
    """A starter replay's scanline budget (its measured peak plus headroom) and
    the invariants every playthrough keeps."""
    invariants = [{"state": f, "never_decreases": True} for f in ("level", "taken", "saved")]
    if hearts:
        invariants.append({"state": "hearts", "from": 60, "min": 1, "max": 4})
    invariants.append({"state": "audio_faults", "max": 0})
    return {"max_wait_scanline": budget, "invariants": invariants}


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


def build_preset(root, genre, title):
    game, replays = _preset(root, genre, title)
    # The scene template also serves the generic runtime. Drop what this
    # genre's kit does not read (contract.KIT_UNUSED and KIT_OPTIONAL).
    drop_kit_unread(game)
    return game, replays


def _preset(root, genre, title):
    game = _base_scene(root)
    game["title"] = title

    if genre == "platformer":
        # Built from kits/platformer: two scrolling stages, each ending in a boss.
        game["district"] = "HILL PASS"
        game["scene"].update(
            instruction="B JUMP  Y SHOT  L DASH",
            hud_frame=True,
            saves=True,
            menu=_title_menu(),
            platformer={
                "clear_label": "PASS CLEAR",
                "clear_title": "HILL RUNNER",
                "clear_subtitle": "TRAIL OPEN",
                "clear_banner": "THE PASS IS OPEN",
                "clear_perfect": "FLAWLESS RUN",
                "clear_good": "STAGES CLEAR",
                "stages": [
                    {
                        "id": "meadow",
                        "name": "MEADOW",
                        "dialogue": "JUMP THE GAP  SHOOT DRONES",
                        "grid": [
                            "................................",
                            "................................",
                            "................................",
                            "............G.G.................",
                            "...........=====................",
                            "................................",
                            ".....G.G........................",
                            "....=====.......................",
                            "...............F..../###\\.......",
                            "##########...###################",
                        ],
                        "movers": [],
                        "enemies": [
                            {"x": 200, "y": 128, "kind": "drone", "hp": 1},
                            {"x": 296, "y": 176, "kind": "turret", "hp": 2},
                            {"x": 456, "y": 176, "kind": "boss", "hp": 5},
                        ],
                    },
                    {
                        "id": "ridge",
                        "name": "RIDGE",
                        "dialogue": "RIDE THE LIFT  AVOID SPIKES",
                        "tint": {"rgb": "201040", "percent": 20},
                        "grid": [
                            "................................",
                            "................................",
                            "................................",
                            ".................G.G............",
                            "................=====...........",
                            "........G.G.....................",
                            ".......=====....................",
                            ".............W..................",
                            "...........F.W..........^^......",
                            "#####....#######....############",
                        ],
                        "movers": [[96, 136, 160]],
                        "enemies": [
                            {"x": 180, "y": 120, "kind": "drone", "hp": 1},
                            {"x": 336, "y": 176, "kind": "turret", "hp": 2},
                            {"x": 456, "y": 176, "kind": "boss", "hp": 6},
                        ],
                    },
                ],
            },
        )
        hold = ["right", "y"]
        jumps = (92, 110, 338, 352, 400, 434)
        p1 = [{"frame": 25, "buttons": ["start"]}, {"frame": 28, "buttons": []},
              {"frame": 45, "buttons": hold}]
        for f in jumps:
            p1.append({"frame": f, "buttons": hold + ["b"]})
            p1.append({"frame": f + 12, "buttons": hold})
        p1 += [{"frame": 236, "buttons": ["y"]}, {"frame": 320, "buttons": hold},
               {"frame": 494, "buttons": ["y"]}]
        p1.sort(key=lambda step: step["frame"])
        replay = {
            "frames": 720,
            "max_wait_scanline": 120,
            "invariants": [
                {"state": "level", "never_decreases": True},
                {"state": "shots_fired", "never_decreases": True},
                {"state": "saved", "never_decreases": True},
                {"state": "hearts", "from": 60, "min": 1, "max": 4},
                {"state": "audio_faults", "max": 0},
            ],
            "p1": p1,
            "p2": [],
            "checks": [
                {"frame": 330, "state": {"level": 1, "clear": 0}},
                {"frame": 710, "state": {"level": 1, "clear": 1}},
            ],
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
            menu=_title_menu(),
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
            **_guards(130),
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
        game["scene"].update(
            instruction="Y SWORD X BOOMERANG L SHIELD",
            hud_frame=True,
            saves=True,
            menu=_title_menu(),
            objective={"collect": 1, "finish": "instant"},
            entities=[_ent("chest", 188, 174, "take", pal=2)],
            topdown={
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
                        "name": "THE GATE",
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
                        "name": "RELIC DEN",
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
            **_guards(140),
            "p1": [
                {"frame": 40, "buttons": ["start"]},
                {"frame": 41, "buttons": []},
                {"frame": 44, "buttons": ["left"]},
                {"frame": 56, "buttons": ["up"]},
                {"frame": 58, "buttons": ["up", "x"]},
                {"frame": 60, "buttons": ["up"]},
                {"frame": 136, "buttons": ["right"]},
                {"frame": 144, "buttons": ["up"]},
                {"frame": 200, "buttons": []},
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
        game["scene"].update(
            instruction="B GAS L DRIFT X ITEM",
            hud_frame=True,
            saves=True,
            menu=_title_menu([("start", "GRAND PRIX"), ("continue", None)]),
            objective={"collect": 1, "finish": "instant"},
            entities=[_ent("cup", 188, 174, "take", pal=2)],
            kart={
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
            "frames": 668,
            **_guards(160, hearts=False),
            "p1": [
                {"frame": 40, "buttons": ["start"]}, {"frame": 41, "buttons": []},
                {"frame": 42, "buttons": ["b"]}, {"frame": 83, "buttons": ["b", "l", "left"]},
                {"frame": 91, "buttons": ["b", "left"]}, {"frame": 97, "buttons": ["b"]},
                {"frame": 147, "buttons": ["b", "left"]}, {"frame": 148, "buttons": ["b"]},
                {"frame": 179, "buttons": ["b", "l", "left"]}, {"frame": 184, "buttons": ["b", "left"]},
                {"frame": 190, "buttons": ["b"]}, {"frame": 213, "buttons": ["b", "left"]},
                {"frame": 214, "buttons": ["b"]}, {"frame": 240, "buttons": ["b", "left"]},
                {"frame": 241, "buttons": ["b"]}, {"frame": 247, "buttons": ["b", "l", "left"]},
                {"frame": 260, "buttons": ["b", "left"]}, {"frame": 267, "buttons": ["b"]},
                {"frame": 374, "buttons": ["b", "left"]}, {"frame": 375, "buttons": ["b"]},
                {"frame": 377, "buttons": ["b", "l", "left"]}, {"frame": 387, "buttons": ["b", "left"]},
                {"frame": 393, "buttons": ["b"]}, {"frame": 486, "buttons": ["b", "l", "left"]},
                {"frame": 491, "buttons": ["b", "left"]}, {"frame": 497, "buttons": ["b"]},
                {"frame": 517, "buttons": ["b", "left"]}, {"frame": 518, "buttons": ["b"]},
                {"frame": 553, "buttons": ["b", "left"]}, {"frame": 554, "buttons": ["b"]},
                {"frame": 556, "buttons": ["b", "l", "left"]}, {"frame": 567, "buttons": ["b", "left"]},
                {"frame": 574, "buttons": ["b"]}, {"frame": 610, "buttons": ["b", "left"]},
                {"frame": 613, "buttons": ["b"]}, {"frame": 614, "buttons": []},
            ],
            "p2": [],
            "checks": [{"frame": 650, "state": {"taken": 1, "clear": 1, "saved": 1}}],
        }
        return game, {"play.json": replay}

    if genre == "rpg":
        # Built from kits/rpg: two overworld rooms and a turn-based boss battle.
        game["district"] = "OLD WOODS"
        game["scene"].update(
            instruction="D-PAD MOVE  B ACT  Y CRIT",
            hud_frame=True,
            saves=True,
            menu=_title_menu([("start", "NEW GAME"), ("continue", None)]),
            rpg={
                "start_room": 0,
                "start_x": 40,
                "start_y": 104,
                "stage_label": "AREA",
                "clear_label": "WOODS SAFE",
                "clear_title": "WOOD WARDEN",
                "clear_subtitle": "OLD OAK END",
                "clear_banner": "THE WOODS ARE SAFE",
                "clear_perfect": "LEGEND OF OAKS",
                "clear_good": "QUEST COMPLETE",
                "enemies": [
                    {"name": "MOSS IMP", "hp": 20, "atk": 4, "def": 1, "xp": 12,
                     "weak_magic": True, "boss": False, "ow_tile": 10, "bt_tile": 64, "pal": 4},
                    {"name": "OLD OAK", "hp": 40, "atk": 5, "def": 2, "xp": 40,
                     "weak_magic": True, "boss": True, "ow_tile": 140, "bt_tile": 256, "pal": 7},
                ],
                "rooms": [
                    {
                        "id": "clearing",
                        "name": "CLEARING",
                        "dialogue": "HEAD EAST TO THE OLD OAK",
                        "grid": [
                            "################",
                            "#~~,,,,,,,,,,~~#",
                            "#..,,....C,,,..#",
                            "#..,,,,,,,,,,..#",
                            "#,,,,,,,,,,,,,,,",
                            "#,,,,,,,,,,,,,,,",
                            "#..,,,,,,,,,,..#",
                            "#..,,,....,,,..#",
                            "#~~,,,,,,,,,,~~#",
                            "################",
                        ],
                        "exits": {"e": 1},
                        "chest": {"tx": 9, "ty": 2, "reward": 0},
                        "encounters": [{"enemy": 0, "x": 184, "y": 56}],
                    },
                    {
                        "id": "oak_grove",
                        "name": "OAK GROVE",
                        "dialogue": "THE OLD OAK STIRS",
                        "grid": [
                            "################",
                            "#~~..........~~#",
                            "#..............#",
                            "#..,,,,,,,,,,..#",
                            ",,,,,,,,,,,,,..#",
                            ",,,,,,,,,,,,,..#",
                            "#..,,,,,,,,,,..#",
                            "#..............#",
                            "#~~..........~~#",
                            "################",
                        ],
                        "exits": {"w": 0},
                        "encounters": [{"enemy": 1, "x": 112, "y": 104}],
                    },
                ],
            },
        )
        p1 = [{"frame": 30, "buttons": ["start"]}, {"frame": 33, "buttons": []},
              {"frame": 40, "buttons": ["right"]}, {"frame": 200, "buttons": []}]
        for f in range(210, 450, 10):
            p1.append({"frame": f, "buttons": ["b"]})
            p1.append({"frame": f + 3, "buttons": []})
        replay = {
            "frames": 480,
            "max_wait_scanline": 200,
            "invariants": [
                {"state": "level", "never_decreases": True},
                {"state": "taken", "never_decreases": True},
                {"state": "saved", "never_decreases": True},
                {"state": "audio_faults", "max": 0},
            ],
            "p1": p1,
            "p2": [],
            "checks": [
                {"frame": 170, "state": {"level": 1, "clear": 0}},
                {"frame": 470, "state": {"clear": 1, "taken": 1, "saved": 1}},
            ],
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
            menu=_title_menu(),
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
        # Stage 2 (starts at frame 375): march right firing rapid Heavy MG, jump the
        # grenadier's lob at frame 476, then L-lock UP+RIGHT at Sky Gunship!
        f = 380
        while f < 940:
            if f < 620:
                if f == 476:
                    p1.append({"frame": f, "buttons": ["right", "b", "y"]})
                    p1.append({"frame": f + 6, "buttons": ["right"]})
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
            **_guards(130),
            "p1": p1,
            "p2": [],
            "checks": [
                {"frame": 385, "state": {"level": 1, "saved": 1, "events": 1, "clear": 0}},
                {"frame": 940, "state": {"clear": 1, "level": 1, "events": 3, "saved": 1}},
            ],
        }
        return game, {"play.json": replay}

    if genre == "fighter":
        # Built from kits/fighter: a two-match best-of-three arcade ladder.
        game["district"] = "RING DUEL"
        game["scene"].update(
            instruction="Y PUNCH B KICK X WAVE A UP",
            hud_frame=True,
            saves=True,
            menu=_title_menu([("start", "ARCADE"), ("coop", "VERSUS"), ("continue", None)]),
            fighter={
                "clear_label": "CHAMPION",
                "clear_title": "RING CHAMP",
                "clear_subtitle": "BELT WON",
                "clear_banner": "LADDER COMPLETE",
                "clear_perfect": "PERFECT LADDER",
                "clear_good": "LADDER CLEAR",
                "stages": [
                    {"id": "harbor", "name": "HARBOR", "opponent": "BRUISER",
                     "dialogue": "Y PUNCH  B KICK  HOLD BACK", "hp": 28, "ai_level": 1,
                     "palette": "emerald"},
                    {"id": "summit", "name": "SUMMIT", "opponent": "TEMPEST",
                     "dialogue": "FINAL MATCH  L PARRY", "hp": 32, "ai_level": 2,
                     "palette": "crimson"},
                ],
            },
        )
        # A recorded two-match win: jab/kick chains, parries and specials.
        p1 = json.loads((Path(root) / "templates/starters/fighter-play.json").read_text())["p1"]
        replay = {
            "frames": 2280,
            "max_wait_scanline": 100,
            "invariants": [
                {"state": "level", "never_decreases": True},
                {"state": "taken", "never_decreases": True},
                {"state": "saved", "never_decreases": True},
                {"state": "audio_faults", "max": 0},
            ],
            "p1": p1,
            "p2": [],
            "checks": [
                {"frame": 1100, "state": {"level": 1, "taken": 2, "saved": 1}},
                {"frame": 2270, "state": {"clear": 1, "level": 1, "taken": 4, "saved": 1}},
            ],
        }
        return game, {"play.json": replay}

    raise ValueError(f"unknown genre starter {genre}")
