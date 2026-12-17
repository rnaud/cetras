"""Ten standalone OpenSNES arcade challenges, built and probed serially."""
import hashlib
import json
import math
from pathlib import Path
import re
import shutil
import struct
import tempfile
import wave

import numpy as np
from PIL import Image

import native
from play import inputs
from .graphics import produce
from .music import part
from .raster import compile_tables
from .charts import HINTS, tables
from . import trials, direction, views, capture

HERE = Path(__file__).parent
SCENES = json.loads((HERE / "scenes.json").read_text())
LAYERS = (31, 23, 19, 19, 19, 19, 17, 17, 19, 19)
# Frames near the first interaction, before the marker disappears.
STILLS = (176, 211, 194, 193, 304, 173, 178, 232, 189, 174)
PADS = dict(frames=600, p1=[
    dict(frame=52, buttons=["right", "up"]),
    dict(frame=66, buttons=["x"]),
    dict(frame=68, buttons=[]),
    dict(frame=80, buttons=["start"]),
    dict(frame=82, buttons=[]),
    dict(frame=100, buttons=["start"]),
    dict(frame=102, buttons=["left"]),
    dict(frame=121, buttons=[]),
], p2=[dict(frame=52, buttons=["down"]), dict(frame=66, buttons=[])], checks=[])


def route(number):
    """Common motion and pause checks, then a win and a fresh round."""
    # Times are unpaused ticks since the B press at frame 130.
    routes = [
        {38:"b",39:"",67:"b",68:"",133:"b",164:"",230:"b",231:"",259:"b",260:""},
        {5:"right",32:"",92:"left",141:"",194:"right",227:""},
        {6:"b",68:"",100:"b",172:"",196:"b",234:""},
        {34:"b",64:"",100:"b",128:"",164:"b",192:""},
        {5:"right",24:"",100:"left",136:"",158:"b",180:"",198:"right",220:""},
        {9:"b",53:"",80:"b",124:"",177:"b",221:""},
        {48:"left",49:"",112:"b",113:"",176:"right",177:""},
        {15:"right",39:"",128:"left",135:"",239:"left",294:""},
        {10:"left",34:"",60:"b",61:"",65:"right",112:"",124:"b",125:"",
         130:"left",172:"",188:"b",189:""},
        {1:"down",13:"",20:"b",50:"",58:"down",75:"",85:"b",112:"",
         124:"up",157:"",162:"b",190:""},
    ]
    moves = {0:"b", 1:"", 400:"b", 401:"", **routes[number]}
    second = {1:"up",13:"",58:"down",75:"",124:"up",157:""} if number == 9 else {}

    def pad(key, events):
        return PADS[key] + [dict(frame=130+t,buttons=b.split()) for t,b in sorted(events.items())]
    return dict(PADS, p1=pad("p1",moves), p2=pad("p2",second))


def visual_route(number):
    """Toggle the HUD off for the first round and restore it on the retry."""
    case = route(number)
    for event in case["p1"]:
        if event["frame"] in (130,530):
            event["buttons"].append("select")
    return case


