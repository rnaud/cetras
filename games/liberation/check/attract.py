"""Make an unattended NTSC timing cartridge from the verified Montmartre recording."""
import argparse
import json
from pathlib import Path
import shutil
import sys
import tempfile

from tour import BUTTONS, LUNA, VRAM, audit, digest, replay, require, run, sha
from cartridge import campaign_assets
from native import asset_layout, emit, inspect_rom
from play import inputs
from raster import FRAMES, ROUTE

TITLE = "CETRAS PARIS TEST"
END = 10828


def track(case, first, stop):
    """Merge both controllers. Preserve held buttons between changes."""
    inputs(case)
    events = {}
    for i, pad in enumerate(("p1","p2")):
        for row in case[pad]:
            if row["frame"] < stop:
                events.setdefault(row["frame"], {})[i] = sum(BUTTONS[k] for k in set(row["buttons"]))
    held, words = [0,0], []
    for frame, changes in sorted(events.items()):
        require(frame >= first, "input before first update")
        for i,value in changes.items():
            held[i] = value
        words.extend([frame-first, *held])
    require(len(words) < 16384, "controller changes exceed one LoROM bank")
    return words + [65535,0,0]


def hook(words, fault=False):
    # Work RAM holds a disposable journal. The cartridge has no SRAM.
    code = """
#include <snes/sram.h>
static u8 test_storage[76];
static u8 test_xor(const u8 *src, u16 n) {
    u8 value = 0;
    while (n) value ^= src[--n];
    return value;
}
#define sramChecksum test_xor
static u8 test_load(u8 *dest, u16 n, u16 offset) {
    if (offset + n > 76) return 1;
    while (n--) *dest++ = test_storage[offset++];
    return SRAM_OK;
}
static u8 test_save(u8 *src, u16 n, u16 offset) {
    if (offset + n > 76) return 1;
    while (n--) test_storage[offset++] = *src++;
    return SRAM_OK;
}
#define sramLoadOffset test_load
#define sramSaveOffset test_save
const u16 test_events[] = {WORDS};
static u16 test_clock, test_index, test_pads[2];
#define pad_keys test_pads
#define PROJECT_TICK test_tick
static void test_tick(void) {
    if (test_clock == 65535) return;
    FAULT
    if (test_clock++ == test_events[test_index]) {
        test_pads[0] = test_events[test_index+1];
        test_pads[1] = test_events[test_index+2];
        test_index += 3;
    }
}
"""
    return code.replace("WORDS", ",".join(map(str,words))).replace(
        "FAULT", "if (test_clock == 118) WaitForVBlank();" if fault else "")


def build(bundle, words, target, fault=False):
    game, blobs = bundle.stages[0]
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp)
        emit(d, game, blobs, False, bundle)
        mk = d/"Makefile"
        make = mk.read_text().replace("USE_SRAM := 1\nSRAM_SIZE := 3\n","")
        mk.write_text(make.replace("ROM_NAME := "+game["title"], "ROM_NAME := "+TITLE))
        with (d/"project.h").open("a") as f:
            f.write(hook(words, fault))
        run(["make","all"], d)
        rom = d/"game.sfc"
        info = inspect_rom(rom)
        data = rom.read_bytes()
        require(info["title"] == TITLE and data[0x7fd6] == data[0x7fd8] == 0, "unexpected title or SRAM")
        asset_layout(data, rom.with_suffix(".sym").read_text(), bundle.payload, False)
        shutil.copyfile(rom,target)
        shutil.copyfile(rom.with_suffix(".sym"),target.with_suffix(".sym"))
        return info


class Monitor:
    def __init__(self, path, frames, pause):
        self.path, self.frames = path, frames
        self.addr = VRAM["hudmap"]+24*32+11 if pause else VRAM["clearmap"]+2*32+11

    def options(self, folder):
        self.path.mkdir()
        args = ["--peek","OAM:0:220","--peek",f"VRAM:{self.addr:x}:14",
                "--screenshot-dir",self.path]
        for f in self.frames:
            args.extend(["--screenshot-frames",f"{f}..{f}"])
        return args

    def collect(self, folder, state):
        self.rows = {h["frame"]:bytes.fromhex(h["peeks"][2]["bytes_hex"]) for h in state["peek_hits"]}


