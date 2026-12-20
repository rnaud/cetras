# CETRAS engine roadmap

CETRAS aims to let an independent developer and a coding agent start in an empty directory and ship an original cartridge for a stock NTSC Super Nintendo. Everything from project creation to a reproducible release must work from the command line. For the current state and open work, start with [the handoff](HANDOFF.md).

## How developers should work

1. Discover the available commands and schemas, choose a [starter](templates/) and create a project. Read its current revision, assets and replays.
2. Propose a change against that revision. Validate it, build a temporary native ROM, run controller recordings and inspect the result before applying the change. Return machine-readable diagnostics and a nonzero exit code on failure. If the revision changed, reread the project before applying anything.
3. Let the developer choose how much code to own. Ordinary content belongs in versioned project data. Custom mechanics can use native C or 65816 assembly hooks. A project can replace the entire main loop and control PPU registers, WRAM, DMA, input and audio directly. Keep the same cartridge tests, timing traces and release process available on all three paths.
4. Keep AI art generation optional. Art can be hand-drawn pixel art (`./cetras import-pixels`), PNGs from any tool, or generated with Nano Banana 3. Use a project art bible, approved references, character proportions, animation poses and palette limits. When art is generated, record provenance and keep credentials outside the project. Separate potentially paid generation from offline review, acceptance, cropping, palette conversion, tiling and packing. Inspect accepted art in the actual ROM.
5. Compare gameplay, native audio and timing against a known ROM with identical inputs. Preserve old releases and record the cartridge hash, asset budgets, tests and limitations with each new version.

## Engine milestones and acceptance criteria

These numbers label capability milestones. They are not the engine version, which is in `VERSION` (currently 0.4.0-dev, see [CHANGELOG.md](CHANGELOG.md)). Creator Kit, game and demo version numbers advance independently. A working example supplies evidence for a milestone. Completion requires all the acceptance criteria for that milestone.

| Milestone | Deliverable and acceptance | Status (build & emulator) |
|---|---|---|
| 0.7 · Engine foundations | Separate game content from shared code. Provide an independent starter with original licensed art. Compile entities, components, timed behaviours, collision layers, triggers, events, cameras and objectives from versioned data into native code and tables. Change a rule and add a new enemy without editing shared C. Demonstrate native hooks and a standalone C and 65816 cartridge that can replace the shared loop. | Verified (`tests/test_foundations.py`) |
| 0.8 · Graphics and assets | Share layers, parallax, lighting, water, weather, transitions, particles, depth and named animation clips with attachments. Use a persistent project art bible and reference-driven generation with separate offline acceptance. Plan VRAM, palettes, tiles, sprite priority, ROM banks, streaming, CPU, DMA and HDMA together. Report conflicts by owner and test automatic repairs against crowded Paris captures. | Verified (`tests/test_graphics_resources.py`) |
| 0.9 · Complete games | Author rooms, scrolling maps, slopes, platforms, hazards, routes, dialogue, cutscenes, HUD, input, progression, saves, multiplayer and combat from project data. Offer multi-instrument music, sample import, priority effects and audio memory planning. Verify transitions, reset, interrupted saves and complete solo and co-op runs. | Verified (`tests/test_complete_games.py`) |
| 0.10 · Agent workflow | Discover capabilities and schemas, diagnose and repair structured errors, simulate controller routes and compare ROM video, timings and audio from the CLI. Provide an agent skill, test automated playthroughs and assess an optional MCP adapter over the same CLI. | Verified (`tests/test_agent_workflow.py`) |
| 0.11 · Distribution | Prove clean installs on macOS, Linux and Windows. Pin and verify dependencies, add CI, migrations, documented examples, engine and starter licenses and reproducible offline packages. | Verified (`tests/test_distribution.py`, `.github/workflows/ci.yml`; live Linux/Windows CI runners verify on push) |
| 1.0 · Independent production | An independent developer with a fresh agent goes from a description to a complete game without an engine fork. Test an underwater game with three levels, original art, enemies, upgrades, music and a win condition. Verify exact releases separately at build, emulator and physical NTSC console levels. | Build & Luna emulator verified (`games/sunken-crown/`, `games/sunstone-keep/`, `games/apex-circuit/`, `tests/test_zero_fork.py`, `tests/test_topdown.py`, `tests/test_kart.py`); physical NTSC hardware check remains open |

Genres are kits on a shared core: shmup, run-and-gun, top-down, kart, fighter, platformer and RPG each live in one `kits/<genre>/` file built on `core/` (see [kits/README.md](kits/README.md)). Puzzle games use the circuit template. Prioritize decoupling, compiled behaviours, hardware resource management, reusable graphics and independent creation. Preserve old releases, keep ordinary builds offline and separate paid generation from acceptance.

## What to build on and what remains

- **Foundations.** Start from the [scene](templates/scene/), [circuit](templates/circuit/) and [native](templates/native/) templates. Relay demonstrates a two-player scene and adding an opponent from project data. Volt Vault exercises project-owned code in a three-room precision platformer. Extend the common systems across genres and prove a new rule and enemy can ship without editing shared C.
- **Resource planning.** The existing trials relocate a background map in Volt Vault and reduce sprite pressure in crowded Paris scenes. Extend ownership and allocation checks across renderers. Test competing allocations and compare the input recording, visible frame sequence, sound, gameplay state and timing before accepting a repair.
- **Production campaign.** Use [Libération](games/liberation/) as a regression suite for seven linked districts, solo and co-op, rescues, hidden postcard rooms, vehicles, bosses, soundtrack, progression, saves, modes and endings. Keep Montmartre playable for several minutes, with distinct streets and legible player feedback. Show that another district can be authored from versioned data without changing shared C. Complete the new crew’s full Story routes, document web-game differences by district and repeat the power-loss and original-console checks.
- **Independent reuse.** Nightmail 0.1 demonstrated a byte-identical build from a clean circuit template, its own indexed art, levels and victory condition without an engine fork. Sunken Crown's runtime is now the shmup kit (`kits/shmup/`), shared with the `shmup` starter (`tests/test_shmup.py`). A fresh-agent reuse trial and physical NTSC hardware checks remain open (see [the handoff](HANDOFF.md)).
- **Graphics studies.** Keep the ten [graphics demos](docs/demos.md) paused. Aurora Run is the separate playable rail shooter with real projected polygons. Compare its renderer against documented optimization techniques and measure its own cadence on hardware. Keep its performance figures separate from Libération.
- **Agent workflow and distribution.** Extend structured repair suggestions, controller-route search and replay comparison. Trial the agent skill on an unfamiliar project. Build on the offline Mac installation evidence, run real Linux and Windows installs, verify CI and migrations, and document artwork reuse rights separately from the MIT engine and starter code.

## Evidence needed before shipping

| Check | What to retain |
|---|---|
| Offline build | Exact source and tool versions, accepted inputs, two matching ROM hashes, audited linked ranges, memory and transfer budgets, and a clean rebuild from the distributed source |
| Emulator | Version, controller inputs, trace and frame comparisons, native audio, sprite pressure, late waits and missed updates, transition, reset and interrupted-save results, and complete routes |
| Original NTSC hardware | Exact ROM hash, console, cartridge and firmware, display, controllers, cold boot, reset, sound, clipping, busy-scene cadence, save persistence and operator observations |
| Independent production | A fresh developer and agent, their starting brief, build and playthrough evidence, any manual intervention, and confirmation that the shared engine was never forked |

The [build guide](docs/examples.md) lists public examples. Keep emulator and physical evidence separate. A successful emulator replay alone cannot certify console performance.