def emit(folder, number, spec, pack=None):
    blobs, uploads, bases = produce(number, spec, pack if number in (2,5) else None)
    mode = spec["mode"]
    mask = LAYERS[number]
    header = [f"#define MODE {mode}", f"#define SCENE {number}", f"#define LAYERS {mask}"]
    if pack:
        header += ["#define "+{2:"HARBOR",5:"TERMINAL",7:"REEF"}[number]+" 1"]
    shot = spec.get("direction")
    if shot:
        header += ["#define DIRECTED 1", "u16 lift, wash, light_x, span;", "s16 pan;"]
        values_by_name = direction.compile_shot(number, shot, blobs, uploads, pack)
    else:
        values_by_name = tables(number)
    raster = compile_tables(number, blobs, bool(shot), harbor=bool(pack) and number==2,
                            reef=bool(pack) and number==7, terminal=bool(pack) and number==5)
    asm = []
    for name, data in blobs.items():
        (folder / (name + ".bin")).write_bytes(data)
        asm.extend([f'ASSET_SECTION "ct_{name}"', f'ct_{name}:', f'.incbin "{name}.bin"', '.ends'])
        header += [f"extern u8 ct_{name}[];", f"#define {name.upper()}_SIZE {len(data)}"]
    for label, scale in [("wave", 16), ("spin", 175)]:
        samples = [round(math.sin(i*math.tau/128)*scale) for i in range(128)]
        header.append("const s16 " + label + "[]={" + ",".join(map(str, samples)) + "};")
    for key, values in values_by_name.items():
        header.append("const u16 " + key + "[]={" + ",".join(map(str, values)) + "};")
    captions = (f"MODE {mode}  B PLAY",spec["prompt"],"CLEAR  B REPLAY","TIME UP B RETRY",
                "PAUSED","PERFECT","NICE","MISSED","BONUS",*HINTS[number])
    if max(map(len,captions)) > 16:
        raise ValueError("caption too long")
    glyphs = [str(64+" ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789".index(c))
              for label in captions for c in label.ljust(16)]
    header.append("const u16 captions[]={" + ",".join(glyphs) + "};")
    header.append(raster)
    header.append(part(number))
    header.append("static void load_scene(void) {")
    used = set()
    for name, start in uploads:
        area = set(range(start*2, start*2 + len(blobs[name])))
        if max(area) >= 65536 or used & area:
            raise ValueError(f"{name}: VRAM overflow or overlap")
        used.update(area)
        header.append(f"dmaCopyVram(ct_{name}, {start}, {len(blobs[name])});")
    if number==7 and pack:
        header += ["bgSetGfxPtr(1, 0x4000); bgSetMapPtr(1, 0x5800, 0);"]
    maps = 0x5000 if number==2 and pack else 0x7000
    for layer, address in bases.items():
        header.extend([f"bgSetGfxPtr({layer}, {address});",
                       f"bgSetMapPtr({layer}, {maps + layer*1024}, 0);",
                       f"bgSetScroll({layer}, 0, 0);"])
    header += ["dmaCopyCGram(ct_colors, 0, 512);", "}"]
    (folder / "scene.h").write_text("\n".join(header) + "\n")
    (folder / "gfx.asm").write_text("\n".join(asm) + "\n")
    shutil.copyfile(HERE / "scene.c", folder / "main.c")
    shutil.copyfile(HERE.parents[1] / "engine/arcade.h", folder / "arcade.h")
    shutil.copyfile(HERE / "games.h", folder / "games.h")
    shutil.copyfile(HERE / "spectacle.h", folder / "spectacle.h")
    modules = "console dma sprite input background"
    modules += " hdma"
    modules += " audio"
    (folder / "Makefile").write_text(f"""OPENSNES := {native.OPEN}
USE_FASTROM := 1
USE_SRAM := {int(number == 9)}
TARGET := game.sfc
ROM_BANKS := 8
ROM_NAME := CETRAS {spec['title']}
USE_LIB := 1
LIB_MODULES := {modules}
CSRC := main.c
ASMSRC := gfx.asm
include $(OPENSNES)/make/common.mk
""")
    return blobs, len(used)


def symbol(path, name):
    m = re.search(r"^(?:00)?([0-9a-f]{2}):?([0-9a-f]{4}) " + name + "$",
                  path.read_text(), re.I | re.M)
    if not m:
        raise ValueError("missing symbol " + name)
    return ":".join(m.groups())


