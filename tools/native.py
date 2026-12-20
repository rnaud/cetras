import hashlib
try:
    import fcntl
except ImportError:
    fcntl = None
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import tempfile
from art import roof_tiles, VRAM, MAP_BYTES, SLOTS
import streampack
from contract import pages, rescue_heights
from score import LANES, declarations
import circuit
import scene
import scene_fx
import corelib
import scene_world
import scene_rungun
import scene_topdown
import scene_kart
import scene_fighter
import scene_platformer
import scene_rpg
import scene_shmup
import project_code
import convoy

ROOT = Path(__file__).resolve().parents[1]
CACHE = Path(os.environ.get("DEV_BUILD", ROOT / ".cache"))
OPEN = Path(os.environ.get("OPENSNES", CACHE / "opensnes/opensnes"))
PV = Path(os.environ.get("PVSNESLIB_HOME", CACHE / "pvsneslib/pvsneslib"))
LUNA = Path(os.environ.get("LUNA_BIN", OPEN / "testing/bin/luna"))


def run(args, cwd=None, timeout=120, allowed=(0,)):
    options = dict(cwd=cwd, capture_output=True, text=True, timeout=timeout)
    if Path(args[0]) == LUNA:
        # All CLI commands sharing this SDK queue here before starting the
        # timeout. Keep the lock in the child if its parent is interrupted.
        CACHE.mkdir(parents=True, exist_ok=True)
        if fcntl is not None:
            with (CACHE / "luna.lock").open("a") as slot:
                fcntl.flock(slot, fcntl.LOCK_EX)
                result = subprocess.run(args, pass_fds=(slot.fileno(),), **options)
        else:
            result = subprocess.run(args, **options)
    else:
        result = subprocess.run(args, **options)
    if result.returncode not in allowed:
        raise ValueError(
            f"{args[0]} failed\n" + (result.stdout + result.stderr)[-4000:]
        )
    return result.stdout


def rom_banks(blobs):
    if "resident_rows" in blobs or "m7hs0" in blobs or "rgstr0" in blobs or "fbg0" in blobs or "pmap0" in blobs:
        free, _ = streampack.bank_plan(streampack.asset_items(blobs))
        # Allow three more banks for startup, SDK, game code and linker slack.
        for banks in (8, 16, 32, 64, 128):
            if banks >= len(free) + 3:
                return banks
        raise ValueError("assets and code reservation exceed 4 MiB")
    # Each distinct panel is >16 KiB and needs its own LoROM bank.
    # Reserve banks for code, actor data, maps and the interior.
    panels = len(set(blobs["sources"]))
    return next(
        n for n in (8, 16, 32, 64) if n >= panels + (5 if "morecolumns" in blobs else 4)
    )


def inspect_rom(path):
    data = path.read_bytes()
    if len(data) not in (262144, 524288, 1048576, 2097152, 4194304):
        raise ValueError(
            "expected a 256, 512, 1024, 2048 or 4096 KiB LoROM without copier header"
        )
    h = data[0x7FC0:0x8000]
    complement, checksum = struct.unpack_from("<HH", h, 28)
    if checksum != sum(data) & 65535 or checksum ^ complement != 65535:
        raise ValueError("invalid ROM checksum")
    nmi, reset = struct.unpack_from("<H", h, 42)[0], struct.unpack_from("<H", h, 60)[0]
    if (
        min(nmi, reset) < 0x8000
        or h[21] not in (32, 48)
        or h[22:26] not in (bytes([0, len(data).bit_length() - 11, 0, 1]),
                            bytes([2, len(data).bit_length() - 11, 3, 1]))
    ):
        raise ValueError(f"invalid native vectors or LoROM configuration {h.hex()}")
    return dict(
        bytes=len(data),
        title=h[:21].decode("ascii").strip(),
        checksum=hex(checksum),
        reset=hex(reset),
        nmi=hex(nmi),
        sha256=hashlib.sha256(data).hexdigest(),
    )


