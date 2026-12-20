"""Entity kinds for core's entity runtime (core/include/cetras/entity.h).

A kit lists its built-in kinds (the numbers it used to have in C) and a
game changes them or adds kinds in scene.<genre>.kinds. compile_kinds turns
both into the three ROM tables core reads: ct_kinds, ct_states and
ct_volleys. The word layouts follow the CT_K_*, CT_S_* and CT_V_* macros.
"""

KIND_WORDS = 32
STATE_WORDS = 32
MOVES = {"none": 0, "patrol": 1, "bounce": 2, "hop": 3, "chase": 4, "advance": 5, "seek": 6, "walk": 7,
         "sine": 8, "glide": 9, "steer": 10}
STEPS = {"speed": 0, "ease": 1, "one": 2, "none": 3}
HEIGHTS = {16: 0, 8: 1, 4: 2, 2: 3, 1: 4}
AIMS = {"target": 0, "left": 1, "right": 2, "facing": 3}
FLAGS = (("stomp", 1), ("shoot", 2), ("harm", 4), ("boss", 8), ("pickup", 16), ("face", 64),
         ("cooldown_in_view", 128), ("alternate", 256), ("half", 512),
         ("keep_rate", 1024))
# CT_KF_GAME0..3: a kit names these for its own rules (game_flags below).
GAME_FLAGS = (0x1000, 0x2000, 0x4000, 0x8000)
KF_CLOCK = 32
V_MX, V_MVX, V_MY, V_AIMY, V_AXIS = 0x100, 0x200, 0x400, 0x800, 0x1000
MIRRORS = {"none": 0, "both": V_MX, "speed": V_MVX}
NO_STATE = 0xFFFF
MAX_KINDS = 32
MAX_STATES = 64


def beat(move, path, key="every"):
    """A movement beat (16-bit pattern, bit n = step when clock & 15 == n)
    from `every` (1, 2, 4, 8 or 16) or `beat` (a string of x and . whose
    length divides 16, e.g. "x." = even updates, "xxx." = three of four)."""
    if "beat" in move:
        text = move["beat"]
        if not text or 16 % len(text) or set(text) - set("x."):
            raise ValueError(f"{path}.beat: x and . only, 1, 2, 4, 8 or 16 long")
        return sum(1 << n for n in range(16) if text[n % len(text)] == "x")
    every = move.get(key, 1)
    if every not in (1, 2, 4, 8, 16):
        raise ValueError(f"{path}.{key}: expected 1, 2, 4, 8 or 16")
    return sum(1 << n for n in range(0, 16, every))


def _resolved(kinds, name, path, default_like, root, seen=()):
    """A kind's fields after following `like` (default: default_like)."""
    if name in seen:
        raise ValueError(f"{path}.like: kinds refer to each other in a loop")
    own = kinds[name]
    parent = own.get("like", default_like if name != default_like else None)
    if parent is None:
        return dict(own)
    if parent not in kinds:
        raise ValueError(f"{path}.like: unknown kind {parent!r}")
    base = _resolved(kinds, parent, f"{root}.{parent}", default_like, root, seen + (name,))
    merged = dict(base)
    for key, value in own.items():
        if key in ("hitbox", "sprite") and isinstance(value, dict):
            merged[key] = {**base.get(key, {}), **value}
        else:
            merged[key] = value
    merged.pop("like", None)
    return merged


