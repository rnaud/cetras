# Changelog

CETRAS uses [semantic versioning](https://semver.org) for the engine: the
`cetras` CLI and project schema, `core/` and `kits/`. Games and demos have
their own version numbers. The engine version is in `VERSION`; core also
reports `CETRAS_CORE_VERSION` in `core/include/cetras/core.h`.

Before 1.0, a minor version (0.x) may break projects. Each break is listed
here with what to change. A patch version never changes a ROM that builds
from an unchanged project.

Published ROMs are not frozen by the engine. Each one records the commit it
was built from (`ref` in `docs/example-roms.json`), and
`./tools/build-examples --check` rebuilds it from there.

## 0.4.0 (unreleased)

### Gameplay changes

- The shmup, run-and-gun and top-down kits advance `ticks` during play.
  Effects keyed on it now run: damage blinks, boss tells, run-and-gun
  enemy-shot gravity and top-down pickup scatter. Builds of Sunken Crown,
  Iron Front and Sunstone Keep from this engine differ from their
  published ROMs, which stay pinned at their old `ref`.
- Replays retimed for it: Iron Front's solo run gives the longer stage-2
  boss fight 79 more frames, and the run-and-gun starter now jumps the
  grenadier's lob at frame 476. Its old jump branch never ran: the frame
  counter stepped past every jump frame.

### Engine layout

- **`core/`**: genre-neutral C library (frame, input, sprites, fx, sound
  effects, music sequencer, journaled saves, BCD, title banner, HDMA bands,
  pools, math, telemetry slots). See `core/README.md`. Sprite writers are
  hand-written 65816 assembly.
- **`kits/`**: all seven genres (shmup, run-and-gun, top-down, kart,
  fighter, platformer, RPG) move out of `engine/main.c` into one kit file
  each, built on core. Each port replays identically to the old runtime in
  Luna, with lower worst-case timing (see `kits/README.md`).
- `engine/main.c` and the `engine/scene_<genre>.h` headers no longer
  contain those genres. The 17 examples that don't use a kit build
  byte-identical to their published ROMs.
- `core/` adds `ct_sfx_cancel()` and the `CT_T_BONUS` and `CT_T_GRADE`
  telemetry slots.
- **`core/` entity runtime** (`cetras/entity.h`): enemies, pickups and
  projectiles driven by ROM tables of kinds and states (movement modes,
  volleys, timed states, on-hit and low-hp boss phases). The platformer kit
  uses it; Cobalt Dash replays identically. `ct_entity_debug_draw()` marks
  hitboxes in builds that define `CT_DEBUG`.
- `scene.platformer.kinds` defines new enemy, pickup and projectile kinds
  in game.json, or changes the built-in drone, turret, boss and orb.
  `enemies[].kind` accepts any defined kind name.

### Reproducibility

- Published ROMs are pinned to a source commit instead of being kept
  identical with `#ifdef` switches in shared code. `build-examples --check`
  rebuilds every recipe from its pinned commit, and CI runs every recipe.
- The five recipes that compile differently on macOS and Linux record one
  hash per platform. The cause is cc65816 register allocation in
  Libération's `move_actor`, not the preprocessor.

### Tools

- `./cetras editor --project P --out DIR`: static browser level editor for
  platformer stages, top-down and RPG rooms (tiles from the generator
  legends, enemies/NPCs/encounters, room fields); saves game.json or a merge
  patch for `apply`.
- `./cetras watch`: polls a project and rebuilds, replays and refreshes a
  capture PNG on every change, one JSON line per cycle.
- `--debug` on `build`, `test` and `replay` compiles with `CT_DEBUG`; core's
  `ct_game_wait` then draws a CPU meter (dims the screen below the scanline
  where the update ended). Release builds are unchanged.
- `./cetras import-pixels` converts an indexed PNG from any pixel editor
  into a `.pixels.json` sheet exactly. AI art generation is optional.
- `./cetras tiled export|import` round-trips grid levels (platformer
  stages, top-down and RPG rooms) through Tiled `.tmj` maps. game.json
  stays the source of truth; an export followed by an import changes
  nothing.
- Kit settings in `scene.<genre>`: `hearts` (shmup, rungun, topdown,
  platformer), `jump` (rungun, fighter, platformer), `run_speed` (rungun,
  platformer), `walk_speed` (topdown) and `grenades` (rungun). Each
  defaults to the value the kit hard-coded before, so the showcase ROMs
  are unchanged. `scene.<genre>.title_lines` replaces the two descriptive
  lines of the title screen.
- A kit game validates against its own schema,
  `./cetras schema scene --kit <genre>`: the scene schema less the fields
  that kit does not read (`KIT_UNUSED` and `KIT_OPTIONAL` in
  `tools/contract.py`). Validate rejects them and names the kit setting to
  use instead. `capabilities --project` reports the kit as `project.kit`.
- `clear_label` now shows all 12 characters the schema allows (it was
  cut to 11). `scene.graphics` on a platformer game is now a validate
  error instead of a compile error.
- Fixes from a second reuse trial (a fresh agent building a top-down game
  from the docs alone):
  - `validate` on a kit game adds a `kit` section: the kit's source file,
    its levels as the kit builds them, and where each piece of kit art
    comes from. `capabilities --project` lists the state fields the kit
    writes (`project.state`). [docs/kit-state.md](docs/kit-state.md) gives
    each kit's clear condition, field meanings and music cues.
  - Validate checks top-down and RPG room links (`start_room`, exits,
    encounter enemies), rejects a game with two kit blocks, and rejects
    another kit's scene block or art keys.
  - An `art.<kit>_*` key that names no file is an error instead of a silent
    fall-back to built-in art.
  - Name limits now match what each HUD draws: top-down rooms 9
    characters, kart tracks 11, fighter opponents 8.
  - Replays reject an invariant with `min` above `max`, or one whose
    `from` is past the end.
  - `build` copies the ROM to `roms/`; `watch` keys its capture by project
    path and replays the starter replay by default.
  - Up to `CETRAS_LUNA_JOBS` Luna emulators run at once across cetras
    commands (default: 3, or fewer on a smaller machine; it was 1). A
    command waiting for a free slot says so once.
  - Grid fields carry their cell legend in the schema, and the browser
    editor labels RPG cells from it.
  - Starters: every kit starter replay has a scanline budget and
    invariants; the top-down starter rooms fit the HUD; `ART.md` lists the
    starter's own art keys.

### Testing

- `tests/test_core.py`: a self-test ROM checks every core module in Luna,
  including the assembly sprite writers.
- Replays accept `max_wait_scanline`, a timing budget that fails the
  replay when any update waits later than that scanline. Sunken Crown uses
  it.

### Breaking

- Shmup, run-and-gun, top-down, kart, fighter, platformer and RPG projects
  build from `kits/<genre>/`. Native hooks that relied on `engine/main.c`
  internals in such a project need porting to the kit.
- PVSnesLib builds of those genres are no longer supported.
- Kit projects must drop the fields their kit does not read: `movement`,
  `scene.camera_lead`, `scene.camera`, `scene.hearts`, `scene.rules` and
  `art.objects`. While `scene.hud_frame` is on they must also drop
  `sections` (except shmup) and `district` (unless a one-word title has no
  `art.title_banner`). `./cetras migrate --project DIR` lists them and
  `--apply` removes them. The ROM does not change.
- `stage_label` is rejected in top-down, kart, fighter and platformer games,
  whose HUDs never drew it; `migrate --apply` removes it. Top-down room
  names over 9 characters, kart track names over 11 and fighter opponent
  names over 8 no longer validate:
  shorten them (Sunstone Keep's rooms were renamed).
- The starter-kit package now includes `core/`, `kits/`, `VERSION` and
  this file.

## 0.3.1

Last release before this changelog. See the GitHub release notes for v0.3.1
and v0.3.0.
