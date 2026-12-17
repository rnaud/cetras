"""Plan opt-in native resources. No assumptions about arbitrary register writes."""
from hashlib import sha256

# Bounds and placements are in the named hardware unit, never a byte offset.
POOLS = {"vram": ("word", 32768), "cgram": ("color", 256),
         "oam": ("slot", 128), "channels": ("channel", 8)}


def memory_size(item, sizes, path):
    names = item.get("assets", [])
    if not names and ("skip_bytes" in item or "take_bytes" in item):
        raise ValueError(f"{path}: slices require assets")
    skip = item.get("skip_bytes", 0)
    largest = 0
    for i, name in enumerate(names):
        here = f"{path}.assets[{i}]"
        if name not in sizes:
            raise ValueError(f"{here}: missing art/{name}.bin")
        if name in names[:i]:
            raise ValueError(f"{here}: duplicate {name}")
        count = item.get("take_bytes", sizes[name] - skip)
        if count <= 0 or count % 2 or skip + count > sizes[name]:
            raise ValueError(f"{here}: need a positive even transfer inside {name} ({sizes[name]} bytes)")
        largest = max(count, largest)
    size = item.get("bytes", largest)
    if not size or size % 2 or size < largest:
        raise ValueError(f"{path}.bytes: reserve a positive even size of at least {max(largest, 2)} bytes")
    return size


def first_fit(spans, length, align, capacity):
    start = 0
    for low, high, _ in sorted(spans):
        if start + length <= low:
            break
        start = (high + align - 1) // align * align
    if start + length <= capacity:
        return start


class Overlap(ValueError):
    def __init__(self, path, pool, unit, current, prior):
        start, end, name = current
        low, high, other = prior
        super().__init__(f"{path}: {name} [{start},{end}) overlaps {other} [{low},{high})")
        self.issue = dict(code="layout.overlap", path=path, pool=pool, unit=unit,
                          spans=[dict(owner=n, start=a, end=b) for a, b, n in (current, prior)])


def allocate(pool, items, sizes, owners):
    unit, capacity = POOLS[pool]
    spans, resolved = [], {}
    # Fixed declarations win even when written after an automatic request.
    for i, item in sorted(enumerate(items), key=lambda t: unit not in t[1]):
        name = item["owner"]
        path = f"$.native.layout.{pool}[{i}]"
        if name in owners:
            raise ValueError(f"{path}.owner: duplicate {name}, already in {owners[name]}")
        owners[name] = pool
        row = dict(item)
        if pool in ("vram", "cgram"):
            row["bytes"] = memory_size(item, sizes, path)
            length = row["bytes"] // 2
        else:
            length = item.get("slots", 1)
        align = item.get("align", 1)
        if align & (align - 1):
            raise ValueError(f"{path}.align: expected a power of two in {unit}s")
        available = first_fit(spans, length, align, capacity)
        start = item.get(unit, available)
        here = f"{path}.{unit}: {name}"
        if start is None:
            raise ValueError(f"{here} needs {length} contiguous {unit}s aligned to {align}")
        end = start + length
        if start % align or end > capacity:
            raise ValueError(f"{here} [{start},{end}) must align to {align} and fit in [0,{capacity})")
        for low, high, other in spans:
            if low < end and start < high:
                raise Overlap(f"{path}.{unit}", pool, unit, (start, end, name), (low, high, other))
        spans.append((start, end, name))
        row.update({unit: start, "automatic": unit not in item})
        resolved[name] = row
    used = sum(high - low for low, high, _ in spans)
    return dict(unit=unit, capacity=capacity, used=used, free=capacity-used,
                regions=[resolved[item["owner"]] for item in items])


def plan(layout, sizes):
    owners = {}
    result = dict(version=1, basis="declared")
    for pool in POOLS:
        if pool in layout:
            result[pool] = allocate(pool, layout[pool], sizes, owners)
    if "vblank" in layout:
        schedule = layout["vblank"]
        total = schedule["oam_bytes"]
        for i, transfer in enumerate(schedule["uploads"]):
            path = f"$.native.layout.vblank.uploads[{i}]"
            name = transfer["owner"]
            if owners.get(name) not in ("vram", "cgram"):
                raise ValueError(f"{path}.owner: {name} needs a VRAM or CGRAM region")
            target = next(r for r in result[owners[name]]["regions"] if r["owner"] == name)
            size, offset = transfer["bytes"], transfer.get("offset_bytes", 0)
            if size % 2 or offset % 2 or size + offset > target["bytes"]:
                raise ValueError(f"{path}: expected whole words within {name} ({target['bytes']} bytes)")
            if "asset" in transfer and sizes.get(transfer["asset"], 0) < size:
                raise ValueError(f"{path}.asset: need {size} bytes in art/{transfer['asset']}.bin")
            total += size
        left = schedule["limit_bytes"] - total
        if left < 0:
            raise ValueError(f"$.native.layout.vblank: {total} payload bytes exceed project limit by {-left}")
        result["vblank"] = dict(schedule, payload_bytes=total, remaining_bytes=left)
    return result


