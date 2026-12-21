"""Compile scene.kart Mode 7 tracks, splines, perspective LUTs, and declarations."""

import math
from kart_art import compile_track


def _c_str(text):
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"') + '"'


def has_kart(game):
    return isinstance(game.get("scene"), dict) and "kart" in game["scene"]


def compile_kart_assets(game, hud_colors16, root=None):
    """Compile all Mode 7 tracks, horizon sky, and theme palettes for art.py."""
    from kart_art import build_horizon_sky, build_m7_tileset, build_theme_cgram
    import numpy as np

    k = game["scene"]["kart"]
    tracks = k["tracks"]
    blobs = {}
    blobs["m7chr"] = build_m7_tileset()
    from indexed_art import backdrop_input
    # NAME.pixels.json is packed exactly; NAME.png goes through the high-colour step.
    horizon_path = backdrop_input(root, game.get("art", {}).get("horizon"))[1]
    sky_bytes, skymap_bytes, nb3_sky_pals = build_horizon_sky(horizon_path)
    blobs["sky"] = sky_bytes
    blobs["skymap"] = skymap_bytes

    lvlpal = []
    per_track_sky = any("horizon" in trk for trk in tracks) and root is not None
    for idx, trk in enumerate(tracks):
        ct = compile_track(trk)
        blobs[f"m7map{idx}"] = ct["m7map"]
        blobs[f"ksurf{idx}"] = ct["surf"]
        trk_sky_pals = nb3_sky_pals
        if per_track_sky:
            h_name = trk.get("horizon") or game.get("art", {}).get("horizon")
            hp = backdrop_input(root, h_name)[1]
            if hp is not None:
                ts_bytes, ts_map, ts_pals = build_horizon_sky(hp)
                blobs[f"ksky{idx}"] = ts_bytes.ljust(4096, b"\0")[:4096]
                blobs[f"kskymap{idx}"] = ts_map
                # Native authentic NB3 colors for this track's dedicated horizon!
                trk_sky_pals = {trk["theme"]: ts_pals["meadow"]}
                if idx == 0:
                    blobs["sky"] = blobs["ksky0"]
                    blobs["skymap"] = blobs["kskymap0"]
                    nb3_sky_pals = trk_sky_pals
            else:
                blobs[f"ksky{idx}"] = blobs["sky"].ljust(4096, b"\0")[:4096]
                blobs[f"kskymap{idx}"] = blobs["skymap"]
        lvlpal.extend(build_theme_cgram(trk["theme"], hud_colors16, trk_sky_pals))
    blobs["lvlpal"] = np.asarray(lvlpal, dtype="<u2").tobytes()

    # TRUE PER-SCANLINE (144-line!) 128-angle ROM Mode 7 HDMA tables (ZERO sawtooth shearing, ZERO runtime CPU!):
    #   Format per angle (padded to exact 320 bytes = (idx << 8) + (idx << 6)):
    #     [80, 0, 0] + [0x80|72, 72x(lo,hi)] + [0x80|72, 72x(lo,hi)] + [0] = 294 bytes -> padded to 320 bytes.
    #   Split into two 64-angle blobs per matrix family (20,480 bytes each, comfortably inside 32 KiB LoROM banks!):
    #     m7hs0/m7hs1: S(dy)*cos(a) -> M7A = hs[a], M7C = hs[(a - 32) & 127] = S(dy)*sin(a)
    #     m7hf0/m7hf1: F(dy)*sin(a) -> M7B = hf[a], M7D = hf[(a - 32) & 127] = -F(dy)*cos(a)
    def build_half(a_start):
        hs = bytearray()
        hf = bytearray()
        for a in range(a_start, a_start + 64):
            th = a * 2.0 * math.pi / 128.0
            cs = math.cos(th)
            sn = math.sin(th)
            ts = bytearray([80, 0, 0])
            tf = bytearray([80, 0, 0])
            for block_y in (80, 152):
                ts.append(0x80 | 72)
                tf.append(0x80 | 72)
                for y in range(block_y, block_y + 72):
                    dy = y - 64
                    sv = int(round(256.0 * 40.0 / dy * cs))
                    fv = int(round(256.0 * 5120.0 / (dy * dy) * sn))
                    sv = max(-32767, min(32767, sv)) & 0xFFFF
                    fv = max(-32767, min(32767, fv)) & 0xFFFF
                    ts.extend((sv & 0xFF, sv >> 8))
                    tf.extend((fv & 0xFF, fv >> 8))
            ts.append(0)
            tf.append(0)
            hs.extend(ts.ljust(320, b"\0"))
            hf.extend(tf.ljust(320, b"\0"))
        return bytes(hs), bytes(hf)

    blobs["m7hs0"], blobs["m7hf0"] = build_half(0)
    blobs["m7hs1"], blobs["m7hf1"] = build_half(64)
    return blobs, nb3_sky_pals


