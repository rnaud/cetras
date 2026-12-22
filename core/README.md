# CETRAS core

`core/` is the genre-neutral part of CETRAS: small C modules (plus one
assembly file) that every kit and native project can link. Each module is
its own compilation unit, and the linker drops what a game doesn't call
(`wlalink -d`), so a module costs nothing unless it's used.

```c
#include "cetras/core.h"   /* every module; needs <snes.h> from OpenSNES */
```

Version: `CETRAS_CORE_VERSION` in `include/cetras/core.h`. See
[CHANGELOG.md](../CHANGELOG.md) for what a version guarantees.

## Building with core

Kits get core automatically (`tools/corelib.py use_kit`). For your own
build directory, `corelib.stage(dir)` copies the headers to `dir/cetras/`
and the sources next to your code and returns their names. Pass the `.c`
files to `CSRC` and the `.asm` files to `ASMSRC`; `corelib.makefile()`
writes a Makefile that does this. Link the OpenSNES modules `console dma
sprite input background audio hdma`.

`python3 tools/corelib.py test` builds `tests/core_test.c` and checks its
results in Luna. `tests/test_core.py` runs the same checks in CI.

## Modules

ROM sizes are bytes of linked code in Sunken Crown (Linux build). "—"
means Sunken Crown doesn't link that function.

| Module | Header | What it does | ROM |
| --- | --- | --- | --- |
| frame | `frame.h` | `ct_frame_begin()` waits out VBlank; `ct_game_wait()` waits for the next one; `ct_frame_align()` waits for a whole VBlank so the first update starts on a full frame. The test harness reads state at `ct_game_wait`. | 23 + 43 + wait |
| input | `input.h` | `ct_input_frame()` fills `ct_pad_now[2]` and new presses in `ct_pad_down[2]`. | 45 |
| sprite | `sprite.h` | `ct_oam()` (large/small, culls off-screen, sets X-high and size bits), `ct_oam8()` and `ct_oam_hide_range()` in assembly; `ct_oam_hide()`, `ct_oam_park()`. | 184 + 32 tables + 80 (`ct_oam_hide_range` 34) |
| fx | `fx.h` | Screen shake and hitstop timers; `ct_scroll_commit()` writes BG1/BG2 scroll with shake applied. | 278 |
| sfx | `sfx.h` | APU boot, BRR sample loading with fault counting, one prioritised effect per update with screen-X pan (`ct_sfx`, `ct_sfx_flush`, `ct_sfx_cancel`). | 376 |
| music | `music.h` | Three-lane phrase sequencer for the CETRAS score format, cue changes, pause, ducking, `ct_note()` one-shot effects, and `ct_music_publish()` to fill the replay telemetry slots. | 1068 |
| save | `save.h` | Two-slot journaled SRAM saves: magic, sequence number, up to 9 payload bytes, checksum and its complement, with range checks on load. | 953 |
| bcd | `bcd.h` | Decimal score digits that saturate at all nines. | 130 |
| banner | `banner.h` | Illustrated Mode 1 title screen streamed over BG1 in three VBlanks, then restored. `ct_banner_return()` also reloads BG1's own tiles and map (`ct_banner_game()`) over the next three. Optional: does nothing until `ct_banner_setup()`. | 742 |
| session | `session.h` | `ct_session_step()` reads the pads and applies START: leave the title (X held asks for the save), pause, restart on game over or clear. Returns what the update does. | 298 |
| title | `title.h` | The title menu: a cursor over up to three choices (new game, co-op, continue), CONTINUE only with a save, and the map rows that changed. | 627 |
| hud | `hud.h` | The HUD's BG3 map page (`ct_hud_map()`) and status label (`ct_hud_status()`: game over, paused, goal reached, or the area page), each written only when it changes. | 195 |
| bands | `bands.h` | HDMA colour-math bands (water, fog, tinted floors) and a fade-in. Band writes are macros, so they compile to plain stores. | 196 |
| pool | `pool.h` | First-free slot allocation for fixed entity arrays. | — |
| entity | `entity.h` | Data-driven enemies, pickups and projectiles: kinds and state machines read from ROM tables the game supplies (`ct_kinds`, `ct_states`, `ct_volleys`), eleven movement modes, aimed volleys with wind-up, half-pixel and arcing projectiles, damage with on-hit and low-hp states, inline hit tests. Spawn, think, projectile update and the crowd hit test are assembly (`src/ct_entity_fast.asm`). | — |
| math | `math.h` | `CT_ABS/MIN/MAX/CLAMP`, inclusive box overlap, Q8 fixed-point macros, `ct_rng()`. | — |
| telemetry | `telemetry.h` | Named slots of the 106-word state block that replays check. Header only. | 0 |

## Entities (`entity.h`)

