"""Contra III / Metal Slug arcade run-and-gun compiler for scene projects."""
import entity_kinds


def _slot(n):
    """First tile of 32x32 OBJ slot n (CT_SLOT_TILE)."""
    return ((n & 28) << 4) + ((n & 3) << 2)


# Built-in entity kinds (core/include/cetras/entity.h). Their values are the
# ones the kit had in C before kinds became data; scene.rungun.kinds can
# change them or add new kinds. Indices 0..8 are fixed: the kit spawns the
# pickup (5) from crates and fires the bullet, shell and grenade (6..8) from
# bosses. The hitbox is what player shots and grenades hit; touching a
# soldier hurts within 11 x 16 of its feet whatever its hitbox.
BUILTIN_KINDS = {
    "trooper": dict(
        hp=2, hitbox=dict(w=14, h=16, dy=-14), sprite=dict(tile=_slot(6), pal=3), flash=4,
        fire_delay=22, fire_stagger=0, shoot=True, harm=True, face=True, clock="own",
        cooldown_in_view=True, death="tumble", damage=1, score=0, vx=0,
        # Runs at the lead player while farther than 96 px; troopers keep 16 px apart.
        states=[dict(name="run", move=dict(mode="chase", zone=96, apart=16, speed=1),
                     fire=dict(cooldown=52, shots=[dict(shot="bullet", dx=10, dy=-16, vx=3)]))],
    ),
    "grenadier": dict(
        sprite=dict(tile=_slot(7), pal=3), vx=-1,
        # Walks in on odd updates of its own clock until 112 px ahead; lobs grenades.
        states=[dict(name="lob", move=dict(mode="advance", beat=".x", range=112),
                     fire=dict(cooldown=52, shots=[dict(shot="grenade", dx=8, dy=-22, vx=2, vy=-5)]))],
    ),
    "sniper": dict(
        sprite=dict(tile=_slot(8), pal=6),
        # Fires 2 px/update down (or up) when the lead player stands more than
        # 6 px below (10 px above) its feet.
        states=[dict(name="aim", fire=dict(cooldown=52, aim_y=dict(speed=2, lo=-10, hi=6),
                                           shots=[dict(shot="bullet", dx=10, dy=-14, vx=3, aim_y=True)]))],
    ),
    "tank": dict(
        hp=6, sprite=dict(tile=_slot(9), pal=6), face=False, death="blast", vx=-1,
        states=[dict(name="roll", move=dict(mode="advance", beat="x...", range=124),
                     fire=dict(cooldown=52, aim="left", shots=[dict(shot="shell", dx=14, dy=-18, vx=3)]))],
    ),
    "crate": dict(
        hp=2, sprite=dict(tile=_slot(23), pal=6), harm=False, face=False, death="shatter",
        states=[dict(name="still")],
    ),
    "pickup": dict(
        hp=1, sprite=dict(tile=_slot(24), pal=2), shoot=False, harm=False, pickup=True, face=False,
        death="shatter", states=[dict(name="still")],
    ),
    "bullet": dict(
        hp=1, hitbox=dict(w=4, h=4, dy=0), sprite=dict(tile=346, pal=7, large=False), shoot=False,
        harm=True, face=False, states=[dict(name="fly")],
    ),
    "shell": dict(like="bullet", hitbox=dict(w=7, h=7, dy=0), sprite=dict(tile=344, pal=7, large=True)),
    "grenade": dict(like="bullet", gravity=dict(beat=".x"), land=184),
}

# Built-in kinds a stage places as spawns; the rest are projectiles.
SPAWN_KINDS = ("trooper", "grenadier", "sniper", "tank", "crate", "pickup")
DEATHS = {"tumble": 0, "shatter": 1, "blast": 2}


def compile_kinds(spec):
    """(names, kind words, state words, volley words) of a run-and-gun game."""
    return entity_kinds.compile_kinds(BUILTIN_KINDS, spec.get("kinds", []), "$.scene.rungun.kinds",
                                      "trooper", DEATHS, "bullet")


def check(spec):
    """Raise ValueError for kinds or spawns that do not resolve."""
    names = compile_kinds(spec)[0]
    for st in spec["stages"]:
        for sp in st["spawns"]:
            if sp["kind"] not in names:
                raise ValueError(f"$.scene.rungun.stages.{st['id']}.spawns: unknown kind "
                                 f"{sp['kind']!r}; define it in scene.rungun.kinds")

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

    names, kind_words, state_words, volley_words = compile_kinds(spec)
    yield from entity_kinds.tables(names, kind_words, state_words, volley_words)
    kw, sw = entity_kinds.KIND_WORDS, entity_kinds.STATE_WORDS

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
            if sp["kind"] not in names:
                raise ValueError(f"$.scene.rungun.stages.{st['id']}.spawns: unknown kind {sp['kind']!r}")
            kind = names.index(sp["kind"])
            # A spawn's fire_rate replaces the cooldown of a kind that fires.
            cooldown = state_words[kind_words[kind * kw + 11] * sw + 7]
            s_x.append(sp["x"])
            s_y.append(sp.get("y", 184))
            s_kind.append(kind)
            s_hp.append(sp.get("hp", kind_words[kind * kw + 1]))
            s_fire.append(sp.get("fire_rate", cooldown) if cooldown else 0)
            s_drop.append(DROP_KINDS[sp.get("drop", "spread" if sp["kind"] == "crate" else "none")])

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
