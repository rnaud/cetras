# Genre kits

A kit is one C file that runs a whole genre on top of `core/` (see
`core/README.md`). The build stages the kit, the core modules it links and
the generated `project.h` (assets plus the game's data tables), instead of
the shared `engine/main.c` runtime.

| Kit | Games | Lines |
| --- | --- | --- |
| `shmup/` | Sunken Crown, the `shmup` starter | 1822 |
| `rungun/` | Iron Front, the `rungun` starter | 1354 |
| `topdown/` | Sunstone Keep, the `topdown` starter | 1370 |
| `kart/` | Apex Circuit, the `racing` starter | 1238 |
| `fighter/` | Solar Strike, the `fighter` starter | 1045 |
| `platformer/` | Cobalt Dash, the `platformer` starter | 1088 |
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

The platformer, run-and-gun, top-down and shmup kits run their enemies and
enemy projectiles on core's entity runtime
(`core/include/cetras/entity.h`). Each kit's built-in kinds carry the
numbers it used to have in C, and a game changes them, or adds kinds, in
`scene.<genre>.kinds` (`./cetras schema scene --kit <genre>` lists the
fields). For example, a platformer hopper:

```json
"kinds": [
  {"name": "hopper", "like": "drone", "hp": 3, "vx": 0,
   "sprite": {"tile": 64, "pal": 4},
   "states": [{"name": "hop",
               "move": {"mode": "hop", "jump": 6, "period": 40},
               "fire": {"cooldown": 40, "count": 3, "spread": 1}}]}
]
```

spawned like any other: `{"x": 232, "y": 176, "kind": "hopper"}`. A
kind takes its unset fields from `like`. States can chain (`ticks`,
`next`), wind up before firing (`fire.wind`), react to hits (`on_hit`),
and the kind can switch state once at `low_hp` (`low_state`), which is how
a boss gets phases. A `fire` lists `shots`, each with a projectile kind,
offset and speed: `mirror` (`both`, `speed` or `none`) turns it toward a
target on the left, `flip_y` toward one above, `aim_y` adds the state's
aimed vertical speed, and `axis` sends it along the target's main axis.
Projectile kinds can arc (`gravity`), land (`land`) and move in half
pixels (`half`). Flags `stomp`, `shoot`, `harm`, `boss` and `pickup` say
what touching or shooting it does; the kit implements those rules, plus
flags of its own:

| Kit | Built-in kinds | Kit flags and deaths | Stays in the kit |
| --- | --- | --- | --- |
| platformer | drone, turret, boss, orb | death `boss` | stomp and shot rules, boss explosion |
| run-and-gun | trooper, grenadier, sniper, tank, crate, pickup; bullet, shell, grenade | deaths `tumble`, `shatter`, `blast` | the stage boss (`bosses[]`), knockback tumble, crate drops, explosions where grenades land |
| top-down | slime, knight, archer, boss; arrow, fireball | flag `solid` (stays out of walls), death `relic` | spawn grace, stun, knockback, wall checks, the boss's rage at half hp, shield blocks |
| shmup | weaver, striker, powerup, turret, diver, block, torpedo; orb, plasma | flags `smoke`, `sturdy`, `heavy`, `rises`, death `blast` | the 64x64 stage boss, the pod, pickups' effects, homing shots, wave cannon |

Spawns name kinds as strings. The shmup's old names (`jelly`, `nautilus`,
`pod`, `mine`, `dart`, `reef`, `homing`) stay as aliases; a wave's `hp`
and `speed` default from its kind.

Each kit has a test that builds its starter with a kind that exists only
in game.json, no C change, and checks it from replay RAM reads: a
platformer hopper with a 3-way spread (`tests/test_platformer.py`), a
run-and-gun mortar lobbing grenades both ways (`tests/test_rungun.py`), a
top-down turret firing four diagonal arrows after a wind-up
(`tests/test_topdown.py`) and a shmup lancer firing half-pixel orbs
(`tests/test_shmup.py`).

Port checks (Luna), each against the ROM the same commit built before its
port: per-frame telemetry on every frame of every replay, and screenshots
at about eight gameplay, boss and clear frames per replay. All match.

| Game | Replay | Worst wait scanline before | After | Budget |
| --- | --- | --- | --- | --- |
| Cobalt Dash | dash | 98 | 106 | 108 |
| Iron Front | coop | 214 | 215 | 220 |
| Iron Front | solo | 202 | 202 | 204 |
| Sunstone Keep | quest | 154 | 158 | 166 |
| Sunstone Keep | elder_bombs | 133 | 137 | 146 |
| Sunken Crown | coop_voyage | 206 | 206 | 212 |
| Sunken Crown | voyage | 171 | 170 | 178 |

Cobalt Dash's "before" is the inline-C kit (e501a74); it measured 105
after the first entity port and 106 with the features the other kits
added. The other rows compare with e5ffd64. Core has no tiles, players or
gravity on entities, so walls, knockback and stun stay in the kits, which
check after `ct_entity_think` and step an entity back. Kart, fighter and
RPG have no entity crowd to share.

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
