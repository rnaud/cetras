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

### Reproducibility

- Published ROMs are pinned to a source commit instead of being kept
  identical with `#ifdef` switches in shared code. `build-examples --check`
  rebuilds every recipe from its pinned commit, and CI runs every recipe.
- The five recipes that compile differently on macOS and Linux record one
  hash per platform. The cause is cc65816 register allocation in
  Libération's `move_actor`, not the preprocessor.

### Tools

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
- The starter-kit package now includes `core/`, `kits/`, `VERSION` and
  this file.

## 0.3.1

Last release before this changelog. See the GitHub release notes for v0.3.1
and v0.3.0.
