"""Top-down Zelda-style action-adventure compiler for CETRAS scene projects."""
import entity_kinds

TILE_CHARS = {
    ".": 0,  # walkable grass / dungeon floor
    "#": 1,  # solid wall / hedge
    "~": 2,  # deep water / pit (boomerang & arrows fly over)
    "B": 3,  # cuttable bush / pot (sword slashes -> floor + pickup)
    "S": 4,  # floor / crystal switch (step or boomerang -> opens gates)
    "L": 6,  # locked iron door (opens on touch with key)
    "G": 7,  # barred gate (opens when switch active or room enemies cleared)
    "C": 8,  # treasure chest (touch or slash -> grants chest_item)
    "P": 10, # glowing torch / pillar (solid, projectiles fly over)
    "X": 12, # cracked bombable dungeon wall (blasted open by Bomb -> floor)
    "N": 13, # friendly village elder / shopkeeper pedestal (grants bombs & heal)
}

def gives(spec):
    """Items the game can hand the player: chest items, the start boomerang,
    and bombs from an elder ("N" tile). The HUD shows a slot only for these."""
    items = {rm.get("chest_item", "none") for rm in spec.get("rooms", [])}
    if spec.get("start_boomerang"):
        items.add("boomerang")
    if any("N" in row for rm in spec.get("rooms", []) for row in rm.get("grid", [])):
        items.add("bombs")
    return items


THEME_KINDS = {
    "overworld": 0,
    "dungeon": 1,
    "sanctum": 2,
}

CHEST_ITEMS = {
    "none": 0,
    "key": 1,
    "boomerang": 2,
    "sword": 3,
    "heart": 4,
    "relic": 5,
    "bombs": 6,
}

# Built-in entity kinds (core/include/cetras/entity.h). Their values are the
# ones the kit had in C before kinds became data; scene.topdown.kinds can
# change them or add new kinds. The hitbox half-width is the contact reach.
# Each enemy runs its own clock from slot * 17 and first fires 48 + 16 per
# slot updates in; odd slots start walking right. "solid" kinds are kept out
# of walls by the kit, "shoot" projectiles can be cut by the sword and
# blocked by the shield, and the "boss" is drawn 32x32 and enters its
# low_state when brought to half its hit points.
BUILTIN_KINDS = {
    "slime": dict(
        hp=2, hitbox=dict(w=10, h=10, dy=0), sprite=dict(tile=32, pal=4), flash=6,
        fire_delay=48, fire_stagger=16, shoot=True, harm=True, solid=True, alternate=True,
        clock="own", clock_step=17, cooldown_in_view=True, death="loot", damage=1, score=0, vx=-1,
        # Three updates of four, toward player 1 on each axis beyond 4 px.
        states=[dict(name="seek", move=dict(mode="seek", beat="xxx.", zone=4, speed=1))],
    ),
    "knight": dict(
        hp=3, sprite=dict(tile=36, pal=3),
        states=[dict(name="seek", move=dict(mode="seek", beat="x.", zone=2, speed=1))],
    ),
    "archer": dict(
        sprite=dict(tile=40, pal=5),
        # Paces 24..232 on even updates; every 58 a 16-update wind-up, then
        # an arrow along the axis player 1 is farther on.
        states=[dict(name="pace", move=dict(mode="walk", beat="x.", min=24, max=232, speed=1),
                     fire=dict(cooldown=58, wind=16, shots=[dict(shot="arrow", vx=3, axis=True)]))],
    ),
    "boss": dict(
        hp=14, hitbox=dict(w=16, h=16), sprite=dict(tile=64, pal=6), solid=False, boss=True,
        death="relic", low_state="rage",
        # Paces 48..208 following player 1's y (60..156); a fireball cross
        # after each wind-up. At half hit points: twice as fast, more often,
        # with a fifth fireball at player 1.
        states=[dict(name="guard", move=dict(mode="walk", beat="x.", min=48, max=208, speed=1,
                                             track=dict(zone=12, lo=60, hi=156)),
                     fire=dict(cooldown=46, wind=16, shots=[
                         dict(shot="fireball", vx=2, mirror="none"), dict(shot="fireball", vx=-2, mirror="none"),
                         dict(shot="fireball", vy=2, mirror="none"), dict(shot="fireball", vy=-2, mirror="none")])),
                dict(name="rage", move=dict(mode="walk", every=1, min=48, max=208, speed=2,
                                            track=dict(zone=12, lo=60, hi=156)),
                     fire=dict(cooldown=32, wind=16, shots=[
                         dict(shot="fireball", vx=2, mirror="none"), dict(shot="fireball", vx=-2, mirror="none"),
                         dict(shot="fireball", vy=2, mirror="none"), dict(shot="fireball", vy=-2, mirror="none"),
                         dict(shot="fireball", vx=2, vy=2, mirror="speed", flip_y=True)]))],
    ),
    "arrow": dict(
        hp=1, hitbox=dict(w=8, h=8), sprite=dict(tile=102, pal=3, large=False), solid=False,
        alternate=False, clock="global", states=[dict(name="fly")],
    ),
    "fireball": dict(like="arrow", sprite=dict(tile=103, pal=3, large=False), shoot=False),
}

