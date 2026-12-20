"""Scrolling SNES action-platformer compiler (slopes, moving platforms, wall-jump, dash, bosses)."""
import entity_kinds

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

# Built-in entity kinds (core/include/cetras/entity.h). Their values are the
# ones the kit had in C before kinds became data; scene.platformer.kinds can
# change them or add new kinds. Indices 0..3 are fixed.
BUILTIN_KINDS = {
    "drone": dict(
        hp=2, hitbox=dict(w=9, h=10, dy=-14), sprite=dict(tile=64, pal=2, large=True),
        flash=6, fire_delay=44, fire_stagger=8, stomp=True, shoot=True, harm=True,
        boss=False, pickup=False, death="burst", damage=1, score=0, vx=-1,
        states=[dict(name="patrol", move=dict(mode="patrol", every=2, flip=64),
                     fire=dict(cooldown=72, count=1, speed=2, aim="target", dx=-10, dy=-14,
                               shot="orb"))],
    ),
    "turret": dict(
        like="drone", sprite=dict(tile=68, pal=2, large=True),
        states=[dict(name="guard", move=dict(mode="none"),
                     fire=dict(cooldown=72, count=1, speed=2, aim="target", dx=-10, dy=-14,
                               shot="orb"))],
    ),
    "boss": dict(
        like="drone", hp=12, sprite=dict(tile=72, pal=3, large=True), stomp=False, boss=True,
        death="boss",
        states=[dict(name="arena", move=dict(mode="bounce", every=2, min=436, max=488, speed=1),
                     fire=dict(cooldown=46, count=1, speed=2, aim="target", dx=-10, dy=-14,
                               shot="orb"))],
    ),
    "orb": dict(
        like="drone", hp=1, hitbox=dict(w=4, h=8, dy=0), sprite=dict(tile=134, pal=5, large=False),
        stomp=False, shoot=False, states=[dict(name="fly", move=dict(mode="none"))],
    ),
}

# Built-in kinds a level places as spawns (the orb is the enemy projectile).
SPAWN_KINDS = ("drone", "turret", "boss")

DEATHS = {"burst": 0, "boss": 1}


def compile_kinds(spec):
    """Entity kinds of a platformer game as (names, kind words, state words,
    volley words). Built-in kinds come first in a fixed order; a game's
    scene.platformer.kinds entries override them by name or add new ones
    after them."""
    return entity_kinds.compile_kinds(BUILTIN_KINDS, spec.get("kinds", []), "$.scene.platformer.kinds",
                                      "drone", DEATHS, "orb", dict(dx=-10, dy=-14))


def check(spec):
    """Raise ValueError for kinds or spawns that do not resolve."""
    names = compile_kinds(spec)[0]
    for st in spec["stages"]:
        for sp in st.get("enemies", []):
            if sp["kind"] not in names:
                raise ValueError(f"$.scene.platformer.stages.{st['id']}.enemies: unknown kind "
                                 f"{sp['kind']!r}; define it in scene.platformer.kinds")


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

    kind_names, kind_words, state_words, volley_words = compile_kinds(spec)
    yield from entity_kinds.tables(kind_names, kind_words, state_words, volley_words)
    kind_hp = {n: kind_words[i * entity_kinds.KIND_WORDS + 1] for i, n in enumerate(kind_names)}

    for st in stages:
        gbytes, _ = compile_stage_tilemap_32(st["grid"])
        grids.extend(gbytes)
        st_en_base.append(len(en_x))
        spawns = st.get("enemies", [])
        st_en_cnt.append(len(spawns))
        for sp in spawns:
            if sp["kind"] not in kind_names:
                raise ValueError(f"$.scene.platformer.stages.{st['id']}.enemies: unknown kind {sp['kind']!r}")
            en_x.append(sp["x"])
            en_y.append(sp["y"])
            en_kind.append(kind_names.index(sp["kind"]))
            en_hp.append(sp.get("hp", kind_hp[sp["kind"]]))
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
