# CETRAS handoff · 19 December 2026

**All 21 ROM recipes — including Sunken Crown 2.6, faithful Libération 0.21 (`liberation-1944` port), Aurora Run 0.3, Sunstone Keep (top-down Zelda-style runtime), Apex Circuit (real SNES Mode 7 kart racer), Iron Front, Libération 0.15–0.20, all 10 Mode tech demos, and the automated Zero-Fork 1.0 trial — are complete and verified at build and Luna emulator levels.** All 21 cartridges export automatically to the gitignored `roms/` directory via `./tools/build-examples`. Only physical NTSC SNES console sessions remain open (requiring real hardware).

## Verified showcase cartridges on `main`

| Recipe | Command | Verified SHA-256 | Hardware tested |
|---|---|---|---|
| Sunken Crown 2.6 (`games/sunken-crown`) | `./tools/build-examples sunken-crown --check` | `12147a406640319b2fbdd6760a14f7ead4fed9b9a51cfec32961b09e06b09a57` | No (emulator-verified only) |
| Libération 0.21 (`paris-overhaul.json`) | `./tools/build-examples liberation-overhaul --check` | `c39381c3673276aa971171babf61665f15a32a33f229a50002801fed2d02d9c8` | No (emulator-verified only) |
| Sunstone Keep (`games/sunstone-keep`) | `./tools/build-examples sunstone-keep --check` | `718690b13271e4a2f7c6b13a78da5829c14e55e32f345a6b4088b4c8529ffdb3` | No (emulator-verified only) |
| Apex Circuit (`games/apex-circuit`) | `./tools/build-examples apex-circuit --check` | `e119afd9cadb4715116aa98765e0e3112ce60db901c135e9890a0f8ad8a9c8c3` | No (emulator-verified only) |
| Aurora Run 0.3 (`tools/lab/vector.c`) | `./tools/build-examples aurora-run --check` | `79f8ab1894650703c1f08a3019a05d50346f8aca01c621a543952601404086c7` | No (emulator-verified only) |
| Iron Front (`games/iron-front`) | `./tools/build-examples iron-front --check` | `d61b007445d28e636c23860e25d9d6b5d91c563b908d40c1a7a6aba4654d1407` | No (emulator-verified only) |
| Libération 0.20 (`paris-timing.json`) | `./tools/build-examples liberation-timing --check` | `2995bc469a496eb3fb85a297e05e7a748ce2892e49f1721a7e6caa546b6fda73` | No (emulator-verified only) |

All five earlier Libération recipes (`liberation`, `liberation-arcade`, `liberation-album`, `liberation-crew`, `liberation-timing`) and Sunken Crown 2.6 rebuild bit-for-bit unchanged.

## Completed milestones

- **Nano Banana 3 Art Standard & True Per-Scanline Mode 7 HDMA (`AGENTS.md`, `skills/cetras/SKILL.md`, `tools/art.py`, `tools/kart_art.py`, `tools/scene_kart.py`, `engine/scene_kart.h`):** Saved mandatory Nano Banana 3 art rule (`AGENTS.md`); generated illustrated Mode 1 title screens (`art.title_banner`), custom HUD portraits (`art.hud_portrait`), and a 360° mountain horizon (`art.horizon`) for `apex-circuit`, `sunstone-keep`, and `iron-front`; replaced 40-band Mode 7 HDMA with **true 144-scanline per-line HDMA** (512 KiB LoROM, 128 angles × 144 scanlines, zero horizontal shearing, zero title VRAM corruption, clean single-chevron boost pads).