# Built-in kinds a room places as enemies; the rest are projectiles.
SPAWN_KINDS = ("slime", "knight", "archer", "boss")
DEATHS = {"loot": 0, "relic": 1}
GAME_FLAGS = ("solid",)  # CT_KF_GAME0: kept out of walls


def compile_kinds(spec):
    """(names, kind words, state words, volley words) of a top-down game."""
    return entity_kinds.compile_kinds(BUILTIN_KINDS, spec.get("kinds", []), "$.scene.topdown.kinds",
                                      "slime", DEATHS, "arrow", game_flags=GAME_FLAGS)


def check(spec):
    """Raise ValueError for kinds or enemies that do not resolve."""
    names = compile_kinds(spec)[0]
    for ri, rm in enumerate(spec["rooms"]):
        for sp in rm.get("enemies", []):
            if sp["kind"] not in names:
                raise ValueError(f"$.scene.topdown.rooms[{ri}].enemies: unknown kind "
                                 f"{sp['kind']!r}; define it in scene.topdown.kinds")


def has_topdown(game):
    return bool(game.get("scene", {}).get("topdown"))


def describe(game):
    spec = game.get("scene", {}).get("topdown")
    if not spec:
        return None
    rooms = spec["rooms"]
    return dict(
        version=1,
        rooms=[
            dict(
                id=rm["id"],
                name=rm["name"],
                theme=rm.get("theme", "overworld"),
                chest_item=rm.get("chest_item", "none"),
                enemies=len(rm.get("enemies", [])),
                exits=rm.get("exits", {}),
            )
            for rm in rooms
        ],
        saves=bool(game["scene"].get("saves", False)),
    )