A new enemy, pickup or projectile is a row of numbers, not C. The game
links three tables of 16-bit words: `ct_kinds[]` (32 words per kind:
flags, hit points, hitbox half-size and offset, sprite, hit flash, fire
delay and per-slot stagger, death effect, contact damage, first state,
low-hp state, score, spawn velocity, own-clock step, projectile gravity
and landing height, blink palette), `ct_states[]` (32 words per state:
duration and next state, movement mode and its parameters, fire cooldown,
volley, aim, wind-up, on-hit state, y tracking) and `ct_volleys[]` (a shot
count, then kind, offset and velocity per shot, with mirror flags). Field
names are the `CT_K_*`, `CT_S_*` and `CT_V_*` macros. The platformer,
run-and-gun, top-down and shmup kits get them from `scene.<genre>.kinds`
through `tools/entity_kinds.py`.

Per update the game sets `ct_ent_ticks`, the fire window
(`ct_ent_view_lo/hi`) and the aim point (`ct_ent_aim_x/y`, and
`ct_ent_aim2_x/y` with `ct_ent_aims = 2` for a second player), calls
`ct_entity_think(i)` for each live slot (or `ct_entity_update()`), and
`ct_shot_update()` with the projectile bounds set. Core moves entities,
counts timers, switches states and spawns volleys; `ct_entity_think`
returns 1 on the update a volley leaves. What touching an entity means
(stomp, hurt, collect) stays in the kit, which reads the `CT_KF_*` flags
and tests contact with `CT_ENT_TOUCH` / `CT_SHOT_TOUCH` (macros over
per-slot copies of the hitbox), or `ct_entity_at()` for the first slot a
box touches (one assembly call per player shot instead of a C loop).
`ct_shot_update()` can also test projectiles against up to two target
points (`ct_shot_tx/tlo/thi`) and counts landings and hits in
`ct_shot_events`, so a kit only scans the slots when something happened.

