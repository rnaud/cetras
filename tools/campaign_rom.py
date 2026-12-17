"""Generate a single street runtime with switchable district data."""
from art import VRAM, roof_tiles
from campaign import assemble, snapshot
from native import route_data
from score import cue_tables, music_bank
from streampack import asset_items, depth

CHUNK = 4096


def transfers(blobs):
    """One DMA per blanked frame. Addresses are words, offsets are bytes."""
    for name, word in VRAM.items():
        size = len(blobs[name])
        for start in range(0, size, CHUNK):
            yield name, start, word + start // 2, min(size - start, CHUNK)
    yield "colors", 0, 0, len(blobs["colors"])


def check_profile(stages):
    """Keep the first stage's feature set and actor format in one C translation unit."""
    first, boot = stages[0]
    if not 2 <= len(stages) <= 7:
        raise ValueError("$.stages: native campaign requires 2..7 districts")
    linked = "convoy" in first.get("patrol", {})
    if not all(k in first for k in ("score", "vehicle", "finale")) or ("hoist" not in boot and not linked):
        raise ValueError("$.stages[0]: expected the score, vehicle, finale and lift profile")
    for i, (game, blobs) in enumerate(stages):
        prefix = f"$.stages[{i}]"
        if linked:
            if "convoy" not in game.get("patrol", {}) or "finale" not in game or "score" not in game:
                raise ValueError(f"{prefix}: linked patrol needs convoy, finale and music")
            if game["finale"]["rush"] != first["finale"]["rush"]:
                raise ValueError(f"{prefix}: rush path length must be shared")
            attached = "component" in game["finale"]
            prompts = 8 + 3 * attached + 6 * ("attack" in game["finale"])
            if (len(blobs["machine"]) != (33 if attached else 30) * 512 or
                    len(blobs["warnings"]) != prompts * 24):
                raise ValueError(f"{prefix}.finale: inconsistent pose or prompt size")
        elif "patrol" in game:
            raise ValueError(f"{prefix}: patrol currently requires a standalone build")
        section = game.get("sections", {})
        if "circuit" in game or not all(k in section for k in ("room", "sky_travel", "upper_rescues")):
            raise ValueError(f"{prefix}: expected a street with room, parallax and upper rescues")
        if section.get("tile_storage") != "shared" or not depth(blobs):
            raise ValueError(f"{prefix}: use shared tile storage with streamed rows")
        if not set(blobs) <= set(boot):
            raise ValueError(f"{prefix}: first district needs to cover all asset slots")
        if "tops0" not in blobs or "cast" not in game["animation"]:
            raise ValueError(f"{prefix}: expected a 40- or 48-pixel cast")
        shared = ("movement", "animation", "palettes")
        for key in shared if linked else (*shared, "vehicle", "finale"):
            if key in game and game[key] != first.get(key):
                raise ValueError(f"{prefix}.{key}: incompatible with first district")
        if "score" in game:
            for key, data in music_bank(game["score"]).items():
                if data != blobs.get(key):
                    raise ValueError(f"{prefix}.score: {key} differs from compiled music")
        elif "phrases" in blobs:
            raise ValueError(f"{prefix}.score: unexpected timeline without score")
        for key in ("tone", "reed", "bass", "brush"):
            if key in blobs and blobs[key] != boot[key]:
                raise ValueError(f"{prefix}.{key}: sample bank must be shared")


def dispatch(function, bodies):
    lines = [f"static void {function}(u16 index) {{", "switch (index) {"]
    for i, body in enumerate(bodies):
        lines += [f"case {i}:", *body, "break;"]
    return lines + ["}", "}"]


