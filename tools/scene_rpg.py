"""Compile scene.rpg world rooms, NPCs, chests, encounters, enemy bestiary, and C declarations."""

from art import PANEL_CHARS
import rpg_text


def _c_str(text):
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"') + '"'


def has_rpg(game):
    return isinstance(game.get("scene"), dict) and "rpg" in game["scene"]


# Tile legend for 16x10 overworld room grids:
#   '.' = 0 star_grass (walkable)
#   '#' = 1 temple_wall (solid)
#   '~' = 2 astral_water (solid)
#   'F' = 3 heal_fountain (solid interactable -> full HP/MP heal!)
#   ',' = 4 cobble_plaza (walkable)
#   'C' = 5 chest_closed (solid interactable -> loot + becomes tile 8!)
#   '=' = 6 crystal_bridge (walkable)
#   'P' = 7 sanctum_portal (walkable glowing arch)
TILE_CHAR = {".": 0, "#": 1, "~": 2, "F": 3, ",": 4, "C": 5, "=": 6, "P": 7}
TILE_PAL = [1, 2, 1, 3, 2, 4, 3, 4, 4]


def compile_room_tilemap(grid):
    """Expand a 16x10 metatile grid into 32x20 (640) BG1 tilemap u16 words (rows 4..23 of screen)."""
    words = []
    for row in grid:
        top_row = []
        bot_row = []
        for ch in row[:16].ljust(16, "."):
            mt = TILE_CHAR.get(ch, 0)
            pal = TILE_PAL[mt]
            base = 1 + mt * 4
            attr = pal << 10
            top_row.append(attr | base)
            top_row.append(attr | (base + 1))
            bot_row.append(attr | (base + 2))
            bot_row.append(attr | (base + 3))
        words.extend(top_row)
        words.extend(bot_row)
    return words


def _hud_word(c, pal=0):
    attr = 0x2000 | (pal << 10)
    if c in PANEL_CHARS:
        return attr | (91 + PANEL_CHARS.index(c))
    if c == "-":
        return attr | 17
    if c == ".":
        return attr | 44
    return attr | 127


