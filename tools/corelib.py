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
    for src in sorted((CORE / "src").glob("*.c")):
        shutil.copyfile(src, d / src.name)
        sources.append(src.name)
    return sources


def makefile(d, title, banks, csrc, asmsrc=("gfx.asm",), modules=("console", "dma", "sprite", "input",
             "background", "audio"), sram=False, fastrom=False):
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
)


def build_test(out_dir):
    from native import run, inspect_rom
    d = Path(out_dir)
    sources = stage(d)
    shutil.copyfile(CORE / "tests/core_test.c", d / "main.c")
    (d / "gfx.asm").write_text("")
    makefile(d, "CETRAS CORE TEST", 8, ["main.c"] + sources, asmsrc=(), sram=True)
    run(["make", "all"], d, timeout=300)
    return d / "game.sfc", inspect_rom(d / "game.sfc")


def test():
    import play
    with tempfile.TemporaryDirectory() as t:
        rom, report = build_test(t)
        case = dict(frames=20, p1=[], p2=[], checks=[dict(frame=15, state=EXPECTED)])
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
