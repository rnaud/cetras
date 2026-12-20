"""1v1 SNES arcade fighting game compiler for CETRAS scene projects (scene_fighter)."""

PAL_KINDS = {
    "cobalt": 1,
    "emerald": 2,
    "crimson": 3,
    "gold": 2,
    "shadow": 3,
}


def has_fighter(game):
    return bool(game.get("scene", {}).get("fighter"))


def describe(game):
    spec = game.get("scene", {}).get("fighter")
    if not spec:
        return None
    stages = spec["stages"]
    return dict(
        version=1,
        stage_label=spec.get("stage_label", "MATCH"),
        stages=[
            dict(
                id=st["id"],
                name=st["name"],
                opponent=st["opponent"],
                hp=st.get("hp", 48),
                ai_level=st.get("ai_level", 2),
                palette=st.get("palette", "cobalt"),
            )
            for st in stages
        ],
        saves=bool(game["scene"].get("saves", False)),
    )


def declarations(game):
    spec = game.get("scene", {}).get("fighter")
    if not spec:
        return
    stages = spec["stages"]
    yield "#define HAS_SCENE_FIGHTER 1"
    yield "#define HAS_ARCADE_SFX 1"
    yield f"#define FT_STAGES {len(stages)}"
    # Kit settings: emitted only when set, so the kit default applies otherwise.
    for field, name in (("jump", "FT_JUMP"),):
        if field in spec:
            yield f"#define {name} {spec[field]}"
    if game["scene"].get("saves"):
        yield "#define HAS_SCENE_SAVES 1"
    if game["scene"].get("hud_frame"):
        yield "#define HAS_HUD_FRAME 1"

    bg_ptrs = ", ".join(f"ct_fbg{i}" for i in range(len(stages)))
    map_ptrs = ", ".join(f"ct_fmap{i}" for i in range(len(stages)))
    yield f"static u8 *const ft_bgs[FT_STAGES] = {{{bg_ptrs}}};"
    yield f"static u8 *const ft_maps[FT_STAGES] = {{{map_ptrs}}};"

    hps = [st.get("hp", 48) for st in stages]
    ais = [st.get("ai_level", 2) for st in stages]
    pals = [PAL_KINDS.get(st.get("palette", "cobalt"), 1) for st in stages]
    for name, vals in (
        ("ft_st_hp", hps),
        ("ft_st_ai", ais),
        ("ft_st_pal", pals),
    ):
        yield f"static const u16 {name}[FT_STAGES] = {{{', '.join(map(str, vals))}}};"