def exercise(number, folder, dest, shot=None, painted=False):
    harbor,reef = painted and number==2, painted and number==7
    rom = folder / "game.sfc"
    sym = rom.with_suffix(".sym")
    case = visual_route(number)
    from review import peak_sprites
    args = inputs(case)
    native.run([native.LUNA, "cart-check", rom])
    native.run([native.LUNA, "state", rom, "--until-frame", str(PADS["frames"]),
                "--peek-at", symbol(sym, "WaitForVBlank"),
                "--peek", symbol(sym, "probe") + ":3c",
                "--peek", "OAM:0:220",
                "--peek-at-out", folder / "hits.csv", "--out", folder / "state.json",
                *capture.resolution(SCENES[number]), "--screenshot-frames", "52..525", "--screenshot-dir", folder / "frames",
                "--audio-out", folder / "audio.wav", *args])
    state = json.loads((folder / "state.json").read_text())
    strict = json.loads(native.run([native.LUNA, "strict", rom, "--frames", str(PADS["frames"]),
                                   "--json", *args], allowed=(0, 1)))
    hits = {h["frame"]: struct.unpack("<30H", bytes.fromhex(h["peeks"][0]["bytes_hex"]))
            for h in state["peek_hits"]}
    running = [f for f, t in hits.items() if t[2]]
    if not running:
        raise ValueError("no live demo frames")
    last = hits[max(running)]
    checks = dict(strict=strict["ok"], scene=last[0] == number, mode=last[1] == SCENES[number]["mode"],
                  cadence=(max(running) == PADS["frames"]-1 and
                           PADS["frames"]-min(running) == len(running) and not last[4]),
                  pause=hits[85][3] == hits[95][3] and hits[90][5] == 1 and not last[5],
                  directions=hits[61][3] - hits[60][3] == 3 and hits[110][3]-hits[111][3] == 2)
    with wave.open(str(folder / "audio.wav"), "rb") as audio:
        peak = int(np.abs(np.frombuffer(audio.readframes(audio.getnframes()), dtype="<i2").astype(int)).max())
    checks["sound"] = 0 < peak < 32767 and last[7] > 0
    sprites = peak_sprites([h for h in state["peek_hits"] if h["frame"] in running],
                           views.owners(number) if shot else None)
    detail = {}
    if shot:
        detail["view"] = views.inspect(number, shot, state, painted)
        checks["view"] = detail["view"]["ok"]
    checks["sprites"] = all(not s["possible_overflow"] for s in sprites.values())
    checks["play"] = hits[125][13] == 0 and hits[140][13] == 1
    checks["clear"] = hits[520][12:14] == (3,2) and last[15] == 1
    finish = hits[520]
    checks["score"] = (finish[18] == finish[19] == last[19] >= 18 and not last[18]
                       and finish[20] == 3 and not finish[21])
    # Sample the actual display list at results and after a restart. The
    # score occupies six small objects ahead of autonomous scenery.
    clean = next(h for h in state["peek_hits"] if h["frame"] == 180)
    objects = bytes.fromhex(clean["peeks"][1]["bytes_hex"])
    checks["clean_view"] = all(objects[slot*4+1] >= 224
                               for slot in (*range(30,36), *range(48,74)))
    checks["score_display"] = True
    for frame, score in ((520, finish[18]), (585, 0)):
        row = next(h for h in state["peek_hits"] if h["frame"] == frame)
        oam = bytes.fromhex(row["peeks"][1]["bytes_hex"])
        glyphs = (83, 91+score//10, 91+score%10, 66, 91+last[19]//10, 91+last[19]%10)
        for slot, (x, tile) in enumerate(zip((199,207,215,228,236,244), glyphs), 30):
            flags = (oam[512+slot//4] >> (2*(slot%4))) & 3
            wanted = bytes((x-4, (192 if shot else 47) if number == 7 else 10, tile))
            if flags or oam[4*slot:4*slot+3] != wanted:
                checks["score_display"] = False
    if number == 1:
        checks["ghost"] = hits[555][27] == hits[155][25] and hits[555][27] > 0
    if number == 9:
        checks["linked"] = finish[29] == 1
    if number == 6:
        checks["sequencer"] = all(hits[n][7] == hits[n-1][7]+1 and hits[n][22] == 2
                                  for n in (179, 243, 307))
    checks["replay"] = last[12:14] == (0,1) and last[16] == 2 and not last[17]
    if number == 9:
        checks["both_pads"] = hits[70][9] < 87 and hits[70][10] > 135
        checks["save_readback"] = last[8] == 1
    stills = {}
    extra = {shot["still"], 146, 160, 175, 190, 205, 276, 315, 361, 390, 435} if shot else set()
    if reef:
        checks["shadow_math"] = state["ppu"]["ts"]==1 and state["ppu"]["cgadsub"]==0x50
        extra.update([149,180,188,192,201,211,216,251,332])
    if harbor:
        extra.update([194,199,204,214,311,373])
        def fish_frame(n):
            hit = next(h for h in state["peek_hits"] if h["frame"]==n)
            obj = bytes.fromhex(hit["peeks"][1]["bytes_hex"])[160:164]
            return obj[1],(obj[3]>>1)&7
        depth,ink = fish_frame(194)
        lifted,sunlit = fish_frame(210)
        checks["water_contact"] = (depth>155 and ink==5 and lifted<depth-28 and sunlit==2
                                   and fish_frame(420)[0]>=224)
    for n in sorted(extra | {52, 76, 89, 96, 114, 155, STILLS[number], 210, 238, 260, 300, 350, 420, 470, 520}):
        p = folder / "frames" / f"frame_{n:06d}.png"
        with Image.open(p) as im:
            rgb = im.convert("RGB")
            stills[n] = hashlib.sha256(rgb.tobytes()).hexdigest()
            if n == 155:
                checks["picture"] = len(set(rgb.getdata())) >= 4
                size = list(im.size)
        shutil.copyfile(p, dest / f"{n}.png")
    checks["movement"] = stills[52] != stills[155]
    checks["pause_pixels"] = stills[89] == stills[96]
    ppu = state["ppu"]
    checks["ppu_mode"] = ppu["bgmode"] & 7 == SCENES[number]["mode"]
    terminal = painted and number==5
    checks["screens"] = ppu["tm"] == (18 if terminal else LAYERS[number])
    if terminal:
        from .terminal import light_columns
        with Image.open(dest/"190.png") as im:
            detail["stripe_run"] = light_columns(np.asarray(im.convert("RGB")))
        checks["light_columns"] = detail["stripe_run"]<10
        checks["paired_light"] = ppu["cgadsub"]==0 and ppu["cgwsel"]==0
    if harbor:
        checks["water_math"] = ppu["ts"]==1 and ppu["cgwsel"]==2 and ppu["cgadsub"]==0x50
    if number in (5, 6):
        checks["both_screens"] = ppu["ts"] == ppu["tm"]
        with Image.open(dest/"155.png") as im:
            audit = capture.verify(np.asarray(im.convert("RGB")),dict(SCENES[number],ppu=ppu),155)
        checks["subpixels"] = audit["different_pairs"]>0
    if number == 7:
        checks["banking"] = ppu["m7b"] != 0 and (ppu["m7c"] == 0 if shot else ppu["m7b"] == -ppu["m7c"])
    if number == 8:
        checks["window"] = ppu["tmw"] == 1 and ppu["w12sel"] == 3 and ppu["cgadsub"] == 2
    if number == 3:
        checks["mosaic"] = ppu["mosaic"] & 1 == 1 and stills[114] != stills[76]
    events = [dict(frame=n, elapsed=v[14], stars=v[12], score=v[18], chain=v[20],
                   misses=v[21], grade=v[22], position=v[25], target=v[26])
              for n,v in hits.items() if 130 < n <= 520 and n-1 in hits and
              (hits[n-1][12],hits[n-1][21]) != (v[12],v[21])]
    changes = {n:v[12] for n,v in hits.items()
               if n > 130 and n-1 in hits and hits[n-1][12] != v[12]}
    return dict(**detail, replay=case, sprites=sprites, events=events, best=last[19],
                points_by_frame=changes,
                checks=checks, strict_faults=strict.get("faults", []), pixels=stills,
                capture_size=size, peak_pcm=peak, first_update=min(running),
                updates=len(running), frame_counter_gaps=last[4],
                ppu={k:v for k,v in ppu.items() if type(v) is int},
                ok=all(checks.values()))


def timeout(folder):
    """Negative replay. With no gameplay input a round must expire, then retry."""
    case = dict(frames=1050, p1=[dict(frame=n, buttons=b) for n,b in
                ((40, ["b"]), (41, []), (1020, ["b"]), (1021, []))], p2=[], checks=[])
    sym = folder / "game.sym"
    native.run([native.LUNA, "state", folder / "game.sfc", "--until-frame", str(case["frames"]),
                "--peek-at", symbol(sym, "WaitForVBlank"),
                "--peek", symbol(sym, "probe") + ":24",
                "--peek-at-out", folder / "hits.csv", "--out", folder / "state.json",
                *inputs(case)])
    state = json.loads((folder / "state.json").read_text())
    hits = {h["frame"]: struct.unpack("<18H", bytes.fromhex(h["peeks"][0]["bytes_hex"]))
            for h in state["peek_hits"]}
    before, end, retry = (hits[n] for n in (999,1001,1049))
    checks = dict(waiting=before[12:15] == (0,1,959), expired=end[12:18] == (0,3,960,0,1,1),
                  retry=retry[12:18] == (0,1,29,0,2,1), cadence=retry[4] == 0)
    return dict(checks=checks, replay=case, ok=all(checks.values()),
                observed={n:hits[n][12:18] for n in (999,1001,1049)})


def build(number, verify, idle=False, compare=False, shot=None, art_pack=None):
    spec = SCENES[number]
    pack = None
    if art_pack:
        if number==7 and shot:
            from .reef import read
        elif number==5 and shot:
            from .terminal import read
        elif number==2 and not shot:
            from .harbor import read
        else:
            raise ValueError("select swell or directed orbit or scope for an offline pack")
        manifest,pack = read(art_pack)
        spec = dict(spec,art=manifest)
    if shot:
        spec = dict(spec, direction=shot)
    out = native.CACHE / "lab" / spec["id"]
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        d = Path(tmp)
        blobs, vram = emit(d, number, spec, pack)
        native.run(["make", "all"], d)
        rom = d / "game.sfc"
        info = native.inspect_rom(rom)
        layout = native.asset_layout(rom.read_bytes(), rom.with_suffix(".sym").read_text(), blobs, False)
        dest = out / info["sha256"][:16]
        dest.mkdir(exist_ok=True)
        for ext in (".sfc", ".sym"):
            shutil.copyfile(rom.with_suffix(ext), dest / (spec["id"] + ext))
        report = dict(**spec, cartridge=info, rom=str(dest / (spec["id"] + ".sfc")),
                      vram_bytes=vram, physical_console_tested=False, ok=True)
        if verify:
            report.update(exercise(number, d, dest, shot, bool(pack)))
            if shot or pack:
                report["layout"] = layout
            if shot:
                report["stress"] = views.stress(number,shot,d,symbol,bool(pack))
                report["ok"] = report["ok"] and all(s["ok"] for s in report["stress"])
        if idle:
            idle_result = timeout(d)
            if verify:
                report["timeout"] = idle_result
                report["ok"] = report["ok"] and idle_result["ok"]
            else:
                report.update(idle_result)
                report["rom"] = spec["id"] + ".sfc"
        if compare:
            result = trials.measure(d, number, route, symbol)
            report["trials"] = result["trials"]
            report["ok"] = report["ok"] and result["ok"]
            if not verify:
                report["rom"] = spec["id"] + ".sfc"
        return report


def main(action, scene="all", plan=None, art_pack=None):
    if scene=="vector":
        from . import vector
        if plan:
            raise ValueError("vector uses hull.json and its flight replay")
        if action=="list":
            return dict(scenes=[vector.SPEC])
        if action not in ("build","test","release"):
            raise ValueError("use demos test --scene vector for flight and retry trials")
        row = vector.build(action!="build",art_pack)
        return dict(ok=row["ok"],scenes=[row])
    shots = direction.validate(plan) if plan is not None else {}
    selected = [i for i,s in enumerate(SCENES) if scene in ("all", s["id"])
                and (not shots or s["id"] in shots)]
    if not selected:
        raise ValueError("unknown demo")
    if action == "list":
        return dict(scenes=[dict(SCENES[i],direction=shots[SCENES[i]["id"]]) if shots else SCENES[i] for i in selected])
    results = []
    for i in selected:
        try:
            results.append(build(i, action in ("test", "release"), action in ("timeout", "release"),
                                 action in ("trials", "release"), shots.get(SCENES[i]["id"]), art_pack))
        except (ValueError, KeyError, OSError) as error:
            results.append(dict(id=SCENES[i]["id"], ok=False, error=str(error)))
    return dict(ok=all(item["ok"] for item in results), scenes=results)


def release(dest, scene, plan=None, art_pack=None):
    """Keep ROMs, one image each and input evidence. Publish only complete sets locally."""
    if dest.exists():
        raise ValueError("demo release directory must be new")
    result = main("release", scene, plan, art_pack)
    if not result["ok"]:
        return result
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as scratch:
        stage = Path(scratch) / "roms"
        stage.mkdir()
        for row in result["scenes"]:
            source = Path(row["rom"])
            if row["id"]=="vector":
                from . import vector
                again = vector.build(False,art_pack)
                frame = vector.STILL
            else:
                number = next(i for i,s in enumerate(SCENES) if s["id"] == row["id"])
                again = build(number, False, shot=row.get("direction"), art_pack=art_pack)
                frame = row.get("direction",{}).get("still", STILLS[number])
            if row["cartridge"] != again["cartridge"]:
                raise ValueError(f"{row['id']}: repeated build differs")
            shutil.copyfile(source, stage / source.name)
            shutil.copyfile(source.parent / f"{frame}.png", stage / (row["id"] + ".png"))
            row.update(rom=source.name, still_frame=frame, reproducible=True)
        shutil.copyfile(native.OPEN / "LICENSE", stage / "OpenSNES-LICENSE.txt")
        result.update(version=7 if scene=="vector" else 6 if art_pack else (5 if plan else 4), emulator=native.run([native.LUNA, "--version"]).strip())
        (stage / "report.json").write_text(json.dumps(result, indent=2) + "\n")
        stage.rename(dest)
    return dict(ok=True, report=str(dest / "report.json"), cartridges=len(result["scenes"]))
