"""Exercise the native two-slot journal, including power loss between byte writes."""
import hashlib
import json
from pathlib import Path
import struct
import tempfile

from contract import BUTTONS, FIELDS, digest
from native import LUNA, run
from play import inputs, replay, symbols


# OpenSNES 0.56.0 sramSaveOffset: bank argument at 12,s, followed by
# the slow copy path and the WRAM -> SRAM MVN fast path. sramSave uses
# a different stack offset. Old releases did not ship SDK symbol names.
COPY = bytes.fromhex(
    "a30cf020c97ef0238504c2208602e600bba00000e220b7029f000070e8c8c400"
    "d0f48014e00020900280ddc2209818690000a8a50054707ec230a90000ab286b"
)
MOVE = COPY.index(bytes.fromhex("54707e"))
BLANK = bytes([255]) * 8192


def move_address(data):
    start = data.find(COPY)
    if start < 0 or data.count(COPY) != 1 or start // 32768 != (start+len(COPY)-1) // 32768:
        raise ValueError("expected one bank-local OpenSNES sramSaveOffset pattern")
    bank, offset = divmod(start + MOVE, 32768)
    return f"{bank | 128:02x}:{offset | 32768:04x}"


def record(count, sequence, district, album, total, level, *, collection=None):
    mask = (1 << district) - 1
    version, cards = 1, 0
    if collection is not None:
        if count != 7 or not 0 <= collection <= 127 or album & ~collection:
            raise ValueError("bad lifetime postcard mask")
        version, cards = 2, collection
    raw = bytes([67, 84, version, count, sequence & 255, district, mask, album, total, level,
                 cards, cards << 1, 0, 0])
    check = 0
    for byte in raw:
        check ^= byte
    return raw + bytes([check, check ^ 255])


def expected(saved, players):
    # A completed campaign resumes at a fresh first district. The checkpoint
    # itself remains visible in saved_clear until the next story clear.
    district = saved[5] if saved and saved[5] < saved[3] else 0
    return dict(title=0, loading=0, practice=0, district_no=district+1, players=players,
                completed=saved[6] if district else 0, album=saved[7] if district else 0,
                rescued_total=saved[8] if district else 0, saved_clear=saved[6] if saved else 0,
                difficulty=saved[9] if saved else 0)


