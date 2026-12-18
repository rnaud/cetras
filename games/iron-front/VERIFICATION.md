# Iron Front Verification Record

- **Genre:** 3-Stage Arcade Run-and-Gun (Solo & 2-Player Co-Op)
- **Cartridge:** `IRON-FRONT.sfc` (`262144` bytes, LoROM FastROM + 8 KB SRAM)
- **Verified ROM SHA-256:** `1cb822bd49e378d498ff17240d47c485e30f395856339be1539adce32063308b`
- **Engine (`scene_rungun` + `HAS_ARCADE_SFX`):** 8-way aiming + `L`/`R` aim-lock, variable-height jump, crouch/drop-through, 12 player shots (Rifle, 5-way Spread, Heavy MG, arcing Grenades), auto bayonet melee slash, 10 simultaneous enemies/crates/pickups with 16-frame knockback death animations, 12 simultaneous enemy bullets/grenades, 64×64 multi-phase bosses, hardware screen shake, hitstop, 3-voice SPC700 score, 4 stereo BRR SFX samples, and dual-slot SRAM saves.
- **Emulator (`luna 1.44.0+c14ce34`):**
  - `solo` (Solo 3-stage playthrough: 23 kills/crates/bosses, Spread + Heavy MG + Grenades, all 3 bosses defeated, SRAM saves): 1,345 updates, **0 skipped**, `max_wait_scanline: 153`, `cpu_active_pct: 43.0%`, `peak_pcm: 23860`, `audio_faults: 0`
  - `coop` (2-player co-op 3-stage playthrough: 260 shots, 23 kills, Grade S): 1,345 updates, **0 skipped**, `max_wait_scanline: 171`, `cpu_active_pct: 50.26%`, `peak_pcm: 29358`, `audio_faults: 0`
- **Physical NTSC Console:** `physical_console_tested: false` (emulator-verified only).
