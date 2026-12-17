# Sunken Crown · Verification Record

Evidence is separated across build, emulator, and physical NTSC hardware levels per the [CETRAS 1.0 criteria](../../ROADMAP.md).

## 1. Offline Build Evidence

- **Engine fork:** None (built strictly on shared `engine/` + versioned `games/sunken-crown/game.json`).
- **ROM SHA-256 (twice-built reproducible):** `57cd9144c210cfe337d3a82995615a713445dbac1b7656e0739977733e8d9b3d`
- **Cartridge:** 262,144 bytes (FastROM + 8 KB SRAM), title `SUNKEN CROWN`, verified by `./cetras audit` and `./tools/build-examples sunken-crown --check`.
- **Budgets:** VRAM cleanly within 64 KB; SPC700 ARAM `54,680` bytes free out of 64 KB; HDMA channel 5 (`CGADSUB`/`COLDATA`) + DMA channel 0 (`opensnes`); per-level HUD titles/dialogues + per-level CGRAM atmosphere palettes + OBJ palette 3 for enemies.
- **Art acceptance:** Nano Banana 3 backdrops (`sky`, `street`, `ground`) and 17-pose diver (`diver_nb3.png`) + 7-frame `relics.pixels.json` verified offline in [art-bible.json](art-bible.json) (`./cetras art-bible --project games/sunken-crown --verify`).

## 2. Emulator Evidence (Luna 1.44.0+c14ce34)

- **Solo 3-level playthrough (`replays/voyage.json`):** 6/6 checks passed across all 3 levels (`CORAL SHELF` → `KELP TRENCH` → `CROWN VAULT`), all 4 upgrades (`upgrades: 15`), 2 harpoon shots, SRAM save written (`saved: 1`), `clear: 1`, `grade: 3`, `skipped: 0`, `max_wait_scanline: 155`, `cpu_active_pct: 31.19%`, `peak_pcm: 4008`, `strict: true`.
- **Co-op 3-level playthrough (`replays/coop_voyage.json`):** 2/2 checks passed (`players: 2`, `level: 2`, `upgrades: 15`, `saved: 1`, `clear: 1`), `skipped: 0`, `strict: true`.
- **Visual inspection:** Captured stills (`85`, `250`, `340`, `415`) reviewed directly in Luna; Nano Banana 3 ocean god-rays, sunken Greek temple ruins, seabed mosaic, 17-pose brass diver, animated crimson jellyfish, horned guardian, per-level emerald/sapphire atmosphere tints, per-level HUD titles/dialogues, and Grade S victory panel all verified.

## 3. Original NTSC Hardware Evidence

- **`physical_console_tested`: `false`** (pending physical NTSC SNES + flash cartridge session).
- Run `./cetras console <release-dir>` to generate the hardware checklist against ROM SHA-256 `57cd9144c210cfe337d3a82995615a713445dbac1b7656e0739977733e8d9b3d`.
