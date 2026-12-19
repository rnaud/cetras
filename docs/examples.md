# Rebuild the gallery

Start with [setup](install.md). Run these commands from the repository root. The game projects use the art and music in this tree. Normal builds work offline after setup.

```sh
./tools/build-examples --list
./tools/build-examples liberation --check
./tools/build-examples coral-flight --check
./tools/build-examples --check
```

The [builder](../tools/build-examples) runs the CLI once per cartridge in sequence. The final JSON contains absolute ROM paths and a SHA-256 comparison with the [downloaded cartridges](demos.md). With `--check` any byte difference fails the command. Omit that flag when experimenting with your own changes. Compilation and controller testing are separate steps.

Nine additional recipes are available on main beyond the twelve `v0.3.1` downloads (21 recipes total, all automatically exported into the gitignored `roms/` directory for direct emulator playtesting). Use `./tools/build-examples sunken-crown --check` for [Sunken Crown 2.6](../games/sunken-crown/README.md) (3-stage underwater R-Type shooter with Homing Torpedoes & cavern terrain), `./tools/build-examples sunstone-keep --check` for [Sunstone Keep](../games/sunstone-keep/README.md) (5-room top-down Zelda-style action-adventure), `./tools/build-examples apex-circuit --check` for [Apex Circuit](../games/apex-circuit/README.md) (3-circuit SNES Mode 7 kart racer), `./tools/build-examples iron-front --check` for [Iron Front](../games/iron-front/README.md) (3-stage run-and-gun showcase), `./tools/build-examples liberation-overhaul --check` for [0.21 faithful port of liberation-1944](../games/liberation/patches/paris-overhaul.json), `./tools/build-examples liberation-timing --check` for [0.20 with packed sprites and indexed rescues](../games/liberation/TIMING.md), or `./tools/build-examples liberation-crew --check` for [0.19 with four playable characters](../games/liberation/CREW.md). The earlier builds are `liberation-arcade` for [0.17](../games/liberation/VERIFICATION.md) and `liberation-album` for [0.18](../games/liberation/ALBUM.md).

## Choose a technique

| Project | Start in the source | Try changing |
|---|---|---|
| [Libération](../games/liberation/) | [Seven-district campaign](../games/liberation/patches/paris-overhaul.json) | Wave order, Molotov & dodge-roll balance, or boss phases |
| [Sunken Crown](../games/sunken-crown/) | [3-stage underwater R-Type shooter](../games/sunken-crown/game.json) | Enemy waves, cavern terrain, Homing Torpedoes & 64×64 boss patterns |
| [Sunstone Keep](../games/sunstone-keep/) | [5-room top-down action-adventure](../games/sunstone-keep/game.json) | Room tile grids, switches, locked doors, boomerang puzzles & Guardian boss |
| [Apex Circuit](../games/apex-circuit/) | [3-circuit Mode 7 kart racer](../games/apex-circuit/game.json) | Waypoint splines, road width, boost pads, item cubes & rival speeds |
| [Iron Front](../games/iron-front/) | [3-stage run-and-gun](../games/iron-front/game.json) | Squad spawns, supply crates, weapons & 64×64 bosses |
| [Aurora Run](../tools/lab/vector.c) | [Ship geometry](../tools/lab/hull.json) and [65816 rasterizer](../engine/facets.asm) | Move one vertex, then compare the ship silhouette |
| [Ember Pass](../tools/lab/games.h#L159) | [Forest](../tools/lab/worlds.py#L44) | Spacing of the parallax layers |
| [Neon Velocity](../tools/lab/games.h#L184) | [Road curve](../tools/lab/charts.py#L38) | Steering and drift |
| [Moon Tide](../tools/lab/games.h#L201) | [Water and reflection](../tools/lab/harbor.py) | The timing of a bite |
| [Crown of Io](../tools/lab/games.h#L242) | [Planet](../tools/lab/worlds.py#L169) | The focus window |
| [Magma Vault](../tools/lab/games.h#L262) | [Heat distortion](../tools/lab/raster.py) | Hover duration |
| [Glass City](../tools/lab/games.h#L283) | [Dusk and reflections](../tools/lab/terminal.py) | [Camera and lighting keys](../tools/lab/platform.json) |
| [Sonic Garden](../tools/lab/games.h#L300) | [Audio](../tools/lab/music.py) | The input window on each beat |
| [Coral Flight](../tools/lab/games.h#L319) | [Mode 7 terrain](../tools/lab/reef.py) | [Approach and climb](../tools/lab/islands.json) |
| [Eclipse](../tools/lab/games.h#L346) | [Window geometry](../tools/lab/raster.py#L43) | The speed of the shadow |
| [Twin Comets](../tools/lab/games.h#L371) | [Two-player challenge](../tools/lab/games.h#L371) | The alignment tolerance |

The [Libération walkthrough](../games/liberation/README.md) and [graphics lab](../tools/lab/README.md) explain the different build and replay paths. Use [example-roms.json](example-roms.json) to see the exact CLI arguments. The base ten-scene gallery predates updated versions of three scenes. The recipes select the newer versions.

## Scope and credits

The [MIT license](../LICENSE) covers the engine, base starters, and genre starter presets (including the starfighter `shmup` sprite pack). The game-specific examples, art, music and screenshots are separate from that grant. Use the starter templates and presets as a starting point for your own games. Obtain permission before redistributing game-specific material.

Libération adapts [the original web game](https://github.com/rnaud/liberation-1944). Its [art provenance](../games/liberation/ART.md) identifies the source revision. The graphics lab includes the indexed inputs and palettes used for compilation. Some assets were produced with Nano Banana 3. Their reference hashes and briefs are included. Private generation caches, credentials and external SDK installations are excluded.

These builds target stock NTSC SNES hardware. Matching bytes proves that you rebuilt the downloadable ROM. Physical timing, controller response and cartridge saves still need original-console tests.
