"""Stage the CETRAS core library into a build directory, and test it.

core/ holds genre-neutral C modules (core/src/*.c) and their headers
(core/include/cetras/*.h). A build copies them next to the game's sources,
so each module is its own compilation unit and the linker keeps only what
the game calls.

`python3 tools/corelib.py test` builds core/tests/core_test.c and checks
every result it records in Luna.
"""
import json
from pathlib import Path
import shutil
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
CORE = ROOT / "core"
sys.path.insert(0, str(ROOT / "tools"))


def stage(d):
    """Copy core sources and headers into build dir `d`; return the C files."""
    include = d / "cetras"
    include.mkdir(exist_ok=True)
    for header in sorted((CORE / "include/cetras").glob("*.h")):
        shutil.copyfile(header, include / header.name)
    sources = []
    for src in sorted((CORE / "src").glob("*.c")) + sorted((CORE / "src").glob("*.asm")):
        shutil.copyfile(src, d / src.name)
        sources.append(src.name)
    return sources


KITS = ROOT / "kits"


def use_kit(d, kit):
    """Swap the generated build in `d` from engine/main.c to kits/<kit>.

    emit() has already written project.h, gfx.asm and a Makefile for the
    legacy runtime. A kit build keeps those, drops main.c and the engine
    headers, stages core/ and compiles the kit with it."""
    for name in ["main.c"] + [p.name for p in d.glob("*.h") if p.name != "project.h"]:
        (d / name).unlink()
    shutil.copyfile(KITS / kit / f"{kit}.c", d / f"{kit}.c")
    # A kit may keep its hottest loops in assembly next to its C file.
    kit_asm = sorted(p.name for p in (KITS / kit).glob("*.asm"))
    for name in kit_asm:
        shutil.copyfile(KITS / kit / name, d / name)
    staged = stage(d)
    csrc = [f"{kit}.c"] + [s for s in staged if s.endswith(".c")]
    asmsrc = [s for s in staged if s.endswith(".asm")] + kit_asm
    make = (d / "Makefile").read_text().splitlines()
    for i, line in enumerate(make):
        if line.startswith("CSRC :="):
            make[i] = "CSRC := " + " ".join(csrc)
        elif line.startswith("ASMSRC :="):
            make[i] = line + " " + " ".join(asmsrc)
        elif line.startswith("LIB_MODULES :=") and " hdma" not in line:
            make[i] = line + " hdma"
    (d / "Makefile").write_text("\n".join(make) + "\n")


def makefile(d, title, banks, csrc, asmsrc=("gfx.asm",), modules=("console", "dma", "sprite", "input",
             "background", "audio", "hdma"), sram=False, fastrom=False):
    from native import OPEN
    lines = []
    if fastrom:
        lines.append("USE_FASTROM := 1")
    if sram:
        lines += ["USE_SRAM := 1", "SRAM_SIZE := 3"]
    lines += [
        f"OPENSNES := {OPEN}",
        "TARGET := game.sfc",
        f"ROM_BANKS := {banks}",
        f"ROM_NAME := {title}",
        "USE_LIB := 1",
        "LIB_MODULES := " + " ".join(modules),
        "CSRC := " + " ".join(csrc),
        "ASMSRC := " + " ".join(asmsrc),
        "include $(OPENSNES)/make/common.mk",
    ]
    (d / "Makefile").write_text("\n".join(lines) + "\n")


# What core/tests/core_test.c records (USER_FIELDS reg0..reg11).
def _rng(state, n):
    out = []
    for _ in range(n):
        state = (state * 5 + 0x3619) & 0xFFFF
        out.append(state)
    return out


EXPECTED = dict(
    clear=1,
    reg0=106,         # bcd: 990 + 70 at the tens digit
    reg1=45,          # bcd saturates every digit at 9
    reg2=1,           # pool reuses the freed slot
    reg3=3,           # three live entries
    reg4=_rng(1, 2)[0],
    reg5=_rng(1, 2)[1],
    reg6=1,           # a valid save exists after two stores
    reg7=2 * 256 + 43,  # the newest record wins
    reg8=0,           # another game's magic is rejected
    reg9=1,           # an out-of-range record falls back to the older slot
    reg10=1,          # overlap is inclusive at the edge
    reg11=48,         # clamp and abs
    section=0,
)

EXPECTED_PHASE2 = dict(
    section=2,
    reg0=100 + 50 * 256,       # ct_oam8 writes x, y
    reg1=0x42 + 0x35 * 256,    # ... tile, attr
    reg2=7,                    # culls x>248 and x<0; negative y wraps
    reg3=248 + 20 * 256,       # ct_oam at x=-8 writes the low X byte
    reg4=0xA3 + 0x35 * 256,    # tile bit 8 lands in the attribute byte
    reg5=0xCF,                 # high table: id 9 sets X-high+size, id 10 clears its bits
    reg6=15,                   # ct_oam culls x<-31, x>255, y<-31 and keeps -31,-31
    reg7=40 + 3 * 256,         # band 0: lines, CGADSUB
    reg8=0xE5,                 # band 0 COLDATA; band 1 closes the table
    reg9=5 * 16 + 4,           # shake keeps the longest time and strongest magnitude
    reg10=6,                   # hitstop keeps the longest
    reg11=7,                   # loudest effect committed; banner idle; music state published
)