def asset_layout(data, symbols, blobs, pv):
    """Match both SDK symbol formats and check DMA sources in the linked LoROM."""
    positions = {
        name: (int(bank, 16), int(address, 16))
        for bank, address, name in re.findall(
            r"^(?:00)?([\da-f]{2}):?([\da-f]{4}) ct_(\w+)$", symbols, re.I | re.M
        )
    }
    layout = {}
    for key, blob in streampack.asset_items(blobs):
        if pv and key in ("tone", *LANES, "sfxboom", "sfxzap", "sfxclang", "sfxroar") and key not in positions:
            # PVSnesLib drops unused BRR samples. Its silent scheduler still
            # reads the phrase commands, so those bytes remain mandatory.
            continue
        if key not in positions:
            raise ValueError(f"{key}: missing ROM symbol")
        bank, addr = positions[key]
        remaining = 0x10000 - addr - len(blob)
        if bank in (0x7e, 0x7f) or addr < 0x8000 or remaining < 0:
            raise ValueError(f"{key}: outside one LoROM bank at {bank:02x}:{addr:04x}")
        offset = (bank & 0x7F) * 32768 + addr - 0x8000
        if data[offset : offset + len(blob)] != blob:
            raise ValueError(f"{key}: compiled bytes differ at ROM offset {offset}")
        layout[key] = dict(
            bank=bank, address=addr, bytes=len(blob), bytes_to_boundary=remaining
        )
    return layout


