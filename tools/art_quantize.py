"""`./cetras art quantize`: run a kit's high-colour step and keep its result.

Each kit input given as `<name>.png` is cut, scaled and quantized exactly as a
build would, and the indexed sheet that step produced is written as
`<name>.pixels.json` (plus `<name>.preview.png` to look at). From then on the
build reads the .pixels.json through the exact route, so the compiled bytes
stay the same until someone edits the sheet by hand.
"""
import json
from pathlib import Path

import indexed_art


def _kit(game):
    scene = game.get("scene", {})
    for kit in ("platformer", "topdown", "kart", "fighter", "rpg", "shmup", "rungun"):
        if kit in scene:
            return kit
    return None


def _entries(kit, game):
    """(art key, layout, high-colour step taking the PNG path) for every quantizable input of a kit."""
    import art
    out = []
    if game.get("scene", {}).get("hud_frame"):
        out.append(("hud_portrait", art.PORTRAIT, art.portrait_indexed))
    if kit == "platformer":
        import platformer_art as m
        out += [("sky", m.SKY, m.platformer_sky_indexed),
                ("platformer_tiles", m.TILES, m.platformer_tiles_indexed),
                ("platformer_sprites", m.SPRITES, m.platformer_sprites_indexed)]
    elif kit == "topdown":
        import topdown_art as m
        out += [("topdown_tiles", m.TILES, m.topdown_tiles_indexed),
                ("topdown_sprites", m.SPRITES, m.topdown_sprites_indexed)]
    elif kit == "kart":
        import kart_art as m
        tracks = game["scene"]["kart"]["tracks"]
        out += [("kart_sprites", m.SPRITES, lambda p: m.kart_sprites_indexed(p, tracks=tracks)),
                ("kart_pylons", m.PYLONS, m.kart_pylons_indexed)]
    elif kit == "fighter":
        import fighter_art as m
        out.append(("fighter_sprites", m.SPRITES, m.fighter_sprites_indexed))
    elif kit == "rpg":
        import rpg_art as m
        out += [("rpg_tiles", m.TILES, m.rpg_tiles_indexed),
                ("rpg_overworld", m.OVERWORLD, None), ("rpg_battle_sprites", m.BATTLE, None)]
    return out


def keys(game):
    return [key for key, _, _ in _entries(_kit(game), game)]


def quantize(project, key=None, force=False):
    project = Path(project)
    game = json.loads((project / "game.json").read_text())
    root = project / "art"
    art_map = game.get("art", {})
    kit = _kit(game)
    entries = _entries(kit, game)
    known = [k for k, _, _ in entries]
    if key is not None and key not in known:
        raise ValueError(f"--key {key}: not a quantizable input of this {kit or 'non-kit'} project "
                         f"(choose from {', '.join(known) or 'none'})")
    written, skipped = [], []
    rpg_sprites = None
    for name, layout, step in entries:
        if key is not None and name != key:
            continue
        route, path = indexed_art.kit_input(root, art_map, name)
        png = root / (art_map[name] + ".png") if name in art_map else None
        if route == "exact" and force and png.is_file():
            route, path = "png", png
        if route != "png":
            reason = (f"already exact ({path.name}); pass --force to quantize {png.name} over it"
                      if route == "exact" else "not set or no PNG (built-in art)")
            if key is not None:
                raise ValueError(f"{name}: {reason}")
            skipped.append(dict(key=name, reason=reason))
            continue
        if step is None:  # rpg sprites: both sheets share palette groups, so quantize them together
            if rpg_sprites is None:
                import rpg_art
                ow = indexed_art.kit_input(root, art_map, "rpg_overworld")
                bt = indexed_art.kit_input(root, art_map, "rpg_battle_sprites")
                if "exact" in (ow[0], bt[0]) and not force:
                    raise ValueError("rpg_overworld and rpg_battle_sprites share palettes; "
                                     "one is already exact, so quantize the other by hand")
                pngs = [root / (art_map[k] + ".png") if k in art_map else None
                        for k in ("rpg_overworld", "rpg_battle_sprites")]
                rpg_sprites = rpg_art.rpg_sprites_indexed(*[p if p is not None and p.is_file() else None
                                                            for p in pngs])
            ind = rpg_sprites
        else:
            ind = step(path)
        out = root / (art_map[name] + ".pixels.json")
        preview = indexed_art.write(ind, layout, out, force=force)
        written.append(dict(key=name, source=str(path), sheet=str(out), preview=str(preview),
                            frames=[r.name for r in layout.roles if r.name in ind.frames and ind.frames[r.name].any()]))
    return dict(ok=True, kit=kit, written=written, skipped=skipped,
                note="the build now reads each written .pixels.json exactly; delete it to return to the PNG")
