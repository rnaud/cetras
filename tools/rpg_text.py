"""Party, arts and message defaults for the RPG kit (kits/rpg/rpg.c).

Each value is what the kit showed before it became data, so a game that sets
none of scene.rpg.party, arts, item_label, level_xp, npc_lines or text builds
the same game as Astral Loom. tools/scene_rpg.py turns them into project.h
macros; tools/contract.py builds the schema from them.

Each art slot has a default rule (ART_RULES): hero 1's first art is a magic
bolt (1.5x against weak_magic foes) and its second heals the party; hero 2's
first art is a heavy strike and its second shreds armour. An `arts` entry may
be an object that changes the rule; level-up gains come from `party`
(docs/kit-state.md).
"""

# Enemy sprite names -> OAM tile / palette (tools/rpg_art.py SPRITE_SLOTS and GROUP_PAL).
OW_TILES = {"wisp": 10, "sentinel": 12}
BT_TILES = {"moth": 64, "automaton": 68, "stalker": 72}
SPRITE_PALS = {"moth": 4, "automaton": 5, "stalker": 6}

# hp_per_level, mp_per_level: what each level-up adds to the hero's maximum.
# Attack is atk + atk_per_level * level (+3 per charm).
PARTY = [
    dict(name="LYRA", hp=36, mp=14, atk=9, hp_per_level=6, mp_per_level=3, atk_per_level=2),
    dict(name="CAEL", hp=44, mp=10, atk=13, hp_per_level=6, mp_per_level=3, atk_per_level=2),
]
# The kit shows HP and MP with two digits and has four levels.
MAX_LEVEL = 4
# Battle menu labels; the menu adds the MP cost.
ARTS = [["STARBOLT", "LOOM MEND"], ["GEAR CLV", "CHRONO"]]
# What each art slot does unless scene.rpg.arts gives an object for it.
#   effect damage: power + per_level * level (+3 per charm) to the foe
#          heal:   power HP to both heroes
#          shred:  damage as above, and the foe's defence is halved and its
#                  attacks weaken for the rest of the battle
#   weak:  1.5x damage against a weak_magic foe (damage and shred)
ART_EFFECTS = ("damage", "heal", "shred")
ART_RULES = [
    [dict(cost=4, effect="damage", power=14, per_level=3, weak=True),
     dict(cost=5, effect="heal", power=22, per_level=0, weak=False)],
    [dict(cost=4, effect="damage", power=18, per_level=3, weak=False),
     dict(cost=5, effect="shred", power=13, per_level=2, weak=False)],
]
# The battle-log line of each art slot (scene.rpg.text keys), whatever it does.
ART_TEXT = [["bolt", "heal"], ["strike", "shred"]]
ITEM_LABEL = "TONIC"
LEVEL_XP = [20, 45, 75]
NPC_LINES = ["ELDER - USE STARBOLT GUARD"]

# Message key -> default. {1} and {2} stand for the two heroes' names where a
# message has one version per hero (key_1 / key_2 below).
TEXT = {
    "opening": "SPEAK WITH ELDER OR GO EAST",
    "encounter": "ASTRAL ENCOUNTER - READY",
    "boss_arrives": "ECLIPSE WEAVER DESCENDS",
    "turn_1": "LYRA TURN - CHOOSE ACTION",
    "turn_2": "CAEL TURN - CHOOSE ACTION",
    "aim": "PRESS Y NOW FOR CRIT",
    "crit_1": "LYRA TIMED CRIT - 1.5X",
    "crit_2": "CAEL TIMED CRIT - 1.5X",
    "attack_1": "LYRA STRIKES WITH STAFF",
    "attack_2": "CAEL SLASHES PENDULUM",
    "bolt": "LYRA WEAVES STARBOLT",
    "bolt_weak": "STARBOLT - WEAKNESS HIT",
    "heal": "LOOM MEND RESTORES PARTY",
    "strike": "CAEL UNLEASHES GEAR CLEAVE",
    "shred": "CHRONO BREAK - ARMOR SHRED",
    "item": "SUN TONIC RESTORED HP MP",
    "no_item": "NO SUN TONICS LEFT",
    "low_mp": "LOW MP - GUARD FOR 4 MP",
    "guard_1": "LYRA GUARDS - 4 MP GAINED",
    "guard_2": "CAEL GUARDS - 4 MP GAINED",
    "foe_hits_1": "FOE STRIKES LYRA",
    "foe_hits_2": "FOE STRIKES CAEL",
    "boss_hits_1": "ECLIPSE STRIKES LYRA",
    "boss_hits_2": "ECLIPSE STRIKES CAEL",
    "boss_charge": "CHARGING ECLIPSE - GUARD",
    "boss_flare": "ECLIPSE FLARE RIPS THE SKY",
    "level_up": "VICTORY - LEVEL UP",
    "victory": "VICTORY - STARLIGHT WON",
    "path_clear": "VICTORY - PATH CLEAR",
    "fallen": "FALLEN - RETURN TO HAVEN",
    "restored": "RESTORED AT STAR HAVEN",
    "fountain": "FOUNTAIN RESTORED HP MP",
    "chest_items": "FOUND 2 SUN TONICS IN CHEST",
    "chest_charm": "FOUND ASTRAL CHARM - ATK UP",
}
TEXT_PATTERN = "^[A-Z0-9][A-Z0-9 .!?/-]{0,27}$"  # 28 columns, as room dialogue
# Messages a game may leave empty: no message at all.
TEXT_OPTIONAL = {"opening"}