EXPECTED_PHASE3 = dict(
    section=3,
    reg0=96 + 256 * 1,          # entity: patrol 4 updates, state timer, bounce at 98..103
    reg1=2 + 16 * 1,            # bounce turned at min; fire cooldown counting
    reg2=0 + 16 * 2 + 256 * 4,  # 3-way volley: vy -2, 0, +2
    reg3=95 + 256 * 46,         # projectile moved by ct_shot_update
    reg4=0x10000 - 4,           # aimed left at the target
    reg5=5 + 256 * 3,           # spawn: fire delay + stagger per slot; kind hp
    reg6=31,                    # damage: on-hit state, then low-hp state once; flash; live bits
    reg7=0 + 16 * 4,            # timed state hands back to state 0
    reg8=4,                     # last hit point kills; one entity left
    reg9=6 + 16 + 64,           # hop: apex 6 px, lands; freed slot reused
    reg10=9,                    # CT_ENT_TOUCH edges with box offset
    reg11=16 + 2,               # CT_SHOT_TOUCH; out-of-bounds projectile removed
)


EXPECTED_PHASE4 = dict(
    section=4,
    reg0=0xF + 16 * 1 + 256 * 5 + 4096 * 3,  # alternating vx by slot; own clock and cooldown per slot
    reg1=42 + 256 * 8,          # seek 2 px, wind-up holds it, fires on the 4th update
    reg2=2 + 16 * 1 + 256 * 3,  # wind-up 2, 1; cooldown restarts at the rate
    reg3=45 + 256 * 59,         # half pixels: 42 + 3/2 + 3/2, 60 - 1/2 - 1/2
    reg4=3 + 16 * 1,            # target 0 hit: live = CT_SHOT_HIT; one event
    reg5=11 + 16 * 15 + 256 * 53,  # walk turns at max 14; tracks y by 1 toward 60
    reg6=7 + 16 * 3,            # CT_KF_RATE keeps the rate; others take the state's
    reg7=90 + 256 * 77,         # sine: 1 px on odd clocks; y from the sine at clock 19
    reg8=83,                    # eased step on odd clocks (not below 1)
    reg9=85 + 256 * 72,         # glide by vx, vy
    reg10=72 + 256 * 73,        # steer at the nearer aim point once more than 10 ahead
    reg11=0 + 4 * 1 + 16 * 4,   # ct_entity_at: first slot; held skipped; no flags: ct_ent_n
)

EXPECTED_PHASE5 = dict(
    section=5,
    reg0=3 + 16 * 2 + 256 * 0 + 4096 * 3,  # session: title holds, START+X continues, play, pause
    reg1=3 + 16 * 3 + 256 * 3 + 4096 * 4,  # paused holds, unpause, clear holds, START on clear resets
    reg2=0 + 16 * 1 + 256 * 3 + 4096 * 4,  # pad 2 START leaves the title; no hearts holds, then resets
    reg3=63,                   # HUD: label picks (lost > paused > goal > page), uploads, map base
    reg4=1 + 4 + 8 + 16 + 32 * 2 + 128 + 256,  # banner return: leave, reload in two steps, screen on
    reg5=0x38,                 # ct_oam_hide_range hides [3, 6) only
    reg6=1,                    # ct_frame_align returns on the first visible scanlines
    reg7=0x932,                # title menu: START lit, COOP idle, CONTINUE's no-save row
    reg8=3 + 16 * 1 + 256 * 0 + 4096 * 1,  # down to COOP, then past CONTINUE; up wraps once
    reg9=1 + 16 * 1 + 64 + 256 * 2,  # COOP begins, joins once; a save starts on CONTINUE
    reg10=0xfff,               # tall letters up, down and up again; the sprite moves; the glow steps
    reg11=0,
)

PHASES = [dict(frame=15, state=EXPECTED), dict(frame=40, state=EXPECTED_PHASE2),
          dict(frame=65, state=EXPECTED_PHASE3), dict(frame=105, state=EXPECTED_PHASE4),
          dict(frame=135, state=EXPECTED_PHASE5)]
PHASE_FRAMES = 140


def build_test(out_dir):
    from native import run, inspect_rom
    d = Path(out_dir)
    sources = stage(d)
    shutil.copyfile(CORE / "tests/core_test.c", d / "main.c")
    (d / "gfx.asm").write_text("")
    makefile(d, "CETRAS CORE TEST", 8, ["main.c"] + [s for s in sources if s.endswith(".c")],
             asmsrc=[s for s in sources if s.endswith(".asm")], sram=True)
    run(["make", "all"], d, timeout=300)
    return d / "game.sfc", inspect_rom(d / "game.sfc")


def test():
    import play
    with tempfile.TemporaryDirectory() as t:
        rom, report = build_test(t)
        case = dict(frames=PHASE_FRAMES, p1=[], p2=[], checks=PHASES)
        result = play.replay(rom, case)
        return dict(ok=not result["failures"], rom_bytes=report["bytes"],
                    failures=result["failures"], observed=result["last"])


if __name__ == "__main__":
    if sys.argv[1:] != ["test"]:
        sys.exit("usage: corelib.py test")
    try:
        out = test()
    except (OSError, ValueError) as exc:
        out = dict(ok=False, error=str(exc))
    print(json.dumps(out))
    sys.exit(0 if out["ok"] else 1)
