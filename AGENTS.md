# CETRAS Project Rules

1. **Ship illustrated art in showcase games; the art tool is your choice:**
   - Never ship a CETRAS showcase game with placeholder/procedural-only graphics, reused starter HUD portraits, or unillustrated title screens. Each needs an illustrated Mode 1 title screen (`art.title_banner`), a custom HUD (`scene.hud_frame: true`), and its own backgrounds and characters.
   - Any source works: hand-drawn pixel art (`./cetras import-pixels sheet.png --out art/hero.pixels.json` keeps an indexed PNG's palette and pixels exactly), PNGs from any tool, or optional generation with Nano Banana 3 (`tools/ai.py`). Generation never runs during builds; record provenance for generated art.
   - Inspect Title, Gameplay and Victory captures in Luna before shipping.
2. **Always export all compiled ROMs to gitignored `roms/`:**
   - Every compiled `.sfc` cartridge must be exported into the gitignored `roms/` directory at the repository root (automated by `./tools/build-examples`).
3. **Preserve published ROMs by pinning, not by flags, and keep emulator/hardware evidence separate:**
   - Every published ROM records the commit it was built from (`ref` in `docs/example-roms.json`). `./tools/build-examples --check` rebuilds it from that commit and requires the recorded hash, so the shared engine is free to change.
   - Do not add `#ifdef` switches to shared engine code to keep an old ROM identical. Pin the old ROM instead, and give a new release a new `ref` and hash.
   - Where a ROM compiles to different bytes on macOS and Linux, record one hash per platform rather than dropping the check.
   - Never claim physical NTSC console testing unless actually run on real hardware.
