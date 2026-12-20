# Genre kits

A kit is one C file that runs a whole genre on top of `core/` (see
`core/README.md`). The build stages the kit, the core modules it links and
the generated `project.h` (assets plus the game's data tables), instead of
the shared `engine/main.c` runtime.

| Kit | Games | Status |
| --- | --- | --- |
| `shmup/` | Sunken Crown, the `shmup` starter | Ported. Replays pass with no missed updates. |
| rungun, topdown, kart, fighter, platformer, rpg | Iron Front, Sunstone Keep, Apex Circuit, Solar Strike, Cobalt Dash, Astral Loom | Still built by `engine/main.c` |

`tools/native.py` picks the kit (`kit_for`) and `tools/corelib.py use_kit`
swaps the build over.

## What a kit owns

- The frame loop: update, `ct_game_wait()`, then the VBlank commits.
- Genre rules, written against the data tables in `project.h`.
- Its telemetry slots (`cetras/telemetry.h`), so replays can check state.

A kit adapts to which data the project ships (no score, no title banner, no
water). Use `#ifndef` defaults or a presence check like `#ifdef HAS_SCORE`.
Do not add switches that keep an old ROM byte-identical. Published ROMs are
pinned to the commit they were built from (`docs/example-roms.json`).

## Shmup kit results (Luna, NTSC timing)

Sunken Crown replays, before (`engine/main.c`) and after (`kits/shmup`):

| Replay | Worst wait scanline before | After | Missed updates |
| --- | --- | --- | --- |
| coop_voyage | 223 | 205 | 0 |
| voyage | 184 | 170 | 0 |

State telemetry matches frame for frame, and screenshots at title,
gameplay, boss and clear frames are pixel-identical. Most of the gain comes
from `core/src/ct_sprite_fast.asm`. These are emulator measurements; the kit
has not been run on a physical console.
