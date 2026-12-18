# CETRAS Creator Kit

The creator kit includes the engine, three base starters (`scene`, `circuit`, `native`), and six genre starter presets (`platformer`, `shmup`, `topdown`, `racing`, `rpg`, `fighter`). No API key or paid service is needed. Build a reproducible offline kit archive from `main` with `python3 tools/package_kit.py`, or download the earlier `v0.3.1` archives from the [release page](https://github.com/rnaud/cetras/releases/tag/v0.3.1).

## Install

Use a directory without spaces, CPython 3.9–3.12 with pip, GNU Make and a host C preprocessor. The download step also needs curl. **macOS Apple Silicon** (Xcode Command Line Tools) and **Linux x86-64** (glibc) are both verified in GitHub Actions CI. **Windows** runs the offline unit, schema, migration, and packaging suite in CI; native Windows ROM compilation and Intel macOS are not installer targets yet.

Extract a kit archive with unzip and run commands inside the extracted directory (or directly from a git checkout). The default cache is `.cache` inside the kit. Set `DEV_BUILD` to an absolute writable path without spaces to change it. Set `DEV_REVIEW` for large captures.

```sh
./tools/setup --video
./tools/setup --verify --video
./cetras doctor
./cetras new games/first --template scene --title RELAY
./cetras test --project games/first
./cetras preview games/first/replays/pair.json --project games/first --stills 47 118 256
./cetras release releases/first --project games/first
./cetras retest releases/first --rebuild-from games/first
```

The first command downloads verified archives and installs into a private directory. Omit --video for a smaller profile. The CLI selects the active profile automatically. No shell activation or changes to your system Python are needed. The optional FFMPEG, OPENSNES, LUNA_BIN and PVSNESLIB_HOME overrides take priority. Inspect doctor for actual paths. Remove those overrides when testing the managed tools.

For a disconnected installation, stage the files on a connected host using the same platform and CPython minor version. Copy the downloads directory separately with the kit. Run the second command on the destination.

```sh
./tools/setup --fetch-only --downloads downloads --video
./tools/setup --offline --downloads downloads --video
```

To fetch for another machine, add --target darwin_arm64 or --target linux_x86_64 and --abi cp311 to --fetch-only. Substitute cp39, cp310 or cp312 as needed. The download directory contains SDK zips, the Luna archive and wheels. Preserve it for future installs. All URLs and SHA-256 pins are in tools/dependencies.json. The installer also checks the emulator pin inside the OpenSNES archive.

A failed download or install leaves the active profile in place. If a download is missing or corrupt, choose a new downloads directory and fetch again. If --verify detects an altered installation, use a fresh DEV_BUILD and reinstall from verified downloads. Verification compares installed files against a local receipt and the selected dependency pins. It detects accidental changes. Keep the source archive and cache trusted.

## Agent workflow

Point an agent at [the bundled CETRAS skill](../skills/cetras/SKILL.md). It works from the extracted folder. Nothing installs into a global skills directory. Run `./cetras capabilities` for the available commands, schemas and templates, or add `--describe replay --project games/first` for the argument contract and local replay names. Options require their full spelling. A failed command returns nonzero and includes an `issue.code` in its JSON response. Preserve the original response for the detailed evidence.

For projects with a linked street patrol campaign, `repair-sprites CASE ... --project DIR --patch PLAN` measures the sprite budget on each frame and tests an alternate road vehicle layer if the sampled overloads can be resolved. The kit supplies this compiler feature. The [example guide](examples.md) covers Libération and the playable demos. No starter requires a campaign.

## Create and change a game

Use `--template scene` for the two-player Relay action game, `circuit` for the lamp puzzle, `native` for Volt Vault with a project-owned C loop and assembly, or any of the six shared-system genre starters (`platformer`, `shmup`, `topdown`, `racing`, `rpg`, `fighter`). Always pass `--project` when editing. In the kit, `new` defaults to `scene` and the default inspection project is the bundled Circuit example. Use `./cetras demos list` to browse the graphics lab and `./tools/build-examples --list` to see all 17 example recipes.

Additional CLI workflows on `main` include `./cetras simulate` (deterministic controller-route synthesis), `./cetras art-bible` (offline 4bpp palette/tile acceptance), `./cetras migrate` (versioned schema upgrades), and `./cetras mcp` (zero-dependency stdio JSON-RPC 2.0 adapter).

```sh
./cetras schema scene
./cetras schema replay
./cetras show --project games/first
./cetras components --project games/first --export components.json
./cetras validate --project games/first --patch docs/relay-linked.json
./cetras test --project games/first --patch docs/relay-linked.json
```

Use the revision from show with apply --expect REVISION --patch FILE to save a verified change. The included Relay patch extracts shared behaviors. The separate vault-relocate.json patch moves a tilemap in a native starter. Run a replay with --trace --capture to see game state and the final screen. Preview adds an MP4 with SNES audio and a frame report. Compare two reports with compare --before FILE --after FILE.

Generation is optional and separate. Review third-party project code before building it. The compiler reads trusted C, headers and assembly from src. The emulator checks are useful for regressions. Confirm timing and cartridge behavior separately on a real console.