class Bundle:
    def __init__(self, project, spec):
        self._load(snapshot(project, spec), project / "art")

    @classmethod
    def restore(cls, source, *, art=None, restored=None):
        if (art is None) == (restored is None):
            raise ValueError("choose archived ROM assets or project art")
        bundle = cls.__new__(cls)
        bundle._load(source, art, restored)
        return bundle

    def _load(self, source, art, restored=None):
        self.source = source
        spec = source["spec"]
        self.stages = []
        self.report = assemble(source, art, self.stages, restored=restored)
        check_profile(self.stages)
        used = self.report["asset_banks"] + spec["reserve_banks"]
        self.banks = 1 << (used - 1).bit_length()
        self.payload, locations, self.sources = {}, {}, []
        self.moves = []
        for i, (game, blobs) in enumerate(self.stages):
            names = {}
            for key, data in asset_items(blobs):
                if data not in locations:
                    label = f"d{i}_{key}" if i else key
                    self.payload[label] = data
                    locations[data] = label
                names[key] = locations[data]
            self.sources.append(names)
            self.moves.append(list(transfers(blobs)))
        if any(k != name for k, name in self.sources[0].items()):
            raise ValueError("$.stages[0]: duplicate boot symbols")
        if sum(map(len, self.payload.values())) != self.report["asset_bytes"]:
            raise ValueError("campaign payload disagrees with asset plan")
        self.parts = max(map(len, self.moves))
        self.report.update(rom_banks=self.banks, max_load_dma=CHUNK,
                           load_frames=self.parts + 3, stage_loads=[
                               dict(transfers=len(m), bytes=sum(n for _, _, _, n in m))
                               for m in self.moves
                           ])

    def bindings(self):
        """Bind addresses once per load, before defining the aliases used by gameplay."""
        lines = ["#define HAS_CAMPAIGN 1", f"#define TOTAL_DISTRICTS {len(self.stages)}",
                 f"#define LOAD_PARTS {self.parts}"]
        if any("countdowns" in stage for stage in self.source["spec"]["stages"]):
            lines.append("#define HAS_COUNTDOWNS 1")
        aliases = []
        blocks = [[] for _ in self.stages]
        for key in self.sources[0]:
            labels = [names.get(key, key) for names in self.sources]
            if all(label == key for label in labels):
                continue
            kind = "const u16" if key == "striprefs" else "u8"
            if key in ("hoist", "boardable", "phrases"):
                kind = "const u8"
            lines.append(f"{kind} *rom_{key};")
            aliases.append(f"#define ct_{key} rom_{key}")
            for body, label in zip(blocks, labels):
                body.append(f"rom_{key} = ct_{label};")
        return lines + dispatch("bind_assets", blocks) + aliases

    def constants(self):
        if "patrol" in self.stages[0][0]:
            from convoy import actors
            return dict(guard_top=38, guard_capacity=max(len(actors(g["patrol"])) for g, _ in self.stages))
        return dict(guard_top=38 + max(len(roof_tiles(b)) for _, b in self.stages))

    def selectors(self):
        values, arrays, roofs = [], [], []
        for i, (g, blobs) in enumerate(self.stages):
            stage = self.source["spec"]["stages"][i]
            if "signals" in self.payload and "fronts" not in stage:
                stage = dict(stage, fronts=[])
            params, tables, offsets = route_data(g, blobs, stage, "rescue_index" in self.source["spec"])
            if "convoy" in g.get("patrol", {}):
                params.update({"car_" + k: v for k, v in g["vehicle"].items()})
                params.update({"boss_" + k: g["finale"][k]
                               for k in ("hp", "bell", "rush", "stall", "reverse")})
            room = g["sections"]["room"]
            left, right, top = room["ledge"]
            params.update(card_x=(left + right) // 2, card_y=top, door_hold=room["hold"],
                          stage_vehicle=int("vehicle" in g), stage_finale=int("finale" in g),
                          stage_score=int("score" in g), stage_lift=int("hoist" in blobs))
            if "hoist" in blobs:
                lift = g["sections"]["hoist"]
                params.update(deck_goal=g["rescue"].index(lift["rescue"]) + 1,
                              deck_x=lift["center"], deck_high=lift["high"],
                              deck_label=len(blobs["labels"]) // 24 - 6)
            for key, data in asset_items(blobs):
                params[key + "_size"] = len(data)
            values.append(params)
            # Silent districts never schedule a lane. As with other absent
            # assets they still need legal fallback pointers at load time.
            score = g.get("score", self.stages[0][0]["score"])
            arrays.append(dict(tables, sky_offsets=offsets, **cue_tables(score)))
            parts = [f"sprite({38+j},car+{dx},cy,{tile},2,1);"
                     for j, (dx, tile) in enumerate([] if "patrol" in g else roof_tiles(blobs))]
            if parts:
                roofs.append("if (stage_index == %d) { %s }" % (i, " ".join(parts)))
        lines = ["#undef DRAW_ROOF", "#define DRAW_ROOF " + " ".join(roofs)]
        bodies = [[] for _ in self.stages]
        aliases = []
        for key, default in values[0].items():
            choices = [row.get(key, default) for row in values]
            if len(set(choices)) == 1 and not key.startswith("stage_"):
                continue
            # Signed shorts preserve world-coordinate comparisons at the left edge.
            kind = "u16" if key.endswith("_size") else "s16"
            lines.append(f"{kind} st_{key};")
            aliases.extend([f"#undef {key.upper()}", f"#define {key.upper()} st_{key}"])
            for body, choice in zip(bodies, choices):
                body.append(f"st_{key} = {choice};")
        for name, initial in arrays[0].items():
            if all(row[name] == initial for row in arrays):
                continue
            kind = "u16" if name == "sky_offsets" or name.startswith("cue_") else "s16"
            lines.append(f"const {kind} *st_{name};")
            aliases.append(f"#define {name} st_{name}")
            for i, (body, row) in enumerate(zip(bodies, arrays)):
                src = f"d{i}_{name}" if i else name
                if i:
                    data = ",".join(map(str, row[name]))
                    lines.append(f"const {kind} {src}[]={{" + data + "};")
                body.append(f"st_{name} = {src};")
        lines += dispatch("bind_route", bodies) + aliases
        loads = []
        for moves in self.moves:
            block = ["switch (part) {"]
            for j, (key, start, dest, size) in enumerate(moves):
                op = "dmaCopyCGram" if key == "colors" else "dmaCopyVram"
                block.append(f"case {j}: {op}(ct_{key}+{start},{dest},{size}); break;")
            loads.append(block + ["}"])
        lines += ["static void upload_part(u16 index, u16 part) {", "switch (index) {"]
        for i, body in enumerate(loads):
            lines += [f"case {i}:", *body, "break;"]
        return lines + ["}", "}"]
