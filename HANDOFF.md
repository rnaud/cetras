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
3. **Known quirks kept for identity.** The shmup, run-and-gun and top-down
   kits never advance `ticks` during play, so blinks keyed on it never show.
   Fixing it changes gameplay. It belongs in a new game release with its own
   `ref` and hash.
4. **Fresh-agent reuse trial.** Give an agent that has never seen this
   repository a game brief and only the skill (`skills/cetras/SKILL.md`), and
   record whether it ships without editing `core/`, `kits/` or `engine/`.
5. **Hardware.** Run the `./cetras console` checklists on an original NTSC
   SNES with a flash cartridge, for the kit games and Libération 0.20/0.21.
   Record the evidence separately from emulator results.
