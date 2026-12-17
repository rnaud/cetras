"""Reconstruct the same district budgets from source assets and cartridge bytes."""
import circuit
import resources_snes
import scene
import scene_fx
import scene_world
import motion
import score
import streampack
from art import roof_tiles, VRAM, MAP_BYTES, SLOTS as STREET_SLOTS
from contract import digest
from native import rom_banks


def scene_report(game):
    report = scene.describe(game)
    if "components" in game["scene"]:
        report["library_sha256"] = digest(game["scene"]["components"])
    return report


def describe(game, blobs, district):
    if "native" in game:
        result = dict(revision=digest(game), native=game["native"], vram_bytes=None,
                      stream=dict(rom_banks=game["native"]["banks"],
                                  rom_data_bytes=sum(map(len, blobs.values()))))
        if "layout" in game["native"]:
            sizes = {key: len(data) for key, data in blobs.items()}
            result["resources"] = resources_snes.plan(game["native"]["layout"], sizes)
            result["vram_bytes"] = result["resources"]["vram"]["used"] * 2
        return result
    sizes = {k: len(blobs[k]) for k in VRAM}
    result = dict(
        revision=digest(game), vram_bytes=sum(sizes.values()), banks=sizes, **district
    )
    pattern_bytes = streampack.depth(blobs) * streampack.TILE
    result["stream"] = dict(
        pages=len(blobs["sources"]),
        unique_pages=len(set(blobs["sources"])),
        rom_banks=rom_banks(blobs),
        slots=STREET_SLOTS,
        column_bytes=pattern_bytes + MAP_BYTES,
        max_scroll_bytes=pattern_bytes
        + MAP_BYTES
        + 24
        + (64 if "vehicle" in game else 0),
        rom_data_bytes=sum(len(v) for _, v in streampack.asset_items(blobs)),
    )
    if "resident_rows" in blobs:
        result["stream"]["sharing"] = streampack.describe(blobs)
    if "hoist" in blobs:
        h = game["sections"]["hoist"]
        result["hoist"] = dict(
            center=h["center"], rescue=h["rescue"], period=len(blobs["hoist"]),
            boarding_phases=[i for i, ok in enumerate(blobs["boardable"]) if ok],
            width=48, high=h["high"], low=h["low"], objects=6, tiles=[172, 173, 174],
        )
    if "scene" in game:
        result["scene"] = scene_report(game)
        gfx = scene_fx.describe(game)
        if gfx:
            result["graphics"] = gfx
        world = scene_world.describe(game)
        if world:
            result["world"] = world
        result["resources"] = resources_snes.plan_scene(game, blobs, VRAM)
    if "circuit" in game:
        result["circuit"] = circuit.describe(game)
    if "score" in game:
        result["score"] = score.describe(game["score"], blobs=blobs)
    if "motion0" in blobs:
        specials = "specials" in game.get("patrol", {})
        height = game["animation"].get("height", 32)
        transfer = 16 * height
        count = len(motion.pose_order(game)) + int("vehicle" in game)
        if "runner" in blobs:
            result["courier"] = dict(slot=28, bytes=len(blobs["runner"]), peak_transfer=512,
                                     additional_vram_bytes=0, restored_cell=0, walking_cells=8)
        if "wall" in blobs:
            result["barrier"] = dict(bytes=len(blobs["wall"]), slots=[1, 2, 9, 10, 14],
                                     peak_transfer=256, objects=15)
        if "debate" in blobs:
            result["debate"] = dict(bytes=len(blobs["debate"]), slots=[1, 2, 9, 10],
                                    head_tiles=[128, 176, 204, 220], restored_slot=14,
                                    peak_transfer=256, transfers=16)
        if "bike" in blobs:
            result["sidecar"] = dict(poses=4, bytes=len(blobs["bike"]), slots=[3, 4, 5, 6, 7],
                                     peak_transfer=256, width=64, height=40)
            if "trafficflash" in blobs:
                result["sidecar"].update(
                    layer="bg2", object_tiles_saved_per_line=8,
                    map=dict(screen="right", columns=[0, 7], rows=[12, 31]),
                    cache_shared_with="actors", vram_added_bytes=0,
                    hdma=dict(channel=6, mode=3, registers=["BG2HOFS", "BG2VOFS"],
                              table_bytes=21, bytes_per_frame=16),
                    cgram=dict(indices=[3, 4, 7, 8, 11, 12, 13, 14, 15],
                               peak_transfer=len(blobs["trafficflash"])))
        result["animation"] = dict(
            height=height,
            objects_per_player=1 + (height - 32) // 2,
            poses_per_player=count,
            resident_slots=count + 1 - (len(blobs["motion0"]) + len(blobs.get("motionext0", b""))) // 512,
            extra_cast_objects=(24 if specials else 14) if "patrol" in game else 4 + len(roof_tiles(blobs))
            if "cast" in game["animation"]
            else 0,
            swap_bytes_per_player=transfer,
            max_sprite_dma=transfer * 2,
            pose_rom_bytes=sum(
                len(b) for key, b in blobs.items() if key.startswith(("motion", "tops", "neutral"))
            ),
        )
        if "neutral" in blobs:
            resident = result["animation"]["resident_slots"]
            result["animation"].update(
                resident_slots_by_player=[resident - 1, resident],
                head_tiles=[[0, 16], [32, 48]],
                neutral_dma=512,
            )
    if "finale" in game:
        result["finale"] = dict(
            kind=game["finale"]["kind"],
            arena_x=game["distance"] - 256,
            objects=6,
            cells=[24, 26, 27, 28, 30, 31],
            width=96,
            height=64,
            pose_bytes=3072,
            restore_bytes=3072,
            max_cell_dma=512,
            palette_bytes=len(blobs["machinepal"]),
        )
        if "component" in game["finale"]:
            result["finale"]["component"] = dict(
                slot=24, attachment_bytes=3 * 512, prompt_bytes=3 * 24,
                additional_vram_bytes=0, additional_objects=0,
                **game["finale"]["component"],
            )
        if "attack" in game["finale"]:
            style = game["finale"]["attack"]
            result["finale"]["attack"] = dict(
                style=style, warnings_bytes=144,
                phases=len(game["finale"]["cycles"]) if style == "sequence" else 3,
                additional_vram_bytes=0,
                arena_slots=[43, 44] if style in ("surge", "charge") else list(range(43, 52)),
                hdma=dict(channel=5, mode=1, registers=["CGADSUB", "COLDATA"], table_bytes=19)
                if style == "surge" and "trafficflash" in blobs else None,
            )
    if "interior" in blobs:
        result["room"] = dict(
            shared_regions=["sky", "hudmap", "intro", "skymap"],
            pattern_bytes=len(blobs["interior"]),
            map_bytes=len(blobs["roommap"]) + len(blobs["roomhud"]),
            palette_bytes=len(blobs["roompal"]),
            peak_vram_bytes=result["vram_bytes"]
            - sum(sizes[k] for k in ("sky", "hudmap", "intro", "skymap"))
            + len(blobs["interior"])
            + len(blobs["roommap"])
            + len(blobs["roomhud"]),
        )
    return result


def districts(bundle):
    return [
        describe(g, blobs, dict(stage_id=stage["id"]))
        for (g, blobs), stage in zip(bundle.stages, bundle.source["spec"]["stages"])
    ]
