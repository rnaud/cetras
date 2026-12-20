"""Horizontal R-Type arcade shmup compiler for scene projects (formations, terrain blocks, Force Pod, bosses, stereo SFX)."""

import entity_kinds


def _slot(n):
    """First tile of 32x32 OBJ slot n (CT_SLOT_TILE)."""
    return ((n & 28) << 4) + ((n & 3) << 2)


# Built-in entity kinds (core/include/cetras/entity.h). Their values are the
# ones the kit had in C before kinds became data; scene.shmup.kinds can
# change them or add new kinds. Indices 0..8 are fixed: bosses drop weavers
# (0) and turrets (3) and fire orbs and plasma (7, 8). A wave's speed sets
# vx (default: the kind's), its hp the hit points and its fire_rate the
# cooldown (default 0: holds fire); the first volley comes after the rate
# (at most 18 updates; 20 without a rate). Velocities of "half" projectiles
# count half pixels. The hitbox is what player shots hit; touching an enemy
# hurts within 13 x 10 (20 x 18 to collect a pickup).
_ORB_AIM = dict(speed=2, lo=-12, hi=12)
_SINE = dict(mode="sine", rate=3, height=8)
_STRIKER_FIRE = dict(cooldown=60, aim_y=_ORB_AIM, shots=[dict(shot="plasma", dx=-12, vx=-6, mirror="none", aim_y=True)])
BUILTIN_KINDS = {
    "weaver": dict(
        hp=2, hitbox=dict(w=16, h=15, dy=0), sprite=dict(tile=_slot(6), pal=3), flash=4,
        fire_delay=0, fire_stagger=0, shoot=True, harm=True, clock="own", cooldown_in_view=True,
        keep_rate=True, death="blast", damage=1, score=10, vx=-2,
        # Sways 16 px on a 64-update sine; aims its orbs up or down 1 px
        # per update when the nearer player is more than 12 px off.
        states=[dict(name="sway", move=dict(mode="sine", rate=2, height=16),
                     fire=dict(cooldown=60, aim_y=_ORB_AIM,
                               shots=[dict(shot="orb", dx=-12, vx=-6, mirror="none", aim_y=True)]))],
    ),
    "striker": dict(
        sprite=dict(tile=_slot(7), pal=6), smoke=True,
        # Comes in, idles at 1 px every other update for updates 29..53, then leaves.
        states=[dict(name="in", ticks=29, next="idle", move=_SINE, fire=_STRIKER_FIRE),
                dict(name="idle", ticks=25, next="out", fire=_STRIKER_FIRE,
                     move=dict(_SINE, beat=".x", on_beat="one", off_beat="none")),
                dict(name="out", move=_SINE, fire=_STRIKER_FIRE)],
    ),
    "powerup": dict(
        sprite=dict(tile=_slot(8), pal=2), blink=7, shoot=False, harm=False, pickup=True,
        # One slower on odd updates; pickups give power (damage 2: and torpedoes).
        states=[dict(name="drift", move=dict(mode="sine", rate=3, height=4, beat=".x", on_beat="ease"))],
    ),
    "turret": dict(
        hp=4, sprite=dict(tile=_slot(23), pal=6), smoke=True, heavy=True, rises=True, score=15, vx=-1,
        states=[dict(name="drift", move=dict(mode="glide"),
                     fire=dict(cooldown=60, aim_y=_ORB_AIM, shots=[
                         dict(shot="orb", dx=-10, dy=-4, vx=-6, vy=-2, mirror="none", aim_y=True),
                         dict(shot="orb", dx=-10, dy=4, vx=-6, vy=2, mirror="none", aim_y=True)]))],
    ),
    "diver": dict(
        sprite=dict(tile=_slot(24), pal=3),
        # Steers 1 px toward the nearer player's y while more than 36 px
        # ahead of it, beyond 2 px.
        states=[dict(name="dive", move=dict(mode="steer", lead=36, zone=2),
                     fire=dict(cooldown=60, aim_y=_ORB_AIM,
                               shots=[dict(shot="orb", dx=-12, vx=-8, mirror="none", aim_y=True)]))],
    ),
    "block": dict(
        hp=4, sprite=dict(tile=_slot(25), pal=6), smoke=True, heavy=True, sturdy=True, score=15, vx=-1,
        states=[dict(name="drift", move=dict(mode="glide"))],
    ),
    "torpedo": dict(like="powerup", sprite=dict(tile=_slot(8), pal=3), blink=2, damage=2),
    "orb": dict(
        hp=1, hitbox=dict(w=4, h=4, dy=0), sprite=dict(tile=346, pal=7, large=False), half=True,
        keep_rate=False, states=[dict(name="fly")],
    ),
    "plasma": dict(like="orb", hitbox=dict(w=7, h=7), sprite=dict(tile=344, pal=7, large=True), shoot=False),
}

