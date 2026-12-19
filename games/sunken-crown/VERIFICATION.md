# Sunken Crown Verification Record

- **Genre:** 3-Stage Arcade Underwater R-Type Horizontal Shoot-'Em-Up (Solo & 2-Player Co-Op)
- **Cartridge:** `SUNKEN-CROWN.sfc` (`262144` bytes, LoROM FastROM + 8 KB SRAM)
- **Verified ROM SHA-256:** `c804e9e7616e14cad82cf3dc6fce85b3fac8c3fe25f62deed67c6f872634014a`
- **Arcade Core (`scene_shmup` v2.5):** 8-way normalized subpixel flight, forgiving 8×8 cockpit core hitbox, 14 priority-slotted player shots (primary twin lasers, Lv2 spread, arcing underwater Depth-Charges on `A`), rendered muzzle flash, physical R-Type Force Pod (front & rear docking, free-park turret launch via `L`/`R`/`X`, bullet shield, boss ram, co-op sharing), 2-tier 32×32 Wave Cannon (2 independent co-op beam slots, 16/32-tick HUD bar), 10 simultaneous enemies/turrets/destructible coral reefs, underwater thermal currents & rising bubble particles, multi-band HDMA depth shading + Kraken Ink Cloud, 3 signature 64×64 multi-phase bosses with telegraphs (Leviathan suction, Manta rising sea-mines, Kraken Ink Cloud), live 5-digit BCD score, stage retry on Game Over, stage-specific + boss SPC700 music cues, 4 stereo BRR arcade SFX samples, hardware screen shake, hitstop, and dual-slot journaled SRAM saves.
- **Art Bible (`--verify`):** 6 accepted sheets, 0 failures, full Nano Banana 3 provenance recorded in `art-bible.json` and `ART.md`
- **Emulator (`luna 1.44.0+c14ce34`):**
  - `voyage` (Solo 3-stage expanded underwater playthrough: 103 kills, 487 shots, all 5 SPC700 music cues including Boss Music `cue == 4`, thermal currents, Force Pod park/recall, Depth-Charges, Tier-2 Wave Cannon, all 3 bosses, SRAM saves): 4,574+ updates, **0 skipped**, `max_wait_scanline: 189`, `cpu_active_pct: 50.15%`, `peak_pcm: 23941`, `audio_faults: 0`, `strict: true`
  - `coop_voyage` (2-player co-op 3-stage expanded playthrough: 120 kills, 678 shots, 4/4 hearts Grade 3): 3,883 updates, **0 skipped**, `max_wait_scanline: 199`, `cpu_active_pct: 55.79%`, `peak_pcm: 26165`, `audio_faults: 0`, `strict: true`
  - `peak_vram_bytes`: `60032` / `65536`
- **Physical NTSC Console:** `physical_console_tested: false` (emulator-verified only).