def compile_rpg_assets(game, hud_colors16, root):
    """Compile Overworld 4bpp tileset, Illustrated Battle Backdrop, and OAM sprite sheet."""
    import numpy as np
    import rpg_art

    art = game.get("art", {})
    rpg = game["scene"]["rpg"]
    rooms = rpg["rooms"]

    from indexed_art import kit_input, load

    ts_route, ts_p = kit_input(root, art, "rpg_tiles")
    from indexed_art import backdrop_input
    bg_p = backdrop_input(root, art.get("rpg_battle_bg"))[1]  # .pixels.json exactly, else the PNG
    ow_route, ow_p = kit_input(root, art, "rpg_overworld")
    bt_route, bt_p = kit_input(root, art, "rpg_battle_sprites")

    if ts_route == "exact":
        ow_chr, ow_pals, _ = rpg_art.pack_rpg_tiles(load(ts_p, rpg_art.TILES))
    else:
        ow_chr, ow_pals, _ = rpg_art.build_rpg_overworld_tiles(ts_p)
    bt_chr, bt_map, bt_pals = rpg_art.build_rpg_battle_bg(bg_p)
    # Backdrops past the first (encounters' battle_bg): loaded when a fight needs one.
    names, _ = rpg_text.backdrops(game)
    extra = {}
    if len(names) > 1:
        extra["rbgpal0"] = np.asarray(bt_pals, dtype="<u2").tobytes()
    for k, name in enumerate(names[1:], 1):
        route, path = backdrop_input(root, name)
        if route is None:
            raise FileNotFoundError(f"battle_bg names {name!r}, but neither {name}.pixels.json nor "
                                    f"{name}.png is in {root}")
        chr_k, map_k, pals_k = rpg_art.build_rpg_battle_bg(path)
        extra[f"rbg{k}"] = chr_k
        extra[f"rbgmap{k}"] = map_k
        extra[f"rbgpal{k}"] = np.asarray(pals_k, dtype="<u2").tobytes()
    if "exact" in (ow_route, bt_route):
        if "png" in (ow_route, bt_route):
            raise ValueError("$.art: rpg_overworld and rpg_battle_sprites share palettes; "
                             "give both as .pixels.json or both as .png")
        obj_sheet, obj_pals = rpg_art.pack_rpg_sprites(rpg_art.merge_sprites(
            load(ow_p, rpg_art.OVERWORLD) if ow_p else None, load(bt_p, rpg_art.BATTLE) if bt_p else None))
    else:
        obj_sheet, obj_pals = rpg_art.build_rpg_sprites(ow_p, bt_p)

    # Assemble 128-word BG CGRAM:
    #   0..15:   BG3 HUD (celestial_grimoire)
    #   16..79:  BG1 Overworld (Pal 1..4)
    #   80..127: BG2 Battle Arena (Pal 5..7)
    bg_cgram = list(hud_colors16) + list(ow_pals) + list(bt_pals)

    # Initial BG1 tilemap = Room 0 centered at rows 4..23 (1280 bytes at row offset 4)
    r0_words = compile_room_tilemap(rooms[0]["grid"])
    smap = [0] * (32 * 32)
    smap[4 * 32 : 24 * 32] = r0_words
    smap_bytes = np.asarray(smap, dtype="<u2").tobytes()

    blobs = {
        "street": ow_chr,
        "streetmap": smap_bytes + smap_bytes,
        "sky": bt_chr,
        "skymap": bt_map + bt_map,
    }
    blobs.update(extra)
    stage_lbl = rpg.get("stage_label", "ZONE")
    n_rm = len(rooms)
    lvlhud = []
    for idx, rm in enumerate(rooms, 1):
        lvlhud.extend(_hud_word(c, 1) for c in rm["name"].ljust(11)[:11])
        lvlhud.extend(_hud_word(c, 0) for c in f"{stage_lbl} {idx}-{n_rm}".ljust(11)[:11])
    blobs["lvlhud"] = np.asarray(lvlhud, dtype="<u2").tobytes()

    dlgs = [rm["dialogue"] for rm in rooms]
    lvldlg = [_hud_word(c, 0) for txt in dlgs for c in txt.center(28)[:28]]
    blobs["lvldlg"] = np.asarray(lvldlg, dtype="<u2").tobytes()
    return blobs, bg_cgram, obj_sheet, obj_pals


