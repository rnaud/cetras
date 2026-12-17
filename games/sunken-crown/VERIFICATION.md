# Sunken Crown Verification Record

- **Cartridge:** `SUNKEN-CROWN.sfc` (`262144` bytes, LoROM FastROM + 8 KB SRAM)
- **Verified ROM SHA-256:** `998e08cd6340f80981bd5bee9f7dd593919b6e28d55409ab6bd0594c18cfaad5`
- **Project Revision:** `c1166b957cbe829a1336b689ed70b731d2b73f479a141f06add6b00539d03b4e`
- **Reproducible Rebuild:** Confirmed identical SHA-256 via `./cetras retest --rebuild-from games/sunken-crown`
- **Art Bible (`--verify`):** 6 accepted assets, 0 failures, full Nano Banana 3 provenance (including `reference/hud_explorations.png`) recorded in `art-bible.json` and `ART.md`
- **Emulator (`luna 1.44.0+c14ce34`):**
  - `voyage` (Solo 3-level playthrough + SRAM save + harpoon combat + Grade S): 430 updates, **0 skipped**, `max_wait_scanline: 155`, `cpu_active_pct: 31.28%`, `peak_pcm: 4229`
  - `coop_voyage` (2-player co-op 3-level playthrough): 430 updates, **0 skipped**, `max_wait_scanline: 163`, `cpu_active_pct: 33.04%`, `peak_pcm: 4071`
  - `peak_vram_bytes`: `60032` / `65536` (`29` linked assets)
- **Visual Inspection:** All 5 screens visually verified from Luna captures (Mode 1 illustrated Title Screen with riveted brass & cyan-jewel menu plaque, Level 1 `CORAL SHELF`, Level 2 `KELP TRENCH`, Level 3 `CROWN VAULT` with 4-heart LIFE bar, all 4 live GEAR icons lit, and harpoon spear mid-flight, and `VOYAGE COMPLETE` Grade S screen).
- **Physical NTSC Console:** `physical_console_tested: false` (emulator-verified only).
