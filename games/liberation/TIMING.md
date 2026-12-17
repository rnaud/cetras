# Libération 0.20 · Street timing and console diagnostic

Libération 0.20 keeps the exact gameplay, art, saves, crew abilities and 51 controller recordings of [0.19](CREW.md), while adding two opt-in street optimizations (`sprite_writer: "packed"` and `rescue_index: "pages"`) to finish each frame earlier before VBlank.

## Measurements (Luna 1.44.0)

Measured on the two-controller Montmartre route `part_first` (10,859 updates) and the full seven-district Story routes against the 0.19 baseline (`2eebedbe0e266b82d235ca23c73628214a5d634a9088caa81cb01213d832b110`). Physical NTSC console testing remains open.

| Check | 0.19 baseline | 0.20 timing | Notes |
|---|---:|---:|---|
| `part_first` latest wait scanline | 222 | 190 | −32 scanlines at peak frame 6,741 |
| `part_first` mean scanline change | — | −16.07 | 10,838 earlier, 0 later, 21 unchanged |
| `part_first` CPU active | 46.84% | 41.02% | Identical state, OAM, SRAM and 23 captures |
| `part_first` audio envelope | — | 0.999864 | 3,618 × 50 ms RMS windows, −0.00058 dB |
| Solo Story (34,532 updates) | 185 | 161 | 0 skipped updates |
| Co-op Story (34,423 updates) | 222 | 190 | 0 skipped updates, 126 checkpoint boots |

All 51 packaged campaign journey hashes, assets, recordings, state bytes, latched OAM bytes, battery bytes, and 23 sampled frames (including the `MISS 00000` results screen at frame 10,819) match 0.19 bit-for-bit.

## Hands-free diagnostic

[attract.py](check/attract.py) compiles a disposable positive control (`db5a010dc5fb4d2fd99d0acf060e886a44d21eebe8b7a0b10974ee6fe0030073`) that forces one missed refresh and verifies `MISS 00001` on pause, then builds a reproducible 0-SRAM diagnostic cartridge (`CETRAS PARIS TEST`, `b9ba1412b3fe0008386bcd5b7aad53f0ef2359edceee28a1e93960c16816574c`) with the 818 controller changes of `part_first` embedded. In Luna it replays all 10,937 updates without physical input, matches all 23 reference images, stays within sprite limits (peak 19/32 objects, 32/34 slivers) and holds on `MISS 00000`.

## Build and verify

After [setup](../../docs/install.md), run `./tools/build-examples liberation-timing --check` from the repository root. The recorded evidence lives in [timing-results.json](check/timing-results.json). All four earlier recipes (`liberation`, `liberation-arcade`, `liberation-album`, `liberation-crew`) rebuild bit-for-bit unchanged.

## Implementation

- [engine/sprites.asm](../../engine/sprites.asm): 65816 packed OAM writer (`big`, `sprite`, `cap_row`) delegating clipped edge rows to C (`clipped_row`).
- [tools/native.py](../../tools/native.py) and [engine/main.c](../../engine/main.c): 256-pixel page rescue index (`first_goal`) and active salute timer counter (`cheer_left`).
- [games/liberation/patches/paris-timing.json](patches/paris-timing.json): opts into both settings on top of `paris-crew.json`.