- **Sunken Crown 2.6 (`tests/test_sunken_crown.py`, `tests/test_shmup.py`):** Added 6 dedicated Slot 22 OAM tiles (bubbles, depth-charges, homing torpedoes, boss telegraph warning badge, propeller wake, muzzle flash), cavern ceiling & seabed terrain collision (with seabed-bouncing Depth-Charges and Force Pod ceiling/floor scraping), and a **Homing Torpedoes** 3rd loadout (`Select` toggle), all at 60 fps (`0` skipped, `audio_faults == 0`, `strict: true`).
- **Faithful Libération 0.21 (`tests/test_overhaul.py`):** Aligned `paris-overhaul.json` and `HAS_COMBAT_OVERHAUL` strictly with `https://github.com/rnaud/liberation-1944/` — stripped all invented CETRAS `escort`/`defend`/`relay` fronts, street rescue walls, Shield Troopers, random Grenadiers, and sky artillery; implemented authentic 10 starting arcing **Molotov Cocktails** (`X`) with lingering 150-tick ground petrol fire, **Catch-and-Return** enemy stick-grenades (`RETOUR !`), 22-frame **Dodge Roll** (`A`) with bullet i-frames, shoot-to-free hostages, no point-blank enemy fire, 5-dmg close-quarters melee, `L`/`R` aim-lock, variable jump, and 5-heart co-op Boss Rush.
- **Aurora Run 0.3 (`./cetras demos test --scene vector`):** Added Wave 2+ Shield/Turbo pickups (rapid-fire burst) and a Wave 3 3D polygon **Dreadnought Boss** with twin plasma salvos.
- **Top-Down Zelda Runtime & Sunstone Keep (`engine/scene_topdown.h`, `tools/scene_topdown.py`, `tools/topdown_art.py`, `games/sunstone-keep/`, `tests/test_topdown.py`):** Reusable 60 fps top-down action-adventure engine with precompiled ROM room tilemaps, directional Sword Slash (`Y`/`B`), returning Boomerang (`X`/`A`), Shield (`L`/`R`), switches/gates, keys/locked doors, chests, Slimes/Knights/Archers + 32×32 Guardian Boss, 2P co-op, stereo BRR SFX, 3-voice SPC700 music, SRAM saves, upgraded `topdown` starter, and 5-room showcase `Sunstone-Keep.sfc` (`0` skipped, `strict: true`).
- **Real SNES Mode 7 Kart Runtime & Apex Circuit (`engine/scene_kart.h`, `tools/scene_kart.py`, `tools/kart_art.py`, `games/apex-circuit/`, `tests/test_kart.py`):** Reusable 60 fps SNES Mode 7 kart racer with 6-channel HDMA split-screen (Mode 1 360° horizon sky & HUD on lines 0–79; Mode 7 perspective racetrack on lines 80–223), 128-angle precomputed ROM Mode 7 matrices, 8-chunk VBlank map streaming (`0` skipped across circuit transitions!), 3 AI rival karts with depth-sorted 3-scale OAM projection, drift mini-turbos (`L`/`R`), boost pads, `?` item cubes (Nitro Boost & Homing Shell on `X`/`A`), SRAM cup saves, upgraded `racing` starter, and 3-circuit showcase `Apex-Circuit.sfc` (`max_wait_scanline: 175`, `0` skipped, `strict: true`).
- **Zero-Fork 1.0 Trial & Auto-Export (`tests/test_zero_fork.py`, `tools/build-examples`):** Automated test proving `./cetras new` + JSON customization + `src/hooks.h` native C hook + double-build `./cetras release` reproducibility without modifying `engine/`; all 21 cartridges export automatically to gitignored `roms/`.
- **Engine Milestones 0.7–0.11 & Libération 0.20:** All preserved and verified (`tests/test_foundations.py`, `tests/test_graphics_resources.py`, `tests/test_complete_games.py`, `tests/test_agent_workflow.py`, `tests/test_distribution.py`, `tests/test_rungun.py`, `tests/test_shmup.py`).

## Remaining physical-hardware checks

Arrange an original NTSC SNES session with a flash cartridge and run the `./cetras console` checklists separately for the target cartridges (`Libération 0.20/0.21`, `Sunken Crown 2.6`, `Sunstone Keep`, `Apex Circuit`, and `Iron Front`).
