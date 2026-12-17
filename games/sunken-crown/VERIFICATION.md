# Sunken Crown Verification Record

- **Cartridge:** `SUNKEN-CROWN.sfc` (`262144` bytes, LoROM FastROM + 8 KB SRAM)
- **Verified ROM SHA-256:** `b2f5fd44593a8593f910086a52fae6795a9c9fc105fe9474c343c548267ba6ed`
- **Project Revision:** `c1166b957cbe829a1336b689ed70b731d2b73f479a141f06add6b00539d03b4e`
- **Reproducible Rebuild:** Confirmed identical SHA-256 via `./cetras retest --rebuild-from games/sunken-crown`
- **Art Bible (`--verify`):** 6 accepted assets, 0 failures, full Nano Banana 3 provenance recorded in `art-bible.json` and `ART.md`
- **Emulator (`luna 1.44.0+c14ce34`):**
  - `voyage` (Solo 3-level playthrough + SRAM save + harpoon combat + Grade S): 430 updates, **0 skipped**, `max_wait_scanline: 155`, `cpu_active_pct: 31.25%`, `peak_pcm: 4166`
  - `coop_voyage` (2-player co-op 3-level playthrough): 430 updates, **0 skipped**, `max_wait_scanline: 163`, `cpu_active_pct: 33.01%`, `peak_pcm: 4083`
  - `peak_vram_bytes`: `61056` / `65536` (`29` linked assets)
- **Visual Inspection:** All 5 screens visually verified from Luna captures (Mode 1 illustrated Title Screen, Level 1 `CORAL SHELF`, Level 2 `KELP TRENCH`, Level 3 `CROWN VAULT` with harpoon spear mid-flight, and `VOYAGE COMPLETE` Grade S screen).
- **Physical NTSC Console:** `physical_console_tested: false` (emulator-verified only).
