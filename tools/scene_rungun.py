"""Contra III / Metal Slug arcade run-and-gun compiler for scene projects."""

SPAWN_KINDS = {
    "trooper": 0,
    "grenadier": 1,
    "sniper": 2,
    "tank": 3,
    "crate": 4,
    "pickup": 5,
}

DROP_KINDS = {
    "none": 0,
    "spread": 1,
    "heavy": 2,
    "grenades": 3,
    "heart": 4,
}

BOSS_KINDS = {
    "tank": 0,
    "gunship": 1,
    "mech": 2,
}


def has_rungun(game):
    return bool(game.get("scene", {}).get("rungun"))


def describe(game):
    spec = game.get("scene", {}).get("rungun")
    if not spec:
        return None
    stages = spec["stages"]
    return dict(
        version=1,
        stage_label=spec.get("stage_label", "STAGE"),
        stages=[
            dict(
                id=st["id"],
                name=st["name"],
                dialogue=st["dialogue"],
                length=st.get("length", 768),
                platforms=len(st.get("platforms", [])),
                spawns=len(st["spawns"]),
                boss_name=st["boss"]["name"],
                boss_hp=st["boss"]["hp"],
                boss_kind=st["boss"]["kind"],
            )
            for st in stages
        ],
        saves=bool(game["scene"].get("saves", False)),
    )


def declarations(game):
    spec = game.get("scene", {}).get("rungun")
    if not spec:
        return
    stages = spec["stages"]
    yield "#define HAS_SCENE_RUNGUN 1"
    yield "#define HAS_ARCADE_SFX 1"
    yield f"#define RG_STAGES {len(stages)}"
    # Kit settings: emitted only when set, so the kit default applies otherwise.
    for field, name in (("hearts", "RG_HEARTS"), ("jump", "RG_JUMP"), ("run_speed", "RG_RUN_SPEED"), ("grenades", "RG_GRENADES")):
        if field in spec:
            yield f"#define {name} {spec[field]}"
    saves = bool(game["scene"].get("saves"))
    if saves:
        yield "#define HAS_SCENE_SAVES 1"
    # kits/rungun reads these as runtime constants (0 or 1).
    yield f"#define RG_SAVES {int(saves)}"
    if game["scene"].get("hud_frame"):
        yield "#define HAS_HUD_FRAME 1"
    n = len(stages)
    if any("sky" in st or "street" in st for st in stages):
        yield "#define HAS_RG_PER_STAGE_BG 1"
        yield "#define RG_STAGE_BG 1"
        sky_ptrs = ", ".join(f"ct_rgsky{i}" for i in range(n))
        sky_szs  = ", ".join(f"RGSKY{i}_SIZE" for i in range(n))
        smap_ptrs = ", ".join(f"ct_rgskymap{i}" for i in range(n))
        str_ptrs = ", ".join(f"ct_rgstr{i}" for i in range(n))
    else:
        # One shared background: the tables name it for every stage, and
        # RG_STAGE_BG 0 tells the kit never to swap it.
        yield "#define RG_STAGE_BG 0"
        sky_ptrs = ", ".join(["ct_sky"] * n)
        sky_szs = ", ".join(["SKY_SIZE"] * n)
        smap_ptrs = ", ".join(["ct_skymap"] * n)
        str_ptrs = ", ".join(["ct_street"] * n)
    yield f"static u8 *const rg_skys[RG_STAGES] = {{{sky_ptrs}}};"
    yield f"static const u16 rg_sky_sz[RG_STAGES] = {{{sky_szs}}};"
    yield f"static u8 *const rg_skymaps[RG_STAGES] = {{{smap_ptrs}}};"
    yield f"static u8 *const rg_strs[RG_STAGES] = {{{str_ptrs}}};"

    st_len = []
    st_plat_base = []
    st_plat_cnt = []
    st_sp_base = []
    st_sp_cnt = []
    st_b_hp = []
    st_b_kind = []
    st_b_spd = []
    st_b_rate = []

    p_x0, p_x1, p_y = [], [], []
    s_x, s_y, s_kind, s_hp, s_fire, s_drop = [], [], [], [], [], []

    for st in stages:
        st_len.append(st.get("length", 768))
        st_plat_base.append(len(p_x0))
        plats = st.get("platforms", [])
        st_plat_cnt.append(len(plats))
        for x0, x1, py in plats:
            p_x0.append(x0)
            p_x1.append(x1)
            p_y.append(py)

        st_sp_base.append(len(s_x))
        ordered = sorted(st["spawns"], key=lambda item: item["x"])
        st_sp_cnt.append(len(ordered))
        for sp in ordered:
            kind = SPAWN_KINDS[sp["kind"]]
            s_x.append(sp["x"])
            s_y.append(sp.get("y", 184))
            s_kind.append(kind)
            s_hp.append(sp.get("hp", 6 if kind == 3 else (2 if kind == 4 else 2)))
            s_fire.append(sp.get("fire_rate", 0 if kind in (4, 5) else 52))
            s_drop.append(DROP_KINDS[sp.get("drop", "spread" if kind == 4 else "none")])

        b = st["boss"]
        st_b_hp.append(b["hp"])
        st_b_kind.append(BOSS_KINDS[b["kind"]])
        st_b_spd.append(b.get("speed", 1))
        st_b_rate.append(b.get("fire_rate", 46))

    # Avoid zero-length C arrays if a stage has no platforms
    if not p_x0:
        p_x0, p_x1, p_y = [0], [0], [192]

    yield f"#define RG_TOTAL_PLATS {len(p_x0)}"
    yield f"#define RG_TOTAL_SPAWNS {len(s_x)}"
    for name, vals in (
        ("rg_st_len", st_len),
        ("rg_plat_base", st_plat_base),
        ("rg_plat_cnt", st_plat_cnt),
        ("rg_sp_base", st_sp_base),
        ("rg_sp_cnt", st_sp_cnt),
        ("rg_b_hp", st_b_hp),
        ("rg_b_kind", st_b_kind),
        ("rg_b_spd", st_b_spd),
        ("rg_b_rate", st_b_rate),
        ("rg_p_x0", p_x0),
        ("rg_p_x1", p_x1),
        ("rg_p_y", p_y),
        ("rg_s_x", s_x),
        ("rg_s_y", s_y),
        ("rg_s_kind", s_kind),
        ("rg_s_hp", s_hp),
        ("rg_s_fire", s_fire),
        ("rg_s_drop", s_drop),
    ):
        body = ", ".join(str(v) for v in vals)
        yield f"static const u16 {name}[{len(vals)}] = {{{body}}};"