def declarations(game):
    """Emit C constants, Mode 7 perspective LUTs, track splines, and ROM asset externs."""
    if not has_kart(game):
        return
    k = game["scene"]["kart"]
    tracks = k["tracks"]
    yield "#define HAS_SCENE_KART 1"
    yield "#define HAS_ARCADE_SFX 1"
    if game["scene"].get("saves"):
        yield "#define HAS_SCENE_SAVES 1"
    yield f"#define KART_TRACKS {len(tracks)}"
    yield f'#define KART_STAGE_LABEL {_c_str(k.get("stage_label", "CUP"))}'
    yield f'#define KART_CLEAR_LABEL {_c_str(k.get("clear_label", "GRAND PRIX"))}'
    yield f'#define KART_CLEAR_TITLE {_c_str(k.get("clear_title", "CUP CHAMPION"))}'
    yield f'#define KART_CLEAR_SUBTITLE {_c_str(k.get("clear_subtitle", "1ST PLACE"))}'
    yield f'#define KART_CLEAR_BANNER {_c_str(k.get("clear_banner", "GRAND PRIX WON"))}'
    yield f'#define KART_CLEAR_PERFECT {_c_str(k.get("clear_perfect", "APEX LEGEND"))}'
    yield f'#define KART_CLEAR_GOOD {_c_str(k.get("clear_good", "PODIUM FINISH"))}'
    # A clear layout that keeps rows 12..24 free (scene.menu.clear "minimal" or
    # "full") shows the last frame of the track there instead of the backdrop.
    clear = game["scene"].get("menu", {}).get("clear", {})
    if clear.get("layout") in ("minimal", "full"):
        yield "#define KART_CLEAR_TRACK 1"
        bar = clear.get("start_bar", clear["layout"] == "full")
        yield f"#define KART_CLEAR_TRACK_BAR {int(bool(bar))}"

    # Mode 7 ROM assets are already declared as extern u8 ct_*[] by native.py
    map_ptrs = ", ".join(f"ct_m7map{i}" for i in range(len(tracks)))
    surf_ptrs = ", ".join(f"ct_ksurf{i}" for i in range(len(tracks)))
    yield f"static u8 *const kt_m7maps[KART_TRACKS] = {{{map_ptrs}}};"
    yield f"static u8 *const kt_surfs[KART_TRACKS] = {{{surf_ptrs}}};"
    # The kit always reads the sky tables. Without per-track horizons every
    # track shares the scene's sky (KART_SKY_PER_TRACK 0).
    per_track = any("horizon" in trk for trk in tracks)
    if per_track:
        sky_ptrs = ", ".join(f"ct_ksky{i}" for i in range(len(tracks)))
        smap_ptrs = ", ".join(f"ct_kskymap{i}" for i in range(len(tracks)))
        yield "#define HAS_KART_PER_TRACK_SKY 1"
    else:
        sky_ptrs = ", ".join("ct_sky" for _ in tracks)
        smap_ptrs = ", ".join("ct_skymap" for _ in tracks)
    yield f"#define KART_SKY_PER_TRACK {int(per_track)}"
    yield f"static u8 *const kt_skys[KART_TRACKS] = {{{sky_ptrs}}};"
    yield f"static u8 *const kt_skymaps[KART_TRACKS] = {{{smap_ptrs}}};"

    # 256-entry signed sin/cos tables scaled [-128..128] (128 == 1.0)
    # Angle 0 = North (0, -1); 64 = East (+1, 0); 128 = South (0, +1); 192 = West (-1, 0)
    sin_tbl = [max(-128, min(128, int(round(128.0 * math.sin(i * 2.0 * math.pi / 256.0))))) for i in range(256)]
    cos_tbl = [max(-128, min(128, int(round(128.0 * math.cos(i * 2.0 * math.pi / 256.0))))) for i in range(256)]
    yield f"static const s16 kt_sin[256] = {{{', '.join(map(str, sin_tbl))}}};"
    yield f"static const s16 kt_cos[256] = {{{', '.join(map(str, cos_tbl))}}};"

    # Zero-division 3D sprite projection LUTs for forward depth fwd in 0..280 world px
    dy_lut = [0] * 281
    sx_lut = [0] * 281
    for z in range(24, 281):
        dy_lut[z] = min(200, int(round(5120.0 / z)))
        sx_lut[z] = min(1023, int(round(16384.0 / z)))
    yield f"static const u8 kt_dy_lut[281] = {{{', '.join(map(str, dy_lut))}}};"
    yield f"static const u16 kt_sx_lut[281] = {{{', '.join(map(str, sx_lut))}}};"

    # Track metadata, waypoints, items, and scenic props
    laps = []
    rivals = []
    riv_spd = []
    start_ang = []
    wp_counts = []
    wp_x = []
    wp_y = []
    item_counts = []
    item_x = []
    item_y = []
    prop_x = []
    prop_y = []

    for trk in tracks:
        ct = compile_track(trk)
        laps.append(trk["laps"])
        rivals.append(trk.get("rivals", 3))
        riv_spd.append(trk.get("rival_speed", 34))
        start_ang.append(ct["start_ang"])
        wps = trk["waypoints"]
        wp_counts.append(len(wps))
        for i in range(16):
            p = wps[i % len(wps)]
            wp_x.append(p[0])
            wp_y.append(p[1])
        items = ct["items"]
        item_counts.append(len(items))
        for i in range(6):
            p = items[i] if i < len(items) else (0, 0)
            item_x.append(p[0])
            item_y.append(p[1])
        props = ct["props"]
        for i in range(8):
            p = props[i] if i < len(props) else (0, 0)
            prop_x.append(p[0])
            prop_y.append(p[1])

    yield f"static const u8 kt_trk_laps[KART_TRACKS] = {{{', '.join(map(str, laps))}}};"
    yield f"static const u8 kt_trk_rivals[KART_TRACKS] = {{{', '.join(map(str, rivals))}}};"
    yield f"static const u8 kt_trk_rspd[KART_TRACKS] = {{{', '.join(map(str, riv_spd))}}};"
    yield f"static const u8 kt_trk_ang[KART_TRACKS] = {{{', '.join(map(str, start_ang))}}};"
    yield f"static const u8 kt_trk_wpc[KART_TRACKS] = {{{', '.join(map(str, wp_counts))}}};"
    yield f"static const u16 kt_wp_x[KART_TRACKS * 16] = {{{', '.join(map(str, wp_x))}}};"
    yield f"static const u16 kt_wp_y[KART_TRACKS * 16] = {{{', '.join(map(str, wp_y))}}};"
    yield f"static const u8 kt_trk_itc[KART_TRACKS] = {{{', '.join(map(str, item_counts))}}};"
    yield f"static const u16 kt_it_x[KART_TRACKS * 6] = {{{', '.join(map(str, item_x))}}};"
    yield f"static const u16 kt_it_y[KART_TRACKS * 6] = {{{', '.join(map(str, item_y))}}};"
    yield f"static const u16 kt_pr_x[KART_TRACKS * 8] = {{{', '.join(map(str, prop_x))}}};"
    yield f"static const u16 kt_pr_y[KART_TRACKS * 8] = {{{', '.join(map(str, prop_y))}}};"