def reading(probe, frames, missed):
    text = f"MISS {missed:05d}"
    expected = bytes(v for ch in text for v in (ord(ch) if ch != " " else 0,0x24))
    for f in frames:
        require(probe.rows.get(f) == expected, f"expected {text} on frame {f}, got {probe.rows.get(f)}")
    return text


def trial(bundle, plan, first, out):
    # A disposable positive control deliberately loses one refresh and then pauses.
    changes = [dict(frame=n,buttons=["start"] if n%2 == 0 else []) for n in (100,101,160,161)]
    case = dict(frames=210,p1=changes,p2=[],checks=[])
    with tempfile.TemporaryDirectory() as tmp:
        rom = Path(tmp)/"control.sfc"
        info = build(bundle,track(case,first,210),rom,True)
        probe = Monitor(out/"control",(190,),True)
        result = replay(rom,dict(case,p1=[]),trace=True,campaign=plan,review=probe,sprite_gate=True)
        expected = ["missed game updates", f"frame {first + 119}: nonconsecutive campaign updates"]
        require(result["skipped"] == 1 and result["failures"] == expected and
                result["trace"][190]["paused"], f"expected one forced miss, got {result['failures'][:2]}")
        return dict(sha256=info["sha256"],skipped=1,meter=reading(probe,range(180,200),1),
                    picture=sha((probe.path/"frame_000190.png").read_bytes()))


def verify(package, out, reference):
    _, original, archive, report = audit(package)
    bundle = campaign_assets(archive,report,original)
    route = archive["replays"][ROUTE]
    first = report["scenarios"][ROUTE]["first_frame"]
    require(archive["campaign"]["spec"].get("meter") == "vblank" and
            reference["ok"] and reference["after"]["rom_sha256"] == report["sha256"] and
            reference["after"]["input_sha256"] == digest(route), "wrong timing comparison")
    out.mkdir(parents=True)
    control = trial(bundle,report["campaign"],first,out)
    print("One missed refresh detected in the positive control",file=sys.stderr,flush=True)
    words = track(route,first,END)
    rom = out/"CETRAS-PARIS-TEST.sfc"
    info = build(bundle,words,rom)
    with tempfile.TemporaryDirectory() as tmp:
        repeat = build(bundle,words,Path(tmp)/"repeat.sfc")
        require(info == repeat,"unattended build changed")
    case = dict(frames=END+120,p1=[],p2=[],checks=[v for v in route["checks"] if v["frame"] < END])
    probe = Monitor(out/"frames",FRAMES,False)
    r = replay(rom, case, trace=True, campaign=report["campaign"], review=probe,sprite_gate=True)
    require(not r["failures"] and not r["skipped"] and r["peak_pcm"] > 0, f"autoplay: {r['failures'][:4]}")
    require(r["trace"][END+110]["clear"] == 1 and r["trace"][6741]["patrol_count"] == 4,
            "did not replay and hold on results")
    pictures = {str(f):sha((probe.path/f"frame_{f:06d}.png").read_bytes()) for f in FRAMES}
    changed = [f for f,h in pictures.items() if reference["after"]["pictures"].get(f) != h]
    require(not changed, f"autoplay differs at {changed}")
    return dict(ok=True,version=1,physical_console_tested=False,emulator=run([LUNA,"--version"]).strip(),
                playable_sha256=report["sha256"], diagnostic=info, reproducible=True,
                sram_bytes=0, changes=len(words)//3-1, track_sha256=digest(words),control=control,
                meter=reading(probe,range(10812,END+110),0), pictures=pictures,
                **{k:r[k] for k in ("checks","updates","skipped","max_wait_scanline","peak_pcm","sprites")})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("package","comparison","output"):
        parser.add_argument(name,type=Path)
    args = parser.parse_args()
    try:
        print(json.dumps(verify(args.package,args.output,json.loads(args.comparison.read_text()))))
    except (OSError, KeyError, TypeError, IndexError, ValueError) as exc:
        print(json.dumps(dict(ok=False,error=str(exc))))
        sys.exit(1)
