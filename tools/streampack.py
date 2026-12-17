"""Shared BG1 rows and bank-local column transfers for a 33-column scroll ring."""
from struct import pack, unpack_from


ROWS = 18
SLOTS = 33
TILE = 32
COLUMN_BYTES = ROWS * TILE
MAP_BYTES = ROWS * 2
BANK = 32768
TILE_CAPACITY = ROWS * SLOTS  # Tile 0 is an additional transparent tile.
BLANK = bytes(TILE)


def asset_items(blobs):
    for key, data in blobs.items():
        if key not in ("sources", "resident_rows"):
            yield key, data


def depth(blobs):
    return ROWS - len(blobs.get("resident_rows", b""))


def choose_rows(columns):
    """Share the cheapest remaining row while the full ring still fits."""
    patterns = [set(row) - {BLANK} for row in zip(*columns)]
    if len(set.union(*patterns)) <= TILE_CAPACITY:
        return list(range(ROWS))
    free = set(range(ROWS))
    pool = set()
    while free:
        cost, row = min((len(patterns[i] - pool), i) for i in free)
        if len(pool) + cost + (len(free) - 1) * SLOTS > TILE_CAPACITY:
            break
        free.remove(row)
        pool.update(patterns[row])
    return [i for i in range(ROWS) if i not in free]


