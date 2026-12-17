# Libération 0.19 · Choose your crew

Press **Left** or **Right** on either controller at the title. Each player chooses independently. Start on controller 1 for solo, or press **Start** on controller 2 to play together. Player two can also join during play. Matching picks give P2 a cooler uniform.

| Choose at the title | Montmartre | Champ de Mars |
|---|---|---|
| ![Marcel and Camille selected](../../docs/screens/crew-title.png) | ![Marcel jumps higher than Camille](../../docs/screens/crew-leap.png) | ![The last fight](../../docs/screens/crew-boss.png) |

| Character | Available after | Movement |
|---|---|---|
| Lucien | From the start | Standard |
| Josette | From the start | Standard |
| Marcel | 2 different postcards | Jumps 45 pixels above the street, up from 35 |
| Camille | 4 different postcards | Travels 41 pixels in 17 running updates, up from 34 |

**A** opens the [gallery](ALBUM.md). Find a postcard behind a blue door and finish that district in Story to keep it. Cards from different Stories count toward the crew. The complete ending still needs all seven in one Story. Choices last until reset. The album persists. The cartridge reads 0.17 and 0.18 saves and writes the 0.18 format. Back up saves before changing versions.

**Up / Down** switches mode, **Select** chooses practice and **X + Start** resumes a Story. In the street, **B** jumps, **Y** fires and **X** triggers a blast. Starting with a direction held leaves the crew unchanged.

## Build and verify

After [setup](../../docs/install.md), run `./tools/build-examples liberation-crew --check` from the repository root. It prints the ROM path and checks the [recorded hash](check/crew-results.json). For complete controller checks, use a fresh output directory and one emulator at a time.

```sh
set -e
game=games/liberation
out=${DEV_REVIEW:-"$PWD/.cache"}/paris-019
mkdir -p "$out"
pkg=$out/release
./cetras release "$pkg" --project "$game" --campaign --patch "$game/patches/paris-crew.json"
./cetras audit "$pkg" --project "$game"
./cetras retest "$pkg" --rebuild-from "$game" --case docs/replays/arenas-solo.json > "$out/solo.json"
./cetras saves "$pkg" --case docs/replays/arenas-team.json --all-districts > "$out/saves.json"
sdk=${DEV_BUILD:-"$PWD/.cache"}/managed/active
export PYTHONPATH="$sdk/python" OPENSNES="$sdk/opensnes"
python3 -B "$game/check/roster.py" "$pkg" "$out/saves.json" "$out/roster" > "$out/roster.json"
python3 -B "$game/check/album.py" "$pkg" "$out/album"
python3 -B "$game/check/collection.py" "$pkg" "$out/collection"
python3 -B "$game/check/continuity.py" "$pkg" "$out/saves.json" "$out/continuity"
./cetras console "$pkg" > "$out/console.json"
```

The [roster check](check/roster.py) restores the batteries earned during the co-op Story recording. It verifies both controllers, unlocks, movement and the actual sprite colors in captured frames. A separate Boss Rush recording takes Marcel and Camille through all seven arenas. Their combined score is 27,140. The only changed battery bytes are in the new score record. The [matching replay](campaign/crew/replays/matching.json) also checks a late join in practice. These are emulator results. Original NTSC console verification is still open.

## Implementation

The [campaign patch](patches/paris-crew.json) opts in with `gallery.roster`. It requires the lifetime album, illustrated title and 40-pixel patrol actors. [The compiler](../../tools/crew.py) resolves 89 poses per extra actor from the [original art](ART.md). Armed motion combines weapon and stride frames offline. The [runtime](../../engine/crew.h) switches ROM pointers at the title and installs just two sets of idle tiles and palettes during blanking. Standing, firing and running use the existing pose cache. Both characters fit the same VRAM budget as 0.18.

Controller replays expose `hero1` and `hero2` as 1 for Lucien, 2 for Josette, 3 for Marcel and 4 for Camille. `crew_count` reports how many choices the title offered. Older cartridges retain the earlier telemetry layout.