def declarations(game):
    """Emit C constants, room tilemaps, collision grids, NPCs, chests, and bestiary tables."""
    if not has_rpg(game):
        return
    rpg = game["scene"]["rpg"]
    rooms = rpg["rooms"]
    enemies = rpg["enemies"]

    yield "#define HAS_SCENE_RPG 1"
    yield "#define HAS_ARCADE_SFX 1"
    if game["scene"].get("saves"):
        yield "#define HAS_SCENE_SAVES 1"
    yield f"#define RPG_ROOMS {len(rooms)}"
    yield f"#define RPG_ENEMY_TYPES {len(enemies)}"
    yield f"#define RPG_START_ROOM {rpg.get('start_room', 0)}"
    yield f"#define RPG_START_X {rpg.get('start_x', 64)}"
    yield f"#define RPG_START_Y {rpg.get('start_y', 112)}"
    yield f'#define RPG_CLEAR_LABEL {_c_str(rpg.get("clear_label", "LOOM RESTORED"))}'
    yield f'#define RPG_CLEAR_TITLE {_c_str(rpg.get("clear_title", "ASTRAL DAWN"))}'
    yield f'#define RPG_CLEAR_SUBTITLE {_c_str(rpg.get("clear_subtitle", "ECLIPSE ENDED"))}'
    yield f'#define RPG_CLEAR_BANNER {_c_str(rpg.get("clear_banner", "TAPESTRY REWOVEN"))}'
    yield f'#define RPG_CLEAR_PERFECT {_c_str(rpg.get("clear_perfect", "MASTER WEAVER"))}'
    yield f'#define RPG_CLEAR_GOOD {_c_str(rpg.get("clear_good", "STARLIGHT SAVED"))}'

    # Party, arts, item label, level thresholds and messages (tools/rpg_text.py).
    cfg = rpg_text.settings(rpg)
    for i, hero in enumerate(cfg["party"], 1):
        yield f"#define RPG_HERO{i}_NAME {_c_str(hero['name'])}"
        yield f"#define RPG_HERO{i}_HP {hero['hp']}"
        yield f"#define RPG_HERO{i}_MP {hero['mp']}"
        yield f"#define RPG_HERO{i}_ATK {hero['atk']}"
        # Battle status rows: a cursor or space, then the name in 5 columns.
        yield f"#define RPG_HERO{i}_SEL {_c_str('>' + hero['name'].ljust(5))}"
        yield f"#define RPG_HERO{i}_ROW {_c_str(' ' + hero['name'].ljust(5))}"
        for j in (1, 2):
            art = cfg["arts"][i - 1][j - 1]
            yield f"#define RPG_ART{i}{j} {_c_str(art['name'] + ' ' + str(art['cost']))}"
    yield f"#define RPG_ITEM_LABEL {_c_str(cfg['item_label'].ljust(5) + ' ')}"
    yield "static const u8 rpg_lv_xp[3] = {" + ", ".join(map(str, cfg["level_xp"])) + "};"
    lines = cfg["npc_lines"]
    for i, rm in enumerate(rooms):
        msg = rm.get("npc", {}).get("msg", 0)
        if msg >= len(lines):
            raise ValueError(f"$.scene.rpg.rooms[{i}].npc.msg: {msg} names no line; "
                             f"scene.rpg.npc_lines has {len(lines)}")
    yield (f"static const char *const rpg_npc_lines[{len(lines)}] = "
           "{" + ", ".join(_c_str(t) for t in lines) + "};")
    for key, value in cfg["text"].items():
        yield f"#define RPG_T_{key.upper()} {_c_str(value)}"
    if cfg["text"]["opening"]:
        yield "#define RPG_OPENING 1"

    # Level-up gains and each art's rule, indexed hero * 2 + slot (tools/rpg_text.py).
    party = cfg["party"]
    for field in ("atk", "hp_per_level", "mp_per_level", "atk_per_level"):
        yield f"static const u8 rpg_party_{field}[2] = {{{party[0][field]}, {party[1][field]}}};"
    arts = [a for row in cfg["arts"] for a in row]
    for field, conv in (("cost", int), ("power", int), ("per_level", int), ("weak", int),
                        ("effect", rpg_text.ART_EFFECTS.index)):
        yield f"static const u8 rpg_art_{field}[4] = {{{', '.join(str(conv(a[field])) for a in arts)}}};"
    logs = [f"RPG_T_{key.upper()}" for row in rpg_text.ART_TEXT for key in row]
    yield f"static const char *const rpg_art_log[4] = {{{', '.join(logs)}}};"

    # Battle backdrops: 0 is art.rpg_battle_bg (loaded at boot); the kit loads
    # the others while a fight fades in (rpg_enc_bg: backdrop per encounter slot).
    names, enc_bg = rpg_text.backdrops(game)
    yield f"#define RPG_BACKDROPS {len(names)}"
    if len(names) > 1:
        chrs = ["ct_sky"] + [f"ct_rbg{k}" for k in range(1, len(names))]
        sizes = ["SKY_SIZE"] + [f"RBG{k}_SIZE" for k in range(1, len(names))]
        maps = ["ct_skymap"] + [f"ct_rbgmap{k}" for k in range(1, len(names))]
        pals = [f"ct_rbgpal{k}" for k in range(len(names))]
        yield f"static u8 *const rpg_bg_chr[RPG_BACKDROPS] = {{{', '.join(chrs)}}};"
        yield f"static const u16 rpg_bg_size[RPG_BACKDROPS] = {{{', '.join(sizes)}}};"
        yield f"static u8 *const rpg_bg_map[RPG_BACKDROPS] = {{{', '.join(maps)}}};"
        yield f"static u8 *const rpg_bg_pal[RPG_BACKDROPS] = {{{', '.join(pals)}}};"
        yield f"static const u8 rpg_enc_bg[{len(enc_bg)}] = {{{', '.join(map(str, enc_bg))}}};"

    # Room BG1 tilemaps (640 words per room) + 160-byte tile type grids + exits (N, S, W, E)
    room_maps = []
    room_grids = []
    exits = []
    npc_data = []    # (has_npc, x, y, msg_id)
    chest_data = []  # (has_chest, tx, ty, reward_kind)
    enc_data = []    # 2 roaming encounters per room: (kind, x, y) -> kind=255 means none

    for rm in rooms:
        room_maps.extend(compile_room_tilemap(rm["grid"]))
        for row in rm["grid"]:
            for ch in row[:16].ljust(16, "."):
                room_grids.append(TILE_CHAR.get(ch, 0))
        ex = rm.get("exits", {})
        exits.extend([ex.get("n", 255), ex.get("s", 255), ex.get("w", 255), ex.get("e", 255)])
        npc = rm.get("npc")
        if npc:
            npc_data.extend([1, npc["x"], npc["y"], npc.get("msg", 0)])
        else:
            npc_data.extend([0, 0, 0, 0])
        ch = rm.get("chest")
        if ch:
            chest_data.extend([1, ch["tx"], ch["ty"], ch.get("reward", 0)])
        else:
            chest_data.extend([0, 0, 0, 0])
        encs = rm.get("encounters", [])
        for ei in range(2):
            if ei < len(encs):
                enc_data.extend([encs[ei]["enemy"], encs[ei]["x"], encs[ei]["y"]])
            else:
                enc_data.extend([255, 0, 0])

    yield f"static const u16 rpg_room_maps[{len(room_maps)}] = {{{', '.join(map(str, room_maps))}}};"
    yield f"static const u8 rpg_room_grids[{len(room_grids)}] = {{{', '.join(map(str, room_grids))}}};"
    yield f"static const u8 rpg_exits[{len(exits)}] = {{{', '.join(map(str, exits))}}};"
    yield f"static const u8 rpg_npcs[{len(npc_data)}] = {{{', '.join(map(str, npc_data))}}};"
    yield f"static const u8 rpg_chests[{len(chest_data)}] = {{{', '.join(map(str, chest_data))}}};"
    yield f"static const u8 rpg_encs[{len(enc_data)}] = {{{', '.join(map(str, enc_data))}}};"

    # Enemy bestiary tables: hp, atk, def, xp, weak_magic, is_boss, ow_tile, bt_tile, pal
    e_hp, e_atk, e_def, e_xp, e_weak, e_boss, e_owt, e_btt, e_pal = [], [], [], [], [], [], [], [], []
    e_names = []
    for e in enemies:
        e_hp.append(e["hp"])
        e_atk.append(e["atk"])
        e_def.append(e["def"])
        e_xp.append(e["xp"])
        e_weak.append(1 if e.get("weak_magic") else 0)
        e_boss.append(1 if e.get("boss") else 0)
        e_owt.append(rpg_text.OW_TILES.get(e.get("ow_tile"), e.get("ow_tile", 10)))
        e_btt.append(rpg_text.BT_TILES.get(e.get("bt_tile"), e.get("bt_tile", 64)))
        e_pal.append(rpg_text.SPRITE_PALS.get(e.get("pal"), e.get("pal", 4)))
        e_names.append(_c_str(e["name"][:14]))

    yield f"static const u8 rpg_e_hp[{len(enemies)}] = {{{', '.join(map(str, e_hp))}}};"
    yield f"static const u8 rpg_e_atk[{len(enemies)}] = {{{', '.join(map(str, e_atk))}}};"
    yield f"static const u8 rpg_e_def[{len(enemies)}] = {{{', '.join(map(str, e_def))}}};"
    yield f"static const u8 rpg_e_xp[{len(enemies)}] = {{{', '.join(map(str, e_xp))}}};"
    yield f"static const u8 rpg_e_weak[{len(enemies)}] = {{{', '.join(map(str, e_weak))}}};"
    yield f"static const u8 rpg_e_boss[{len(enemies)}] = {{{', '.join(map(str, e_boss))}}};"
    yield f"static const u16 rpg_e_owt[{len(enemies)}] = {{{', '.join(map(str, e_owt))}}};"
    yield f"static const u16 rpg_e_btt[{len(enemies)}] = {{{', '.join(map(str, e_btt))}}};"
    yield f"static const u8 rpg_e_pal[{len(enemies)}] = {{{', '.join(map(str, e_pal))}}};"
    yield f"static const char *const rpg_e_name[{len(enemies)}] = {{{', '.join(e_names)}}};"
