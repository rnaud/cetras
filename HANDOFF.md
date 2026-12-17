# CETRAS handoff · 17 December 2026

**Libération 0.20 emulator verification is complete.** The verified recipe is `liberation-timing` ([TIMING.md](games/liberation/TIMING.md), [timing-results.json](games/liberation/check/timing-results.json)), with playable ROM SHA-256 `2995bc469a496eb3fb85a297e05e7a748ce2892e49f1721a7e6caa546b6fda73`. All four earlier Libération recipes (`liberation`, `liberation-arcade`, `liberation-album`, `liberation-crew`) rebuild bit-for-bit unchanged. Original NTSC console testing remains open.

## Verified emulator evidence (Luna 1.44.0)

| Build | Latest scanline (`part_first`) | CPU active | Solo Story peak | Co-op Story peak |
|---|---:|---:|---:|---:|
| 0.19 baseline | 222 | 46.84% | 185 | 222 |
| 0.20 timing | 190 | 41.02% | 161 | 190 |

- **Raster comparison (`raster.py`):** −32 scanlines at peak frame 6,741, −16.07 mean scanline reduction across 10,859 updates (10,838 earlier, 0 later, 21 unchanged). Identical state, OAM, SRAM, all 51 journey hashes, all 23 sampled images (including frame 10,819 with `MISS 00000`), and 50 ms audio envelope (`rms_correlation: 0.999864`, `level_delta_db: -0.00058`).
- **Hands-free diagnostic (`attract.py`):** Fixed the positive control assertion to expect both `"missed game updates"` and `"frame 130: nonconsecutive campaign updates"` at the deliberately skipped frame (`first + 118`). Control ROM (`db5a010dc5fb4d2fd99d0acf060e886a44d21eebe8b7a0b10974ee6fe0030073`) paused with `MISS 00001`. Reproducible 0-SRAM diagnostic (`CETRAS PARIS TEST`, `b9ba1412b3fe0008386bcd5b7aad53f0ef2359edceee28a1e93960c16816574c`) replayed all 10,937 updates with zero physical input, matched all 23 captures, held on `MISS 00000`, and stayed within sprite limits (peak 19/32 objects, 32/34 slivers).
- **Regression suite:** `audit`, `saves` (126 checkpoint boots), `continuity.py`, `retest` (solo Story), `roster.py`, `collection.py`, `replay swap.json`, `console`, all 20 unit tests (`unittest`), `bench`, and `./tools/build-examples NAME --check` for all five Libération recipes all passed.

## Remaining hardware check

Arrange an original NTSC console session. Test the real playable cartridge (`2995bc469a496eb3fb85a297e05e7a748ce2892e49f1721a7e6caa546b6fda73`) separately from the hands-free diagnostic (`b9ba1412b3fe0008386bcd5b7aad53f0ef2359edceee28a1e93960c16816574c`). Record hashes, console, flash cartridge, cold boot, reset, audio, edge visibility, controller behavior, misses and save persistence.

## Next work: engine roadmap

Continue on [ROADMAP.md](ROADMAP.md), starting with **Milestone 0.7 · Engine foundations** (decoupling game content from shared C, compiled entities/components/timed behaviors/collision/triggers/events/cameras/objectives, adding a new rule and enemy from versioned data without editing shared C, native hooks, and standalone C/65816 cartridge verification).
