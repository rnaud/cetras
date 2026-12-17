# Libération – Paris 1944

![Pigalle](../../docs/screens/pigalle.png) ![Les Toits](../../docs/screens/liberation.png)

The source for the seven-district SNES preview 0.15 lives here and in the [shared native engine](../../engine/). [Controls](../../docs/demos.md) · [Build guide](../../docs/examples.md) · [Artwork credits](ART.md)

## Build and test

After [setup](../../docs/install.md), run from the repository root.

```sh
./tools/build-examples liberation --check
project=games/liberation
plan=$project/patches/paris-tour.json
./cetras validate --project "$project" --campaign --patch "$plan"
./cetras test --project "$project" --campaign --patch "$plan"
./cetras preview "$project/campaign/tour/replays/rush_team.json" --project "$project" --campaign --patch "$plan" --stills 280 3290 7090
```

Use the campaign flag and the [tour patch](patches/paris-tour.json) together. The [base project](game.json) is an early standalone street and [campaign.json](campaign.json) is an earlier linked example. The release patch selects all seven districts, their overlays and the Story, Arcade and Boss Rush rules. The full test suite includes long controller recordings. Preview needs video setup.

## Follow a feature

1. Start with the first stage of [paris-tour.json](patches/paris-tour.json). Its ordered patch names refer to [these files](patches/). Look at [Montmartre](patches/paris-montmartre.json), its [music](patches/montmartre-score.json) and its [mill encounter](patches/windmill.json).
2. The [campaign loader](../../tools/campaign.py) resolves those layers. The [ROM compiler](../../tools/campaign_rom.py) places assets in banks and the [native generator](../../tools/native.py) supplies the C tables.
3. [main.c](../../engine/main.c) drives the game. Inspect [street patrols](../../engine/patrol.h), [escorts and defense](../../engine/fronts.h), [vehicles](../../engine/vehicle.h), [bosses](../../engine/finale.h), [district transitions](../../engine/campaign.h), [the score](../../engine/score.h) and [challenge records](../../engine/tour.h).
4. For a complete route, inspect [solo](../../docs/replays/charges-solo.json) or [local co-op](../../docs/replays/charges-team.json). To test an edit, copy the campaign patch, change one encounter and point the same commands at your copy. Check failing frames before changing replay expectations.

The [reference data](reference/) is already extracted. [import_missions.py](../../tools/import_missions.py) and [port_paris.py](../../tools/port_paris.py) document the original conversion. Running those conversion scripts can overwrite authored data. Neither script is needed for normal builds. The [check directory](check/) also contains historical release comparisons, some of which expect older local ROMs or capture folders.