def capture(rom, case, address, folder, gallery=False):
    # The emulator observes MVN once per byte, before the corresponding
    # store. The exported battery file supplies the final post-write image.
    initial, final = folder / "empty.srm", folder / "final.srm"
    initial.write_bytes(BLANK)
    state = folder / "writes.json"
    run([LUNA, "state", rom, "--until-frame", str(case["frames"]), "--no-render",
         "--srm-in", initial, "--srm-out", final, "--out", state,
         "--peek-at", address, "--peek", "70:0000:4c" if gallery else "70:0000:20", "--peek-at-out", folder/"writes.csv",
         *inputs(case)], timeout=120+case["frames"]//30)
    return json.loads(state.read_text()).get("peek_hits", []), final.read_bytes()


def garage_writes(trace, initial=0):
    """Locate each first boarding from the update trace, independently of SRAM."""
    mask = initial
    for frame, state in trace.items():
        now = state["garage_mask"]
        if mask == now:
            continue
        bit = now ^ mask
        if (bit & mask or bit & (bit - 1) or now > 63 or state["practice"]
                or state["run_mode"] or not state["driver"]):
            raise ValueError(f"invalid vehicle unlock at frame {frame}")
        mask = now
        yield frame, bit.bit_length()-1


def garage_image(image, writes):
    data = bytearray(image)
    for _, model in writes:
        data[64+model*2:66+model*2] = bytes([81+model, 174-model])
    return bytes(data)


def separate_garage(hits, final, trace):
    """Validate both stores for each new ride, keeping journal probes in order."""
    writes = list(garage_writes(trace))
    remaining = [(f, 64+model*2+j, v) for f, model in writes
                 for j, v in enumerate((81+model, 174-model))]
    expected = bytearray(BLANK[32:76])
    journal = []
    for hit in hits:
        data = bytes.fromhex(hit["peeks"][0]["bytes_hex"])
        if data[32:] != expected:
            raise ValueError("unexpected garage or score record before SRAM write")
        if remaining and hit["frame"] in (remaining[0][0]-1, remaining[0][0]):
            _, offset, value = remaining.pop(0)
            expected[offset-32] = value
        else:
            journal.append(dict(hit, peeks=[dict(bytes_hex=data[:32].hex())]))
    if remaining or final[32:] != garage_image(BLANK, writes)[32:]:
        raise ValueError("incomplete garage writes or damaged battery")
    return journal, final[:32] + BLANK[32:], writes


def transactions(hits, final, clears, levels, counts, *, lifetime=False):
    if not clears or len(clears) > len(counts):
        raise ValueError("expected a story recording clearing one campaign or a prefix")
    if len(final) != len(BLANK) or final[32:] != BLANK[32:]:
        raise ValueError("unexpected battery size or writes outside the journal")
    if len(hits) not in (16*len(clears), 17*len(clears)):
        raise ValueError(f"unexpected number of SRAM byte probes: {len(hits)}")
    width = len(hits)//len(clears)
    memory = bytearray(BLANK[:32])
    previous = None
    for i, clear in enumerate(clears):
        if clear["district"] != i+1 or clear["total"] != sum(counts[:i+1]):
            raise ValueError("expected ordered story clears with all rescues")
        # capture() starts from erased SRAM. On this first playthrough
        # the lifetime collection must match the current Story exactly.
        goal = record(len(counts), i+1, i+1, clear["album"], clear["total"], levels[i],
                      collection=clear["album"] if lifetime else None)
        start = 16 * ((i+1) % 2)
        ops = list(enumerate(goal))
        if width == 17:
            ops = [(0, 0), *ops[1:], (0, goal[0])]
        snapshots = []
        for j, (offset, value) in enumerate(ops):
            hit = hits[i*width+j]
            data = bytes.fromhex(hit["peeks"][0]["bytes_hex"])
            if hit["frame"] not in (clear["frame"]-1, clear["frame"]) or data != memory:
                raise ValueError(f"unexpected SRAM before district {i+1} write {j+1}")
            snapshots.append(data)
            memory[start+offset] = value
        after = (bytes.fromhex(hits[(i+1)*width]["peeks"][0]["bytes_hex"])
                 if i+1 < len(clears) else final[:32])
        if after != memory:
            raise ValueError(f"district {i+1} wrote an unexpected record")
        yield previous, goal, snapshots + [after]
        previous = goal


def boot(rom, folder, data, players, wanted):
    """New process and reset vector every time. Only battery bytes survive."""
    battery, output = folder/"input.srm", folder/"output.srm"
    state = folder/"boot.json"
    battery.write_bytes(data + BLANK[32:])
    _, table, _, words = symbols(rom)
    args = ["--input", f"70:{BUTTONS['x'] | BUTTONS['start']:x},71:0"]
    if players == 2:
        args += ["--input2", f"70:{BUTTONS['start']:x},71:0"]
    run([LUNA, "state", rom, "--until-frame", "130", "--no-render", "--srm-in", battery,
         "--srm-out", output, "--peek", table+f":{2*words:x}", "--out", state, *args])
    raw = bytes.fromhex(json.loads(state.read_text())["peeks"][0]["bytes_hex"])
    tick = dict(zip(FIELDS, struct.unpack(f"<{words}H", raw)))
    need = expected(wanted, players)
    got = {k:tick[k] for k in need}
    if got != need or not tick["ticks"] or tick["audio_faults"] or battery.read_bytes() != output.read_bytes():
        return dict(expected=need, actual=got, ticks=tick["ticks"], audio_faults=tick["audio_faults"],
                    battery_changed=battery.read_bytes() != output.read_bytes(), journal=data.hex())


def fixtures(counts):
    """Explicitly fabricated v1 records, separate from captured interruption images."""
    count = len(counts)
    old = record(count, 255, 1, 1, counts[0], 1)
    new = record(count, 0, 2, 2, sum(counts[:2]), 2)
    yield "rollover", new + old, new
    yield "rollover-reversed", old + new, new
    yield "bad-checksum", old + new[:-1] + bytes([new[-1]^1]), old
    yield "impossible-total", record(count, 0, 2, 2, sum(counts[:2])-1, 2) + old, old
    yield "invalid-album", record(count, 0, 2, 4, sum(counts[:2]), 2) + old, old
    if count >= 3:
        # Reconstruct the exact v1 interruption from an all-cards route.
        first = record(count, 1, 1, 1, counts[0], 0)
        second = record(count, 2, 2, 3, sum(counts[:2]), 0)
        third = record(count, 3, 3, 7, sum(counts[:3]), 0)
        yield "v1-third-clear-cut-8", second + third[:8] + first[8:], second
    yield "erased", BLANK[:32], None
    yield "zeroed", bytes(32), None


def verify(rom, archive, report, case, full):
    stages = archive.get("campaign", {}).get("stages", [])
    if len(stages) < 2 or any("convoy" not in s["game"].get("patrol", {}) for s in stages):
        raise ValueError("saves requires a linked convoy campaign with battery SRAM")
    counts = [len(stage["game"]["rescue"]) for stage in stages]
    address = move_address(rom.read_bytes())
    route = replay(rom, case, trace=True, campaign=report["campaign"], sprite_gate=True)
    trace = route.pop("trace")
    clears = route.get("journey", {}).get("clears", [])
    if route["failures"] or not clears or any(trace[c["frame"]]["practice"] for c in clears):
        raise ValueError(f"need a passing story clear replay: {route['failures'][:3]}")
    if full and len(clears) != len(counts):
        raise ValueError("--all-districts requires a complete campaign")
    levels = [trace[c["frame"]]["difficulty"] for c in clears]
    failures, records = [], []
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        gallery = "gallery" in report["campaign"]
        hits, final = capture(rom, case, address, folder, gallery)
        journal, writes = final, []
        if gallery:
            hits, journal, writes = separate_garage(hits, final, trace)
        lifetime = report["campaign"].get("gallery", {}).get("postcards") == "lifetime"
        commits = transactions(hits, journal, clears, levels, counts, lifetime=lifetime)
        for i, (prior, goal, images) in enumerate(commits):
            players = clears[i]["players"]
            failed = []
            for n, image in enumerate(images):
                error = boot(rom, folder, image, players, goal if n == len(images)-1 else prior)
                if error:
                    failures.append(dict(district=i+1, after_bytes=n, **error))
                    failed.append(n)
            records.append(dict(**clears[i], difficulty=levels[i], writes=len(images)-1,
                                snapshots=[data.hex() for data in images], failed_cuts=failed))
        for name, data, wanted in fixtures(counts):
            error = boot(rom, folder, data, 1, wanted)
            if error:
                failures.append(dict(fixture=name, **error))
    return dict(ok=not failures, emulator=run([LUNA, "--version"]).strip(),
                rom_sha256=report["sha256"], physical_console_tested=False,
                input_sha256=digest(case), probe=address, sram_sha256=hashlib.sha256(final).hexdigest(),
                replay={k:route[k] for k in ("updates","checks","skipped","max_wait_scanline",
                                             "peak_pcm","sprites","journey")},
                **(dict(garage_writes=writes) if gallery else {}),
                checkpoints=records, checkpoint_boots=len(hits)+len(records),
                fixtures=[name for name, _, _ in fixtures(counts)], failures=failures)
