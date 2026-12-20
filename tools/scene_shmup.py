"""Horizontal R-Type arcade shmup compiler for scene projects (formations, terrain blocks, Force Pod, bosses, stereo SFX)."""

WAVE_KINDS = {
    "weaver": 0,
    "jelly": 0,
    "striker": 1,
    "nautilus": 1,
    "powerup": 2,
    "pod": 2,
    "turret": 3,
    "mine": 3,
    "diver": 4,
    "dart": 4,
    "block": 5,
    "reef": 5,
    "torpedo": 6,
    "homing": 6,
}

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


def _expand_waves(waves):
    """Expand squadron formation entries (count/gap/dy) into sorted individual spawns."""
    out = []
    for idx, w in enumerate(waves):
        count = w.get("count", 1)
        gap = w.get("gap", 16)
        dy = w.get("dy", 0)
        base_f = w["frame"]
        base_y = w["y"]
        kind = WAVE_KINDS[w["kind"]]
        hp = w.get("hp", 4 if kind in (3, 5) else 2)
        spd = w.get("speed", 1 if kind in (3, 5) else 2)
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
                spawns=len(_expand_waves(st["waves"])),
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
        expanded = _expand_waves(st["waves"])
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