# Built-in kinds a wave can name (with their older names); the rest are projectiles.
SPAWN_KINDS = ("weaver", "striker", "powerup", "turret", "diver", "block", "torpedo")
ALIASES = {"jelly": "weaver", "nautilus": "striker", "pod": "powerup", "mine": "turret",
           "dart": "diver", "reef": "block", "homing": "torpedo"}
DEATHS = {"blast": 0}
# CT_KF_GAME0..3: sparks at 1 hp; survives touching a player; shakes the
# screen when destroyed; rises during a boss fight.
GAME_FLAGS = ("smoke", "sturdy", "heavy", "rises")


def compile_kinds(spec):
    """(names, kind words, state words, volley words) of a shmup game."""
    return entity_kinds.compile_kinds(BUILTIN_KINDS, spec.get("kinds", []), "$.scene.shmup.kinds",
                                      "weaver", DEATHS, "orb", game_flags=GAME_FLAGS)


def kind_index(names, kind):
    """A wave's kind: a name, or an older name of a built-in kind."""
    if kind in names:
        return names.index(kind)
    if kind in ALIASES:
        return names.index(ALIASES[kind])
    raise ValueError(f"unknown kind {kind!r}; define it in scene.shmup.kinds")


def check(spec):
    """Raise ValueError for kinds or waves that do not resolve."""
    names = compile_kinds(spec)[0]
    for si, st in enumerate(spec["stages"]):
        for wi, w in enumerate(st["waves"]):
            try:
                kind_index(names, w["kind"])
            except ValueError as exc:
                raise ValueError(f"$.scene.shmup.stages[{si}].waves[{wi}].kind: {exc}") from None


BOSS_KINDS = {
    "spread": 0,
    "leviathan": 0,
    "swoop": 1,
    "manta": 1,
    "barrage": 2,
    "kraken": 2,
}


def has_shmup(game):
    return bool(game.get("scene", {}).get("shmup"))


def _expand_waves(waves, kinds=None):
    """Expand squadron formation entries (count/gap/dy) into sorted individual spawns."""
    names, kind_words = (kinds or compile_kinds({}))[:2]
    kw = entity_kinds.KIND_WORDS
    out = []
    for idx, w in enumerate(waves):
        count = w.get("count", 1)
        gap = w.get("gap", 16)
        dy = w.get("dy", 0)
        base_f = w["frame"]
        base_y = w["y"]
        kind = kind_index(names, w["kind"])
        hp = w.get("hp", kind_words[kind * kw + 1])
        vx = kind_words[kind * kw + 15]
        spd = w.get("speed", 0x10000 - vx if vx & 0x8000 else vx)
        fire = w.get("fire_rate", 0)
        for n in range(count):
            y = max(48, min(176, base_y + n * dy))
            out.append((base_f + n * gap, idx, n, kind, y, hp, spd, fire))
    out.sort(key=lambda item: (item[0], item[1], item[2]))
    return out


def describe(game):
    spec = game.get("scene", {}).get("shmup")
    if not spec:
        return None
    stages = spec["stages"]
    return dict(
        version=2,
        stage_label=spec.get("stage_label", "DEPTH"),
        player_speed=spec.get("player_speed", 2),
        charge_ticks=spec.get("charge_ticks", 20),
        wave_damage=spec.get("wave_damage", 4),
        stages=[
            dict(
                id=st["id"],
                name=st["name"],
                dialogue=st["dialogue"],
                boss_name=st["boss"]["name"],
                boss_hp=st["boss"]["hp"],
                boss_kind=st["boss"]["kind"],
                waves=len(st["waves"]),
                spawns=len(_expand_waves(st["waves"], compile_kinds(spec))),
            )
            for st in stages
        ],
        saves=bool(game["scene"].get("saves", False)),
    )


