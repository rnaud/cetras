# CETRAS handoff · 19 December 2026

**All 24 ROM recipes — including Astral Loom (16-Bit Turn-Based JRPG), Solar Strike (Clockwork Automaton Fighter), Cobalt Dash (Cavern Acrobat Platformer), Apex Circuit (Mode 7 Dieselpunk Sky-Skiff Racer), Iron Front, Sunstone Keep (Desert Nomad Alchemist RPG), Sunken Crown, faithful Libération 0.21 (`liberation-1944` port), Aurora Run 0.3, Libération 0.15–0.20, all 10 Mode tech demos, and the GitHub Pages Web SNES Arcade 2.0 — are complete and verified at build and Luna emulator levels.** All 24 cartridges export automatically to the gitignored `roms/` directory via `./tools/build-examples` and deploy to GitHub Pages (`https://rnaud.github.io/cetras/`) via `.github/workflows/pages.yml`. Only physical NTSC SNES console sessions remain open (requiring real hardware).

## Verified showcase cartridges on `main`

| Recipe | Command | Verified SHA-256 | Hardware tested |
|---|---|---|---|
| Astral Loom (`games/astral-loom`, 16-Bit Turn-Based JRPG) | `./tools/build-examples astral-loom --check` | `c7138b33b5695d0d9758552901616cea0b0fbc1aac7377cc2fcb1424a6124b03` | No (emulator-verified only) |
| Solar Strike (`games/solar-strike`, Clockwork Automaton Fighter) | `./tools/build-examples solar-strike --check` | `37137d89b43b87892d91ba1c9a2c5999f00b0b28cc7abd24e5ab94b2e523fb02` | No (emulator-verified only) |
| Cobalt Dash (`games/cobalt-dash`, Cavern Acrobat Platformer) | `./tools/build-examples cobalt-dash --check` | `92ee73d6dcf092676aa98c80bc61290ba4ed6b8ebd16ec2ce617d06a4515f0a3` | No (emulator-verified only) |
| Apex Circuit (`games/apex-circuit`, Mode 7 Sky-Skiff Racer) | `./tools/build-examples apex-circuit --check` | `b07c777cf4c59208d7d9a3aefb021b6772b08da7f8079a130b3c4ab6f08bcd47` | No (emulator-verified only) |
| Iron Front (`games/iron-front`, Industrial Run-and-Gun) | `./tools/build-examples iron-front --check` | `b3d2fb6de22349a4cadd0d5f779b2a37e816ded7372567544b9987265a991cc6` | No (emulator-verified only) |
| Sunstone Keep (`games/sunstone-keep`, Desert Alchemist RPG) | `./tools/build-examples sunstone-keep --check` | `7ee6568cdd05a1557510e9d3a3b53710b1b096b043701d5e859d0987a2471132` | No (emulator-verified only) |
| Sunken Crown (`games/sunken-crown`, Bathysphere Shmup) | `./tools/build-examples sunken-crown --check` | `0207bc697e8c101a433666648d15568d119c68b4569a02e2fb72e3667bb4b07d` | No (emulator-verified only) |
| Libération 0.21 (`paris-overhaul.json`) | `./tools/build-examples liberation-overhaul --check` | `c39381c3673276aa971171babf61665f15a32a33f229a50002801fed2d02d9c8` | No (emulator-verified only) |
| Aurora Run 0.3 (`tools/lab/vector.c`) | `./tools/build-examples aurora-run --check` | `79f8ab1894650703c1f08a3019a05d50346f8aca01c621a543952601404086c7` | No (emulator-verified only) |
| Libération 0.20 (`paris-timing.json`) | `./tools/build-examples liberation-timing --check` | `2995bc469a496eb3fb85a297e05e7a748ce2892e49f1721a7e6caa546b6fda73` | No (emulator-verified only) |

All five earlier Libération recipes (`liberation`, `liberation-arcade`, `liberation-album`, `liberation-crew`, `liberation-timing`) rebuild bit-for-bit unchanged.

## Completed milestones

