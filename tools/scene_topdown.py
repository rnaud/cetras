"""Top-down Zelda-style action-adventure compiler for CETRAS scene projects."""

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

ENEMY_KINDS = {
    "slime": 0,
    "knight": 1,
    "archer": 2,
    "boss": 3,
}


def has_topdown(game):
    return bool(game.get("scene", {}).get("topdown"))


def describe(game):
    spec = game.get("scene", {}).get("topdown")
    if not spec:
        return None
    rooms = spec["rooms"]
    return dict(
        version=1,
        stage_label=spec.get("stage_label", "ROOM"),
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
    if game["scene"].get("saves"):
        yield "#define HAS_SCENE_SAVES 1"
    if game["scene"].get("hud_frame"):
        yield "#define HAS_HUD_FRAME 1"

    rm_theme = []
    rm_chest = []
    rm_ex_n, rm_ex_e, rm_ex_s, rm_ex_w = [], [], [], []
    rm_en_base, rm_en_cnt = [], []
    grids = []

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
            kind = ENEMY_KINDS[sp["kind"]]
            en_x.append(sp["x"])
            en_y.append(sp["y"])
            en_kind.append(kind)
            default_hp = 14 if kind == 3 else (3 if kind == 1 else 2)
            en_hp.append(sp.get("hp", default_hp))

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
