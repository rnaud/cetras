"""Compile authored street interruptions into indexed 65816 tables."""
from contract import array, number, obj
from art import words

KINDS = ("relay", "defend", "escort")
FRONT = obj(camera=number(64, 7800), objective={"enum": list(KINDS)},
            waves=number(1, 8), attacks=array({"enum": ["west", "east", "drop", "pincer"]}, 1, 8))
FRONT["properties"]["ledge"] = number(64, 8100)
FRONTS = array(FRONT, 1, 8)
PROMPTS = ("GET DISPATCH", "BRING IT IN", "CLEAR GUARDS", "STAY CLOSE", "ESCORT", "START RETRY",
           "GO TO ARROW", "DUCK FIRE", "JUMP FIRE", "PAUSED", "B GET BAG")


def signals(regroup=False):
    prompts = PROMPTS + ("REGROUP",) if regroup else PROMPTS
    return words([0 if c == " " else ord(c) | 0x2400 for text in prompts for c in text.ljust(12)])


def check(stage, game):
    if "fronts" not in stage:
        return
    if ("convoy" not in game.get("patrol", {}) or game.get("animation", {}).get("height") != 40
            or "low" not in game["animation"].get("actions", {})
            or "march" not in game["patrol"].get("animation", {})):
        raise ValueError(".fronts: requires the 40-row linked patrol and crouch poses")
    last = -256
    for j, front in enumerate(stage["fronts"]):
        if not last + 256 <= front["camera"] < game["distance"] - 512:
            raise ValueError(f".fronts[{j}].camera: separate fronts by one screen and keep the arena clear")
        last = front["camera"]
        if "ledge" in front:
            x = front["ledge"]
            if (front["objective"] != "relay" or not 112 <= x - last <= 224 or
                    not any(a + 12 <= x % 256 <= b - 12 and 145 <= h <= 165
                            for a, b, h in game["sections"]["pages"][x // 256]["platforms"])):
                raise ValueError(f".fronts[{j}].ledge: place dispatch on a reachable relay platform")
        if len(front["attacks"]) != front["waves"]:
            raise ValueError(f".fronts[{j}].attacks: supply one entry per wave")


def tables(stage):
    rows = stage.get("fronts", [])
    plans = ("west", "east", "drop", "pincer")
    return [(name, values or [0]) for name, values in (
        ("front_camera", [row["camera"] for row in rows]),
        ("front_mode", [1 + KINDS.index(row["objective"]) for row in rows]),
        ("front_ledge", [row.get("ledge", 0) for row in rows]),
        ("front_goals", [row["waves"] for row in rows]),
        ("front_orders", [p for row in rows for p in
                          [plans.index(a) for a in row["attacks"]] + [0] * (8 - row["waves"])]),
    )]
