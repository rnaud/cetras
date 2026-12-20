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
| `fighter/` | Solar Strike, the `fighter` starter | 1045 |
| `platformer/` | Cobalt Dash, the `platformer` starter | 1094 |
| `rpg/` | Astral Loom, the `rpg` starter | 1344 |

All seven genres are ported. `engine/main.c` no longer contains any of them;
what remains there is the Libération street runtime and the generic
`scene` runtime (`scene_world.h`) used by the other examples and starters.
The `rpg` and `fighter` starters build from their kits too.

[docs/kit-state.md](../docs/kit-state.md) lists what each kit does that its
`game.json` doesn't say: when it clears, what the replay state fields mean
there, its music cues and its HUD text limits.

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

## Entities as data

The platformer kit runs its enemies, the boss and their projectiles on
core's entity runtime (`core/include/cetras/entity.h`). Drone, turret, boss
and orb are built-in kinds whose numbers are the ones the kit used to have
in C (boss arena 436..488 is the boss state's bounce bounds). A game
changes them, or adds kinds, in `scene.platformer.kinds`:

```json
"kinds": [
  {"name": "hopper", "like": "drone", "hp": 3, "vx": 0,
   "sprite": {"tile": 64, "pal": 4},
   "states": [{"name": "hop",
               "move": {"mode": "hop", "jump": 6, "period": 40},
               "fire": {"cooldown": 40, "count": 3, "spread": 1}}]}
]
```

and spawns it like any other: `{"x": 232, "y": 176, "kind": "hopper"}`.
A kind takes its unset fields from `like` (default `drone`). States can
chain (`ticks`, `next`), react to hits (`on_hit`) and the kind can switch
state once at `low_hp` (`low_state`), which is how a boss gets phases.
Flags `stomp`, `shoot`, `harm`, `boss` and `pickup` say what touching or
shooting it does; the kit implements those rules. `death: "boss"` plays the
two-stage boss explosion and ends the stage. `tests/test_platformer.py`
builds a hopper project that jumps every 40 updates and fires a 3-way
spread, with no C change, and checks it from replay RAM reads.

Port check (Luna): Cobalt Dash's `dash` replay matches the pre-port ROM
(e501a74) in telemetry on all 1220 frames and in screenshots at 10 frames.
Worst wait scanline 98 before, 105 after (budget 108); the stage-load
update is the worst one.

Which kits could use it next, and what stops them today:

- **run-and-gun**: the closest fit (walkers, turrets, a boss, enemy shots,
  a flat floor at y = 186 that hop could land on). Blocked by 10 enemies
  and 12 enemy shots against the 8/8 slots and by shots aimed with a
  vertical speed (volleys aim on x only).
- **shmup**: enemies move on a sine of a per-enemy clock around their
  spawn height, at a per-spawn speed, and some home in on the nearer of two
  players. That needs a sine movement mode with a per-entity clock and
  per-spawn parameters, plus more than 8 slots.
- **top-down**: enemies move on both axes, with tile collision and
  knockback; core moves on x only (hop moves y). Needs a 2D chase mode and
  a kit-side wall check after thinking.
- Shmup, run-and-gun and top-down now advance `ticks` during play (see
  below), so it can feed `ct_ent_ticks` directly.
- Kart, fighter and RPG have no entity crowd to share.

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