def declarations(game):
    spec = game.get("scene", {}).get("shmup")
    if not spec:
        return
    stages = spec["stages"]
    yield "#define HAS_SCENE_SHMUP 1"
    yield "#define HAS_ARCADE_SFX 1"
    yield f"#define SHMUP_STAGES {len(stages)}"
    # Kit settings: emitted only when set, so the kit default applies otherwise.
    for field, name in (("hearts", "SHMUP_HEARTS"),):
        if field in spec:
            yield f"#define {name} {spec[field]}"
    if "player_speed" in spec:
        yield f"#define SHMUP_PLAYER_SPEED {spec['player_speed']}"
    if "charge_ticks" in spec:
        yield f"#define SHMUP_CHARGE_TICKS {spec['charge_ticks']}"
    if "wave_damage" in spec:
        yield f"#define SHMUP_WAVE_DMG {spec['wave_damage']}"
    if game["scene"].get("saves"):
        yield "#define HAS_SCENE_SAVES 1"
    if game["scene"].get("hud_frame"):
        yield "#define HAS_HUD_FRAME 1"

    kinds = compile_kinds(spec)
    yield from entity_kinds.tables(*kinds)
    st_wave_base = []
    st_wave_count = []
    st_boss_hp = []
    st_boss_kind = []
    st_boss_speed = []
    st_boss_rate = []
    st_water = []

    w_time = []
    w_kind = []
    w_y = []
    w_hp = []
    w_speed = []
    w_fire = []

    for st in stages:
        st_wave_base.append(len(w_time))
        expanded = _expand_waves(st["waves"], kinds)
        st_wave_count.append(len(expanded))
        b = st["boss"]
        st_boss_hp.append(b["hp"])
        st_boss_kind.append(BOSS_KINDS[b["kind"]])
        st_boss_speed.append(b.get("speed", 1))
        st_boss_rate.append(b.get("fire_rate", 48))
        st_water.append(st.get("water_line", game["scene"].get("graphics", {}).get("water", {}).get("line", 44)))
        for frame, _, _, kind, y, hp, spd, fire in expanded:
            w_time.append(frame)
            w_kind.append(kind)
            w_y.append(y)
            w_hp.append(hp)
            w_speed.append(spd)
            w_fire.append(fire)

    yield f"#define SHMUP_TOTAL_WAVES {len(w_time)}"
    for name, vals in (
        ("sh_wave_base", st_wave_base),
        ("sh_wave_count", st_wave_count),
        ("sh_b_hp", st_boss_hp),
        ("sh_b_kind", st_boss_kind),
        ("sh_b_speed", st_boss_speed),
        ("sh_b_rate", st_boss_rate),
        ("sh_water", st_water),
        ("sh_w_time", w_time),
        ("sh_w_kind", w_kind),
        ("sh_w_y", w_y),
        ("sh_w_hp", w_hp),
        ("sh_w_speed", w_speed),
        ("sh_w_fire", w_fire),
    ):
        body = ", ".join(str(v) for v in vals)
        yield f"static const u16 {name}[{len(vals)}] = {{{body}}};"

    # The kit always reads these tables; a stage without zones has count 0.
    # C has no empty arrays, so an unused table holds one unread 0.
    pad = lambda vals: vals or [0]
    c_base, c_cnt = [], []
    c_s, c_e, c_x0, c_x1, c_dx, c_dy = [], [], [], [], [], []
    for st in stages:
        cur = st.get("currents", [])
        c_base.append(len(c_s))
        c_cnt.append(len(cur))
        for z in cur:
            c_s.append(z["frame_start"])
            c_e.append(z["frame_end"])
            c_x0.append(z["x_min"])
            c_x1.append(z["x_max"])
            c_dx.append(z.get("dx", 0))
            c_dy.append(z.get("dy", -1))
    if c_s:
        yield "#define HAS_SHMUP_CURRENTS 1"
    for name, vals in (
        ("sh_cur_base", c_base),
        ("sh_cur_count", c_cnt),
        ("sh_c_start", c_s),
        ("sh_c_end", c_e),
        ("sh_c_xmin", c_x0),
        ("sh_c_xmax", c_x1),
    ):
        vals = pad(vals)
        body = ", ".join(str(v) for v in vals)
        yield f"static const u16 {name}[{len(vals)}] = {{{body}}};"
    for name, vals in (("sh_c_dx", c_dx), ("sh_c_dy", c_dy)):
        vals = pad(vals)
        body = ", ".join(str(v) for v in vals)
        yield f"static const s16 {name}[{len(vals)}] = {{{body}}};"

    t_base, t_cnt = [], []
    t_s, t_e, t_top, t_bot = [], [], [], []
    for st in stages:
        ter = st.get("terrain", [])
        t_base.append(len(t_s))
        t_cnt.append(len(ter))
        for z in ter:
            t_s.append(z["frame_start"])
            t_e.append(z["frame_end"])
            t_top.append(z.get("top_y", 46))
            t_bot.append(z.get("bot_y", 178))
    if t_s:
        yield "#define HAS_SHMUP_TERRAIN 1"
    for name, vals in (
        ("sh_ter_base", t_base),
        ("sh_ter_count", t_cnt),
        ("sh_t_start", t_s),
        ("sh_t_end", t_e),
        ("sh_t_top", t_top),
        ("sh_t_bot", t_bot),
    ):
        vals = pad(vals)
        body = ", ".join(str(v) for v in vals)
        yield f"static const u16 {name}[{len(vals)}] = {{{body}}};"
