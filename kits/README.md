# Genre kits

A kit is one C file that runs a whole genre on top of `core/` (see
`core/README.md`). The build stages the kit, the core modules it links and
the generated `project.h` (assets plus the game's data tables), instead of
the shared `engine/main.c` runtime.

| Kit | Games | Lines |
| --- | --- | --- |
| `shmup/` | Sunken Crown, the `shmup` starter | 1869 |
| `rungun/` | Iron Front, the `rungun` starter | 1400 |
| `topdown/` | Sunstone Keep, the `topdown` starter | 1420 |
| `kart/` | Apex Circuit, the `racing` starter | 1238 |
| `fighter/` | Solar Strike | 1045 |
| `platformer/` | Cobalt Dash | 1081 |
| `rpg/` | Astral Loom | 1344 |

All seven genres are ported. `engine/main.c` no longer contains any of them;
what remains there is the Libération street runtime and the generic
`scene` runtime (`scene_world.h`) used by the other examples and starters.
The `fighter` starter template is a generic combat scene, not
`scene.fighter`, so it still builds from `engine/main.c`.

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

## Results (Luna, NTSC timing)

Each port was checked against the ROM the old runtime built from the same
commit: per-frame telemetry over every replay frame, and screenshots at
title, gameplay, boss and clear frames. All seven match exactly.

| Game | Replay | Worst wait scanline before | After | Missed updates |
| --- | --- | --- | --- | --- |
| Sunken Crown | coop_voyage | 223 | 205 | 0 |
| Sunken Crown | voyage | 184 | 170 | 0 |
| Iron Front | coop | 217 | 213 | 0 |
| Iron Front | solo | 199 | 196 | 0 |
| Sunstone Keep | quest | 161 | 158 | 0 |
| Sunstone Keep | elder_bombs | 140 | 138 | 0 |
| Apex Circuit | grand_prix | 219 | 205 | 0 |
| Solar Strike | arcade | 99 | 82 | 0 |
| Cobalt Dash | dash | 112 | 100 | 0 |
| Astral Loom | journey | 196 | 190 | 0 |

These were measured before main's HUD redesign (7bc48b2). That redesign was merged into the kits afterwards. All replays pass with the redesigned HUDs, and the merged kit ROMs match main's old-runtime ROMs (telemetry on every replay frame; 80 screenshots).

Most of the gain comes from `core/src/ct_sprite_fast.asm`. A few light
screens (title, clear) got 1 to 7 lines slower; none comes near a budget.

Known differences that do not show in these games:

- `ct_oam` culls sprites above y = -31; several old helpers culled at y < 0.
  The fighter, platformer and top-down kits keep the stricter cull locally.
- PVSnesLib builds of kit genres are not supported. No recipe uses them.
- The old runtime never advanced `ticks` during top-down, run-and-gun and
  shmup play, so blinks keyed on it never showed. The kits now advance it
  (after the measurements above). This is a gameplay change: run-and-gun
  enemy shots arc under gravity, and Iron Front's solo replay was retimed
  by 79 frames for its longer stage-2 boss fight. The published ROMs stay
  pinned at their old `ref`.

These are emulator measurements. No kit has been run on a physical console.
