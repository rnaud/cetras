# CETRAS

Build native Super Nintendo games from the command line. Describe a game to a coding agent, edit the project yourself, or combine both. CETRAS compiles a real `.sfc` cartridge and plays controller recordings against it so you can check what changed.

[**Play all 24 ROMs in Browser (GitHub Pages)**](https://rnaud.github.io/cetras/) · [**Download the engine**](https://github.com/rnaud/cetras/releases/download/v0.3.1/cetras-0.3.1.zip) · [**Play Libération**](https://github.com/rnaud/cetras/releases/download/v0.3.1/liberation-paris-0.15.zip) · [**Get 11 playable demos**](https://github.com/rnaud/cetras/releases/download/v0.3.1/cetras-demos-0.3.1.zip) · [Installation](docs/install.md) · [Engine roadmap](ROADMAP.md)

| Libération – Paris 1944 | Sunken Crown (R-Type Shmup) | Aurora Run | Moon Tide |
|:---:|:---:|:---:|:---:|
| ![Two players face an airship over Paris](docs/screens/liberation.png) | ![Brass submarine fights the 64x64 Kraken King boss](docs/screens/sunken-crown.png) | ![Polygon ship over a planet](docs/screens/aurora-run.png) | ![Fishing under a full moon](docs/screens/moon-tide.png) |

These are emulator captures. [Browse the cartridges and controls](docs/demos.md). The downloads contain standalone games. You can play them in an SNES emulator without installing the engine.

## New on main

- **[Playable Web SNES Arcade 2.0 (GitHub Pages)](https://rnaud.github.io/cetras/):** Play all **24 compiled `.sfc` cartridges** directly in your browser with a tactile **below-the-game Super Famicom controller deck** (zero screen overlay), toggleable CRT scanlines, real cover art for all 24 cartridges, keyboard + USB/Bluetooth gamepads, fullscreen, and direct `.sfc` downloads powered by open-source EmulatorJS (Snes9x WebAssembly), built fresh from source on every push to `main` via [`.github/workflows/pages.yml`](.github/workflows/pages.yml).
- **[Astral Loom (original 16-bit Turn-Based JRPG)](games/astral-loom/game.json):** 4-realm 60 fps SNES Turn-Based JRPG (`scene_rpg`, `celestial_grimoire` velvet-indigo & antique-gold HUD) starring Lyra & Cael across Star Haven, Astral Step, Glass Spire, and Loom Sanctum with instant PPU layer-flip battle transitions, **Timed-Hit Crits (1.5×)**, **Starbolt / Loom Mend / Gear Cleave / Chrono Break Arts**, Guard (+4 MP), XP level-ups, a colossal **64×64 multi-phase Eclipse Weaver Boss**, and SRAM saves (`./tools/build-examples astral-loom --check`).
- **[Solar Strike (original Clockwork Automaton 1v1 fighter)](games/solar-strike/game.json):** 3-stage 60 fps Clockwork & Porcelain Automaton dueler (`scene_fighter`, `clockwork_duel` burgundy-lacquer brass HUD with twin 9-tile solid life bars & 99s golden clock) across Celestial Brass Orrery, Sunken Glass Conservatory, and Obsidian Foundry with **Just-Frame Clockwork Parry (`L`/`R`)**, **3-hit chain-cancel combos (`Y→B→X/A`)**, 6f input buffer, 2P Versus + CPU Arcade ladder, stereo BRR SFX, SPC700 soundtrack, and SRAM saves (`./tools/build-examples solar-strike --check`).
- **[Cobalt Dash (original Cavern Acrobat action platformer)](games/cobalt-dash/game.json):** 3-cavern 60 fps scrolling platformer (`scene_platformer`, `crystal_cavern` amethyst-turquoise HUD with live 4-orb hex Phase-Blink gauge) starring a bioluminescent Moth-Cloaked Cave Acrobat across Spore Cave, Prism Chasm, and Magma Geode with **Mid-Air Moth-Flutter Double-Jump**, **6f Coyote Time & Jump Buffer**, **invulnerable Phase-Blink (`L`/`R`/`A`) with cyan afterimage ghost**, 45° slopes, wall-jump, crystal lance, Geode Leviathan bosses, 2P Co-op, and SRAM saves (`./tools/build-examples cobalt-dash --check`).
- **[Apex Circuit (original Dieselpunk Mode 7 Sky-Skiff racer)](games/apex-circuit/README.md):** 3-circuit 60 fps SNES Mode 7 Sky Cup racer (`scene_kart`, `diesel_cockpit` checkered-flag carbon-slate HUD + live 32×32 minimap) with twin-turbine brass Sky-Skiffs, **per-track riveted sky-bridge / canyon viaduct / nebula Mode 7 floors & Brass Wind-Pylon props** across Cloud Arch, Rust Mesa, and Aether Peak, **2-tier Drift Surge** (Amber Mini-Turbo → Electric-Cyan Overdrive), Aether Cubes, EMP Orbs, true 144-scanline Mode 7 HDMA, and SRAM cup + Best Lap saves (`./tools/build-examples apex-circuit --check`).
- **[Iron Front (3-stage industrial run-and-gun)](games/iron-front/README.md):** 3-stage 60 fps SNES run-and-gun (`scene_rungun`, `steel_tactical` olive-drab & caution-stripe HUD) across 3 distinct Nano Banana 3 parallax stages (Dockyard, Sky Bridge, Iron Citadel) with 8-way aiming + `L`/`R` aim-lock, Spread/Heavy MG/Grenades, Bayonet Slash, 3 multi-phase 64×64 bosses, 2P Co-op, and SRAM saves (`./tools/build-examples iron-front --check`).
- **[Sunstone Keep (original Desert Nomad Alchemist action RPG)](games/sunstone-keep/README.md):** 12-room 60 fps SNES action-adventure (`scene_topdown`, `desert_tablet` carved sandstone & lapis HUD) starring a Gold-Masked Desert Nomad Alchemist across sandstone temple & tomb rooms (`SUN COURT`, `OASIS BANK`, `DUNE GROVE`, `SANCTUM`, `TWIN VAULT`) with **Elemental Alchemy Shatter Crits (2× Sun-Scimitar dmg on Prism-stunned foes)**, Alchemical Bombs (`A`), cracked walls, Winged Obsidian Sphinx boss, 2P Co-op, and SRAM saves (`./tools/build-examples sunstone-keep --check`).
- **[Sunken Crown (deep-sea bathysphere horizontal shmup)](games/sunken-crown/README.md):** 3-stage 60 fps horizontal underwater SNES shoot-'em-up (`brass_sonar` deep sea-teal & double-piped brass bulkhead HUD) with multi-band underwater HDMA depth shading, cavern ceiling & seabed collision, **Homing Torpedoes** 3rd loadout (`Select`), arcing Depth-Charges (`A`), Force Pod (`L`/`R`/`X`, co-op shareable), 2-tier Wave Cannon, multi-act stages, active boss hazards, live 5-digit BCD score, SPC700 soundtrack, 4 stereo BRR SFX samples, and dual-slot SRAM saves (`./tools/build-examples sunken-crown --check`).
- **[Libération 0.21 — Faithful Port of liberation-1944](games/liberation/patches/paris-overhaul.json):** Opt-in `combat_overhaul: "arcade"` edition (`./tools/build-examples liberation-overhaul --check`) preserving all 0.15–0.20 ROMs bit-for-bit while bringing `liberation-1944`'s authentic mechanics to SNES: 10 starting arcing **Molotov Cocktails** (`X`) with lingering 150-tick ground petrol fire, **Catch-and-Return** enemy stick-grenades (`RETOUR !`), 22-frame **Dodge Roll** (`A`) with bullet i-frames, shoot-to-free hostages, no point-blank enemy ground fire, 5-dmg close-quarters melee, 3-shot rifles, variable-height jumps, `L`/`R` aim-lock, stereo BRR arcade SFX + screen shake/hitstop, 5-heart co-op Boss Rush, and authentic `missions.json` street/boss progression (with zero invented escort/defend/relay fronts or rescue walls).
- **[Upgraded Tech Demos (all 11 cartridges)](docs/demos.md):** Aurora Run 0.3 adds Shield/Turbo pickups and a Wave 3 3D polygon **Dreadnought Boss**; all 10 Mode demos (`ember-pass`, `neon-velocity`, `moon-tide`, `crown-of-io`, `magma-vault`, `glass-city`, `sonic-garden`, `coral-flight`, `eclipse`, `twin-comets`) feature responsive physical collision, active enemy fire, 2-axis altitude flight, express throttle, and 2× sequencer-synced rhythm streams (`./cetras demos test`).
- **Arcade `shmup`, `rungun`, `topdown` & `racing` (Mode 7) starters:** `./cetras new` now ships dedicated 60 fps SNES runtimes across `shmup`, `rungun`, `topdown` (Zelda-style 2-room vault), and `racing` (real Mode 7 kart oval), plus an automated Zero-Fork 1.0 trial (`tests/test_zero_fork.py`).
- **[Libération 0.20](games/liberation/TIMING.md):** Verified in Luna (`./tools/build-examples liberation-timing --check`), reducing peak Montmartre wait scanline from 222 to 190 with identical state, OAM, SRAM, and captures, alongside a reproducible hands-free console diagnostic.
- **Engine Milestones 0.7–1.0 (build & emulator verified):** Data-driven triggers/rules/enemies/cameras, native hooks, HDMA graphics effects, offline `art-bible` acceptance, multi-pool resource planning & repair, multi-level progression/SRAM saves, ARAM audio planner, 6 genre starters, `./cetras simulate`, `./cetras mcp`, `./cetras migrate`, CI, and reproducible MIT starter-kit packaging. Original NTSC physical console testing remains open; see [HANDOFF.md](HANDOFF.md) and [ROADMAP.md](ROADMAP.md). The `v0.3.1` download links above predate these additions.

![Select your crew](docs/screens/crew-title.png) ![Marcel and Camille in action](docs/screens/crew-boss.png)

[Build Libération 0.19](games/liberation/CREW.md) (`./tools/build-examples liberation-crew --check`) or 0.20 (`./tools/build-examples liberation-timing --check`) and pick your character with Left or Right on each controller. Collect two postcards for Marcel’s higher jump and four for Camille’s faster run. The release downloads above still contain 0.15.

## Learn from a complete game

**[Libération source](games/liberation/)** · **[Sunken Crown source](games/sunken-crown/)** · **[Graphics demo source](tools/lab/)** · **[Rebuild the games](docs/examples.md)**

Follow a rescue from a [district file](games/liberation/patches/paris-montmartre.json) into [native gameplay](engine/main.c). Inspect [Mode 7 flight](tools/lab/reef.py), [train reflections](tools/lab/terminal.py) or a [software triangle renderer](engine/facets.asm). The projects include accepted art inputs, music, controller routes and build recipes.

After setup, try one example or compare all 23 source recipes (the 12 published `v0.3.1` cartridges plus Solar Strike, Cobalt Dash, Apex Circuit 2.0, Iron Front 2.0, Sunstone Keep 2.0, Sunken Crown 2.6, and Libération 0.17–0.21) with their recorded hashes. Every built ROM is also exported automatically to the gitignored `roms/` directory for direct emulator playtesting.

```sh
./tools/build-examples liberation --check
./tools/build-examples sunken-crown --check
./tools/build-examples aurora-run --check
./tools/build-examples --check
```

## Build your first cartridge

Developer preview verified in CI on **macOS Apple Silicon** and **Linux x86-64** (Python 3.9–3.12, GNU Make, host C preprocessor). **Windows** runs the offline unit, schema, migration, and packaging test suite in CI, while native Windows ROM toolchain execution remains pending. Use a directory without spaces.

```sh
git clone https://github.com/rnaud/cetras.git
cd cetras
./tools/setup --video
./cetras doctor
./cetras new games/first --template scene --title RELAY
./cetras release releases/first --project games/first
```

Open **`releases/first/RELAY.sfc`** in an SNES emulator. The release command runs the controller tests and builds twice to check reproducibility. Use a new output directory for each release.

Setup downloads pinned dependencies into a local cache. After setup, normal builds run offline. No AI account, API key or paid service is required. The [installation guide](docs/install.md) covers staging dependencies for a disconnected machine.

## Choose how much code you own

| Starter | Run this in a fresh directory | What you can change |
|---|---|---|
| [Relay](templates/scene/game.json) | `./cetras new games/relay --template scene --title RELAY` | Entities, collision, events, objectives, camera and co-op rules |
| [Circuit](templates/circuit/game.json) | `./cetras new games/puzzle --template circuit --title CIRCUIT` | Puzzle boards, switch rules, indexed art and music |
| [Volt Vault](templates/native/src/main.c) | `./cetras new games/vault --template native --title "VOLT VAULT"` | Your own frame loop, registers, DMA, C and [65816 assembly](templates/native/src/burst.asm) |
| [Genre starters](tools/starters.py) | `./cetras new games/front --template rungun --title "IRON FRONT"` | 7 reusable presets: `shmup`, `rungun`, `platformer`, `topdown`, `racing`, `rpg`, and `fighter` |

You can also extend the shared loop with project hooks. Review third-party source before building it.

## Give an agent a reproducible task

Point your coding agent at the [CETRAS skill](skills/cetras/SKILL.md). Try this after creating Relay.

> Inspect games/first. Change one timed behavior, add a controller recording that demonstrates the change, and show me a before-and-after frame. Check the ROM before saving the edit.

```sh
./cetras capabilities --project games/first
./cetras show --project games/first
./cetras test --project games/first
./cetras preview games/first/replays/pair.json --project games/first --stills 47 118 256
```

Commands return JSON. Failed checks exit nonzero. Replays can report game state, sprite pressure and missed updates. Preview records gameplay with native audio. The [agent guide](skills/cetras/SKILL.md) covers proposed edits, revision checks and recovery.

## Scope and credits

This repository includes the engine, three base starters plus seven reusable genre starters, Libération 0.15–0.21, Sunken Crown 2.5, Iron Front, and eleven playable graphics studies. The target is a stock NTSC SNES. Checks so far use emulation. Physical cartridge timing and save retention remain unverified.

The CETRAS engine and original starter code use the [MIT License](LICENSE). The example game projects, art, soundtracks and screenshots are published for study and are separate from the engine license. See [example scope and credits](docs/examples.md#scope-and-credits). The ROM downloads include the OpenSNES and PVSnesLib notices. The installer fetches [OpenSNES](https://github.com/k0b3n4irb/opensnes), [PVSnesLib](https://github.com/alekmaul/pvsneslib), [Luna](https://github.com/k0b3n4irb/luna) and [other pinned dependencies](tools/dependencies.json) under their respective licenses.