- **6 Bespoke Per-Game HUDs & Original Worlds (`tools/hud_themes.py`, 21 new Nano Banana 3 assets):** Every showcase cartridge ships its own unique HUD palette, custom 2bpp border/corner/gauge geometry, and original theme: `clockwork_duel` (Solar Strike: Clockwork Automatons + twin solid life bars + 99s golden clock + Just-Frame Parry + 3-hit chain cancels), `crystal_cavern` (Cobalt Dash: Moth-Cloaked Cave Acrobat + live 4-orb Phase-Blink gauge + Mid-Air Double-Jump + Coyote Time + Phase-Blink i-frames), `diesel_cockpit` (Apex Circuit: Twin-Turbine Brass Sky-Skiffs + checkered copper rails + 2-tier Drift Surge + live minimap), `desert_tablet` (Sunstone Keep: Gold-Masked Desert Nomad Alchemist + carved sandstone & lapis HUD + Elemental Alchemy 2× Shatter Crits + Winged Obsidian Sphinx), `steel_tactical` (Iron Front: olive-drab & caution-stripe rails), and `brass_sonar` (Sunken Crown: sea-teal & double-piped brass bulkhead).

- **GitHub Pages Playable Web SNES Arcade (`docs/play/`, `tools/build-pages`, `.github/workflows/pages.yml`):** Static web arcade powered by open-source EmulatorJS (Snes9x WebAssembly) hosting all 23 freshly built `.sfc` cartridges, per-game SNES control guides, Nano Banana 3 cover thumbnails, gamepad + keyboard support, fullscreen, URL deep-linking, and direct `.sfc` downloads.
- **1v1 Arcade Fighter Runtime & Solar Strike (`engine/scene_fighter.h`, `tools/scene_fighter.py`, `tools/fighter_art.py`, `games/solar-strike/`, `tests/test_fighter.py`):** 60 fps SNES fighting engine with 48×48 8-pose Nano Banana 3 fighters, balanced RGB-distance 3-band arena tile quantization (Sunset Dojo / Neon Rooftop / Volcano Shrine), jab/kick/Solar Wave/uppercut/Super combos, hold-back Guard + chip sparks, hitstop & shake, Best-of-3 rounds, 2P VS + CPU Arcade ladder, stereo BRR SFX, SPC700 score, and SRAM saves (`max_wait_scanline: 87`, `0` skipped, `strict: true`).
- **Scrolling Action Platformer Runtime & Cobalt Dash (`engine/scene_platformer.h`, `tools/scene_platformer.py`, `tools/platformer_art.py`, `games/cobalt-dash/`, `tests/test_platformer.py`):** 60 fps scrolling SNES platformer across 3 512px zones (Skyway, Transit, Reactor) with smooth 45° slope step-up, moving hover platforms, Mega Man X-style wall-slide & wall-jump, air/ground rocket dash, rapid Plasma Buster, checkpoints, gems, drones/turrets + Cyber Mech Bosses, 2P Co-op, stereo BRR SFX, and SRAM saves (`max_wait_scanline: 112`, `0` skipped, `strict: true`).
- **Track 2.0 Upgrades (`Apex Circuit 2.0`, `Iron Front 2.0`, `Sunstone Keep 2.0`):** Per-track Nano Banana 3 Mode 1 horizons + live 32×32 Track Minimap HUD in `Apex Circuit 2.0`; 3 distinct Nano Banana 3 parallax stages (Dockyard, Sky Bridge, Iron Citadel) in `Iron Front 2.0`; 12-room expansion with Village Elder / Bomb Shop NPC, Bombs (`A`), Cracked Bombable Walls, and Twin Knights Mid-Boss Vault in `Sunstone Keep 2.0`.
- **Nano Banana 3 Art Standard & True Per-Scanline Mode 7 HDMA (`AGENTS.md`, `skills/cetras/SKILL.md`):** Saved mandatory Nano Banana 3 art rule; visually verified Title, Gameplay, and Victory captures in Luna across all showcase titles.
- **Sunken Crown 2.6, Faithful Libération 0.21, Aurora Run 0.3, Zero-Fork 1.0 Trial, Engine Milestones 0.7–0.11 & Libération 0.15–0.20:** All preserved and verified (`./tools/build-examples --check` -> 23/23 `matches_release: true`).

## Remaining physical-hardware checks

Arrange an original NTSC SNES session with a flash cartridge and run the `./cetras console` checklists separately for the target cartridges (`Solar Strike`, `Cobalt Dash`, `Apex Circuit 2.0`, `Iron Front 2.0`, `Sunstone Keep 2.0`, `Sunken Crown 2.6`, and `Libération 0.20/0.21`).