def _volley(fire, names, path):
    """Volley words (without the count) for a state's fire spec."""
    if "shots" in fire:
        words = []
        for n, shot in enumerate(fire["shots"]):
            spath = f"{path}.shots[{n}]"
            kind = shot.get("shot", fire.get("shot"))
            if kind not in names:
                raise ValueError(f"{spath}.shot: unknown kind {kind!r}")
            flags = MIRRORS[shot.get("mirror", "both")]
            if shot.get("flip_y"):
                flags |= V_MY
            if shot.get("aim_y"):
                flags |= V_AIMY
            if shot.get("axis"):
                flags |= V_AXIS
            words += [names.index(kind) | flags, shot.get("dx", 0) & 0xFFFF, shot.get("dy", 0) & 0xFFFF,
                      shot.get("vx", 0) & 0xFFFF, shot.get("vy", 0) & 0xFFFF]
        return words
    # A fan: count projectiles at `speed`, the middle one level, `spread`
    # apart in vy, all from (dx, dy); the speed turns with the aim.
    shot = fire.get("shot")
    if shot not in names:
        raise ValueError(f"{path}.shot: unknown kind {shot!r}")
    count, spread, speed = fire.get("count", 1), fire.get("spread", 0), fire.get("speed", 2)
    vy = -spread * ((count - 1) >> 1)
    words = []
    for n in range(count):
        words += [names.index(shot) | V_MVX, fire.get("dx", 0) & 0xFFFF, fire.get("dy", 0) & 0xFFFF,
                  speed & 0xFFFF, (vy + n * spread) & 0xFFFF]
    return words


