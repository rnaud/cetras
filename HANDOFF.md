# CETRAS handoff · 20 December 2026

Engine version `0.4.0-dev` (`VERSION`). See [CHANGELOG.md](CHANGELOG.md).

## Where things stand

- **Engine layout.** `core/` is a genre-neutral C library (frame, input,
  sprites, fx, sound effects, music, saves, BCD, title banner, HDMA bands,
  pools, math, telemetry). `kits/` holds one file per genre, built on core:
  shmup, run-and-gun, top-down, kart, fighter, platformer and RPG.
  `engine/main.c` is now the Libération street runtime plus the generic
  `scene` runtime used by the starters and the other examples. It no
  longer contains any of the seven genres.
- **HUDs.** Each of the seven showcase games has its own genre HUD layout
  and font (merged from main's HUD redesign: `tools/hud_themes.py`, `tools/hud_fonts.py` and the kits).
- **Games stay in this repository** (`games/`, `tools/lab/`, `templates/`)
  and build from the engine in the same tree.
- **Published ROMs are pinned, not frozen.** Each entry in
  `docs/example-roms.json` records the commit it was built from (`ref`).
  `./tools/build-examples --check` rebuilds it there and requires the
  recorded hash. Shared code carries no `#ifdef` switches to keep old ROMs
  identical.

## Verification (Linux, Luna emulator only)

| Check | Result |
| --- | --- |
| `./tools/build-examples --check` | Rebuilds all 24 recipes from their pinned commits and matches every recorded hash |
| Working-tree builds | The 17 recipes that don't use a kit build byte-identical to their published ROMs. The 7 kit games build new ROMs (expected: they now come from `kits/`) |
| Kit ports | For each kit game, every replay frame's telemetry and screenshots at title, gameplay, boss and clear frames match the ROM the old runtime built from the same commit (details in `kits/README.md`) |
| Timing | Every kit game's worst wait scanline is at or below the old runtime's; each replay carries a `max_wait_scanline` budget and state invariants |
| Test suite | All 26 `tests/test_*.py` modules pass, including `test_core` (a self-test ROM for every core module), `test_golden_assets` and `test_tiled` |

Not verified:

- **macOS.** Five recipes record a separate darwin hash. Those hashes were
  not rebuilt in this session.
- **Physical NTSC console.** Nothing has been run on real hardware. Every
  timing figure is a Luna measurement.

## Open work

1. **Behaviour tables.** Enemy and boss behaviour is still C code inside each
   kit. The next step is a core state-machine module driven by ROM tables
   generated from project data, adopted by one kit at a time with the same
   telemetry and screenshot comparison used for the ports.
2. **Shared kit code.** The seven kits still repeat some glue: the title and
   clear screen flow, the HUD label commit and sprite parking. Move what is
   identical into core once two or more kits use it unchanged.
3. **Republish the `ticks` fix.** The shmup, run-and-gun and top-down kits
   now advance `ticks` during play (blinks, enemy-shot gravity, pickup
   scatter). Sunken Crown, Iron Front and Sunstone Keep still publish the
   ROMs pinned at their old `ref`; a new release of each needs a new `ref`
   and hash.
4. **Fix what the reuse trial found.** A fresh agent, given only a brief and
   `skills/cetras/SKILL.md`, built a two-stage platformer (LANTERN RUN) that
   passes `./cetras test` without editing `core/`, `kits/`, `engine/` or
   `tools/`. But it had to read the tools' source to find out what works.
   In order of impact:
   - The `platformer` starter template is the generic `scene` runtime, not
     the platformer kit. A kit game needs `scene.platformer.stages`, which
     nothing documents; the starters for the other kit genres should be
     checked for the same gap.
   - `validate` accepts fields the kits ignore (`scene.hearts`,
     `movement.*`) or reject at build time (`scene.graphics` on the
     platformer kit). Hearts and jump height are hard-coded in the kit.
   - Kit art is read from fixed PNG layouts (2x4 cell sheets, magenta key,
     resized cells) that are undocumented, and `.pixels.json` from
     `import-pixels` isn't used by the kits.
   - The platformer title screen hard-codes "3 ZONES" and its control lines
     in `tools/art.py`, so a game can't change them.
   - `preview` and `art-bible` fail on kit games (sprite-size and
     whole-sheet 15-colour assumptions).
   - `tiled export` only puts characters already used in some room into the
     tileset, and `tiled import` bypasses the `--expect` revision guard.
   - A replay with input events past `frames` reports "frames must increase".
5. **Hardware.** Run the `./cetras console` checklists on an original NTSC
   SNES with a flash cartridge, for the kit games and Libération 0.20/0.21.
   Record the evidence separately from emulator results.