def constants(plan):
    output = {}
    for pool, (unit, _) in POOLS.items():
        for row in plan.get(pool, {}).get("regions", []):
            prefix = "CT_HW_" + row["owner"].upper() + "_"
            for key in (unit, "bytes", "slots"):
                if key in row:
                    output[prefix + key.upper()] = row[key]
    return output


def probes(requests, report, blobs, frames):
    """Select declared slices for Luna. Limit the per-frame trace volume."""
    regions = report.get("resources", {}).get("vram", {}).get("regions", [])
    result = []
    for request in requests:
        owner, _, asset = request.partition("=")
        row = next((r for r in regions if r["owner"] == owner), None)
        if not row or asset not in row.get("assets", []):
            raise ValueError(f"--check-vram {request}: expected a declared native OWNER=ASSET")
        start = row.get("skip_bytes", 0)
        data = blobs[asset][start:start + row.get("take_bytes", len(blobs[asset]))]
        result.append((owner, asset, row["word"], data))
    if len(result) > 6 or frames * sum(len(p[3]) for p in result) > 4194304:
        raise ValueError("--check-vram: use fewer regions or a shorter replay (6 regions, 4 MiB trace limit)")
    return result


def compare(probes, hit):
    checks = []
    for index, (owner, asset, word, expected) in enumerate(probes, 1):
        if index >= len(hit["peeks"]):
            raise ValueError(f"{owner}: missing VRAM probe")
        actual = bytes.fromhex(hit["peeks"][index]["bytes_hex"])
        checks.append(dict(owner=owner, asset=asset, word=word, bytes=len(expected),
                           frame=hit["frame"], ok=actual == expected,
                           expected_sha256=sha256(expected).hexdigest(),
                           observed_sha256=sha256(actual).hexdigest()))
    return checks


def plan_scene(game, blobs, vram_map):
    """Build a unified owner-attributed hardware plan for a shared scene cartridge."""
    spec = game["scene"]
    gfx = spec.get("graphics", {})
    sizes = {k: len(v) for k, v in blobs.items() if isinstance(v, (bytes, bytearray))}
    vram_items = []
    for key, word in sorted(vram_map.items(), key=lambda kv: kv[1]):
        if key in sizes:
            vram_items.append(dict(owner=key, word=word, bytes=sizes[key]))
    cgram_items = [
        dict(owner="bg_palettes", color=0, bytes=256),
        dict(owner="obj_palettes", color=128, bytes=256),
    ]
    n_entities = len(spec["entities"])
    n_goal = spec["objective"]["collect"]
    oam_items = [
        dict(owner="players", slot=0, slots=10),
        dict(owner="entities", slot=10, slots=max(1, n_entities)),
        dict(owner="hud_hearts", slot=20, slots=3),
    ]
    if n_goal:
        oam_items.append(dict(owner="hud_goal", slot=23, slots=n_goal))
    if "particles" in gfx:
        oam_items.append(dict(owner="particles", slot=33, slots=gfx["particles"]["count"]))
    if gfx.get("attachments"):
        oam_items.append(dict(owner="attachments", slot=39, slots=len(gfx["attachments"])))
    channels = [dict(owner="opensnes", channel=0, mode="dma")]
    if "water" in gfx:
        channels.append(dict(owner="scene_water", channel=5, mode="hdma"))
    layout = dict(
        version=1,
        vram=vram_items,
        cgram=cgram_items,
        oam=oam_items,
        channels=channels,
        vblank=dict(limit_bytes=2048, oam_bytes=544, uploads=[]),
    )
    return plan(layout, sizes)


def repair_overlap(layout, sizes, error):
    """Propose non-overlapping relocations across VRAM, CGRAM, OAM, or DMA/HDMA channels."""
    from copy import deepcopy
    issue = error.issue
    pool = issue["pool"]
    unit = issue["unit"]
    proposals = []
    for span in issue["spans"]:
        owner = span["owner"]
        rows = deepcopy(layout[pool])
        row = next((r for r in rows if r["owner"] == owner), None)
        if not row or unit not in row:
            continue
        del row[unit]
        candidate = dict(layout, **{pool: rows})
        try:
            resolved = plan(candidate, sizes)
        except ValueError:
            continue
        regions = resolved[pool]["regions"]
        target = next(r for r in regions if r["owner"] == owner)
        if target[unit] == span["start"]:
            continue
        entry = dict(
            pool=pool,
            owner=owner,
            unit=unit,
            **{unit: target[unit]},
            placements={r["owner"]: r[unit] for r in regions},
            macro="CT_HW_" + owner.upper() + "_" + unit.upper(),
            rows=rows,
        )
        if "bytes" in target:
            entry["bytes"] = target["bytes"]
        if "slots" in target:
            entry["slots"] = target["slots"]
        proposals.append(entry)
    return proposals
