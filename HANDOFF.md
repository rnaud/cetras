# CETRAS handoff · 19 December 2026

**All 23 ROM recipes — including Solar Strike (1v1 Arcade Fighter), Cobalt Dash (Scrolling Action Platformer), Apex Circuit 2.0 (3 per-track horizons + live minimap), Iron Front 2.0 (3 distinct parallax stages), Sunstone Keep 2.0 (12-room Overworld + 2-Floor Dungeon with Elder NPC & Bombs), Sunken Crown 2.6, faithful Libération 0.21 (`liberation-1944` port), Aurora Run 0.3, Libération 0.15–0.20, all 10 Mode tech demos, and the GitHub Pages Web SNES Arcade — are complete and verified at build and Luna emulator levels.** All 23 cartridges export automatically to the gitignored `roms/` directory via `./tools/build-examples` and deploy to GitHub Pages (`https://rnaud.github.io/cetras/`) via `.github/workflows/pages.yml`. Only physical NTSC SNES console sessions remain open (requiring real hardware).

## Verified showcase cartridges on `main`

| Recipe | Command | Verified SHA-256 | Hardware tested |
|---|---|---|---|
| Solar Strike (`games/solar-strike`) | `./tools/build-examples solar-strike --check` | `0f345ea50e16f833ae2d48ccd61cdcfdda68e994cd2f48e800ee6960cd6aefaf` | No (emulator-verified only) |
| Cobalt Dash (`games/cobalt-dash`) | `./tools/build-examples cobalt-dash --check` | `43b0e3082b4f56dba3d6abd8fb0fce299aeaaa3d02e5c578697b6f666dd28414` | No (emulator-verified only) |
| Apex Circuit 2.0 (`games/apex-circuit`) | `./tools/build-examples apex-circuit --check` | `9624d172cc0b4c57e7727b7b7a05d28a5df4ecf0b28fe9b34bc1bf8981346e73` | No (emulator-verified only) |
| Iron Front 2.0 (`games/iron-front`) | `./tools/build-examples iron-front --check` | `700cf37e7cdb9729792f5cab0fa139b6973c396628ae7a2d696a7bce432a2554` | No (emulator-verified only) |
| Sunstone Keep 2.0 (`games/sunstone-keep`) | `./tools/build-examples sunstone-keep --check` | `4989d75b1341a0f7908dd01263f0d4e4e9f89b1ca26b3ad9c6085b5ae45d1b1b` | No (emulator-verified only) |
| Sunken Crown 2.6 (`games/sunken-crown`) | `./tools/build-examples sunken-crown --check` | `12147a406640319b2fbdd6760a14f7ead4fed9b9a51cfec32961b09e06b09a57` | No (emulator-verified only) |
| Libération 0.21 (`paris-overhaul.json`) | `./tools/build-examples liberation-overhaul --check` | `c39381c3673276aa971171babf61665f15a32a33f229a50002801fed2d02d9c8` | No (emulator-verified only) |
| Aurora Run 0.3 (`tools/lab/vector.c`) | `./tools/build-examples aurora-run --check` | `79f8ab1894650703c1f08a3019a05d50346f8aca01c621a543952601404086c7` | No (emulator-verified only) |
| Libération 0.20 (`paris-timing.json`) | `./tools/build-examples liberation-timing --check` | `2995bc469a496eb3fb85a297e05e7a748ce2892e49f1721a7e6caa546b6fda73` | No (emulator-verified only) |

All five earlier Libération recipes (`liberation`, `liberation-arcade`, `liberation-album`, `liberation-crew`, `liberation-timing`) and Sunken Crown 2.6 rebuild bit-for-bit unchanged.

## Completed milestones

- **GitHub Pages Playable Web SNES Arcade (`docs/play/`, `tools/build-pages`, `.github/workflows/pages.yml`):** Static web arcade powered by open-source EmulatorJS (Snes9x WebAssembly) hosting all 23 freshly built `.sfc` cartridges, per-game SNES control guides, Nano Banana 3 cover thumbnails, gamepad + keyboard support, fullscreen, URL deep-linking, and direct `.sfc` downloads.
- **1v1 Arcade Fighter Runtime & Solar Strike (`engine/scene_fighter.h`, `tools/scene_fighter.py`, `tools/fighter_art.py`, `games/solar-strike/`, `tests/test_fighter.py`):** 60 fps SNES fighting engine with 48×48 8-pose Nano Banana 3 fighters, balanced RGB-distance 3-band arena tile quantization (Sunset Dojo / Neon Rooftop / Volcano Shrine), jab/kick/Solar Wave/uppercut/Super combos, hold-back Guard + chip sparks, hitstop & shake, Best-of-3 rounds, 2P VS + CPU Arcade ladder, stereo BRR SFX, SPC700 score, and SRAM saves (`max_wait_scanline: 87`, `0` skipped, `strict: true`).
- **Scrolling Action Platformer Runtime & Cobalt Dash (`engine/scene_platformer.h`, `tools/scene_platformer.py`, `tools/platformer_art.py`, `games/cobalt-dash/`, `tests/test_platformer.py`):** 60 fps scrolling SNES platformer across 3 512px zones (Skyway, Transit, Reactor) with smooth 45° slope step-up, moving hover platforms, Mega Man X-style wall-slide & wall-jump, air/ground rocket dash, rapid Plasma Buster, checkpoints, gems, drones/turrets + Cyber Mech Bosses, 2P Co-op, stereo BRR SFX, and SRAM saves (`max_wait_scanline: 112`, `0` skipped, `strict: true`).
- **Track 2.0 Upgrades (`Apex Circuit 2.0`, `Iron Front 2.0`, `Sunstone Keep 2.0`):** Per-track Nano Banana 3 Mode 1 horizons + live 32×32 Track Minimap HUD in `Apex Circuit 2.0`; 3 distinct Nano Banana 3 parallax stages (Dockyard, Sky Bridge, Iron Citadel) in `Iron Front 2.0`; 12-room expansion with Village Elder / Bomb Shop NPC, Bombs (`A`), Cracked Bombable Walls, and Twin Knights Mid-Boss Vault in `Sunstone Keep 2.0`.
- **Nano Banana 3 Art Standard & True Per-Scanline Mode 7 HDMA (`AGENTS.md`, `skills/cetras/SKILL.md`):** Saved mandatory Nano Banana 3 art rule; visually verified Title, Gameplay, and Victory captures in Luna across all showcase titles.
- **Sunken Crown 2.6, Faithful Libération 0.21, Aurora Run 0.3, Zero-Fork 1.0 Trial, Engine Milestones 0.7–0.11 & Libération 0.15–0.20:** All preserved and verified (`./tools/build-examples --check` -> 23/23 `matches_release: true`).

## Remaining physical-hardware checks

Arrange an original NTSC SNES session with a flash cartridge and run the `./cetras console` checklists separately for the target cartridges (`Solar Strike`, `Cobalt Dash`, `Apex Circuit 2.0`, `Iron Front 2.0`, `Sunstone Keep 2.0`, `Sunken Crown 2.6`, and `Libération 0.20/0.21`).