Movement modes, each stepping on a 16-bit beat of the global or the
entity's own clock (`CT_KF_CLOCK`): none; patrol (flip mask); bounce
between two x bounds; hop (jumps from its spawn height, turns toward the
aim point); chase (toward the aim point beyond a dead zone, keeping
entities of the same kind apart); advance (by vx while farther than a range
ahead of the aim point); seek (toward the aim point on x then y); walk
(turns at two x bounds, optionally follows the aim point's y within
bounds); sine (sway around the spawn height, x stepped by speed codes on
and off the beat); glide (vx, vy); steer (vx, and toward the nearer aim
point's y while ahead of it). Core has no gravity, tiles or players: a kit
that keeps entities out of walls checks after `ct_entity_think` and steps
them back (the top-down kit does).

Volleys aim on both axes: a shot can mirror its offset and speed when the
aim point is left (`CT_V_MX`, `CT_V_MVX`) or above (`CT_V_MY`), add an
aimed vertical speed (`CT_V_AIMY`), or fly along the aim point's main axis
(`CT_V_AXIS`). A state can wind up for `CT_S_WIND` updates (standing
still) before each volley. The cooldown runs anywhere and waits for the
window, or with `CT_KF_WINDOW` runs only inside it. With `CT_KF_RATE` a
rate the game set at spawn survives state changes. Projectiles can arc
(`CT_K_GRAVITY` on a beat), land (`CT_K_LAND`, live becomes
`CT_SHOT_LANDED`) and move in half pixels (`CT_KF_HALF`). `CT_KF_GAME0..3`
are free for a kit's own rules.

Boss phases: a state can time out into the next (`CT_S_TIME`,
`CT_S_NEXT`), a hit can switch state (`CT_S_ON_HIT`), and falling to
`CT_K_LOW_HP` switches to `CT_K_LOW_STATE` once (a kit with its own rule
can enter `CT_K_LOW_STATE` itself). `CT_ENT_HELD` keeps a slot taken
without thinking or touching, for a kit's death animation.

Capacity is `CT_ENT_MAX` (12) entities and `CT_SHOT_MAX` (12) projectiles;
`ct_entity_init(n, m)` uses fewer. `ct_entity_debug_draw()` marks every
live hitbox's corners in spare OAM; it exists only when the build defines
`CT_DEBUG` (the one `#ifdef` in core, and it adds code rather than changing
behaviour).

A game that doesn't call the module needn't define the tables: the
linker drops the module with its references.

## Session glue (`session.h`, `hud.h`)

Every kit runs the same session around its genre: a title that START (pad
1 pressed, or pad 2 held) leaves, X held on the title to continue a save,
START to pause, START to restart on the game-over and clear screens, and
a HUD whose BG3 map page and status label change with that state. Core
owns that flow; the kit owns the flags (`title`, `paused`, `clear`,
`hearts`) and what the codes mean for its stage:

```c
static void step(void) {
    u16 go = ct_session_step(&title, &paused, clear, hearts);
    if (go == CT_SESSION_RESET)
        reset_stage();
    if (go >= CT_SESSION_HOLD)
        return;
    if (go != CT_SESSION_PLAY) { /* the title ended */
        hud = HUDMAP_ADDR;
        if (go == CT_SESSION_CONTINUE && ct_saved)
            load_saved_stage();
    }
    /* ... co-op join, then the genre update ... */
}
```

In VBlank, `ct_banner_return()` takes over from the title banner,
`ct_hud_status(!hearts, paused, goal_reached, page)` keeps the label and
`ct_hud_map(hud)` the map page. `ct_hud_setup(labels, vram, pages)`
names the label rows once at boot.

### Title menu (`title.h`)

`scene.menu.title.items` in game.json gives the title a cursor over a few
choices instead of "press START". The art tool draws them and defines
`TITLE_ITEMS`; the kit then needs these calls:

```c
#include "cetras/title_boot.h"            /* after project.h */
    title_boot();                         /* at boot, before the first show_title() */
    ct_title_open(ct_saved);              /* each time the title shows */
    ct_title_draw();                      /* every update while it shows, after your own sprites */
    ct_title_commit();                    /* in VBlank while it shows */
    if (active == 1 && ct_title_join())   /* player 2: START, or the co-op choice */
```

`ct_session_step()` runs the menu: up, down and SELECT move, START, A or B
choose, and it returns `CT_SESSION_BEGIN` or `CT_SESSION_CONTINUE`. The
cursor skips CONTINUE without a save and starts on it with one. START on
pad 2 and X + START still work. Without `ct_title_setup()` the title stays
the plain one that START leaves.

`title_boot()` calls `ct_title_setup()` and, for the options a game uses,
`ct_title_letters()` (two-row letters, whose tiles borrow the clear screen's
map), `ct_title_glow()` (the lit choice pulses) and `ct_title_sprite()` (OAM
entry 0 is the cursor). `ct_banner_return()` and `ct_banner_leave()` call
`ct_title_leave()`, which puts the clear screen's map back; without them,
call it yourself in VBlank when the title ends.

## Calling conventions and costs

- All functions follow the cc65816 convention: arguments are 16-bit words
  on the stack, results in A, and A/X/Y are clobbered. `ct_oam` and
  `ct_oam8` are hand-written to the same contract (`src/ct_sprite_fast.asm`).
- The entity hot paths are assembly for the same reason: keeping the slot
  in Y and the table row in X avoids recomputing `kind * 32 + field` for
  every access. In Cobalt Dash the C version of the runtime cost up to 13
  more lines than the kit's inline enemy code; the assembly brought the
  worst update back to 105 (from 98 before the port, budget 108), 106 with
  the run-and-gun, top-down and shmup features added. In Iron Front the
  first run-and-gun port cost 10 lines (coop 224, budget 220) until the
  player-shot and enemy-shot hit tests moved into core assembly too
  (`ct_entity_at`, `ct_shot_update` targets): now 215.
- Calls between C files are `jsl` and can't be inlined. Keep per-sprite or
  per-entity work in the kit and call core for the parts that are the same
  everywhere. For something called dozens of times per update, add an
  assembly version, as the sprite writers do.
- In Sunken Crown the assembly sprite writers turned a 6-line average loss
  from the move to separate files into a gain. The worst co-op update went
  from scanline 223 (old runtime) to 205. All seven kits are at or below
  the old runtime's worst case (`kits/README.md`). These are Luna
  measurements, not console measurements.

## Rules for core code

1. Genre-neutral only. If only one genre needs it, it belongs in that kit.
2. No `#ifdef` that changes behaviour per game. A module adapts at runtime
   (e.g. `ct_note()` plays directly when no song is loaded), or the kit
   decides what to call.
3. A change to an existing function's behaviour is a breaking change: bump
   the minor version while below 1.0 and note it in the changelog.
   Published ROMs are pinned to the commit they were built from
   (`docs/example-roms.json`), so they never block a change.
4. Every module gets a check in `tests/core_test.c`. Hot paths get a timing
   check in a kit replay (`max_wait_scanline`). That number is the scanline
   where the frame's update finished in Luna. The hardware limit is the
   end of the picture: NTSC draws lines 1-224 and VBlank starts at 225, so
   work that runs past it misses VBlank and drops a frame. Replay budgets
   sit below that on purpose, as a tripwire that fails a test when code
   gets slower, long before it would drop frames.

Project assets also use the `ct_` prefix (`ct_street`, `ct_banner`). Don't
name an asset after a core module or global (`bands`, `sound`, `saved`,
`pad_now`).
