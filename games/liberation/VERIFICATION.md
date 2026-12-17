# Libération 0.17 · Campaign and save checks

The [quick build](README.md) and the [full test plan](patches/paris-collection.json) produce the same 4 MiB ROM. The difference is the set of controller recordings. In Luna, all 48 packaged cases passed 1,069 checks over 134,369 updates with no skipped updates. Both Story routes rescued 39 people. Solo took the ordinary ending and co-op found all seven postcards. Compare the hash in [results.json](check/results.json) before comparing timing or save data.

| Montmartre tram | Seine launch | Seventh postcard |
|---|---|---|
| ![Both players riding the tram](../../docs/screens/paris-tram.png) | ![Both players boarding the launch](../../docs/screens/paris-launch.png) | ![Final postcard after the complete ending](../../docs/screens/paris-postcard.png) |

## Try the two optional rides

In co-op Story, leave the first car with **L** after the fourth rescue in Montmartre. Head right on foot and press **Down** beside the tram. On the Seine, leave the car before the third rescue, jump to the civilian on the pier, then board the launch. Reset and open the gallery with **A**. The garage remembers each first ride. Practice and the two score modes do not add vehicles.

## Build and play through

Run from the repository root after [setup](../../docs/install.md). Choose a new output directory. This sequence runs one emulator at a time. The release step compiles twice and stores the 48 cases with the cartridge. The next two recordings play through all seven districts, including the regular and complete-album endings.

```sh
set -e
game=games/liberation
out=${DEV_REVIEW:-"$PWD/.cache"}/paris-017
mkdir -p "$out"
pkg=$out/release
./cetras release "$pkg" --project "$game" --campaign --patch "$game/patches/paris-collection.json"
./cetras audit "$pkg" --project "$game" --expect fdbd42235ab91fd02401d890c40abc70f2b85076732a2e8b271616a8a36c0676
./cetras retest "$pkg" --rebuild-from "$game" --case docs/replays/arenas-solo.json > "$out/solo.json"
./cetras saves "$pkg" --case docs/replays/arenas-team.json --all-districts > "$out/saves.json"
```

## Test the battery

Continue in the same shell. The standalone checks use the managed Python dependencies and Luna. Run each into a fresh directory.

```sh
sdk=${DEV_BUILD:-"$PWD/.cache"}/managed/active
export PYTHONPATH="$sdk/python" OPENSNES="$sdk/opensnes"
python3 -B "$game/check/journal.py" "$pkg" "$out/journal"
python3 -B "$game/check/continuity.py" "$pkg" "$out/saves.json" "$out/continuity"
python3 -B "$game/check/tour.py" "$pkg" "$out/scores" cuts
python3 -B "$game/check/tour.py" "$pkg" "$out/arcade" arcade_solo
python3 -B "$game/check/collection.py" "$pkg" "$out/collection"
./cetras console "$pkg" > "$out/console.json"
```

[Continuity](check/continuity.py) reconstructs the 8 KiB battery from the co-op trace, checks the final SHA-256, then starts from the second checkpoint. It adds both optional rides by controller input and checks cold boots before, during and after each two-byte unlock. It plays both co-op challenges, resumes Story five times with **X + Start**, compares each district with uninterrupted co-op and reads all 17 gallery captions from video memory.

[Score recovery](check/tour.py) tests interruptions inside a high-score write. [Gallery checks](check/collection.py) use separate fixtures for an empty battery, earlier saves, partial progress, damaged data and every unlock. The final command prepares an empty physical test record with 40 checks. These emulator results leave sustained frame rate, sound and save retention on an original NTSC console unverified.
