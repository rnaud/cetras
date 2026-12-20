"""Scrolling SNES action-platformer compiler (slopes, moving platforms, wall-jump, dash, bosses)."""

TILE_CHARS = {
    ".": 0,  # empty sky
    "#": 1,  # solid highway floor
    "W": 2,  # solid industrial wall
    "/": 3,  # 45-deg ascending ramp slope (left->right)
    "=": 4,  # one-way glowing cyan platform
    "^": 5,  # crimson laser spikes (hazard)
    "F": 6,  # checkpoint beacon (off -> 7 on touch)
    "G": 8,  # collectible gold crystal core
    "\\": 9, # 45-deg descending ramp slope (left->right)
}

ENEMY_KINDS = {
    "drone": 0,
    "turret": 1,
    "boss": 2,
}


def has_platformer(game):
    return bool(game.get("scene", {}).get("platformer"))


def describe(game):
    spec = game.get("scene", {}).get("platformer")
    if not spec:
        return None
    stages = spec["stages"]
    return dict(
        version=1,
        stage_label=spec.get("stage_label", "ZONE"),
        stages=[
            dict(
                id=st["id"],
                name=st["name"],
                enemies=len(st.get("enemies", [])),
                movers=len(st.get("movers", [])),
            )
            for st in stages
        ],
        saves=bool(game["scene"].get("saves", False)),
    )


def compile_stage_tilemap(grid_rows):
    """Compile a 10-row x 64-col metatile map into a 4096-byte SC_64x32 BG1 tilemap + 640-byte grid."""
    import numpy as np
    if len(grid_rows) != 10 or any(len(r) != 64 for r in grid_rows):
        raise ValueError("$.scene.platformer.stages[*].grid: expected 10 rows of 64 chars")
    grid = bytearray(640)
    screens = np.zeros((2, 32, 32), dtype="<u2")
    for r, row in enumerate(grid_rows):
        for c, ch in enumerate(row):
            if ch not in TILE_CHARS:
                raise ValueError(f"$.scene.platformer: unknown tile {ch!r}")
            mt = TILE_CHARS[ch]
            grid[r * 64 + c] = mt
            if mt == 0:
                continue
            sc = 1 if c >= 32 else 0
            lc = (c & 31) * 2
            # Wait: 32 cols x 2 tiles = 64 tiles = two 32-tile screens!
            # Each 16x16 metatile occupies 2x2 8x8 tiles -> 64 metatiles = 128 8x8 tiles?
            # Hold on! SC_64x32 is 64 8x8 tiles = 512px = 32 metatiles wide!
            # Let's check! Yes: 32 metatiles x 16px = 512px!
            # WAIT: We want 64 metatiles OR 32 metatiles (512px) scrolling smoothly!
            pass
    return bytes(grid), screens.tobytes()


def compile_stage_tilemap_32(grid_rows):
    """Compile a 10-row x 32-col (512px wide!) scrolling metatile map into a 4096-byte SC_64x32 BG1 tilemap + 320-byte grid."""
    import numpy as np
    if len(grid_rows) != 10 or any(len(r) != 32 for r in grid_rows):
        raise ValueError("$.scene.platformer.stages[*].grid: expected 10 rows of 32 chars (512px wide)")
    grid = bytearray(320)
    screens = np.zeros((2, 32, 32), dtype="<u2")
    for r, row in enumerate(grid_rows):
        for c, ch in enumerate(row):
            if ch not in TILE_CHARS:
                raise ValueError(f"$.scene.platformer: unknown tile {ch!r}")
            mt = TILE_CHARS[ch]
            grid[r * 32 + c] = mt
            if mt == 0:
                continue
            tx = c * 2
            sc = 1 if tx >= 32 else 0
            lx = tx & 31
            ty = 4 + r * 2
            base = (mt << 2) | 0x0800  # BG Pal 2
            screens[sc, ty, lx]         = base
            screens[sc, ty, lx + 1]     = base + 1
            screens[sc, ty + 1, lx]     = base + 2
            screens[sc, ty + 1, lx + 1] = base + 3
            if r == 9 and mt in (1, 2, 5):
                # Extend solid cavern stone floor down rows 24..27 so open platformer viewport has no floor gap!
                sub = (1 << 2) | 0x0800
                for by in (24, 26):
                    screens[sc, by, lx]         = sub
                    screens[sc, by, lx + 1]     = sub + 1
                    screens[sc, by + 1, lx]     = sub + 2
                    screens[sc, by + 1, lx + 1] = sub + 3
    return bytes(grid), screens.tobytes()


def declarations(game):
    spec = game.get("scene", {}).get("platformer")
    if not spec:
        return
    stages = spec["stages"]
    yield "#define HAS_SCENE_PLATFORMER 1"
    yield "#define HAS_ARCADE_SFX 1"
    yield f"#define PL_STAGES {len(stages)}"
    # Kit settings: emitted only when set, so the kit default applies otherwise.
    for field, name in (("hearts", "PL_HEARTS"), ("jump", "PL_JUMP"), ("run_speed", "PL_RUN_SPEED")):
        if field in spec:
            yield f"#define {name} {spec[field]}"
    if game["scene"].get("saves"):
        yield "#define HAS_SCENE_SAVES 1"
    if game["scene"].get("hud_frame"):
        yield "#define HAS_HUD_FRAME 1"

    map_ptrs = ", ".join(f"ct_pmap{i}" for i in range(len(stages)))
    yield f"static u8 *const pl_maps[PL_STAGES] = {{{map_ptrs}}};"

    grids = []
    st_en_base, st_en_cnt = [], []
    en_x, en_y, en_kind, en_hp = [], [], [], []
    st_mv_base, st_mv_cnt = [], []
    mv_x0, mv_x1, mv_y = [], [], []

    for st in stages:
        gbytes, _ = compile_stage_tilemap_32(st["grid"])
        grids.extend(gbytes)
        st_en_base.append(len(en_x))
        spawns = st.get("enemies", [])
        st_en_cnt.append(len(spawns))
        for sp in spawns:
            k = ENEMY_KINDS[sp["kind"]]
            en_x.append(sp["x"])
            en_y.append(sp["y"])
            en_kind.append(k)
            en_hp.append(sp.get("hp", 12 if k == 2 else 2))
        st_mv_base.append(len(mv_x0))
        movers = st.get("movers", [])
        st_mv_cnt.append(len(movers))
        for mv in movers:
            mv_x0.append(mv[0])
            mv_x1.append(mv[1])
            mv_y.append(mv[2])

    if not en_x:
        en_x, en_y, en_kind, en_hp = [440], [160], [2], [8]
    if not mv_x0:
        mv_x0, mv_x1, mv_y = [0], [0], [224]

    yield f"static const u8 pl_grids[{len(grids)}] = {{{', '.join(map(str, grids))}}};"
    for name, vals in (
        ("pl_en_base", st_en_base),
        ("pl_en_cnt", st_en_cnt),
        ("pl_sp_x", en_x),
        ("pl_sp_y", en_y),
        ("pl_sp_kind", en_kind),
        ("pl_sp_hp", en_hp),
        ("pl_mv_base", st_mv_base),
        ("pl_mv_cnt", st_mv_cnt),
        ("pl_mv_x0", mv_x0),
        ("pl_mv_x1", mv_x1),
        ("pl_mv_ry", mv_y),
    ):
        yield f"static const u16 {name}[{len(vals)}] = {{{', '.join(map(str, vals))}}};"
