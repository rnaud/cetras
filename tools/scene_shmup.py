"""Horizontal R-Type shmup compiler for scene projects (waves, bosses, charge beam, explosions)."""


def has_shmup(game):
    return bool(game.get("scene", {}).get("shmup"))


def describe(game):
    spec = game.get("scene", {}).get("shmup")
    if not spec:
        return None
    stages = spec["stages"]
    return dict(
        version=1,
        stages=[
            dict(
                id=st["id"],
                name=st["name"],
                dialogue=st["dialogue"],
                boss_name=st["boss"]["name"],
                boss_hp=st["boss"]["hp"],
                boss_kind=st["boss"]["kind"],
                waves=len(st["waves"]),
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
    yield f"#define SHMUP_STAGES {len(stages)}"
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

    kind_map = {"jelly": 0, "nautilus": 1, "pod": 2}
    boss_map = {"leviathan": 0, "manta": 1, "kraken": 2}

    for st in stages:
        st_wave_base.append(len(w_time))
        waves = st["waves"]
        st_wave_count.append(len(waves))
        b = st["boss"]
        st_boss_hp.append(b["hp"])
        st_boss_kind.append(boss_map[b["kind"]])
        st_boss_speed.append(b.get("speed", 1))
        st_boss_rate.append(b.get("fire_rate", 48))
        st_water.append(st.get("water_line", game["scene"].get("graphics", {}).get("water", {}).get("line", 44)))
        for w in waves:
            w_time.append(w["frame"])
            w_kind.append(kind_map[w["kind"]])
            w_y.append(w["y"])
            w_hp.append(w.get("hp", 2))
            w_speed.append(w.get("speed", 2))
            w_fire.append(w.get("fire_rate", 0))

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