def sequence_table(finale):
    """Three fixed-width rows reuse the mutually exclusive charge table binding."""
    from contract import ARENA_PERIOD
    actions = list(ARENA_PERIOD)
    rows = []
    phases = finale["cycles"]
    for i, phase in enumerate(phases):
        threshold = phases[i+1]["percent"] if i+1 < len(phases) else 0
        row = [finale["hp"] * threshold // 100, len(phase["moves"])]
        for move in phase["moves"]:
            row.extend((actions.index(move["action"]), move["period"]))
        rows.extend(row + [0] * (12 - len(row)))
    return rows


def rescue_index(goals, distance):
    """First sorted goal whose 32-pixel sprite could overlap each page.
    The 12-pixel interaction radius fits in the same window. Include a
    sentinel page for an actor placed exactly at the right boundary.
    """
    return [sum(x < left-15 for x in goals) for left in range(0, distance+1, 256)]


def route_data(game, blobs, stage=None, indexed_rescues=False):
    """Values shared by the single-stage and campaign code generators."""
    puzzle = "circuit" in game or "scene" in game
    offsets = []
    route = pages(game)
    if "sky_travel" in game.get("sections", {}):
        travel = game["sections"]["sky_travel"]
        end = (len(route) - 1) * 32
        offsets = [str((i * travel + end // 2) // max(end, 1)) for i in range(end + 1)]
    platforms = []
    gates = []
    for i, page in enumerate(route):
        ledges = page["platforms"]
        for left, right, y in ledges:
            if not puzzle and left <= game["postcard"] - i * 256 <= right:
                card_y = y
            platforms.extend((left, right, y * 20))
        platforms.extend([256, 256, 0] * (2 - len(ledges)))
        gates.append(
            sum(1 << n for n, x in enumerate(game["rescue"]) if x < (i + 1) * 256)
            if page["exit"] == "rescue"
            else 0
        )
    room = game.get("sections", {}).get("room")
    if room:
        a, b, top = room["ledge"]
        platforms.extend((a, b, top * 20, 256, 256, 0))
    params = dict(game["movement"], distance=game["distance"])
    if not puzzle:
        params.update(
            count=len(game["rescue"]),
            guards=len(game["guards"]),
            postcard=game["postcard"],
            awn_y=card_y,
        )
    params.update(
        last_column=len(route) * 32 - 1,
        page_count=len(route),
        column_bytes=streampack.depth(blobs) * streampack.TILE,
        map_bytes=MAP_BYTES,
        slots=SLOTS,
        notes=len(game["melody"]),
    )
    if game.get("sections", {}).get("upper_rescues"):
        params["climb_label"] = len(route) + (11 if "vehicle" in game else 2)
    notes = [round(2048 * 2 ** ((n - 69) / 12)) if n else 0 for n in game["melody"]]
    tables = [("score", notes), ("platforms", platforms), ("gates", gates)]
    if indexed_rescues:
        tables.append(("first_goal", rescue_index(game["rescue"],game["distance"])))
        params["indexed_rescues"] = 1
    if not puzzle:
        guards = game["guards"]
        if "patrol" in game:
            linked = "convoy" in game["patrol"]
            if linked:
                component = game.get("finale", {}).get("component", {})
                params.update(component_hp=component.get("hp", 0), component_stun=component.get("stun", 0))
                attack = game.get("finale", {}).get("attack")
                params.update(attack_kind={None: 0, "dive": 1, "surge": 2, "charge": 3, "sequence": 4}[attack])
                if attack == "sequence":
                    tables.append(("charge_plan", sequence_table(game["finale"])))
                elif stage is not None or attack == "charge":
                    from contract import COUNTERS
                    pattern = game.get("finale", {}).get("pattern", [])
                    values = [v for p in pattern for v in (
                        p["bell"], p["stall"], p["reverse"], COUNTERS.index(p["counter"]))]
                    tables.append(("charge_plan", values or [0]))
            posts = convoy.actors(game["patrol"]) if linked else game["patrol"]["posts"]
            guards = [p["x"] for p in posts]
            params.update(guards=len(guards), has_patrol=1)
            params["lead_x"] = game["patrol"].get("lead_x", 72)
            params["patrol_cached"] = 3 if "animation" in game["patrol"] else 8
            if "specials" in game["patrol"]:
                gift = game["patrol"]["specials"]["heavy_at"]
                params.update(has_specials=1, patrol_cached=1, heavy_at=gift,
                              heavy_y=rescue_heights(game)[game["rescue"].index(gift)])
                roles = ("soldier", "officer", "thrower")
                tables.append(("patrol_role", [roles.index(p.get("role", "soldier")) for p in posts]))
            if not linked and "sidecar" in game["patrol"]:
                params.update(has_sidecar=1, bike_cue=game["patrol"]["sidecar"]["camera"])
                arrivals = game["patrol"]["sidecar"].get("followups")
                if arrivals:
                    params["bike_more"] = len(arrivals)
                    tables.append(("bike_cues", [r["camera"] for r in arrivals]))
            if "spread" in game["patrol"]:
                gift = game["patrol"]["spread"]["x"]
                params.update(has_spread=1, spread_at=gift,
                              spread_y=rescue_heights(game)[game["rescue"].index(gift)])
            focus = game["patrol"].get("lookahead")
            if focus:
                span = (params["lead_x"] - focus["lead_x"]) * 4
                params.update(focus_in=focus["start"] - span, focus_start=focus["start"],
                              focus_end=focus["end"], focus_out=focus["end"] + span,
                              focus_lead=focus["lead_x"])
            if "ride" in game["patrol"]:
                params["ride_cue"] = game["patrol"]["ride"]["at"]
            clocks = convoy.countdowns(game, stage or {})
            paths = convoy.routing(posts, clocks)
            if linked:
                convoy.tables(game, posts, params, tables, paths)
                if stage is not None and ("fronts" in stage or "signals" in blobs):
                    import fronts
                    params["front_count"] = len(stage.get("fronts", []))
                    tables.extend(fronts.tables(stage))
            elif "barriers" in game["patrol"]:
                walls = [w["x"] for w in game["patrol"]["barriers"]["posts"]]
                params.update(has_walls=1, wall_count=len(walls), wall_swap=walls[0] - 384)
                tables.append(("wall_posts", walls))
                partners = [p["x"] for p in posts if p["idle"] == "argue"]
                if partners:
                    params["debate_end"] = max(partners) + 96
            entries = [p.get("entry", p.get("descent", {})) for p in posts]
            ends = paths["patrol_start"]
            if linked or any(e.get("direction") for e in entries):
                params["has_left_entry"] = 1
                tables.append(("post_open", paths["post_open"]))
            tables.extend([
                ("idle_kind", [("watch", "eat", "nap", "smoke", "argue").index(p["idle"])
                               + int(p.get("partner") == -1) for p in posts]),
                ("patrol_floor", [p.get("perch", 191) for p in posts]),
                ("patrol_start", ends),
                ("patrol_cue", paths["patrol_cue"]),
                ("patrol_delay", [e.get("delay", 0) for e in entries]),
            ])
        # An entrant may start to the right of the next authored post.
        bounds = [max(a, b) for a, b in zip(guards, ends)] if "patrol" in game else guards
        starts = [
            next((i for i, x in enumerate(bounds) if x >= page * 256 - 15), len(bounds))
            for page in range(len(route))
        ]
        tables.extend(
            [
                ("goals", game["rescue"]),
                ("goal_y", rescue_heights(game)),
                ("next_post", starts),
                ("posts", guards or [0]),
            ]
        )
    return params, tables, offsets


def emit(d, game, blobs, pv, bundle=None):
    shutil.copyfile(ROOT / "engine/main.c", d / "main.c")
    if "patrol" in game:
        shutil.copyfile(ROOT / "engine/patrol.h", d / "patrol.h")
        if "specials" in game["patrol"]:
            shutil.copyfile(ROOT / "engine/specials.h", d / "specials.h")
            if "barriers" in game["patrol"] or "convoy" in game["patrol"]:
                shutil.copyfile(ROOT / "engine/wall.h", d / "wall.h")
            if any(k in game["patrol"] for k in ("sidecar", "spread", "convoy")):
                shutil.copyfile(ROOT / "engine/road.h", d / "road.h")
    if "vehicle" in game:
        shutil.copyfile(ROOT / "engine/vehicle.h", d / "vehicle.h")
    asm = ['.include "hdr.asm"'] if pv else []
    header = ["#define PV 1"] if pv else []
    uploads = []
    for key, data in streampack.asset_items(bundle.payload if bundle else blobs):
        if len(data) > 32768:
            raise ValueError(f"{key}: exceeds 32 KiB LoROM bank")
        (d / (key + ".bin")).write_bytes(data)
        asm += [
            f'.section "ct_{key}" superfree' if pv else f'ASSET_SECTION "ct_{key}"',
            f"ct_{key}:",
            f'.incbin "{key}.bin"',
            ".ends",
        ]
        kind = "u16" if key.endswith("striprefs") else "u8"
        # OpenSNES selects bank-aware CPU reads through const pointees.
        if not pv and key.endswith(("striprefs", "hoist", "boardable", "wiring", "phrases")):
            kind = "const " + kind
        header.append(f"extern {kind} ct_{key}[];")
        header.append(f"#define {key.upper()}_SIZE {len(data)}")
        if key in VRAM:
            header.append(f"#define {key.upper()}_ADDR {VRAM[key]}")
            uploads.append(f"dmaCopyVram(ct_{key},{VRAM[key]},{len(data)});")
    uploads.append("dmaCopyCGram(ct_colors,0,512);")
    if "score" in game:
        shutil.copyfile(ROOT / "engine/score.h", d / "score.h")
        header.extend(declarations(game["score"]))
    if "scene" in game:
        shutil.copyfile(ROOT / "engine/scene.h", d / "scene.h")
        header.extend(scene.declarations(game))
        if "graphics" in game["scene"]:
            shutil.copyfile(ROOT / "engine/scene_fx.h", d / "scene_fx.h")
            header.extend(scene_fx.declarations(game))
        if scene_shmup.has_shmup(game):
            header.extend(scene_shmup.declarations(game))
        if scene_rungun.has_rungun(game):
            header.extend(scene_rungun.declarations(game))
        elif scene_topdown.has_topdown(game):
            header.extend(scene_topdown.declarations(game))
        elif scene_kart.has_kart(game):
            header.extend(scene_kart.declarations(game))
        elif scene_fighter.has_fighter(game):
            header.extend(scene_fighter.declarations(game))
        elif scene_platformer.has_platformer(game):
            header.extend(scene_platformer.declarations(game))
        elif scene_rpg.has_rpg(game):
            header.extend(scene_rpg.declarations(game))
        elif scene_world.has_world(game):
            shutil.copyfile(ROOT / "engine/scene_world.h", d / "scene_world.h")
            header.extend(scene_world.declarations(game))
    if "circuit" in game:
        shutil.copyfile(ROOT / "engine/circuit.h", d / "circuit.h")
        header.extend(circuit.declarations(game))
    room = game.get("sections", {}).get("room")
    spec = bundle.source["spec"] if bundle else {}
    params, tables, offsets = route_data(game, blobs, spec["stages"][0] if bundle else None,
                                         "rescue_index" in spec)
    banks = bundle.banks if bundle else rom_banks(blobs)
    if offsets:
        header.append("#define SKY_TRAVEL 1")
        header.append("const u16 sky_offsets[]={" + ",".join(offsets) + "};")
    if room:
        a, b, top = room["ledge"]
        header.extend(
            [
                "#define HAS_ROOM 1",
                f"#define DOOR_HOLD {room['hold']}",
                f"#define CARD_X {(a + b) // 2}",
                f"#define CARD_Y {top}",
            ]
        )
    if bundle:
        shutil.copyfile(ROOT / "engine/campaign.h", d / "campaign.h")
        if "convoy" in game.get("patrol", {}):
            shutil.copyfile(ROOT / "engine/progress.h", d / "progress.h")
            header.append("#define HAS_PROGRESS 1")
            if "scorecards" in blobs:
                if pv:
                    raise ValueError("tour modes require OpenSNES")
                shutil.copyfile(ROOT / "engine/tour.h", d / "tour.h")
                if "gpanel" in blobs:
                    import gallery
                    shutil.copyfile(ROOT / "engine/gallery.h", d / "gallery.h")
                    header.extend(gallery.declarations())
                    if bundle.report["gallery"].get("postcards") == "lifetime":
                        header.append("#define LIFETIME_POSTCARDS 1")
                    if "crewpal" in blobs:
                        shutil.copyfile(ROOT / "engine/crew.h", d / "crew.h")
                        for n, entry in enumerate(bundle.report["gallery"]["roster"]["extras"], 2):
                            header.append(f"#define CREW_JUMP{n} {entry['jump']}")
                            header.append(f"#define CREW_BONUS{n} {entry['bonus']}")
            from itertools import accumulate
            totals = accumulate(len(stage["rescue"]) for stage, _ in bundle.stages)
            header.append("const u16 checkpoint_totals[]={" + ",".join(map(str, totals)) + "};")
            if "signals" in blobs:
                shutil.copyfile(ROOT / "engine/fronts.h", d / "fronts.h")
                if "rally" in bundle.source["spec"]:
                    header.append("#define HAS_REGROUP 1")
            if "effects" in bundle.source["spec"]:
                shutil.copyfile(ROOT / "engine/feedback.h", d / "feedback.h")
                header.append("#define HAS_SPARKS 1")
            if "edge_hits" in bundle.source["spec"]:
                header.append("#define HAS_EDGE_RECOIL 1")
            if "traffic_layer" in bundle.source["spec"]:
                if pv:
                    raise ValueError("BG2 traffic requires OpenSNES HDMA")
                header.append("#define HAS_TRAFFIC_LAYER 1")
            if "sprite_writer" in bundle.source["spec"]:
                if pv:
                    raise ValueError("packed sprite writer requires OpenSNES")
                header.append("#define CT_PACKED_OAM 1")
                asm.append((ROOT / "engine/sprites.asm").read_text())
            if "combat_overhaul" in bundle.source["spec"]:
                header.append("#define HAS_COMBAT_OVERHAUL 1")
                header.append("#define HAS_ARCADE_SFX 1")
            if "meter" in bundle.source["spec"] and not pv:
                shutil.copyfile(ROOT / "engine/cadence.h", d / "cadence.h")
                header.append("#define HAS_FRAME_METER 1")
        header.extend(bundle.bindings())
    # Resolve far pointers before the VBlank deadline. Keep pointers inside
    # one linker section, including when the route reuses an earlier page.
    if kit_for(game):
        pass  # kits scroll whole maps; they have no column streaming
    elif "resident_rows" in blobs:
        header.extend(streampack.lookup(blobs))
    else:
        header.append("static u8 *column_data(u16 n) { u16 offset; offset=(n&31)*576;")
        if len(set(blobs["sources"])) > 1:
            header.append("switch(n>>5) {")
            for i, source in enumerate(blobs["sources"]):
                if source:
                    header.append(f"case {i}: return ct_panel{source}+offset;")
            header.append("}")
        header.append("return ct_street+32+offset; }")
    if not kit_for(game):
        header.append("static u8 *column_map(u16 n) {")
        if "morecolumns" in blobs:
            header.append("if(n>=512) return ct_morecolumns+(n-512)*36;")
        header.append("return ct_columns+n*36; }")
    if "hoist" in blobs:
        h = game["sections"]["hoist"]
        header.append("#define HAS_HOIST 1")
        params.update(
            deck_x=h["center"],
            deck_goal=game["rescue"].index(h["rescue"]) + 1,
            deck_label=len(blobs["labels"]) // 24 - 6,
            deck_high=h["high"],
        )
    if "finale" in game:
        shutil.copyfile(ROOT / "engine/finale.h", d / "finale.h")
        f = game["finale"]
        header.append("#define HAS_FINALE 1")
        stages = bundle.stages if bundle else [(game, blobs)]
        if any("component" in stage.get("finale", {}) for stage, _ in stages):
            header.append("#define HAS_COMPONENT 1")
        if any("attack" in stage.get("finale", {}) for stage, _ in stages):
            header.append("#define HAS_ASSAULT 1")
            shutil.copyfile(ROOT / "engine/assault.h", d / "assault.h")
        if any(stage.get("finale", {}).get("attack") == "charge" for stage, _ in stages):
            header.append("#define HAS_CHARGE 1")
            shutil.copyfile(ROOT / "engine/charge.h", d / "charge.h")
        if any(stage.get("finale", {}).get("attack") == "sequence" for stage, _ in stages):
            header.append("#define HAS_SEQUENCE 1")
            shutil.copyfile(ROOT / "engine/sequence.h", d / "sequence.h")
        params.update(
            {"boss_" + k: f[k] for k in ("hp", "bell", "rush", "stall", "reverse")}
        )
        # Precalculate brush motion in pixels for the 65C816.
        rush = [160 - (144 * i // f["rush"]) for i in range(1, f["rush"] + 1)]
        rise = [(4 * i * (36 - i) * 100) // (36 * 36) for i in range(37)]
        for key, vals in (("rush_path", rush), ("drop_height", rise)):
            header.append(f"const s16 {key}[]={{" + ",".join(map(str, vals)) + "};")
    if "vehicle" in game:
        header.append("#define HAS_VEHICLE 1")
        params.update({"car_" + k: v for k, v in game["vehicle"].items()})
    if "animation" in game:
        header.append("#define HAS_MOTION 1")
        if "actions" in game["animation"]:
            header.append("#define HAS_ACTIONS 1")
            if "reach" in game["animation"]["actions"]:
                params["stance_reach"] = game["animation"]["actions"]["reach"]
            if "low" in game["animation"]["actions"]:
                actions = game["animation"]["actions"]
                params["low_start"] = 31 + 26 * (("heavy" in actions) + ("spread" in actions))
            if "heavy" in game["animation"]["actions"]:
                header.append("#define HAS_HEAVY_POSES 1")
        if "cast" in game["animation"]:
            params["cheer_ticks"] = game["animation"]["cast"]["cheer_ticks"]
            roof = [] if "patrol" in game else roof_tiles(blobs)
            # Inline only the occupied 8x8 objects. The frame is already mirrored.
            calls = " ".join(
                f"sprite({38 + i},car+{dx},cy,{tile},2,1);"
                for i, (dx, tile) in enumerate(roof)
            )
            header.append("#define DRAW_ROOF " + calls)
            params["guard_top"] = 38 + len(roof)
        for name in ("idle_ticks", "land_ticks", "win_ticks"):
            params[name] = game["animation"][name]
        if any("expression_ticks" in game["animation"][p] for p in ("p1", "p2")):
            for p in ("p1", "p2"):
                params[p + "_expression"] = game["animation"][p].get(
                    "expression_ticks", params["idle_ticks"]
                )
    if bundle:
        params.update(bundle.constants())
    for key, value in params.items():
        header.append(f"#define {key.upper()} {value}")
    for label, arr in tables:
        header.append("const s16 " + label + "[]={" + ",".join(map(str, arr)) + "};")
    if bundle:
        header.extend(bundle.selectors())
    header.append("static void upload(void) {\n" + "\n".join(uploads) + "\n}")
    (d / "project.h").write_text("\n".join(header) + "\n")
    (d / "gfx.asm").write_text("\n".join(asm) + "\n")
    if pv:
        make = f"""export PVSNESLIB_HOME := {PV}
export ROMNAME := game
export ROMBANKS := {banks}
export ROMSIZE := {banks.bit_length() + 4:02X}
export ROMTITLE := {game["title"]:<21}
include ${{PVSNESLIB_HOME}}/devkitsnes/snes_rules
all: $(OBJS) game.sfc
"""
    else:
        make = f"""OPENSNES := {OPEN}
TARGET := game.sfc
ROM_BANKS := {banks}
ROM_NAME := {game["title"]}
USE_LIB := 1
LIB_MODULES := console dma sprite input background audio{" hdma" if "trafficflash" in blobs or "water" in game.get("scene", {}).get("graphics", {}) or scene_kart.has_kart(game) else ""}
CSRC := main.c
ASMSRC := gfx.asm
include $(OPENSNES)/make/common.mk
"""
    if bundle and "convoy" in game.get("patrol", {}):
        # Both linked patrol backends need FastROM for crowded co-op frames.
        save = ("FASTROM := 1\nCARTRIDGETYPE := 02\nSRAMSIZE := 03\n"
                if pv else "USE_FASTROM := 1\nUSE_SRAM := 1\nSRAM_SIZE := 3\n")
        make = save + make
    elif game.get("scene", {}).get("saves") and not pv:
        make = "USE_FASTROM := 1\nUSE_SRAM := 1\nSRAM_SIZE := 3\n" + make
    (d / "Makefile").write_text(make)
    kit = kit_for(game)
    if kit:
        corelib.use_kit(d, kit)


# Fields of game.json that a kit game carries for the shared scene runtime but
# its kit does not use, so validate can say so. Measured by changing each field
# in the showcase games and rebuilding: none of these changes kit behaviour.
# scene.entities stays listed although its names still feed
# scene.objective.require, which picks the clear-screen label.
_KIT_COMMON = {
    "movement": "use the kit's own settings under scene.<genre> (e.g. jump, run_speed)",
    "scene.hearts": "use scene.<genre>.hearts where the kit offers it",
    "scene.camera_lead": "the kit runs its own camera",
    "scene.camera": "the kit runs its own camera",
    "scene.rules": "the kit has its own damage and invulnerability rules",
    "scene.entities": "the kit spawns its own enemies from scene.<genre>; only entity names "
                      "used by scene.objective.require matter",
    "palettes": "the kit's palettes come from its art",
    "district": "not shown by kit games",
}
KIT_IGNORES = {
    "shmup": dict(_KIT_COMMON),
    "rungun": dict(_KIT_COMMON, sections="the kit builds stages from scene.rungun"),
    "topdown": dict(_KIT_COMMON, sections="the kit builds rooms from scene.topdown"),
    "kart": dict(_KIT_COMMON, sections="the kit builds tracks from scene.kart",
                 animation="kart sprites come from the kart art"),
    "fighter": dict(_KIT_COMMON, sections="the kit builds arenas from scene.fighter"),
    "platformer": dict(_KIT_COMMON, sections="the kit builds stages from scene.platformer"),
    "rpg": dict(_KIT_COMMON, sections="the kit builds rooms from scene.rpg"),
}


def kit_ignored(game):
    """Paths in game.json that this game's kit ignores, if it has a kit."""
    kit = kit_for(game)
    if not kit:
        return []
    found = []
    for path in KIT_IGNORES[kit]:
        node = game
        for key in path.split("."):
            node = node.get(key) if isinstance(node, dict) else None
        if node is not None:
            found.append(path)
    return found


def kit_warnings(game):
    """One line per ignored field, naming the kit setting to use instead where there is one."""
    import contract
    kit = kit_for(game)
    if not kit:
        return []
    settings = contract.KIT_SETTINGS[kit]
    lines = []
    for path in kit_ignored(game):
        why = KIT_IGNORES[kit][path].replace("<genre>", kit)
        if path == "scene.hearts":
            why = (f"use scene.{kit}.hearts" if "hearts" in settings
                   else "this kit has no lives setting")
        elif path == "movement":
            props = contract.SCENE["properties"]["scene"]["properties"][kit]["properties"]
            knobs = [f"scene.{kit}.{k}" for k in ("jump", "run_speed", "walk_speed", "player_speed")
                     if k in props]
            why = f"use {', '.join(knobs)}" if knobs else "this kit has no movement settings"
        lines.append(f"{path}: ignored by the {kit} kit ({why})")
    return lines


def kit_for(game):
    """The genre kit (kits/<name>/) that replaces engine/main.c, if any."""
    if "scene" not in game:
        return None
    for kit, has in (("shmup", scene_shmup.has_shmup),
                     ("platformer", scene_platformer.has_platformer),
                     ("rpg", scene_rpg.has_rpg),
                     ("topdown", scene_topdown.has_topdown),
                     ("kart", scene_kart.has_kart),
                     ("rungun", scene_rungun.has_rungun),
                     ("fighter", scene_fighter.has_fighter)):
        if has(game):
            return kit
    return None


def debug_flags(d):
    """Compile every C file of a staged build with CT_DEBUG (core's CPU meter,
    kit debug overlays). A release build never calls this, so its Makefile and
    bytes are unchanged."""
    make = (d / "Makefile").read_text().splitlines()
    at = next(i for i, line in enumerate(make) if line.startswith("include "))
    make.insert(at, "CFLAGS += -DCT_DEBUG")
    (d / "Makefile").write_text("\n".join(make) + "\n")


def build(game, blobs, pv=False, bundle=None, src=None, debug=False):
    if src and (pv or bundle):
        raise ValueError("project sources currently target single OpenSNES ROMs")
    if debug and pv:
        raise ValueError("--debug builds use the OpenSNES backend only")
    if "native" in game and not src:
        raise ValueError("native project requires src/main.c")
    dest = CACHE / ("pv" if pv else "open") / game["title"].replace(" ", "-")
    if debug:
        dest = dest / "debug"
    if bundle:
        dest = dest / "campaign"
    dest.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest) as tmp:
        d = Path(tmp)
        if "native" in game:
            for key, data in blobs.items():
                (d / (key + ".bin")).write_bytes(data)
        else:
            emit(d, game, blobs, pv, bundle)
        if src:
            project_code.configure(d, game, src, OPEN,
                                   game["native"]["banks"] if "native" in game else rom_banks(blobs))
        if debug:
            debug_flags(d)
        run(["make", "all"], d)
        report = inspect_rom(d / "game.sfc")
        if src:
            report["sources"] = project_code.hashes(src)
        if "native" in game:
            if report["bytes"] != game["native"]["banks"] * 32768:
                raise ValueError("native ROM differs from requested bank count")
            report["native"] = game["native"]
            from play import symbols
            from contract import USER_FIELDS
            if symbols(d / "game.sfc")[-1] != len(USER_FIELDS):
                raise ValueError("native ROM requires ct_user[16] and a frame probe")
        if bundle and "convoy" in game.get("patrol", {}) and (d / "game.sfc").read_bytes()[0x7FD5] != 0x30:
            raise ValueError("linked patrol needs FastROM LoROM timing")
        report["rom_assets"] = asset_layout(
            (d / "game.sfc").read_bytes(), (d / "game.sym").read_text(),
            bundle.payload if bundle else blobs, pv
        )
        if bundle and report["bytes"] != bundle.banks * streampack.BANK:
            raise ValueError("campaign ROM size differs from the selected bank count")
        dest = dest / report["sha256"][:16]
        dest.mkdir(exist_ok=True)
        for ext in [".sym", ".sfc"]:
            (d / ("game" + ext)).replace(dest / ("game" + ext))
    if debug:
        report["debug"] = True
    return dict(report, rom=str(dest / "game.sfc"))
