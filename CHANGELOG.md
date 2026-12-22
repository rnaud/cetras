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

### Title screens

- `art.title_banner` may be 256×224, a painting that fills the title screen.
- `scene.menu.title` has `letters` (bold 16-pixel letters in five styles),
  `colors` (the title's own, with a glow) and a sprite `cursor`.
- The seven showcase games use all three: a full-screen painting, their own
  lettering and a hero of the game as the cursor (`tools/title_screens.py`).
- A kit of your own: replace `ct_title_setup()` with `title_boot()` and call
  `ct_title_draw()` while the title shows (`core/README.md`, "Title menu").

### Gameplay changes

- Karts and planes bank into the turn. A drawn kart sheet's `bank left`
  pose was shown when steering right (and mirrored when steering left), and
  rival karts did the same; the build now stores it mirrored so both
  directions match (Apex Circuit). Coral Flight showed its bank-left plane
  pose when steering right and the bank-right pose when steering left.
- The shmup, run-and-gun and top-down kits advance `ticks` during play.
  Effects keyed on it now run: damage blinks, boss tells, run-and-gun
  enemy-shot gravity and top-down pickup scatter. Builds of Sunken Crown,
  Iron Front and Sunstone Keep from this engine differ from their
  published ROMs, which stay pinned at their old `ref`.
- Replays retimed for it: Iron Front's solo run gives the longer stage-2
  boss fight 79 more frames, and the run-and-gun starter now jumps the
  grenadier's lob at frame 476. Its old jump branch never ran: the frame
  counter stepped past every jump frame.
- RPG arts, level gains, battle backdrops and the side walk frame come from
  game data. Each `scene.rpg.arts` entry may be an object with `cost`,
  `effect` (`damage`, `heal` or `shred`), `power`, `per_level` and `weak`.
  Each `party` hero has `hp_per_level`, `mp_per_level` and `atk_per_level`
  (by default +6, +3 and +2, the values the kit had built in). A room's or an encounter's `battle_bg` picks one of
  up to 4 backdrops, and the `rpg_overworld` sheet has an optional
  `hero_side_walk` frame. `validate` rejects a hero whose HP or MP would pass
  99 by level 4. Two fixes: Continue now restores the saved level's
  maximum HP and MP (it kept level 1's), and the damage popup is clamped
  to two digits. Astral Loom builds to a new hash
  (`bee98136c48f…`) with telemetry identical on every frame of its journey
  replay; it is republished from 0935334.

### Art

- Each kit game can draw its own menus. `art.ui_frame` (frame pieces and
  the four BG3 HUD palettes) and `art.ui_font` (the HUD and menu letters)
  are exact 2bpp `.pixels.json` sheets, or PNGs through `art quantize`;
  pieces a sheet leaves out keep the `hud_style`'s. `scene.menu.title`
  places the title menu (panel or frameless, position, size, alignment, a
  separate PRESS START bar, own lines) and `scene.menu.clear` picks the
  clear screen (`panel`, `full` or `minimal`). Validation names lines that
  do not fit, boxes off screen and clear layouts that change rows outside
  7-11. Without the new keys every game builds to the same bytes as
  before. See docs/kit-art.md §2.6.
- The seven showcase games use it, each with its own frame sheet, font
  and layout (`games/<game>/source/ui/make_ui.py`, hand-drawn in Python;
  see each game's ART.md). Iron Front: a riveted plate on the left and a
  hazard-tape start bar. Sunken Crown, Cobalt Dash and Solar Strike: a
  frameless title over the banner. Astral Loom: a centred starfield
  window. Sunstone Keep: a carved tablet. Apex Circuit: a kerb-striped
  box with italic letters. The clear screens are `full` (Iron Front,
  Astral Loom), `minimal` (Sunken Crown, Cobalt Dash, Solar Strike) or
  `panel` (Sunstone Keep, Apex Circuit). Gameplay is unchanged: every
  replay gives the same telemetry on every frame as before. Issue #1
  covers redoing these menus and HUDs from generated explorations.
- The seven showcase menus are redrawn from Nano Banana 3 title-menu
  explorations (issue #1), one chosen direction per game: brass diving pipes
  (Sunken Crown), riveted olive plate and hazard tape (Iron Front), a lapis
  and gold cartouche (Sunstone Keep), a pit-lane LED board with a dot-matrix
  font (Apex Circuit), stained-glass lead and gold (Solar Strike), frosted ice
  glass (Cobalt Dash) and a silver filigree JRPG window (Astral Loom). The
  sheets are still drawn by hand in each game's `source/ui/make_ui.py`; each
  ART.md records the exploration's prompt, model, date, reference and hash.
  Gameplay is unchanged: every replay gives the same telemetry on every frame.
- Title screens are menus of choices, as on real SNES games.
  `scene.menu.title.items` lists them (1 PLAYER, 2 PLAYERS, CONTINUE, or
  your own labels) and a cursor picks one: Up, Down or Select moves; Start,
  A or B chooses. CONTINUE appears only when there is a save, and the cursor
  then starts on it. The seven showcase games and all kit starters use it
  in place of the boxes that listed the controls, which the arcade page still
  lists. Start on pad 2 and X + Start still work. The new
  core module is `title.h`; games without `items` keep their title. Every
  replay gives the same telemetry on its last 120 frames as before.
- Kart clear screens with the `minimal` or `full` layout keep the last
  view of the track under the text, instead of an empty backdrop: Mode 7
  stays on from line 96 down to the PRESS START bar. Apex Circuit uses
  `minimal`. The NMI copies BG1's scroll shadow into the Mode 7 offsets
  every VBlank, so the kit writes them again on each clear frame.
- OBJ palettes 4 and 5 now belong to the kit. The engine's 8x8 icon set
  (HUD hearts, sparks) and its colours 1-4 in those two palettes are only
  written for games that draw them: the scene runtime and the shmup and
  rungun kits. Platformer, top-down, kart, fighter and RPG games used to
  lose colours 1-4 of both palettes; the sprites drawn in them (top-down
  slime, archer and rupee pickup; kart exhaust flame and star; platformer
  shots, explosions and hover platforms; fighter hit sparks; RPG wisp,
  moth, sentinel and automaton) now show the colours their art gives. Apex Circuit, Astral
  Loom, Cobalt Dash, Solar Strike and Sunstone Keep compile to new
  `colors` and `actors`; their replays give identical per-frame telemetry.
  Published ROMs stay pinned at their old `ref`.
- Exact `.pixels.json` sheets for `art.title_banner` (layers
  `banner1`..`banner7`, one palette each), the kart `horizon` (art and
  per-track), fighter stage `bg` and `art.rpg_battle_bg`. Each is packed
  as drawn, with clear errors for sizes, palettes, banner tiles drawn in
  two layers and tile budgets (`docs/kit-art.md` §0.1). A PNG still goes
  through the high-colour step.
- `./cetras art quantize` covers those keys (`--key title_banner`,
  `horizon`, `bg`, `rpg_battle_bg`) and writes what the kit shows, merged
  tiles included. For all seven kit showcases, quantize-then-build without
  the PNGs gives byte-identical compiled assets.
- The fighter stage and RPG battle backdrop now store their tiles in
  reading order on both routes. The picture is unchanged, but Solar
  Strike's `fbg*`/`fmap*` and Astral Loom's battle `sky`/`skymap` bytes
  differ (decoded screens compared pixel for pixel).
- A `title_banner` naming a missing file now says which two files it
  looked for.
- Exact sheets for the shmup and run-and-gun backdrops: `art.sky` (256x96,
  palettes `sky_top` and `sky_low`), `art.street` (256x104, `roof` and
  `facade`), `art.ground` (256x40, `ground`) and each rungun stage's own
  `sky` and `street` (`tools/street_art.py`, `docs/kit-art.md` §0.1). A
  sheet is exact when it names those palettes; one that names none, like
  the starters' `grid`, `hall` and `deck`, is still drawn and re-quantized,
  so the starters build as before. PNG-only fields (`sky_crop`,
  `street_bands`, `street_inset`, `street_crop`, a panorama repeat) and
  page props, setbacks or platform art over an exact street are errors.
  `art quantize --key sky|street|ground` writes what the PNG route
  produced; for Sunken Crown and Iron Front, quantize-then-build without
  the PNGs gives byte-identical compiled assets and the same ROM bytes.

### Engine layout

- The kart kit switches the HUD map before its VBlank uploads and waits for
  VBlank to end only after its last register write. The first frame of a
  race restarted from the cup-clear screen no longer shows a torn HUD row.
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
- The run-and-gun, top-down and shmup kits run their enemies and enemy
  shots on the entity runtime too, with `scene.rungun.kinds`,
  `scene.topdown.kinds` and `scene.shmup.kinds`. Iron Front, Sunstone Keep
  and Sunken Crown replay identically (telemetry every frame, screenshots)
  and stay within their timing budgets; see `kits/README.md`. Spawn and
  wave `kind` fields take kind names; the shmup's old names remain as
  aliases.
- The entity runtime grows for them: 12 entities and 12 projectiles,
  32-word kind and state rows, movement modes seek, walk, sine, glide and
  steer, an own clock per entity, fire wind-up, volleys aimed on both axes,
  arcing, landing and half-pixel projectiles, projectile hit tests against
  two target points (`ct_shot_tx`, `ct_shot_events`), a crowd hit test in
  assembly (`ct_entity_at`), a second aim point (`ct_ent_aim2_x/y`), a held
  slot for death animations and four flags left to the kit
  (`CT_KF_GAME0..3`).
- The kits' shared session glue moved into core. `ct_session_step()`
  (`cetras/session.h`) reads the pads and applies START: leave the title,
  continue a save with X, pause, restart on game over or clear.
  `cetras/hud.h` keeps the HUD's BG3 map page and status label
  (`ct_hud_setup`, `ct_hud_map`, `ct_hud_status`). `ct_banner_game()` and
  `ct_banner_return()` reload BG1 after the title banner.
  `ct_oam_hide_range()` (assembly) hides a run of sprites, and
  `ct_frame_align()` starts the first update on a full frame. All seven
  kits use them (the kart keeps its own Mode 7 reload after the banner).
  Every shipped replay of the seven showcase games gives the same
  telemetry and screenshots in Luna as before.
- The run-and-gun kit has more CPU headroom. A stage's background reload
  is split a quarter, a half and a quarter over its three screen-off
  VBlanks instead of front-loading the first one, and the player shot,
  enemy shot and enemy sprite loops are in kit assembly
  (`kits/rungun/rungun_fast.asm`; `use_kit` stages a kit's `*.asm`).
  Iron Front's worst wait scanline drops from 217 to 181 (coop) and from
  204 to 176 (solo); outside stage reloads from 176 to 149 and 153 to 131.
  Telemetry is the same on every frame. The first visible frame after a
  stage reload shows 2 to 7 more rows at the top, because the last copy
  ends earlier. Budgets: Iron Front 185 and 180, the `rungun` starter 130.

### Reproducibility

- Published ROMs are pinned to a source commit instead of being kept
  identical with `#ifdef` switches in shared code. `build-examples --check`
  rebuilds every recipe from its pinned commit, and CI runs every recipe.
- The five recipes that compile differently on macOS and Linux record one
  hash per platform. The cause is cc65816 register allocation in
  Libération's `move_actor`, not the preprocessor.
- The seven showcase games are republished from 0560636 (`ref` and hash in
  `docs/example-roms.json`): Sunken Crown, Iron Front, Sunstone Keep,
  Apex Circuit, Solar Strike, Cobalt Dash and Astral Loom. The new ROMs
  carry the `ticks` fix, the entity runtime, the art-limit changes and the
  shared session glue. Title, gameplay and victory screens were inspected
  in Luna. CI reproduces the same hashes on Linux and macOS.
- Iron Front, Apex Circuit and Astral Loom are republished again from
  af844e2, for the run-and-gun headroom work, the kart HUD-map fix and the
  RPG kit fixes. Title, gameplay and victory screens were inspected in
  Luna.
- Apex Circuit is republished from f9d87c0 with the kart banking fix.
  Coral Flight is republished from a26ae1d with its banking fix. That
  recipe compiles differently on Linux and macOS, so it records one hash
  for each; the macOS hash is the one CI's macOS job built at a26ae1d.
- Apex Circuit is republished from 58ac8f8 with the track under its
  clear screen. Astral Loom is republished from 0935334 with the RPG kit's
  arts, level growth and battle backdrops. Title, gameplay and victory
  screens (and Astral Loom's battle) were inspected in Luna.
- All seven showcase games are republished from 35af0f0 with the redrawn
  menus. Title, gameplay and victory screens were inspected in Luna.
- All seven showcase games are republished from 216009c with the cursor title
  menus. Titles with and without a save, gameplay and victory screens were
  inspected in Luna.

### Tools

- The web arcade (GitHub Pages) loads games again. EmulatorJS's "stable"
  CDN channel moved to 4.x, which reads control tables for all four players;
  the player set only player 1's and stopped with a TypeError before any
  game loaded. The player now pins EmulatorJS 4.2.3 and sets all four.
- The web arcade plays with a controller, for handhelds such as the Retroid
  Pocket. The first controller press turns the shelf into a grid of covers:
  the D-pad or left stick picks a game, L and R change the category, A or
  START opens it full page. On the player page a tap goes full screen and
  holding SELECT + START goes back to the shelf. Face buttons map by position
  (bottom B, right A, left Y, top X), and a pad that is already connected
  when the page loads is given to player 1 (EmulatorJS 4.2.3 missed it). A
  web app manifest with `display: fullscreen` lets the page be added to the
  home screen without browser bars. `tools/check-arcade` (and
  tests/test_web_arcade.py) checks all of this in Chromium with a stubbed
  gamepad and a local copy of EmulatorJS from npm.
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
  - Top-down clear screens seal row 24 as the play HUD does; the rows past
    the room no longer show through as a dotted strip above the bottom bar.
  - The clear-screen header cuts a title over 12 characters after its last
    whole word ("SUNSTONE", not "SUNSTONE KEE").
  - The top-down HUD shows the X (boomerang) and A (bombs) slots only in
    games that can give that item: a chest, `start_boomerang`, or an elder
    (`N`) tile for bombs.
- Fixes from a third reuse trial (a fresh agent building an RPG,
  EMBERFALL, from the docs alone):
  - RPG soft-lock fixed: defeated encounters were kept in an 8-bit mask
    indexed by `room * 2 + slot`, so an encounter in rooms 4-7 never stayed
    beaten and the hero re-entered its battle forever. The mask is 16 bits
    (eight rooms, two encounters each) in play and in the save.
  - The RPG overworld HUD clears columns 11-13 on every refresh; the end of
    a long room name no longer leaves stale glyphs there.
  - RPG party, menus and text come from game data instead of `rpg.c`:
    `scene.rpg.party` (two heroes: name, hp, mp, atk), `arts` (the two
    spells or skills of each hero), `item_label`, `level_xp` (XP for
    levels 2-4), `npc_lines` (picked by each room's `npc.msg`) and `text`
    (34 battle-log and overworld messages, including `opening`, which an
    empty string turns off). Every field defaults to Astral Loom's words,
    so its ROM plays the same. `scene_rpg.py` emits them as `project.h`
    macros and tables. `chest.reward` is documented (0 two items, 1 charm).
  - A lost battle reloads `start_room` (it reloaded room 0), and Continue
    restores the saved position instead of a fixed spot.
  - RPG enemies take sprite names: `ow_tile` `wisp`/`sentinel`, `bt_tile`
    `moth`/`automaton`/`stalker`, `pal` `moth`/`automaton`/`stalker`; the
    numbers still work and are documented (`docs/kit-art.md` §0.1).
  - `docs/kit-art.md` §4.7 now separates the PNG route (4×2 tiles, open
    chest made from the plaza tile) from the exact route (§0.1: 5×2 tiles
    with `chest_open`), and says how palette groups work across the two
    sprite sheets.
  - Schema errors on strings say the limit in words ("at most 11
    characters: A-Z first, then A-Z 0-9 space . -") and the length given.
    `validate` reports every schema error at once: the first in the issue,
    the rest in `issue.others`.
  - `import-pixels --force` overwrites an existing sheet, and an empty cell
    before the last named frame is an error instead of shifting every
    later `--names` entry by one.
  - Kit starters without a title banner spell the title plainly (the
    ornate HUD sheet has no double-size masthead, so it showed frame
    pieces). The RPG starter title drops "SOLO / P2 CO-OP" and
    "B JUMP Y ACTIVATE".
  - `validate` on a kit project leaves out the scene runtime's `scene`,
    `world` and `animation` reports (`--full` prints them) and says so in
    `omitted`.
  - The scene `objective.collect` error explains what counts as
    collectible.
  - `max_wait_scanline` is explained for newcomers (`core/README.md`,
    skill): NTSC VBlank starts at line 225, and the replay budgets sit
    below that on purpose as a regression tripwire.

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
- RPG saves use format 6 (a 9-byte payload with a 16-bit defeat mask and
  the hero's position); saves from earlier builds are ignored.
- RPG `chest.reward` accepts only 0 or 1, the two rewards the kit gives.
- `validate` failures carry every schema problem: the first in `issue`,
  the others in `issue.others`, and the message ends "(and N more: ...)".

## 0.3.1

Last release before this changelog. See the GitHub release notes for v0.3.1
and v0.3.0.
