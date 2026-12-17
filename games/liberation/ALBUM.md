# Libération 0.18 · A lifetime postcard album

On the title screen, **A** opens the gallery. The new **ALBUM** line shows every postcard earned in Story on this save. Find a blue door, collect the postcard and finish the district. Start a new Story and the gallery keeps those cards. The title, results and ending still count only the current run.

| Current Story | Lifetime collection |
|---|---|
| ![One card in this Story](../../docs/screens/album-current.png) | ![Four accumulated cards unlock Camille](../../docs/screens/album-camille.png) |

Two different cards reveal Marcel and four reveal Camille. They are gallery exhibits. Lucien and Josette are the playable crew. Collect all seven in a single Story for the complete ending. Practice, Arcade and Boss Rush do not add postcards.

**Make a backup before changing versions.** The game reads 0.17 saves and imports the cards from the latest valid Story checkpoint. It cannot recover cards already lost in earlier runs. Opening the gallery does not write anything. The next Story clear writes a new record that older ROMs cannot read. To return to 0.17 use the backup. The cartridge still uses 8 KiB of battery RAM.

## Build and check

After [setup](../../docs/install.md), run from the repository root. The first command builds the ROM and compares it with the [verified hash](check/album-results.json).

```sh
./tools/build-examples liberation-album --check
```

For full controller verification use fresh directories and run one emulator at a time. The two full Story recordings end with different postcard totals.

```sh
set -e
game=games/liberation
out=${DEV_REVIEW:-"$PWD/.cache"}/paris-018
mkdir -p "$out"
pkg=$out/release
./cetras release "$pkg" --project "$game" --campaign --patch "$game/patches/paris-album.json"
./cetras audit "$pkg" --project "$game"
./cetras retest "$pkg" --rebuild-from "$game" --case docs/replays/arenas-solo.json > "$out/solo.json"
./cetras saves "$pkg" --case docs/replays/arenas-team.json --all-districts > "$out/saves.json"
sdk=${DEV_BUILD:-"$PWD/.cache"}/managed/active
export PYTHONPATH="$sdk/python" OPENSNES="$sdk/opensnes"
python3 -B "$game/check/album.py" "$pkg" "$out/album"
python3 -B "$game/check/collection.py" "$pkg" "$out/collection"
python3 -B "$game/check/continuity.py" "$pkg" "$out/saves.json" "$out/continuity"
./cetras console "$pkg" > "$out/console.json"
```

[The migration test](check/album.py) begins with a constructed old checkpoint containing cards 3, 5 and 7, and an older slot with seven cards. The newest valid slot wins. Co-op collects card 1 and wins Montmartre. After the sequence counter wraps, the gallery has four cards and the Story has one. The test reboots before each byte write and after the commit, checks damaged records and resumes into the Métro. A second run starts from the exact battery earned during the 0.17 co-op tests, plays solo without collecting a card and checks the regular ending and all 17 exhibits.

| The same first clear in 0.17 | 0.18 after a full Story without a card |
|---|---|
| ![Camille stays locked on the older cartridge](../../docs/screens/album-legacy.png) | ![Complete postcard gallery after a no-card run](../../docs/screens/album-postcards.png) |

For comparison, build the [0.17 package](VERIFICATION.md) separately and run `python3 -B "$game/check/album.py" "$old_package" "$out/old" --baseline` with its path. In that version only card 1 survives the new checkpoint.

The [campaign setting](patches/paris-album.json) is `gallery.postcards = "lifetime"`. Omitting it keeps the old format. Each [16-byte record](../../engine/progress.h) contains the current run in byte 7. Version 2 uses bytes 10 and 11 for the lifetime mask and its left-shifted copy. The commit marker is written last. No high score or vehicle bytes move. The [console checklist](../../tools/console_check.py) remains pending on an original NTSC Super Nintendo.
