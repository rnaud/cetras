# Sunken Crown Verification Record

- **Genre:** 3-Stage Arcade Underwater R-Type Horizontal Shoot-'Em-Up (Solo & 2-Player Co-Op)
- **Cartridge:** `SUNKEN-CROWN.sfc` (`262144` bytes, LoROM FastROM + 8 KB SRAM)
- **Verified ROM SHA-256:** `ce08c77c66dc45d379e3c61d0074c2a9cd7f3a8c1ff780dffde9dc26a4a100c5`
- **Arcade Core (`scene_shmup` v2):** 8-way normalized subpixel flight, forgiving 8×8 cockpit core hitbox, 12 player shots, physical R-Type Force Pod (dock/launch via `L`/`R`/`X`, bullet shield, boss ram, synced turret fire), Lv0/Lv1/Lv2 Overdrive weapons, 32×32 Wave Cannon, 10 simultaneous enemies/turrets/destructible coral reef blocks, 12 enemy plasma orbs, 6 explosions, hardware screen shake, hitstop, seamless H-mirrored infinite parallax, and 4 stereo BRR arcade SFX samples (`sfxboom`, `sfxzap`, `sfxclang`, `sfxroar`) alongside 3-voice SPC700 music.
- **Art Bible (`--verify`):** 6 accepted sheets, 0 failures, full Nano Banana 3 provenance recorded in `art-bible.json` and `ART.md`
- **Emulator (`luna 1.44.0+c14ce34`):**
  - `voyage` (Solo 3-stage arcade playthrough: 66 enemies/reefs/bosses destroyed, Force Pod launch/recall & loss-on-hit, Wave Cannon, all 3 multi-phase 64×64 bosses, SRAM saves): 2,585 updates, **0 skipped**, `max_wait_scanline: 179`, `cpu_active_pct: 43.12%`, `peak_pcm: 27057`, `sprites.objects.peak: 13/32`, `sprites.slivers.peak: 33/34` (`possible_overflow: false`)
  - `coop_voyage` (2-player co-op 3-stage arcade playthrough: 65 kills, 369 shots): 2,485 updates, **0 skipped**, `max_wait_scanline: 187`, `cpu_active_pct: 45.72%`, `peak_pcm: 20806`
  - `peak_vram_bytes`: `60032` / `65536`
- **Visual Inspection:** Action stills visually verified across Coral Shelf (docked Force Pod, destructible reef blocks, sea-mine, explosions), Kelp Trench (launched Force Pod firing synced Twin Lasers at twin sea-mines), and Crown Vault (Overdrive 5-way spread + Force Pod vs. Kraken King) with seamless parallax scrolling.
- **Physical NTSC Console:** `physical_console_tested: false` (emulator-verified only).
