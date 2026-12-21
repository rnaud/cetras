"""`./cetras art quantize`: run a kit's high-colour step and keep its result.

Each kit input given as `<name>.png` is cut, scaled and quantized exactly as a
build would, and the indexed sheet that step produced is written as
`<name>.pixels.json` (plus `<name>.preview.png` to look at). This covers the
sprite, tile and portrait sheets and the full-screen pictures: the title
banner, kart horizons, fighter stage backgrounds, the RPG battle backdrop and
the shmup and run-and-gun sky, street and ground (a run-and-gun stage's own
sky and street included).
For a picture, the sheet is what the kit shows, after any tile merging. From then on the
build reads the .pixels.json through the exact route, so the compiled bytes
stay the same until someone edits the sheet by hand.
"""
import json
from pathlib import Path

import indexed_art
import street_art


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
        import ui_art
        style = game["scene"].get("hud_style", "classic")
        out += [("ui_frame", ui_art.FRAME, lambda p: ui_art.indexed_from_png(p, ui_art.FRAME, style)),
                ("ui_font", ui_art.FONT, lambda p: ui_art.indexed_from_png(p, ui_art.FONT, style))]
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


def _backdrops(kit, game, project=None):
    """(key, Backdrop, high-colour step, art names) for every full-screen picture a game names.
    `horizon` covers art.horizon and every track's horizon; `bg` every fighter stage; `sky` and
    `street` every run-and-gun stage's own. The shmup and run-and-gun steps take the PNG path and
    return what a build recorded for it (street_art.captured), or None if it can't be recorded."""
    import marquee
    art_map, scene = game.get("art", {}), game.get("scene", {})
    out = []
    if "title_banner" in art_map:
        out.append(("title_banner", marquee.BANNER, marquee.banner_indexed, [art_map["title_banner"]]))
    if kit == "kart":
        import kart_art
        names = [art_map.get("horizon")] + [t.get("horizon") for t in scene["kart"]["tracks"]]
        names = [n for i, n in enumerate(names) if n and n not in names[:i]]
        if names:
            out.append(("horizon", kart_art.HORIZON, kart_art.horizon_indexed, names))
    elif kit == "fighter":
        import fighter_art
        names = [st.get("bg") for st in scene["fighter"]["stages"]]
        names = [n for i, n in enumerate(names) if n and n not in names[:i]]
        if names:
            out.append(("bg", fighter_art.STAGE, fighter_art.stage_bg_indexed, names))
    elif kit == "rpg":
        import rpg_art
        rooms = scene["rpg"]["rooms"]
        names = [art_map.get("rpg_battle_bg")] + [r.get("battle_bg") for r in rooms] + [
            e.get("battle_bg") for r in rooms for e in r.get("encounters", [])]
        names = [n for i, n in enumerate(names) if n and n not in names[:i]]
        if names:
            out.append(("rpg_battle_bg", rpg_art.BATTLE_BG, rpg_art.battle_bg_indexed, names))
    elif kit in street_art.KITS:
        runs = {}

        def recorded(key):
            def step(path, force=False):
                if force not in runs:
                    runs[force] = street_art.captured(project, force=force)
                name = path.name[: -len(".png")]
                pic = runs[force]["pics"].get(key, {}).get(name)
                if pic is None:  # the reason the build gave, as a string
                    return runs[force]["refused"].get(key, {}).get(
                        name, f"the build did not read {path.name} through the {key} route")
                return pic
            return step

        for key, names in street_art.names(game).items():
            if names:
                out.append((key, street_art.BACKDROPS[key], recorded(key), names))
    return out


def keys(game):
    kit = _kit(game)
    return [key for key, _, _ in _entries(kit, game)] + [key for key, _, _, _ in _backdrops(kit, game)]


def quantize(project, key=None, force=False):
    project = Path(project)
    game = json.loads((project / "game.json").read_text())
    root = project / "art"
    art_map = game.get("art", {})
    kit = _kit(game)
    entries = _entries(kit, game)
    backdrops = _backdrops(kit, game, project)
    known = [k for k, _, _ in entries] + [k for k, _, _, _ in backdrops]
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
    for name, bd, step, names in backdrops:
        if key is not None and name != key:
            continue
        recorded = kit in street_art.KITS and name in street_art.BACKDROPS
        for art_name in names:
            if recorded:
                route, path = street_art.input_route(root, art_name, name)
            else:
                route, path = indexed_art.backdrop_input(root, art_name)
            png = root / (art_name + ".png")
            if route == "exact" and force and png.is_file():
                route, path = "png", png
            if route != "png":
                reason = (f"already exact ({path.name}); pass --force to quantize {png.name} over it"
                          if route == "exact" else
                          f"{path.name} is a picture sheet (it names no {name} palettes): the build "
                          f"draws and re-quantizes it; quantize reads a PNG"
                          if route == "picture-sheet" else f"no {png.name} (built-in art)")
                if key is not None and len(names) == 1:
                    raise ValueError(f"{name}: {reason}")
                skipped.append(dict(key=name, name=art_name, reason=reason))
                continue
            if recorded:
                pic = step(path, force=force)
                if isinstance(pic, str):
                    reason = pic
                    if key is not None and len(names) == 1:
                        raise ValueError(f"{name}: {reason}")
                    skipped.append(dict(key=name, name=art_name, reason=reason))
                    continue
            else:
                pic = step(path)
            out = root / (art_name + ".pixels.json")
            preview = indexed_art.write_backdrop(pic, bd, out, force=force)
            written.append(dict(key=name, source=str(path), sheet=str(out), preview=str(preview),
                                frames=sorted(pic.frames)))
    if key is not None and not written:
        raise ValueError(f"{key}: nothing to quantize ({'; '.join(s['reason'] for s in skipped)})")
    return dict(ok=True, kit=kit, written=written, skipped=skipped,
                note="the build now reads each written .pixels.json exactly; delete it to return to the PNG")