def art_rules(rpg):
    """[hero][slot] -> dict(name, cost, effect, power, per_level, weak): each art's
    rule, from scene.rpg.arts (a name, or an object) over ART_RULES."""
    given = rpg.get("arts", ARTS)
    out = []
    for h in range(2):
        row = []
        for s in range(2):
            entry = given[h][s]
            if isinstance(entry, str):
                entry = dict(name=entry)
            rule = dict(ART_RULES[h][s], **entry)
            if rule["effect"] == "heal":  # a slot's damage defaults do not carry over to a heal
                for key, value in (("per_level", 0), ("weak", False)):
                    if key not in entry:
                        rule[key] = value
            row.append(rule)
        out.append(row)
    return out


def check(rpg, path="$.scene.rpg"):
    """Limits the schema cannot state: HP and MP stay within two digits at the
    top level, and a heal does not scale with level."""
    party = [dict(PARTY[i], **(rpg.get("party", [{}, {}])[i])) for i in range(2)]
    for i, hero in enumerate(party):
        for stat in ("hp", "mp"):
            top = hero[stat] + (MAX_LEVEL - 1) * hero[f"{stat}_per_level"]
            if top > 99:
                raise ValueError(
                    f"{path}.party[{i}]: {stat} {hero[stat]} + 3 level-ups of {hero[f'{stat}_per_level']} "
                    f"reach {top} at level {MAX_LEVEL}; the battle window shows two digits, so keep it "
                    f"at 99 or less (lower {stat} or {stat}_per_level)")
    for h, row in enumerate(art_rules(rpg)):
        for s, rule in enumerate(row):
            if rule["effect"] == "heal" and (rule["per_level"] or rule["weak"]):
                raise ValueError(f"{path}.arts[{h}][{s}]: a heal restores power HP; per_level and weak "
                                 "only apply to damage and shred")


# Battle backdrops a game may have, art.rpg_battle_bg included: the kit loads
# the one a fight needs while the screen fades in.
MAX_BACKDROPS = 4


def backdrops(game):
    """(names, per-encounter index): the art names of the game's battle
    backdrops, art.rpg_battle_bg first (None: the kit's flat colour), and for
    each room's two encounter slots the backdrop it fights on."""
    rpg = game["scene"]["rpg"]
    names = [game.get("art", {}).get("rpg_battle_bg")]
    index = []
    for i, room in enumerate(rpg["rooms"]):
        encs = room.get("encounters", [])
        for j in range(2):
            name = (encs[j].get("battle_bg") if j < len(encs) else None) or room.get("battle_bg") or names[0]
            if name not in names:
                names.append(name)
                if len(names) > MAX_BACKDROPS:
                    where = (f"rooms[{i}].encounters[{j}]" if j < len(encs) and "battle_bg" in encs[j]
                             else f"rooms[{i}]")
                    raise ValueError(f"$.scene.rpg.{where}.battle_bg: {name!r} would be backdrop "
                                     f"{len(names)}; the kit holds {MAX_BACKDROPS} battle backdrops "
                                     "(art.rpg_battle_bg and three more), so reuse one")
            index.append(names.index(name))
    return names, index


def settings(rpg):
    """scene.rpg with every party, arts and text default filled in."""
    party = [dict(PARTY[i], **(rpg.get("party", [{}, {}])[i])) for i in range(2)]
    text = dict(TEXT, **rpg.get("text", {}))
    return dict(party=party, arts=art_rules(rpg), item_label=rpg.get("item_label", ITEM_LABEL),
                level_xp=rpg.get("level_xp", LEVEL_XP), npc_lines=rpg.get("npc_lines", NPC_LINES),
                text=text)
