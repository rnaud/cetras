---
name: cetras
description: Build, edit, debug and verify native NTSC SNES games with the CETRAS CLI. Use for CETRAS projects, creator kits, controller replays, hardware budgets and local cartridge releases.
---

# CETRAS

Run from the directory containing `cetras`. Read project instructions before editing. Use `./cetras capabilities` to discover this installation. Check `./cetras doctor` for installed tools. For a fresh kit, follow [setup](../../docs/install.md). Reuse cached dependencies for offline work.

## Pick the ownership boundary

Use `./cetras new DIR --template NAME --title "UPPERCASE TITLE"` in a fresh directory. Available templates include:

- **Kit games.** A genre kit owns the whole frame loop, and the game is built from its kit block in `game.json`:
  - `platformer` uses `scene.platformer.stages`; the starter has two stages.
  - `shmup` uses `scene.shmup`.
  - `rungun` uses `scene.rungun`.
  - `topdown` uses `scene.topdown`.
  - `racing` uses `scene.kart`.
  - `rpg` uses `scene.rpg`; the starter has two rooms and a boss.
  - `fighter` uses `scene.fighter`; the starter is a two-opponent ladder.

  Each kit starter ships a replay that reaches its clear screen, with a scanline budget and invariants. The budget (`max_wait_scanline` in the replay case) is a self-imposed regression tripwire, not the hardware limit: the NTSC picture ends at line 224 and VBlank starts at 225, so a frame whose update ends past about 224 spills into VBlank and drops a frame. Starters set the budget below that to catch a slowdown early; raise it only after checking what got slower. Project hooks (`src/hooks.h`) and the generic `levels`, `combat` and `entities` fields do not drive kit games.

  A kit game validates against `./cetras schema scene --kit GENRE` (`capabilities --project DIR` reports the kit as `project.kit`). Leave out the fields kits don't read: `movement`, `scene.camera_lead`, `scene.camera`, `scene.hearts`, `scene.rules` and `art.objects`. While `scene.hud_frame` is on, also leave out `sections` (every kit but shmup) and `district` (unless a one-word title has no `art.title_banner`, which shows it). Validate rejects any of these and says what to use instead, such as `scene.platformer.jump` for `movement`. `./cetras migrate --project DIR` lists the fields it would drop from an older kit project, and `--apply` drops them. Kit games still need `animation` and `palettes`, because the clear screen times itself with `animation.win_ticks` and the hero atlases are compiled into the ROM. They also need `scene.entities`, which `scene.objective` counts. `cetras schema scene --kit GENRE` describes each grid's cell legend. `validate` adds a `kit` section (levels and where each piece of kit art comes from), and `capabilities --project DIR` lists the state fields the kit writes (`project.state`). [docs/kit-state.md](../../docs/kit-state.md) gives each kit's clear condition, what `level` and `upgrades` mean there, and its music cues.
- **The generic scene runtime.** `scene` (Relay co-op action) is data-driven entities, levels, combat and rules, and runs project hooks.
- **Standalone starters.**
  - `circuit` is a lamp puzzle.
  - `native` (Volt Vault) is standalone C + 65816.

`street` is available only in the full checkout and uses Libération content. Check provenance before reusing art.

For custom mechanics, inspect `src/hooks.h` or add it to a shared game. For direct PPU, DMA, audio or controller access, the native starter owns `src/main.c` and can link project C and 65816 assembly. Review code before building it. These paths use OpenSNES. Check the starter's telemetry and wait call before changing the loop. Keep a probe for every frame. Prefer the requested ownership level even when it requires writing code.

## Change and observe

1. Run `./cetras capabilities --project DIR`. Read the schema named in `project.schema`, plus `./cetras schema replay`, game.json and the relevant replays. Add `--describe COMMAND` to capabilities to inspect flags, choices and mutually exclusive options. For MCP clients, `./cetras mcp` exposes a read-only / proposal-safe stdio JSON-RPC 2.0 adapter over the same CLI without paid flags.
2. Use `./cetras show --project DIR` to get the base revision. JSON merge patches replace whole arrays and null deletes a field. Pipe a proposed patch into `./cetras validate --project DIR --patch -`, then into `./cetras test --project DIR --patch -`. Use `./cetras simulate --project DIR --out FILE` to synthesize and verify a winning controller route for a scene project.
3. Check a targeted case with `./cetras replay CASE --project DIR --patch FILE --trace --capture`. Inspect the returned state and PNG together. Preserve a failing recording for a bug. Change expected values only for intended behavior. Run emulator jobs serially.
4. Save verified JSON with `./cetras apply --project DIR --expect REVISION --patch FILE`. On revision drift, read show again and rebase. The guard covers the game configuration. Check source and asset changes separately. Use `./cetras art-bible --project DIR --init/--accept NAME|all/--verify` for offline acceptance and SHA-256 provenance. It checks each asset by what the build does with it: `.pixels.json` sheets and small indexed PNGs must stay within 15 colours on 8-pixel tiles; illustrations the build quantizes (kit sprite sheets, title banners, skies) pass when the project's art compiles and fits CGRAM; PNGs the build doesn't read are pinned as `source` only.
5. Use `preview CASE --project DIR --stills FRAME ...` for native audio and video. Sprite peaks use the OBJ sizes the ROM selects (`obj_sizes`, e.g. 8/32 or 16/32); rectangular size modes are reported as not measured. Use `compare --before REPORT --after REPORT` with identical controller recordings to compare traces, video frames, scanline timings, and 50 ms RMS audio envelopes. Keep renders outside the repository when the project specifies external storage.
6. Music: `./cetras import-music song.mid|.mod|.xm --out score.json [--project DIR --cue boss] [--channels REED,BASS,BRUSH] [--tempo-scale F]` writes a validated score merge patch for `apply`. Stdout reports what was dropped or approximated: extra channels, effects, samples, octave folds, timing offsets and tempo changes. The lanes keep their fixed reed, bass and brush instruments; tempo is one per cue on straight eighths. Read [music](../../docs/music.md) for the mapping rules, then listen with `preview`.

