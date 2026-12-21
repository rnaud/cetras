# Genre kits

A kit is one C file that runs a whole genre on top of `core/` (see
`core/README.md`), plus, where it pays, an assembly file for its hottest
loops. The build stages the kit, the core modules it links and
the generated `project.h` (assets plus the game's data tables), instead of
the shared `engine/main.c` runtime.

| Kit | Games | Lines |
| --- | --- | --- |
| `shmup/` | Sunken Crown, the `shmup` starter | 1786 |
| `rungun/` | Iron Front, the `rungun` starter | 1303 (+ 403 assembly) |
| `topdown/` | Sunstone Keep, the `topdown` starter | 1338 |
| `kart/` | Apex Circuit, the `racing` starter | 1208 |
| `fighter/` | Solar Strike, the `fighter` starter | 1013 |
| `platformer/` | Cobalt Dash, the `platformer` starter | 1044 |
| `rpg/` | Astral Loom, the `rpg` starter | 1305 |

All seven genres are ported. `engine/main.c` no longer contains any of them;
what remains there is the Libération street runtime and the generic
`scene` runtime (`scene_world.h`) used by the other examples and starters.
The `rpg` and `fighter` starters build from their kits too.

[docs/kit-state.md](../docs/kit-state.md) lists what each kit does that its
`game.json` doesn't say: when it clears, what the replay state fields mean
there, its music cues and its HUD text limits.

`tools/native.py` picks the kit (`kit_for`) and `tools/corelib.py use_kit`
swaps the build over. `use_kit` also stages any `*.asm` file next to the
kit's C file (`kits/rungun/rungun_fast.asm`); a kit without one builds as
before.

## What a kit owns

- The frame loop: update, `ct_game_wait()`, then the VBlank commits.
- The session flags (`title`, `paused`, `clear`, `hearts`) and what a
  restart or a continued save means for its stage. The flow around them
  is core's (see below).
- Genre rules, written against the data tables in `project.h`.
- Its telemetry slots (`cetras/telemetry.h`), so replays can check state.

A kit adapts to which data the project ships (no score, no title banner, no
water). Use `#ifndef` defaults or a presence check like `#ifdef HAS_SCORE`.
Do not add switches that keep an old ROM byte-identical. Published ROMs are
pinned to the commit they were built from (`docs/example-roms.json`).

## Shared session glue

The title, pause, restart and HUD handling used to be repeated in every
kit. It now lives in core, and all seven kits call it:

| Core function | Replaces in each kit | Kits |
| --- | --- | --- |
| `ct_session_step()` (`session.h`) | the title START and X-continue test, pause, restart on game over and clear, the hold while paused, cleared or out of hearts | all seven |
| `ct_hud_setup()`, `ct_hud_status()`, `ct_hud_map()` (`hud.h`) | the status label pick and upload, and the BG3 map page switch | all seven |
| `ct_banner_game()`, `ct_banner_return()` (`banner.h`) | the three-VBlank BG1 reload after the title banner | all but kart (Mode 7 reload) |
| `ct_oam_hide_range()` (`sprite.h`, assembly) | loops that hide a run of unused sprites | fighter, kart, platformer, RPG, top-down |
| `ct_frame_align()` (`frame.h`) | the two busy-waits before the first update | all but top-down (turns the screen on mid-wait) |
| `ct_frame_begin()` (`frame.h`, existing) | inline end-of-VBlank spins | kart, run-and-gun |

The kits also lost `win_clock`, which counted clear-screen frames that
nothing read. The kits are 291 lines shorter (442 removed, 151 added).

Check (Luna): each showcase game built from the kits before the move
(9456ff9, already on the entity runtime) and after it gives the same
telemetry on every frame of every replay, and the same screenshots at 8
frames spread over each replay.
Extra cases the shipped replays don't reach (pauses, a pad-2 join, X held
on the title, START on the clear and game-over screens, an idle run with
START taps) give the same telemetry on every frame and the same
screenshots, with one exception: in Apex Circuit, the one frame after START
restarts a finished race has different rows 2-3 and Mode 7 floor. On that
frame the kart's VBlank work ran past VBlank, so the HUD map switch landed
in the first visible lines, one line later after the move. Since then the
kart switches the HUD map first and waits for VBlank to end only after its
last register write, so that frame no longer tears. Worst wait scanlines
stayed within each budget (the budgets at the time; Iron Front's have since
been lowered, see "Run-and-gun headroom"):

| Game | Replay | Before | After | Budget then |
| --- | --- | --- | --- | --- |
| Sunken Crown | coop_voyage | 206 | 204 | 212 |
| Sunken Crown | voyage | 170 | 169 | 178 |
| Iron Front | coop | 215 | 217 | 220 |
| Iron Front | solo | 202 | 204 | 204 |
| Sunstone Keep | quest | 158 | 159 | 166 |
| Sunstone Keep | elder_bombs | 137 | 139 | 146 |
| Apex Circuit | grand_prix | 205 | 202 | 213 |
| Solar Strike | arcade | 83 | 82 | 90 |
| Cobalt Dash | dash | 106 | 106 | 108 |
| Astral Loom | journey | 192 | 188 | 198 |

Still repeated, on purpose:

- `show_title()` and `reset_stage()` set the kit's own flags, and the co-op
  join spawns the kit's own player type.
- The results-panel upload and the cue passed to `ct_music_frame()` are a
  line or two each.
- The telemetry block in `render()` writes a different set of slots in each
  kit, and passing a dozen values to a core function would cost about as
  much per update as storing them.
- The audio boot in `main()` is the same in all seven but names the
  project's own sample assets; it would fit generated code (`project.h`)
  better than core.
- The top-down kit's `park_sprites()` is a fast `ct_oam_park(108, 24)`.
  Making core's version fast would shorten the other kits' boot, which
  could move their first update to an earlier frame and shift every replay.

## Run-and-gun headroom

Iron Front's worst frames were not game logic. Changing stage reloads the
sky tiles, sky map and street tiles (about 190 scanlines of VRAM copies)
during three VBlanks with the screen off, and the first copy ran about 105
lines, deep into the next update. The kit now splits the copy a quarter, a
half and a quarter (`rg_bg_copy`): the updates after the first and last
copies are the heavier ones in Iron Front, so the middle VBlank takes the
most. The screen goes off and comes back on at the same VBlanks as before.

The rest is per-frame work:

- The player shot, enemy shot and enemy sprite loops of `rg_draw()` are in
  `kits/rungun/rungun_fast.asm`. They write the same OAM bytes with
  `ct_oam8`'s culling, without the compiler's per-slot stack spills and one
  call per 8x8 sprite (about 18 lines a frame in coop).
- `rg_step_pshots()` keeps each shot's kind and position in locals
  (about 2.5 lines), and `render()` divides the players' heights once.

Worst wait scanline (Luna), from 912bbe0 to now:

| Replay | Worst before | Worst now | Worst outside stage reloads, before → now | Budget |
| --- | --- | --- | --- | --- |
| Iron Front coop | 217 | 181 | 176 → 149 | 185 |
| Iron Front solo | 204 | 176 | 153 → 131 | 180 |
| `rungun` starter | 143 | 117 | 143 → 117 (one background, no reloads) | 130 |

Check: telemetry is the same on every frame of both Iron Front replays and
the starter's, and every displayed frame is the same except the first
visible frame after each stage reload. There the black band at the top is
24 to 29 rows instead of 31, because the last copy is shorter and the
screen comes on earlier in the frame. The starter's 960 frames are all the
same. The six other showcase ROMs are byte-identical to their published
builds.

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
