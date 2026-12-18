# Sunken Crown Verification Record

- **Genre:** 3-Stage Underwater R-Type Horizontal Shoot-'Em-Up (Solo & 2-Player Co-Op)
- **Cartridge:** `SUNKEN-CROWN.sfc` (`262144` bytes, LoROM FastROM + 8 KB SRAM)
- **Verified ROM SHA-256:** `a91738c5448200d4d33c02b10d81ec5038f8646ed274a9937b8b71894fa469d5`
- **Project Revision:** `5f02f16dcf9afe2a90716801a01d29045bf347e972de779f2aa5e83cb0ae1f9c`
- **Reproducible Rebuild:** Confirmed bit-identical SHA-256 via `./cetras retest --rebuild-from games/sunken-crown` (`differences: {}`)
- **Art Bible (`--verify`):** 6 accepted sheets, 0 failures, full Nano Banana 3 provenance recorded in `art-bible.json` and `ART.md`
- **Emulator (`luna 1.44.0+c14ce34`):**
  - `voyage` (Solo 3-stage playthrough: Force Pod upgrade, R-Type Wave Cannon, all three 64×64 bosses *Coral Leviathan*, *Abyssal Manta*, *Kraken King*, chain explosions, SRAM saves): 1,270 updates, **0 skipped**, `max_wait_scanline: 139`, `cpu_active_pct: 34.58%`, `peak_pcm: 6215`
  - `coop_voyage` (2-player co-op 3-stage playthrough): 1,170 updates, **0 skipped**, `max_wait_scanline: 130`, `cpu_active_pct: 36.60%`, `peak_pcm: 5410`
  - `peak_vram_bytes`: `60032` / `65536` (`28` linked assets)
- **Visual Inspection:** All 8 action stills visually verified from Luna captures (Title Screen, Stage 1 wave + Wave Cannon + Force Pod, Boss 1 Coral Leviathan, Boss 1 chain explosions, Boss 2 Abyssal Manta + Wave Cannon, Boss 3 Kraken King + 16×16 plasma barrage, Boss 3 chain explosions, and Victory screen).
- **Physical NTSC Console:** `physical_console_tested: false` (emulator-verified only).
