# CETRAS handoff · 17 December 2026

**Stopped by request during 0.20 verification.** The last verified public cartridge recipe is [Libération 0.19](games/liberation/CREW.md), from commit 024ae5c. The 0.20 sources are a development snapshot. No 0.20 release, tag or original-console result exists. The interrupted release job was terminated. Run only one emulator at a time.

## Current evidence

The [preliminary measurements](games/liberation/check/timing-preliminary.json) come from the same two-controller Montmartre recording, `part_first`. All three builds reached their latest pre-VBlank wait at frame 6,741, when the team exits the car by four patrol actors. An earlier wait gives the engine more time before the next refresh.

| Build | Latest scanline | CPU active |
|---|---:|---:|
| 0.19 baseline | 222 | 46.84% |
| Packed sprites alone | 207 | 42.29% |
| Packed sprites and rescue index | 190 | 41.02% |

All 10,859 measured updates per build had matching state and sprite-memory hashes. All 22 sampled images and the final battery matched. No updates were skipped in this test. The audio hashes differ. The new audio envelope check, extra results screenshot and counter check still need to run. These measurements cannot establish sustained frame rate on a physical SNES.

The [candidate patch](games/liberation/patches/paris-timing.json) adds two optional settings. The [65816 writer](engine/sprites.asm) packs sprite attributes and positions, keeping the C path for clipped heads. The rescue index in [the compiler](tools/native.py) and [runtime](engine/main.c) skips distant civilians and avoids idle salute timers. There are no art changes. The quick five-case suite passed. Four new offline tests passed before the fifth controller-track test was added. The candidate SHA-256 was `2995bc469a496eb3fb85a297e05e7a748ce2892e49f1721a7e6caa546b6fda73`.

## Resume in order

1. Follow [installation](docs/install.md). Use a fresh output directory and retain earlier packages. The commands below run from the repository root after setup. If a verified 0.19 package already exists, point `prior` at it and skip its release command.
2. Rebuild the candidate twice with the release command. Audit it and compare both versions using [raster.py](games/liberation/check/raster.py). Investigate any change to controller inputs, journey hashes, assets, saves, visible sprites or audio before promotion. Keep the old assertions intact.
3. Verify the [hands-free diagnostic](games/liberation/check/attract.py). The full input track compiled in a temporary build with no battery RAM. Its playback timing and deliberate one-miss control have never been run. First check that the disposable control pauses with MISS 00001. The normal diagnostic must play through Montmartre without physical inputs, match the reference images and hold on MISS 00000. Check the first pad latch against the native replay if a frame shifts. The diagnostic has its own ROM hash.
4. Run the campaign, save, crew, unit and benchmark checks. Review actual captures for the dismount, edge clipping, HUD and results. Preserve the outputs and record failures separately.

```sh
set -e
game=games/liberation
out=${DEV_REVIEW:-"$PWD/.cache"}/timing-repeat
mkdir -p "$out"
prior="$out/previous"
pkg="$out/candidate"
./cetras release "$prior" --project "$game" --campaign --patch "$game/patches/paris-crew.json"
./cetras release "$pkg" --project "$game" --campaign --patch "$game/patches/paris-timing.json"
./cetras audit "$pkg" --project "$game"
sdk=${DEV_BUILD:-"$PWD/.cache"}/managed/active
export PYTHONPATH="$sdk/python" OPENSNES="$sdk/opensnes"
python3 -B "$game/check/raster.py" "$prior" "$pkg" "$out/comparison" > "$out/raster.json"
python3 -B "$game/check/attract.py" "$pkg" "$out/raster.json" "$out/automatic" > "$out/automatic.json"
./cetras saves "$pkg" --case docs/replays/arenas-team.json --all-districts > "$out/saves.json"
python3 -B "$game/check/continuity.py" "$pkg" "$out/saves.json" "$out/continuity"
./cetras retest "$pkg" --rebuild-from "$game" --case docs/replays/arenas-solo.json
python3 -B "$game/check/roster.py" "$pkg" "$out/saves.json" "$out/roster"
python3 -B "$game/check/collection.py" "$pkg" "$out/collection"
./cetras replay "$game/campaign/crew/replays/swap.json" --project "$game" --campaign --patch "$game/patches/paris-timing.json" --trace --capture
./cetras console "$pkg" > "$out/console.json"
python3 -B -m unittest discover -s tests
./cetras bench
```

5. Build the earlier Libération recipes with `./tools/build-examples NAME --check` for `liberation`, `liberation-arcade`, `liberation-album` and `liberation-crew`. Add a verified 0.20 recipe only after the gates pass. Keep the release downloads unchanged.
6. Arrange an original NTSC console session. Test the real playable cartridge separately from the diagnostic. Record hashes, console, flash cartridge, cold boot, reset, audio, edge visibility, controller behavior, misses and save persistence. A hardware result requires actual observation.

## Work beyond this milestone

Read the [full engine roadmap](ROADMAP.md) for milestones 0.7 through 1.0, native code options and acceptance criteria.

Finish full Story routes for Marcel and Camille and record remaining differences from the original web campaign. Keep the engine CLI-only, support direct C and 65816 control, and keep AI generation separate from offline asset acceptance. Next engine priorities include reusable gameplay rules, graphics and audio budgets, reproducible clean installs, and a complete independent game built from a fresh template without an engine fork.