def declarations(game):
    spec = game.get("scene", {}).get("topdown")
    if not spec:
        return
    rooms = spec["rooms"]
    yield "#define HAS_SCENE_TOPDOWN 1"
    yield "#define HAS_ARCADE_SFX 1"
    yield f"#define TD_ROOMS {len(rooms)}"
    # Kit settings: emitted only when set, so the kit default applies otherwise.
    for field, name in (("hearts", "TD_HEARTS"), ("walk_speed", "TD_WALK_SPEED")):
        if field in spec:
            yield f"#define {name} {spec[field]}"
    yield f"#define TD_START_ROOM {spec.get('start_room', 0)}"
    yield f"#define TD_START_X {spec.get('start_x', 128)}"
    yield f"#define TD_START_Y {spec.get('start_y', 128)}"
    yield f"#define TD_START_BOOM {1 if spec.get('start_boomerang') else 0}"
    items = gives(spec)
    yield f"#define TD_GIVES_BOOM {1 if 'boomerang' in items else 0}"
    yield f"#define TD_GIVES_BOMBS {1 if 'bombs' in items else 0}"
    if game["scene"].get("saves"):
        yield "#define HAS_SCENE_SAVES 1"
    if game["scene"].get("hud_frame"):
        yield "#define HAS_HUD_FRAME 1"

    rm_theme = []
    rm_chest = []
    rm_ex_n, rm_ex_e, rm_ex_s, rm_ex_w = [], [], [], []
    rm_en_base, rm_en_cnt = [], []
    grids = []

    names, kind_words, state_words, volley_words = compile_kinds(spec)
    yield from entity_kinds.tables(names, kind_words, state_words, volley_words)
    en_x, en_y, en_kind, en_hp = [], [], [], []

    for ri, rm in enumerate(rooms):
        rm_theme.append(THEME_KINDS[rm.get("theme", "overworld")])
        rm_chest.append(CHEST_ITEMS[rm.get("chest_item", "none")])
        ex = rm.get("exits", {})
        rm_ex_n.append(ex.get("north", -1))
        rm_ex_e.append(ex.get("east", -1))
        rm_ex_s.append(ex.get("south", -1))
        rm_ex_w.append(ex.get("west", -1))

        grid_rows = rm["grid"]
        if len(grid_rows) != 10 or any(len(r) != 16 for r in grid_rows):
            raise ValueError(f"$.scene.topdown.rooms[{ri}].grid: expected 10 rows of 16 chars")
        for row in grid_rows:
            for ch in row:
                if ch not in TILE_CHARS:
                    raise ValueError(f"$.scene.topdown.rooms[{ri}].grid: unknown tile {ch!r}")
                grids.append(TILE_CHARS[ch])

        rm_en_base.append(len(en_x))
        spawns = rm.get("enemies", [])
        rm_en_cnt.append(len(spawns))
        for sp in spawns:
            if sp["kind"] not in names:
                raise ValueError(f"$.scene.topdown.rooms[{ri}].enemies: unknown kind {sp['kind']!r}")
            kind = names.index(sp["kind"])
            en_x.append(sp["x"])
            en_y.append(sp["y"])
            en_kind.append(kind)
            en_hp.append(sp.get("hp", kind_words[kind * entity_kinds.KIND_WORDS + 1]))

    if not en_x:
        en_x, en_y, en_kind, en_hp = [0], [0], [0], [1]

    yield f"#define TD_TOTAL_ENEMIES {len(en_x)}"
    for name, vals in (
        ("td_rm_theme", rm_theme),
        ("td_rm_chest", rm_chest),
        ("td_rm_en_base", rm_en_base),
        ("td_rm_en_cnt", rm_en_cnt),
        ("td_sp_x", en_x),
        ("td_sp_y", en_y),
        ("td_sp_kind", en_kind),
        ("td_sp_hp", en_hp),
    ):
        body = ", ".join(str(v) for v in vals)
        yield f"static const u16 {name}[{len(vals)}] = {{{body}}};"
    for name, vals in (
        ("td_ex_n", rm_ex_n),
        ("td_ex_e", rm_ex_e),
        ("td_ex_s", rm_ex_s),
        ("td_ex_w", rm_ex_w),
    ):
        body = ", ".join(str(v) for v in vals)
        yield f"static const s16 {name}[{len(vals)}] = {{{body}}};"
    gbody = ", ".join(str(v) for v in grids)
    yield f"static const u8 td_grids[{len(grids)}] = {{{gbody}}};"
    # Pre-compiled 32x20 BG1 tilemap words (640 u16 per room) so room transitions are pure zero-CPU VBlank DMA!
    tmap = []
    for ri, rm in enumerate(rooms):
        th = rm_theme[ri]
        row_grids = grids[ri * 160 : (ri + 1) * 160]
        buf = [0] * 640
        for r in range(10):
            rt = r * 64
            rb = rt + 32
            for c in range(16):
                mt = row_grids[r * 16 + c]
                if mt == 0 and th == 2:
                    mt = 11
                base = (mt << 2) | 0x0800
                buf[rt + c * 2] = base
                buf[rt + c * 2 + 1] = base + 1
                buf[rb + c * 2] = base + 2
                buf[rb + c * 2 + 1] = base + 3
        tmap.extend(buf)
    tbody = ", ".join(str(v) for v in tmap)
    yield f"static const u16 td_room_maps[{len(tmap)}] = {{{tbody}}};"