def compact(blobs):
    """Convert page-aligned artwork once, before linking. Never decompress in VBlank."""
    columns = []
    for source in blobs["sources"]:
        page = blobs[f"panel{source}"] if source else blobs["street"][TILE:]
        for start in range(0, 32 * COLUMN_BYTES, COLUMN_BYTES):
            columns.append(tuple(page[j:j + TILE] for j in range(start, start + COLUMN_BYTES, TILE)))
    original_maps = blobs["columns"] + blobs.get("morecolumns", b"")
    fixed = choose_rows(columns)
    blobs["resident_rows"] = bytes(fixed)
    moving = depth(blobs)
    size = moving * TILE
    # Tile zero, then 33 equally sized DMA slots, then the permanent tiles.
    boot = bytearray(TILE + SLOTS * size)
    permanent = {BLANK: 0}
    locations = {}
    blocks = []
    refs = bytearray()
    maps = bytearray()
    initial = bytearray(4096)
    for n, column in enumerate(columns):
        data = bytearray()
        for row, pixels in enumerate(column):
            if row in fixed:
                if pixels not in permanent:
                    permanent[pixels] = len(boot) // TILE
                    boot.extend(pixels)
                tile = permanent[pixels]
            else:
                tile = 1 + (n % SLOTS) * moving + len(data) // TILE
                data.extend(pixels)
            attributes = unpack_from("<H", original_maps, len(maps))[0] & 0xfc00
            entry = pack("<H", attributes | tile)
            maps.extend(entry)
            if n < SLOTS:
                start = map_offset(n, row)
                initial[start:start + 2] = entry
        if not moving:
            continue
        key = bytes(data)
        if n < SLOTS:
            start = TILE + n * size
            boot[start:start + size] = key
            locations.setdefault(key, start // TILE)
        elif key not in locations:
            if not blocks or len(blocks[-1]) + size > BANK:
                blocks.append(bytearray())
            # The high six bits select a block. The low ten are an offset
            # in tiles from its start. Block zero points into the boot image.
            locations[key] = (len(blocks) << 10) | (len(blocks[-1]) // TILE)
            blocks[-1].extend(key)
        refs.extend(pack("<H", locations[key]))
    for name in list(blobs):
        if name.startswith("panel"):
            del blobs[name]
    blobs["street"] = bytes(boot)
    blobs["streetmap"] = bytes(initial)
    blobs["columns"] = bytes(maps[:512 * MAP_BYTES])
    if len(maps) > 512 * MAP_BYTES:
        blobs["morecolumns"] = bytes(maps[512 * MAP_BYTES:])
    if moving:
        blobs["striprefs"] = bytes(refs)
    for i, block in enumerate(blocks, 1):
        blobs[f"strip{i}"] = bytes(block)
    verify(blobs, columns, original_maps)


def map_offset(n, row):
    # Two 32x32 tile maps. The street begins ten rows below the top edge.
    return 2 * (((n & 32) << 5) + 320 + row * 32 + (n & 31))


def transfer(blobs, n):
    """Resolve a packed column pointer in the same units as the generated C."""
    size = depth(blobs) * TILE
    if not size:
        return b""
    ref = unpack_from("<H", blobs["striprefs"], n * 2)[0]
    block, tile = divmod(ref, 1024)
    source = blobs[f"strip{block}"] if block else blobs["street"]
    offset = tile * TILE
    if offset + size > min(BANK, len(source)):
        raise ValueError(f"column {n}: pattern transfer crosses source boundary")
    return source[offset:offset + size]


def verify(blobs, columns, original_maps):
    """Prove every streamed write stays in its slot and reproduces the source."""
    boot = blobs["street"]
    if boot[:TILE] != BLANK or len(boot) > (TILE_CAPACITY + 1) * TILE:
        raise ValueError("invalid resident street tile allocation")
    moving = depth(blobs)
    fixed = blobs["resident_rows"]
    maps = blobs["columns"] + blobs.get("morecolumns", b"")
    for n, column in enumerate(columns):
        data = transfer(blobs, n)
        first = 1 + n % SLOTS * moving
        if n < SLOTS and boot[first * TILE:(first + moving) * TILE] != data:
            raise ValueError(f"column {n}: boot patterns differ")
        for row, expected in enumerate(column):
            pos = n * MAP_BYTES + 2 * row
            entry = unpack_from("<H", maps, pos)[0]
            if n < SLOTS and entry != unpack_from("<H", blobs["streetmap"], map_offset(n, row))[0]:
                raise ValueError(f"column {n}: boot map differs")
            tile = entry & 1023
            if row in fixed:
                if 0 < tile <= SLOTS * moving:
                    raise ValueError(f"column {n}: resident tile in scroll ring")
                actual = boot[tile * TILE:(tile + 1) * TILE]
            else:
                if not first <= tile < first + moving:
                    raise ValueError(f"column {n}: tile aliases another slot")
                start = (tile - first) * TILE
                actual = data[start:start + TILE]
            if actual != expected or (entry ^ unpack_from("<H", original_maps, pos)[0]) & 0xfc00:
                raise ValueError(f"column {n}, row {row}: packed artwork differs")


def describe(blobs):
    fixed = blobs["resident_rows"]
    moving = depth(blobs)
    return dict(
        resident_rows=list(fixed),
        resident_tiles=len(blobs["street"]) // TILE - SLOTS * moving - 1,
        transfer_bytes=moving * TILE,
        pattern_blocks=sum(key.startswith("strip") and key != "striprefs" for key in blobs),
        pointers_bytes=len(blobs.get("striprefs", b"")),
        verified_columns=len(blobs["sources"]) * 32,
    )


def bank_plan(items):
    """Place indivisible assets by descending size. Model only asset banks."""
    free = []
    placement = {}
    for key, data in sorted(items, key=lambda item: (-len(item[1]), item[0])):
        size = len(data)
        if not 0 < size <= BANK:
            raise ValueError(f"{key}: asset must occupy 1..{BANK} bytes")
        target = next((i for i, left in enumerate(free) if left >= size), len(free))
        if target == len(free):
            free.append(BANK)
        placement[key] = dict(bank=target, offset=BANK - free[target], bytes=size)
        free[target] -= size
    return free, placement


def lookup(blobs):
    """Resolve a 16-bit tile reference to one far pointer before VBlank."""
    if not depth(blobs):
        return []
    lines = [
        "static u8 *column_data(u16 n) {",
        "    u16 ref, offset;",
        "    ref = ct_striprefs[n];",
        "    offset = (ref & 1023) << 5;",
        "    switch (ref >> 10) {",
    ]
    for i in range(1, describe(blobs)["pattern_blocks"] + 1):
        lines.append(f"    case {i}: return ct_strip{i} + offset;")
    return lines + ["    }", "    return ct_street + offset;", "}"]
