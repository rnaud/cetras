"""Play co-op Story across cold boots, then inspect the title in actual BG3 memory."""
import argparse
import json
from pathlib import Path
import struct
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools"))
from art import PANEL_CHARS, VRAM
from cartridge import audit, require, sha
from contract import BUTTONS, digest
from native import LUNA, run
from play import replay
from savecheck import BLANK, garage_image, garage_writes, record

NAMES = ["MONTMARTRE", "METRO LIGNE 4", "LA SEINE", "LES TOITS",
         "GARE DE LYON", "SOUS PARIS", "CHAMP DE MARS"]
TOTALS = [0, 7, 13, 19, 24, 29, 34, 39]


def full_slot(plan, n):
    """Expected record on a complete co-op run starting with empty SRAM."""
    cards = (1 << n) - 1
    lifetime = plan.get("gallery", {}).get("postcards") == "lifetime"
    return record(7, n, n, cards, TOTALS[n], 0, collection=cards if lifetime else None)


class Battery:
    """The entire persistent state between Luna processes is the exported .srm."""
    def __init__(self, image):
        self.image = image

    def options(self, folder):
        (folder / "in.srm").write_bytes(self.image)
        return ["--no-render", "--peek", "OAM:0:220", "--srm-in", folder / "in.srm",
                "--srm-out", folder / "out.srm"]

    def collect(self, folder, state):
        self.image = (folder / "out.srm").read_bytes()


def leg(route, n, clears):
    # Keep movement and combat inputs at their exact offsets from Start.
    start = 100 if n == 1 else clears[n-2] + 20
    stop = clears[n-1] + (350 if n == 7 else 12)
    shift = start - 100
    case = dict(frames=stop-shift)
    for key in ("p1", "p2", "checks"):
        case[key] = [dict(c, frame=c["frame"]-shift) for c in route[key]
                     if start <= c["frame"] < stop]
    if n > 1:
        require(case["p1"][0] == dict(frame=100, buttons=["start"]), "missing advance")
        case["p1"][0]["buttons"] = ["x", "start"]
        case["p2"][:0] = [dict(frame=100, buttons=["start"]), dict(frame=101, buttons=[])]
        case["checks"].insert(0, dict(frame=123, state=dict(
            district_no=n, players=2, practice=0, completed=(1 << (n-1))-1,
            album=(1 << (n-1))-1, rescued_total=TOTALS[n-1], difficulty=0, loading=0)))
    return case


def menu_start(rom):
    return 15 if " ct_banner\n" in rom.with_suffix(".sym").read_text() else 9