## Recover from a failure

Parse stdout even on a nonzero exit. Check `ok`, `issue.code` and the original evidence. For a schema failure inspect the path, field and rules. For a replay mismatch examine the first divergent frame, controller inputs, state, then the full failures list. Avoid rewriting checks just to obtain a pass.

For `layout.overlap`, validate the native project to request proposals. Each proposed patch retains the submitted edits. Compare every placement, the declared alignment, source hashes and the macro used in both register writes and uploads. VRAM addresses count words, transfer lengths count bytes. Skip proposals that violate code assumptions. Test the chosen patch and use `replay --check-vram OWNER=ASSET` where the expected data should still be resident at the final probe. Compare rendered frames and audio against the original. The planner cannot inspect arbitrary assembly or certify scanline timing.

For a linked patrol campaign use `replay CASE --campaign --require-sprite-budget` with your project and campaign patch. On `sprites.overflow`, run `./cetras repair-sprites CASE ... --project DIR --patch PLAN` with crowded and ordinary recordings. This OpenSNES check tests moving road vehicles to BG2. Inspect the reported palette, HDMA usage, pictures and gameplay evidence. Only `verified` emits a candidate campaign patch. A `within_budget` result covers the submitted inputs. Keep the original proposal and retest the candidate against the wider campaign before release. The kit omits Libération and its recordings.

## Visual direction and presentation (MANDATORY)

Never ship a game with bare placeholder or procedural-only title screens, HUDs or sprites. The bar is the result, not the tool:
1. Explore the look before authoring tiles: full-screen mockups (gameplay with HUD, heroes, enemies, backgrounds, title) in `reference/` or `art/`, inspected visually.
2. Ship an illustrated Mode 1 title screen (`art.title_banner`) and a custom HUD portrait/frame (`scene.hud_frame: true`), not floating text or reused starter icons.
   Give each game its own menus too: `art.ui_frame` (a 64x16 sheet of 8x8 frame pieces and the four BG3 HUD palettes), `art.ui_font` (a 104x24 sheet of A-Z, 0-9, `-` and `.` glyphs), both 2bpp exact `.pixels.json` (indices 0-3), and `scene.menu` for the layout: `title` (`layout` panel or frameless, `position`, `width`, `height`, `align`, `start_bar`, own `lines` and `prompt`) and `clear` (`layout` panel, full or minimal). Everything that differs between the grade A and grade S clear screens must stay on rows 7-11. Formats, tile names and limits: [docs/kit-art.md §2.6](../../docs/kit-art.md); worked example in `tests/fixtures/ui-menu`.
3. Art can come from anywhere. Hand-drawn pixel art goes in exactly with `./cetras import-pixels sheet.png --out art/hero.pixels.json --frame 32x32` (indexed PNG, index 0 transparent, up to 15 colours). Larger illustrations are quantized offline into SNES 4bpp/8bpp palettes. Nano Banana 3 (`tools/ai.py`, `./cetras redraw --generate`) is optional; when you use it, keep the provenance it records. Grid levels (platformer stages, top-down and RPG rooms) can be edited in the Tiled map editor: `./cetras tiled export DIR --project P`, edit the `.tmj` maps, then `./cetras tiled import DIR --project P` writes them back into game.json. Or use the browser editor: `./cetras editor --project P --out DIR`, then open `DIR/index.html` ([tools/editor](../../tools/editor/index.html), static, offline). Paint tiles from the genre legend, place or move enemies, NPCs and encounters, edit room fields, and save game.json or a merge patch for `./cetras apply --patch FILE --expect REVISION`. While iterating, `./cetras watch --project P [--replay R] [--debug]` rebuilds and replays on every save and refreshes `.cache/watch/NAME.png` (one JSON line per cycle; `--once` for one pass). `--debug` on `build`/`test`/`replay` adds the core CPU meter, which dims the screen below the scanline where each update ended. Lock accepted assets with `./cetras art-bible --project DIR --accept` and inspect every screen (Title, each Level/Circuit/Room, Victory) in Luna captures before shipping.

## Release locally

Always export built ROMs into the gitignored `roms/` directory at the repository root so they can be playtested directly in an SNES emulator. Running `./tools/build-examples` (or `./tools/build-examples <recipe>`) automatically copies each compiled `.sfc` into `roms/`.

Use `./cetras release NEW_DIRECTORY --project DIR`, then `audit NEW_DIRECTORY --project DIR` and `retest NEW_DIRECTORY --rebuild-from DIR`. Keep old releases. Record hashes, skipped updates and any missing evidence. Use `console NEW_DIRECTORY` for a physical test record. Emulator checks alone cannot establish operation on a stock console.

Keep image generation separate from offline builds and acceptance. Inspect the project's art rules, available references and authorization before using any paid flag. Preserve provenance and check new assets in the ROM. Local packaging does not authorize external publication.
