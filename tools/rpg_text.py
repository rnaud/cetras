"""Party, arts and message defaults for the RPG kit (kits/rpg/rpg.c).

Each value is what the kit showed before it became data, so a game that sets
none of scene.rpg.party, arts, item_label, level_xp, npc_lines or text builds
the same game as Astral Loom. tools/scene_rpg.py turns them into project.h
macros; tools/contract.py builds the schema from them.

The behaviour stays with the party slot: hero 1's first art is a magic bolt
(1.5x against weak_magic foes) and its second heals the party; hero 2's first
art is a heavy strike and its second shreds armour. Names and text change, the
rules do not (docs/kit-state.md).
"""

# Enemy sprite names -> OAM tile / palette (tools/rpg_art.py SPRITE_SLOTS and GROUP_PAL).
OW_TILES = {"wisp": 10, "sentinel": 12}
BT_TILES = {"moth": 64, "automaton": 68, "stalker": 72}
SPRITE_PALS = {"moth": 4, "automaton": 5, "stalker": 6}

PARTY = [
    dict(name="LYRA", hp=36, mp=14, atk=9),
    dict(name="CAEL", hp=44, mp=10, atk=13),
]
# Battle menu labels; the menu adds the MP cost (4 for the first, 5 for the second).
ARTS = [["STARBOLT", "LOOM MEND"], ["GEAR CLV", "CHRONO"]]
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


def settings(rpg):
    """scene.rpg with every party, arts and text default filled in."""
    party = [dict(PARTY[i], **(rpg.get("party", [{}, {}])[i])) for i in range(2)]
    text = dict(TEXT, **rpg.get("text", {}))
    return dict(party=party, arts=rpg.get("arts", ARTS), item_label=rpg.get("item_label", ITEM_LABEL),
                level_xp=rpg.get("level_xp", LEVEL_XP), npc_lines=rpg.get("npc_lines", NPC_LINES),
                text=text)
