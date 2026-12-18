# CETRAS Licensing & Provenance

CETRAS separates the open-source engine and starter templates from example game artwork and third-party SDK dependencies.

## 1. Engine, CLI, Starters & Original Production Sample (MIT License)

Licensed under the [MIT License](LICENSE):

- `cetras`, `engine/`, `tools/` (excluding `tools/lab/` example art), `skills/`, `tests/`
- All starter templates under `templates/` (`scene`, `circuit`, `native`, including `templates/scene/art/shmup_starter.json` and `templates/scene/art/rungun_starter.json`) and genre starter presets in `tools/starters.py`
- The Milestone 1.0 flagship examples `games/sunken-crown/` (original code, soundtrack, and art with provenance recorded in `games/sunken-crown/ART.md` and `art-bible.json`) and `games/iron-front/` (original MIT-licensed run-and-gun code, art, and soundtrack)

## 2. Example Games & Graphics Studies (Study Rights Separate)

- `games/liberation/`: Adapts the web game [liberation-1944](https://github.com/rnaud/liberation-1944). See [games/liberation/ART.md](games/liberation/ART.md) for source revisions and provenance. Artwork, soundtracks and screenshots are published for study and are not covered by the MIT engine grant.
- `tools/lab/`: Playable SNES graphics studies and their indexed art packs (`tools/lab/art/`). See [docs/examples.md](docs/examples.md#scope-and-credits).

## 3. Pinned Third-Party Dependencies

All external toolchains and wheels are pinned by SHA-256 in [tools/dependencies.json](tools/dependencies.json) and fetched into a local cache by `./tools/setup` under their own upstream licenses:

- **OpenSNES** (`v0.56.0`) — MIT / zlib (notice bundled in every packaged release as `OpenSNES-LICENSE.txt`)
- **Luna** (`v1.44.0`) — SNES emulator used for automated controller replays and hardware checks
- **PVSnesLib** (`4.8.0`) — Optional secondary backend
- **NumPy**, **Pillow**, **imageio-ffmpeg** — Python wheels pinned per platform/ABI
