# Sunken Crown · Verification Record

Evidence is separated across build, emulator, and physical NTSC hardware levels per the [CETRAS 1.0 criteria](../../ROADMAP.md).

## 1. Offline Build Evidence

- **Engine fork:** None (built strictly on shared `engine/` + versioned `games/sunken-crown/game.json`).
- **ROM SHA-256 (twice-built reproducible):** `a6ecf105452d047ed550231a611d4baee36f51607c3b50982c673a3aba9c0893`
- **Cartridge:** 262,144 bytes (FastROM + 8 KB SRAM), title `SUNKEN CROWN`, verified by `./cetras audit` and `./tools/build-examples sunken-crown --check`.
- **Budgets:** VRAM `53,056` / `65,536` bytes; SPC700 ARAM `10,856` / `65,536` bytes (`54,680` bytes free); HDMA channel 5 (`CGADSUB`/`COLDATA`) + DMA channel 0 (`opensnes`).
- **Art acceptance:** All 5 original MIT `.pixels.json` sheets verified offline via `./cetras art-bible --project games/sunken-crown --verify` (<= 15 opaque colors per sheet, pinned SHA-256 in [art-bible.json](art-bible.json)).

## 2. Emulator Evidence (Luna 1.44.0+c14ce34)

- **Solo 3-level playthrough (`replays/voyage.json`):** 6/6 checks passed across all 3 levels (`level: 0 -> 1 -> 2`), all 4 upgrades (`upgrades: 15`), 2 harpoon shots, SRAM save written (`saved: 1`), `clear: 1`, `grade: 3`, `skipped: 0`, `max_wait_scanline: 174`, `cpu_active_pct: 37.54%`, `peak_pcm: 3979`, `strict: true`.
- **Co-op 3-level playthrough (`replays/coop_voyage.json`):** 2/2 checks passed (`players: 2`, `level: 2`, `upgrades: 15`, `saved: 1`, `clear: 1`), `skipped: 0`, `strict: true`.
- **Visual inspection:** Captured stills (`85`, `250`, `340`, `415`) reviewed directly in Luna; diver, coral columns, kelp, seabed, HDMA water tint line, bubbles, relics, 4-heart HUD, and Grade S victory panel verified.

## 3. Original NTSC Hardware Evidence

- **`physical_console_tested`: `false`** (pending physical NTSC SNES + flash cartridge session).
- Run `./cetras console <release-dir>` to generate the hardware checklist for cold boot, reset, 4:3 display, solo/co-op controls, audio, busy-scene timing, and SRAM save persistence against ROM SHA-256 `a6ecf105452d047ed550231a611d4baee36f51607c3b50982c673a3aba9c0893`.
