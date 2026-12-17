# CETRAS graphics lab

[Browse all eleven games by technique](../../docs/examples.md) · [Controls](../../docs/demos.md) · [Build recipes](../../docs/example-roms.json)

Run the following from the repository root after [setup](../../docs/install.md).

```sh
./cetras demos list
./tools/build-examples glass-city --check
./cetras demos test --scene scope --direction tools/lab/platform.json --art-pack tools/lab/art/glass-city
./cetras demos test --scene vector
```

The first ten games share a [C loop](scene.c). The index in [scenes.json](scenes.json) selects a compile-time branch in [games.h](games.h). [spectacle.h](spectacle.h) draws the moving scenery. The Python build step generates [tiles and palettes](graphics.py), [scanline tables](raster.py), [music](music.py) and [projection tables](charts.py). Look for `route` and `exercise` in [the build module](__init__.py) for controller and frame checks.

[Moon Tide](harbor.py), [Coral Flight](reef.py) and [Glass City](terminal.py) also use committed [indexed art packs](art/). The latter two use [direction tracks](direction.py). If you run the base scene without these inputs you will see the earlier graphics.

Aurora Run uses its own [flight loop](vector.c), [ship model](hull.json), [triangle renderer](../../engine/facets.asm), [verification code](vector.py) and [controller inputs](flight.json). Start with `./tools/build-examples aurora-run --check`.

For a simple experiment, change one entry in [islands.json](islands.json) and run `./tools/build-examples coral-flight`. Compare the resulting ROM in your emulator. Revert the edit to restore the published hash.
