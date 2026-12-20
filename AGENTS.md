# CETRAS Project Rules

1. **Always use Nano Banana 3 for game art, HUDs, and title screens:**
   - Never ship a CETRAS showcase game with placeholder/procedural-only graphics, reused starter HUD portraits, or unillustrated title screens.
   - Generate illustrated Mode 1 title screens (`art.title_banner`), custom HUD portraits/ornament tiles (`scene.hud_frame: true`), backgrounds/horizons, and character/vehicle/enemy art with Nano Banana 3 (`image-generator` / `gemini-nano-banana-3`), quantize offline to SNES 4bpp/8bpp hardware palettes, and visually inspect Title, Gameplay, and Victory captures in Luna before shipping.
2. **Always export all compiled ROMs to gitignored `roms/`:**
   - Every compiled `.sfc` cartridge must be exported into the gitignored `roms/` directory at the repository root (automated by `./tools/build-examples`).
3. **Preserve published ROMs by pinning, not by flags, and keep emulator/hardware evidence separate:**
   - Every published ROM records the commit it was built from (`ref` in `docs/example-roms.json`). `./tools/build-examples --check` rebuilds it from that commit and requires the recorded hash, so the shared engine is free to change.
   - Do not add `#ifdef` switches to shared engine code to keep an old ROM identical. Pin the old ROM instead, and give a new release a new `ref` and hash.
   - Where a ROM compiles to different bytes on macOS and Linux, record one hash per platform rather than dropping the check.
   - Never claim physical NTSC console testing unless actually run on real hardware.
