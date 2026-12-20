# CETRAS

Build native Super Nintendo games from the command line. Describe a game to a coding agent, edit the project yourself, or combine both. CETRAS compiles a real `.sfc` cartridge and plays controller recordings against it so you can check what changed.

[**Play all 24 ROMs in Browser (GitHub Pages)**](https://rnaud.github.io/cetras/) · [**Download the engine**](https://github.com/rnaud/cetras/releases/download/v0.3.1/cetras-0.3.1.zip) · [**Play Libération**](https://github.com/rnaud/cetras/releases/download/v0.3.1/liberation-paris-0.15.zip) · [**Get 11 playable demos**](https://github.com/rnaud/cetras/releases/download/v0.3.1/cetras-demos-0.3.1.zip) · [Installation](docs/install.md) · [Engine roadmap](ROADMAP.md)

| Libération – Paris 1944 | Sunken Crown (R-Type Shmup) | Aurora Run | Moon Tide |
|:---:|:---:|:---:|:---:|
| ![Two players face an airship over Paris](docs/screens/liberation.png) | ![Brass submarine fights the 64x64 Kraken King boss](docs/screens/sunken-crown.png) | ![Polygon ship over a planet](docs/screens/aurora-run.png) | ![Fishing under a full moon](docs/screens/moon-tide.png) |

These are emulator captures. [Browse the cartridges and controls](docs/demos.md). The downloads contain standalone games. You can play them in an SNES emulator without installing the engine.

## How the engine is organised

| Part | What it is |
| --- | --- |
| [`core/`](core/README.md) | Genre-neutral C library (plus hand-written 65816 sprite writers): frame and input, sprites, screen shake and hitstop, sound effects, music sequencer, journaled SRAM saves, title banner, HDMA bands. Each module has a check in a self-test ROM. |
| [`kits/`](kits/README.md) | One file per genre on core: shmup, run-and-gun, top-down, kart (Mode 7), fighter, platformer, RPG. |
| `engine/` | The Libération street runtime and the generic `scene` runtime used by the starters. |
| `tools/` | The `cetras` CLI: project schema, asset conversion, builds, replays, previews and packaging. |
| `games/`, `tools/lab/`, `templates/` | The example games, graphics studies and starters. They build from the engine in this tree. |

The engine version is in `VERSION`, and breaking changes are listed in the [changelog](CHANGELOG.md). Published ROMs record the commit they were built from, so the engine can change without breaking them; `./tools/build-examples --check` rebuilds each one from its commit and compares hashes.

Art can come from any source: `./cetras import-pixels` brings in indexed PNGs from a pixel editor exactly, and grid levels can be edited in Tiled (`./cetras tiled export|import`). AI art generation (Nano Banana 3) is optional and never runs during a build.

A faster edit loop:

- `./cetras editor --project P --out DIR` writes a [browser level editor](tools/editor/index.html) for grid levels (platformer stages, top-down and RPG rooms). Open `DIR/index.html` with no server and no network. You can paint with the genre's tile legend; place, move and delete enemies, NPCs and encounters; and edit room fields. Then save a whole game.json, or a merge patch for `./cetras apply --patch FILE --expect REVISION`.
- `./cetras watch --project P [--replay R] [--debug]` polls game.json, art/, replays/ and src/. On each change it validates, rebuilds, reruns the replay and refreshes `.cache/watch/NAME.png`, printing one JSON line per cycle. `--emulator CMD` restarts an emulator on the new ROM.
- `--debug` on `build`, `test` and `replay` compiles with `CT_DEBUG`. In every kit game, core then draws a CPU meter: the screen is dimmed from the scanline where each update's work ended down to VBlank, so a band that starts higher means a heavier frame.

### Example games

| Game | Genre | Built from |
| --- | --- | --- |
| [Libération 0.15–0.21](games/liberation/) | Co-op street action, seven districts | `engine/` |
| [Sunken Crown](games/sunken-crown/README.md) | Underwater horizontal shmup | `kits/shmup` |
| [Iron Front](games/iron-front/README.md) | Run-and-gun | `kits/rungun` |
| [Sunstone Keep](games/sunstone-keep/README.md) | Top-down action adventure | `kits/topdown` |
| [Apex Circuit](games/apex-circuit/README.md) | Mode 7 racer | `kits/kart` |
| [Solar Strike](games/solar-strike/game.json) | 1v1 fighter | `kits/fighter` |
| [Cobalt Dash](games/cobalt-dash/game.json) | Scrolling platformer | `kits/platformer` |
| [Astral Loom](games/astral-loom/game.json) | Turn-based RPG | `kits/rpg` |
| [Aurora Run and ten graphics studies](docs/demos.md) | Mode 7, polygons, HDMA | `tools/lab/` |

The [web arcade](https://rnaud.github.io/cetras/) runs every cartridge in the browser with EmulatorJS.

![Select your crew](docs/screens/crew-title.png) ![Marcel and Camille in action](docs/screens/crew-boss.png)

[Build Libération 0.19](games/liberation/CREW.md) (`./tools/build-examples liberation-crew --check`) or 0.20 (`./tools/build-examples liberation-timing --check`) and pick your character with Left or Right on each controller. Collect two postcards for Marcel’s higher jump and four for Camille’s faster run. The release downloads above still contain 0.15.

## Learn from a complete game

**[Libération source](games/liberation/)** · **[Sunken Crown source](games/sunken-crown/)** · **[Graphics demo source](tools/lab/)** · **[Rebuild the games](docs/examples.md)**

Follow a rescue from a [district file](games/liberation/patches/paris-montmartre.json) into [native gameplay](engine/main.c). Inspect [Mode 7 flight](tools/lab/reef.py), [train reflections](tools/lab/terminal.py) or a [software triangle renderer](engine/facets.asm). The projects include accepted art inputs, music, controller routes and build recipes.

After setup, try one example or rebuild all 24 recipes from their pinned commits and compare them with their recorded hashes. Every built ROM is also exported automatically to the gitignored `roms/` directory for direct emulator playtesting.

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

This repository includes the engine (core, seven genre kits and the shared runtime), three base starters plus seven genre starters, Libération 0.15–0.21, seven genre showcase games, and eleven playable graphics studies. The target is a stock NTSC SNES. Checks so far use emulation. Physical cartridge timing and save retention remain unverified.

The CETRAS engine and original starter code use the [MIT License](LICENSE). The example game projects, art, soundtracks and screenshots are published for study and are separate from the engine license. See [example scope and credits](docs/examples.md#scope-and-credits). The ROM downloads include the OpenSNES and PVSnesLib notices. The installer fetches [OpenSNES](https://github.com/k0b3n4irb/opensnes), [PVSnesLib](https://github.com/alekmaul/pvsneslib), [Luna](https://github.com/k0b3n4irb/luna) and [other pinned dependencies](tools/dependencies.json) under their respective licenses.
