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
- **`kits/`**: genres move out of `engine/main.c` into one kit file each,
  built on core. `shmup` is done. The other six genres are in progress
  (see `kits/README.md`).
- `engine/main.c` no longer contains the shmup. The 23 other example ROMs
  build byte-identical to before.

### Reproducibility

- Published ROMs are pinned to a source commit instead of being kept
  identical with `#ifdef` switches in shared code. `build-examples --check`
  rebuilds every recipe from its pinned commit, and CI runs every recipe.
- The five recipes that compile differently on macOS and Linux record one
  hash per platform. The cause is cc65816 register allocation in
  Libération's `move_actor`, not the preprocessor.

### Testing

- `tests/test_core.py`: a self-test ROM checks every core module in Luna,
  including the assembly sprite writers.
- Replays accept `max_wait_scanline`, a timing budget that fails the
  replay when any update waits later than that scanline. Sunken Crown uses
  it.

### Breaking

- Shmup projects build from `kits/shmup/shmup.c`. Native hooks that relied
  on `engine/main.c` internals in a shmup project need porting to the kit.
- The starter-kit package now includes `core/`, `kits/`, `VERSION` and
  this file.

## 0.3.1

Last release before this changelog. See the GitHub release notes for v0.3.1
and v0.3.0.
