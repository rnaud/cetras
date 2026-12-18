# CETRAS

Build native Super Nintendo games from the command line. Describe a game to a coding agent, edit the project yourself, or combine both. CETRAS compiles a real `.sfc` cartridge and plays controller recordings against it so you can check what changed.

[**Download the engine**](https://github.com/rnaud/cetras/releases/download/v0.3.1/cetras-0.3.1.zip) · [**Play Libération**](https://github.com/rnaud/cetras/releases/download/v0.3.1/liberation-paris-0.15.zip) · [**Get 11 playable demos**](https://github.com/rnaud/cetras/releases/download/v0.3.1/cetras-demos-0.3.1.zip) · [Installation](docs/install.md) · [Engine roadmap](ROADMAP.md)

| Libération – Paris 1944 | Sunken Crown (R-Type Shmup) | Aurora Run | Moon Tide |
|:---:|:---:|:---:|:---:|
| ![Two players face an airship over Paris](docs/screens/liberation.png) | ![Brass submarine fights the 64x64 Kraken King boss](docs/screens/sunken-crown.png) | ![Polygon ship over a planet](docs/screens/aurora-run.png) | ![Fishing under a full moon](docs/screens/moon-tide.png) |

These are emulator captures. [Browse the cartridges and controls](docs/demos.md). The downloads contain standalone games. You can play them in an SNES emulator without installing the engine.

## New on main

- **[Sunken Crown (underwater R-Type shooter example)](games/sunken-crown/README.md):** 3-stage 60 fps horizontal underwater SNES shoot-'em-up with 8-way brass mini-submarine flight, rapid plasma torpedoes, Force Pod Twin+Spread upgrades, 32×32 R-Type charged Wave Cannon beams, 16×16 blazing enemy plasma orbs, 3-frame 32×32 underwater fireball/shockwave explosions, three giant 64×64 multi-phase bosses (*Coral Leviathan*, *Abyssal Manta*, *Kraken King*), Mode 1 illustrated title screen, 1993–1994 riveted antique-brass HUD, HDMA shimmering water, 3-voice SPC700 soundtrack, and dual-slot SRAM saves built without an engine fork (`./tools/build-examples sunken-crown --check`).
- **[Libération 0.20](games/liberation/TIMING.md):** Verified in Luna (`./tools/build-examples liberation-timing --check`), reducing peak Montmartre wait scanline from 222 to 190 with identical state, OAM, SRAM, and captures, alongside a reproducible hands-free console diagnostic.
- **Engine Milestones 0.7–1.0 (build & emulator verified):** Data-driven triggers/rules/enemies/cameras, native hooks, HDMA graphics effects, offline `art-bible` acceptance, multi-pool resource planning & repair, multi-level progression/SRAM saves, ARAM audio planner, 6 genre starters, `./cetras simulate`, `./cetras mcp`, `./cetras migrate`, CI, and reproducible MIT starter-kit packaging. Original NTSC physical console testing remains open; see [HANDOFF.md](HANDOFF.md) and [ROADMAP.md](ROADMAP.md).

![Select your crew](docs/screens/crew-title.png) ![Marcel and Camille in action](docs/screens/crew-boss.png)

[Build Libération 0.19](games/liberation/CREW.md) (`./tools/build-examples liberation-crew --check`) or 0.20 (`./tools/build-examples liberation-timing --check`) and pick your character with Left or Right on each controller. Collect two postcards for Marcel’s higher jump and four for Camille’s faster run. The release downloads above still contain 0.15.

## Learn from a complete game

**[Libération source](games/liberation/)** · **[Sunken Crown source](games/sunken-crown/)** · **[Graphics demo source](tools/lab/)** · **[Rebuild the games](docs/examples.md)**

Follow a rescue from a [district file](games/liberation/patches/paris-montmartre.json) into [native gameplay](engine/main.c). Inspect [Mode 7 flight](tools/lab/reef.py), [train reflections](tools/lab/terminal.py) or a [software triangle renderer](engine/facets.asm). The projects include accepted art inputs, music, controller routes and build recipes.

After setup, try one example or compare the twelve downloadable cartridges and the three source previews with their recorded hashes.

```sh
./tools/build-examples liberation --check
./tools/build-examples sunken-crown --check
./tools/build-examples aurora-run --check
./tools/build-examples --check
```

## Build your first cartridge

Early developer preview. The tested host is an Apple Silicon Mac with Python 3.9, pip and Xcode Command Line Tools. The installer also targets Linux x86-64, where execution still needs verification. Use a directory without spaces. Native Windows support is pending.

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

This release includes the engine, three editable starters, the SNES port of Libération 0.15 and eleven playable graphics studies. The target is a stock NTSC SNES. Checks so far use emulation. Physical cartridge timing and save retention remain unverified.

The CETRAS engine and original starter code use the [MIT License](LICENSE). The example game projects, art, soundtracks and screenshots are published for study and are separate from the engine license. See [example scope and credits](docs/examples.md#scope-and-credits). The ROM downloads include the OpenSNES and PVSnesLib notices. The installer fetches [OpenSNES](https://github.com/k0b3n4irb/opensnes), [PVSnesLib](https://github.com/alekmaul/pvsneslib), [Luna](https://github.com/k0b3n4irb/luna) and [other pinned dependencies](tools/dependencies.json) under their respective licenses.
