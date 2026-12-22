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
| `./tools/run-tests` | Runs every test, in parallel; `--shard I/N` splits the suite across machines, as CI does |
| Working-tree builds | The 17 recipes that don't use a kit build byte-identical to their published ROMs. The 7 kit games build new ROMs (expected: they now come from `kits/`) |
| Kit ports | For each kit game, every replay frame's telemetry and screenshots at title, gameplay, boss and clear frames match the ROM the old runtime built from the same commit (details in `kits/README.md`) |
| Timing | Every kit game's worst wait scanline is at or below the old runtime's; each replay carries a `max_wait_scanline` budget and state invariants |
| Test suite | All 35 `tests/test_*.py` modules pass, including `test_core` (a self-test ROM for every core module, entities included), `test_golden_assets`, `test_exact_art`, `test_kit_schema`, `test_editor`, `test_music_import` and `test_kit_guards` |

Not verified:

- **macOS.** Five recipes record a separate darwin hash. Those hashes were
  not rebuilt in this session.
- **Physical NTSC console.** Nothing has been run on real hardware. Every
  timing figure is a Luna measurement.

## Edit loop and data

- **Entities as data.** `core/src/ct_entity.c` (hot paths in
  `ct_entity_fast.asm`) runs kinds and states from ROM tables. The
  platformer kit uses it, and a game adds enemies in
  `scene.platformer.kinds` without C. Cobalt Dash plays identically (all
  1220 replay frames); its worst wait scanline went from 98 to 105 (budget
  108). See `kits/README.md` § Entities as data.
- **Exact indexed art.** Every kit reads `<name>.pixels.json` before its PNG
  and packs it as drawn. `./cetras art quantize` turns a PNG into a sheet
  plus a 4x preview. Formats are in `docs/kit-art.md` §0.1.
- **Per-kit schemas.** A kit game validates against `cetras schema scene
  --kit <genre>`; fields its kit never reads are errors, and `cetras
  migrate --apply` removes them.
- **Debug builds and tools.** `--debug` on build, test and replay adds a CPU
  meter (the screen dims below the line where the update ended) and the
  platformer's hitbox markers. `cetras watch` rebuilds and replays on save.
  `cetras editor` writes an offline browser level editor for platformer,
  top-down and RPG rooms.
- **Music import.** `cetras import-music` turns MIDI, MOD and XM files into a
  score patch and reports what it dropped (`docs/music.md`). Tested on
  synthetic files only; nobody has listened to an imported real song.

## Open work

1. **Entity runtime.** Done: the platformer, run-and-gun, top-down and
   shmup kits run their enemies and enemy shots on core's entity runtime
   (`scene.<kit>.kinds`). The kart, fighter and RPG kits keep their own
   opponent code (rival karts, one fighter, turn-based battles).
2. **Shared kit code.** Done: session flow, HUD labels and map page, the
   BG1 reload after the title banner, sprite-range hiding and the boot
   frame alignment live in core (`kits/README.md`, "Shared session glue").
   What is still repeated is listed there with the reason.
3. **Republished showcase ROMs.** Done: the seven showcase games are
   pinned at 022e6d6, with their redesigned menus and new hashes
   (`docs/example-roms.json`). Coral Flight is pinned at a26ae1d with
   its banking fix and one hash per platform (the macOS hash comes from
   that commit's CI build). `./tools/build-examples --check` reproduces
   them in CI on Linux and macOS.
4. **Reuse trial.** A second fresh-agent trial (MOSS WARDEN, a top-down
   game) shipped a clearing ROM with no engine edits; every finding is fixed
   (CHANGELOG, "Fixes from a second reuse trial"). A third trial (EMBERFALL,
   an RPG) cleared too, after finding an RPG soft-lock (encounters in rooms
   4-7 never stayed beaten) and party names, menus and text hard-coded in
   `kits/rpg/rpg.c`; those and the doc and tool findings are fixed
   (CHANGELOG, "Fixes from a third reuse trial"). The four gaps it left
   are done too: each art's effect, power and MP cost, the per-level HP, MP
   and ATK gains, a backdrop per room or encounter (up to 4) and a distinct
   side walk frame (`hero_side_walk`) all come from game data
   (`docs/kit-state.md`, "RPG data and saves").
5. **Art limits.** Done in 0.4.0: kits keep all of OBJ palettes 4 and 5
   (only scene-runtime, shmup and rungun games get the icon colours), and
   title banners, horizons, fighter stages and RPG battle backdrops take
   exact `.pixels.json` sheets (`docs/kit-art.md` §0.1), and so do the
   shmup and rungun `sky`, `street` and `ground` (rungun stages included)
   when the sheet names their palettes. A picture sheet without those
   names, as in the starters, is still resized and re-quantized. Page
   props, setbacks, a panorama repeat and platform art stay PNG-only.
   Menus: each showcase game draws its own title and clear screens
   (`scene.menu`, `art.ui_frame`, `art.ui_font`). The art is hand-drawn
   pixel art; redoing the menus and HUDs from Nano Banana 3 explorations
   is GitHub issue #1 and needs a `GEMINI_API_KEY`.
6. **Hardware.** Run the `./cetras console` checklists on an original NTSC
   SNES with a flash cartridge, for the kit games and Libération 0.20/0.21.
   Record the evidence separately from emulator results.