def compile_kinds(builtin, spec_kinds, root, default_like, deaths, default_shot, fire_defaults=None,
                  game_flags=()):
    """Entity kinds as (names, kind words, state words, volley words).

    Built-in kinds come first in a fixed order; spec_kinds entries override
    them by name or add new ones after them. `root` is the JSON path of the
    kinds list, `deaths` maps death names to CT_K_DEATH ids, `default_shot`
    names the projectile a fire spec uses when it names none and
    `fire_defaults` fills other fire fields a spec leaves out. `game_flags`
    names the kit's own boolean kind fields, stored as CT_KF_GAME0.. in order."""
    raw = dict(builtin)
    seen = set()
    for i, entry in enumerate(spec_kinds):
        name = entry["name"]
        kind = {k: v for k, v in entry.items() if k != "name"}
        if name in seen:
            raise ValueError(f"{root}[{i}].name: {name!r} is defined twice")
        seen.add(name)
        raw[name] = {**builtin[name], **kind} if name in builtin else kind
    names = list(raw)
    if len(names) > MAX_KINDS:
        raise ValueError(f"{root}: at most {MAX_KINDS - len(builtin)} new kinds")
    resolved = {n: _resolved(raw, n, f"{root}.{n}", default_like, root) for n in names}
    first = {}
    states = []
    for n in names:
        first[n] = len(states)
        local = [st.get("name") for st in resolved[n]["states"]]
        if len(set(local)) != len(local):
            raise ValueError(f"{root}.{n}.states: state names must differ")
        for st in resolved[n]["states"]:
            states.append((n, st))
    if len(states) > MAX_STATES:
        raise ValueError(f"{root}: at most {MAX_STATES} states in all")

    def state_index(kind, ref, path):
        local = [st.get("name") for st in resolved[kind]["states"]]
        if ref not in local:
            raise ValueError(f"{path}: kind {kind!r} has no state {ref!r}")
        return first[kind] + local.index(ref)

    def mask(value, path):
        if value & (value - 1):
            raise ValueError(f"{path}: expected a power of two")
        return value - 1

    kind_words = []
    for n in names:
        k = resolved[n]
        path = f"{root}.{n}"
        flags = sum(bit for key, bit in FLAGS if k.get(key))
        flags |= sum(bit for key, bit in zip(game_flags, GAME_FLAGS) if k.get(key))
        if k.get("clock", "global") == "own":
            flags |= KF_CLOCK
        sp = k["sprite"]
        sprite = sp["tile"] | (sp["pal"] << 9) | (int(bool(sp.get("large", True))) << 12)
        low_state = NO_STATE
        if k.get("low_hp") and "low_state" not in k:
            raise ValueError(f"{path}.low_state: required with low_hp")
        if "low_state" in k:
            low_state = state_index(n, k["low_state"], f"{path}.low_state")
        if k["death"] not in deaths:
            raise ValueError(f"{path}.death: expected one of {sorted(deaths)}")
        gravity = beat(k["gravity"], f"{path}.gravity") if k.get("gravity") else 0
        words = [
            flags, k["hp"], k["hitbox"]["w"], k["hitbox"]["h"], k["hitbox"]["dy"] & 0xFFFF,
            sprite, k["flash"], k["fire_delay"], k["fire_stagger"], deaths[k["death"]],
            k["damage"], first[n], k.get("low_hp", 0), low_state, k["score"], k["vx"] & 0xFFFF,
            k.get("vy", 0) & 0xFFFF, k.get("clock_step", 0), gravity, k.get("land", 0),
            k["blink"] + 1 if "blink" in k else 0,
        ]
        kind_words += words + [0] * (KIND_WORDS - len(words))
    volley_words = [0]  # offset 0: the empty volley
    state_words = []
    for i, (n, st) in enumerate(states):
        path = f"{root}.{n}.states[{i - first[n]}]"
        move = st.get("move", {"mode": "none"})
        mode = move.get("mode", "none")
        ma = beat(move, f"{path}.move")
        mb = mc = md = 0
        if mode == "patrol":
            mb = mask(move.get("flip", 64), f"{path}.move.flip")
        elif mode == "bounce":
            if "min" not in move or "max" not in move:
                raise ValueError(f"{path}.move: bounce needs min and max")
            mb, mc, md = move["min"], move["max"], move.get("speed", 1)
        elif mode == "hop":
            # core waits MC updates after a jump, then jumps on the next one.
            mb, mc, md = move.get("jump", 6), move.get("period", 40) - 1, move.get("gravity", 1)
        elif mode == "chase":
            mb, mc, md = move.get("apart", 0), move.get("zone", 0), move.get("speed", 1)
        elif mode == "advance":
            mb = move.get("range", 0)
        elif mode == "seek":
            mc, md = move.get("zone", 0), move.get("speed", 1)
        elif mode == "walk":
            if "min" not in move or "max" not in move:
                raise ValueError(f"{path}.move: walk needs min and max")
            mb, mc, md = move["min"], move["max"], move.get("speed", 1)
        elif mode == "sine":
            mb, mc = move.get("rate", 2), HEIGHTS[move.get("height", 16)]
            md = STEPS[move.get("on_beat", "speed")] | STEPS[move.get("off_beat", "speed")] << 8
        elif mode == "steer":
            mb, mc = move.get("lead", 0), move.get("zone", 0)
        track = move.get("track")
        track_words = [track.get("zone", 0), track["lo"], track["hi"]] if track and mode == "walk" else [0, 0, 0]
        fire = st.get("fire")
        aim_words = [0, 0, 0, 0]
        if fire:
            fire = {**(fire_defaults or {}), "shot": default_shot, **fire}
            words = _volley(fire, names, f"{path}.fire")
            volley = len(volley_words)
            volley_words += [len(words) // 5] + words
            aim_y = fire.get("aim_y", {})
            aim_words = [AIMS[fire.get("aim", "target")], aim_y.get("speed", 0),
                         aim_y.get("lo", 0) & 0xFFFF, aim_y.get("hi", 0) & 0xFFFF]
            fire_words = [fire["cooldown"], volley]
            wind = fire.get("wind", 0)
        else:
            fire_words = [0, 0]
            wind = 0
        ticks = st.get("ticks", 0)
        nxt = state_index(n, st["next"], f"{path}.next") if "next" in st else i
        if ticks and "next" not in st:
            raise ValueError(f"{path}.next: required with ticks")
        on_hit = state_index(n, st["on_hit"], f"{path}.on_hit") if "on_hit" in st else NO_STATE
        words = ([ticks, nxt, MOVES[mode], ma, mb & 0xFFFF, mc & 0xFFFF, md] + fire_words + aim_words
                 + [wind, 0, on_hit] + track_words)
        state_words += words + [0] * (STATE_WORDS - len(words))
    return names, kind_words, state_words, volley_words


def tables(names, kind_words, state_words, volley_words):
    """The C definitions of the three tables."""
    for name, words in (("ct_kinds", kind_words), ("ct_states", state_words), ("ct_volleys", volley_words)):
        yield f"const u16 {name}[{len(words)}] = {{{', '.join(map(str, words))}}};"


# JSON schema of a kind (tools/contract.py builds each kit's kinds list from it).
def schema(number, string, array, obj, deaths, moves=tuple(MOVES), game_flags=()):
    name = string("^[a-z][a-z0-9_]{0,15}$")
    beat_text = string("^[x.]{1,16}$")
    shot = {
        "type": "object",
        "required": [],
        "properties": {
            "shot": name, "dx": number(-64, 64), "dy": number(-64, 64),
            "vx": number(-8, 8), "vy": number(-8, 8),
            "mirror": {"enum": list(MIRRORS)}, "flip_y": {"type": "boolean"},
            "aim_y": {"type": "boolean"}, "axis": {"type": "boolean"},
        },
        "additionalProperties": False,
    }
    state = {
        "type": "object",
        "required": ["name"],
        "properties": {
            "name": name,
            "ticks": number(0, 4095),
            "next": name,
            "on_hit": name,
            "move": {
                "type": "object",
                "required": ["mode"],
                "properties": {
                    "mode": {"enum": list(moves)},
                    "every": {"enum": [1, 2, 4, 8, 16]},
                    "beat": beat_text,
                    "flip": {"enum": [2, 4, 8, 16, 32, 64, 128, 256]},
                    "min": number(0, 1023),
                    "max": number(0, 1023),
                    "speed": number(0, 8),
                    "jump": number(1, 12),
                    "period": number(1, 255),
                    "gravity": number(1, 4),
                    "zone": number(0, 255),
                    "apart": number(0, 64),
                    "range": number(0, 255),
                    "rate": number(0, 4),
                    "height": {"enum": [16, 8, 4, 2, 1]},
                    "on_beat": {"enum": list(STEPS)},
                    "off_beat": {"enum": list(STEPS)},
                    "lead": number(-255, 255),
                    "track": {
                        "type": "object",
                        "required": ["lo", "hi"],
                        "properties": {"zone": number(0, 255), "lo": number(0, 1023), "hi": number(1, 1023)},
                        "additionalProperties": False,
                    },
                },
                "additionalProperties": False,
            },
            "fire": {
                "type": "object",
                "required": ["cooldown"],
                "properties": {
                    "cooldown": number(1, 255),
                    "count": number(1, 5),
                    "speed": number(1, 8),
                    "spread": number(0, 4),
                    "aim": {"enum": list(AIMS)},
                    "dx": number(-64, 64),
                    "dy": number(-64, 64),
                    "shot": name,
                    "shots": array(shot, 1, 6),
                    "aim_y": obj(speed=number(0, 8), lo=number(-64, 64), hi=number(-64, 64)),
                    "wind": number(0, 255),
                },
                "additionalProperties": False,
            },
        },
        "additionalProperties": False,
    }
    return {
        "type": "object",
        "required": ["name"],
        "properties": {
            "name": name,
            "like": name,
            "hp": number(1, 99),
            "hitbox": obj(w=number(0, 64), h=number(0, 64), dy=number(-64, 64)),
            "sprite": {
                "type": "object",
                "required": ["tile", "pal"],
                "properties": {"tile": number(0, 511), "pal": number(0, 7), "large": {"type": "boolean"}},
                "additionalProperties": False,
            },
            "flash": number(0, 60),
            "fire_delay": number(0, 255),
            "fire_stagger": number(0, 64),
            "stomp": {"type": "boolean"},
            "shoot": {"type": "boolean"},
            "harm": {"type": "boolean"},
            "boss": {"type": "boolean"},
            "pickup": {"type": "boolean"},
            "face": {"type": "boolean"},
            "cooldown_in_view": {"type": "boolean"},
            "alternate": {"type": "boolean"},
            "half": {"type": "boolean"},
            "keep_rate": {"type": "boolean"},
            **{flag: {"type": "boolean"} for flag in game_flags},
            "blink": number(0, 7),
            "clock": {"enum": ["global", "own"]},
            "clock_step": number(0, 64),
            "death": {"enum": list(deaths)},
            "damage": number(0, 4),
            "score": number(0, 9999),
            "vx": number(-4, 4),
            "vy": number(-8, 8),
            "gravity": {
                "type": "object",
                "properties": {"every": {"enum": [1, 2, 4, 8, 16]}, "beat": beat_text},
                "additionalProperties": False,
            },
            "land": number(0, 255),
            "low_hp": number(0, 99),
            "low_state": name,
            "states": array(state, 1, 8),
        },
        "additionalProperties": False,
    }