def title(rom, out, label, image, district, album, difficulty=0, choice=0):
    """Check displayed text and palette bits independently of the generated strips."""
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        (folder / "in.srm").write_bytes(image)
        events = [f"{50+i*3}:{BUTTONS['select']:x},{51+i*3}:0" for i in range(choice)]
        pad = ["--input", ",".join(events)] if events else []
        png = out / f"{label}.png"
        run([LUNA, "state", rom, "--until-frame", "92", "--srm-in", folder / "in.srm",
             "--srm-out", folder / "out.srm", "--screenshot", png, *pad,
             "--peek", f"VRAM:{VRAM['intro']+menu_start(rom)*32:x}:1c0", "--out", folder / "state.json"])
        require((folder / "out.srm").read_bytes() == image, "title changed the battery")
        raw = bytes.fromhex(json.loads((folder / "state.json").read_text())["peeks"][0]["bytes_hex"])
    words = struct.unpack("<224H", raw)
    rows = []
    illustrated = menu_start(rom) == 15
    for i in (0, 1, 2, 4, 5, 6):
        text = ""
        for word in words[i*32+3:i*32+29]:
            tile = word & 1023
            if illustrated and tile in (3,7,13,14,15,16):
                continue
            require(tile == 44 or 91 <= tile <= 127, f"{label}: invalid panel glyph {tile}")
            text += "." if tile == 44 else PANEL_CHARS[tile-91]
        rows.append(" ".join(text.split()))
    expected = [f"START PRACTICE {choice}" if choice else "START NEW STORY",
                NAMES[choice-1 if choice else 0], "L RESISTANCE R VETERAN"]
    if illustrated and not choice:
        expected[1] = ""
    if not district and illustrated:
        expected += ["", "P2 START TO JOIN", ""]
    elif not district:
        expected += ["NO SAVED STORY", "CLEAR A DISTRICT TO SAVE", "ONE POSTCARD PER DISTRICT"]
    else:
        mode = ["NORMAL", "RESISTANCE", "VETERAN"][difficulty]
        restart = district == 7
        action = "REPLAY" if restart else "RESUME"
        cards = "".join(str(k+1) if album & (1 << k) else "." for k in range(7))
        expected += [f"X START {action} {mode}",
                     "ALL DISTRICTS CLEAR" if restart else f"NEXT {district+1} {NAMES[district]}",
                     f"{TOTALS[district]} SAFE CARDS {cards}"]
        for k, word in enumerate(words[212:219]):
            require(word & 0xfc00 == (0x2400 if album & (1 << k) else 0x2000),
                    f"{label}: wrong card palette {k+1}")
    require(rows == expected, f"{label}: {rows} != {expected}")
    return dict(screen=rows, battery=sha(image), png=sha(png.read_bytes()), vram=sha(raw))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("package", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    out = args.output
    out.mkdir(parents=True, exist_ok=False)
    summary, rom, archive, report = audit(args.package)
    require("choices" in report["rom_assets"], "expected a checkpoint menu cartridge")
    attack = archive["campaign"]["stages"][1]["game"]["finale"].get("attack")
    filename = "arenas-team.json" if attack == "sequence" else "charges-team.json"
    route = json.loads((ROOT / "docs/replays" / filename).read_text())
    clears = [c["frame"] for c in route["checks"] if c["state"].get("clear") == 1]
    require(len(clears) == 7, "expected seven clears")
    battery = Battery(BLANK)
    runs, screens = [], {}
    screens["empty"] = title(rom, out, "empty", BLANK, 0, 0)
    # Existing v1 records with cut writes, non-contiguous cards and wraparound.
    old = json.loads((ROOT / "docs/paris-saves-evidence.json").read_text())["current"]
    cut = bytes.fromhex(old["checkpoints"][2]["snapshots"][8]) + BLANK[32:]
    screens["cut"] = title(rom, out, "cut", cut, 2, 3)
    mixed = record(7, 0, 6, 37, 34, 1) + record(7, 255, 5, 5, 29, 1) + BLANK[32:]
    screens["mixed"] = title(rom, out, "mixed", mixed, 6, 37, 1, 5)
    screens["corrupt"] = title(rom, out, "corrupt", mixed[:15] + bytes([mixed[15] ^ 1]) + mixed[16:], 5, 5, 1)
    veteran = record(7, 1, 7, 0, 39, 2) + BLANK[16:]
    screens["veteran"] = title(rom, out, "veteran", veteran, 7, 0, 2)
    for n in range(1, 8):
        case = leg(route, n, clears)
        (out / f"leg-{n}.json").write_text(json.dumps(case, indent=2) + "\n")
        before = battery.image
        result = replay(rom, case, trace=True, campaign=report["campaign"], review=battery, sprite_gate=True)
        require(not result["failures"] and not result["skipped"], f"district {n}: {result['failures'][:4]}")
        trace = result.pop("trace")
        expected = before
        if "gallery" in report["campaign"]:
            initial = next(iter(trace.values()))["garage_mask"]
            expected = garage_image(before, garage_writes(trace, initial))
        mask = (1 << n) - 1
        goal = full_slot(report["campaign"], n)
        i = (n % 2)*16
        require(battery.image == expected[:i] + goal + expected[i+16:], f"checkpoint {n}")
        require(result["last"]["clear"] and result["last"]["saved_clear"] == mask, "missing clear")
        if n == 7:
            require(result["last"]["ending_page"] == 3, "missing complete album ending")
        label = f"save-{n}"
        screens[label] = title(rom, out, label, battery.image, n, mask)
        runs.append(dict(district=n, replay=digest(case), battery_in=sha(before), battery_out=sha(battery.image),
                         ending_page=result["last"]["ending_page"], **{k:result[k] for k in
                         ("updates", "skipped", "checks", "peak_pcm", "sprites", "max_wait_scanline", "journey")}))
        print(f"District {n} passed", file=sys.stderr, flush=True)
    evidence = dict(ok=True, rom_sha256=summary["cartridge"]["sha256"], physical_console_tested=False,
                    emulator=run([LUNA, "--version"]).strip(), route=digest(route), runs=runs, screens=screens)
    print(json.dumps(evidence, indent=2))


if __name__ == "__main__":
    main()
