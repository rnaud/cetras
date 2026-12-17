# Libération – Paris 1944

## Street timing · 0.20

[Libération 0.20](TIMING.md) adds the opt-in packed 65816 sprite writer and page-indexed rescues on top of 0.19, cutting the peak pre-VBlank wait from scanline 222 to 190 in Luna with identical state, OAM, SRAM, and captures, plus a reproducible hands-free console diagnostic (`CETRAS PARIS TEST`). Build with `./tools/build-examples liberation-timing --check`.

## Playable crew · 0.19

![Independent crew choices](../../docs/screens/crew-title.png) ![Different jump heights](../../docs/screens/crew-leap.png)

Use Left or Right on each controller before pressing Start. Unlock Marcel at two postcards and Camille at four. [Controls, implementation and save tests](CREW.md) include the full co-op Boss Rush route. Build with `./tools/build-examples liberation-crew --check`.

## Lifetime album · 0.18

![The current Story](../../docs/screens/album-current.png) ![Camille in the gallery](../../docs/screens/album-camille.png)

Press **A** on the title to see your collection. Finish a district in Story to keep its postcard across new runs. [Build the cartridge and test the saves](ALBUM.md) with `./tools/build-examples liberation-album --check`. Back up your save before switching versions. The older cartridge cannot read the new record format.

## Arcade presentation · 0.17

![New Story](../../docs/screens/paris-title.png) ![Métro](../../docs/screens/paris-boss.png)

This seven-district preview is available on `main`. The [v0.3.1 download](https://github.com/rnaud/cetras/releases/tag/v0.3.1) keeps its original 0.15 cartridge. Both builds use the same command-line tools. After [installation](../../docs/install.md), run these commands from the repository root.

```sh
./tools/build-examples liberation-arcade --check
project=games/liberation
plan=$project/patches/paris-arcade.json
./cetras test --project "$project" --campaign --patch "$plan"
./cetras preview "$project/campaign/marquee/replays/showdown.json" --project "$project" --campaign --patch "$plan" --stills 85 280 710 1054 1232
```

Press **Start** for Story or start on both pads for co-op. Press **Up** for Boss Rush or **Down** for Arcade. **Select** cycles practice districts. **X + Start** resumes a saved Story. **A** opens the gallery. Left and right browse the collection, up and down change categories, and Y returns to the title.

- [Title, lettering and meters](../../tools/marquee.py) pack a 256×112 banner and a custom bitmap font into Mode 1. The [native runtime](../../engine/main.c) borrows street VRAM for the illustration. The [generation record](reference/masthead.json) preserves the reference and output hashes. No image service is required to compile the game.
- [Gallery compiler](../../tools/gallery.py) and [native controls](../../engine/gallery.h) show four crew members, six vehicles and seven postcards. In 0.17 the latest checkpoint supplies the cards. The garage remembers Story rides independently. Marcel and Camille are gallery unlocks at two and four cards. Both become playable in 0.19.
- [Authored boss attacks](../../engine/sequence.h) include the Métro ram, Seine tank advance and Champ de Mars ground wave. Explore the [Métro schedule](patches/railcar.json) and [test a hit](campaign/arenas/replays/ram_hit.json).

The six quick cases above exercise the presentation. The [full 48-case suite and save tests](VERIFICATION.md) cover the same cartridge. Both Story endings passed in Luna. Physical console testing remains open.

## Released cartridge · 0.15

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
