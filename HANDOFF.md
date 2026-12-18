# CETRAS handoff · 17 December 2026

**Libération 0.20 and Engine Roadmap Milestones 0.7 through 1.0 are complete and verified at build and Luna emulator levels.** All changes are committed and pushed to `main`. Only physical NTSC SNES console sessions remain open (requiring real hardware).

## Verified cartridges on `main`

| Recipe | Command | Verified SHA-256 | Hardware tested |
|---|---|---|---|
| Libération 0.20 (`paris-timing.json`) | `./tools/build-examples liberation-timing --check` | `2995bc469a496eb3fb85a297e05e7a748ce2892e49f1721a7e6caa546b6fda73` | No (pending NTSC session) |
| Libération 0.20 hands-free diagnostic (`CETRAS PARIS TEST`) | `python3 -B games/liberation/check/attract.py ...` | `b9ba1412b3fe0008386bcd5b7aad53f0ef2359edceee28a1e93960c16816574c` | No (pending NTSC session) |
| Sunken Crown 2.0 (`games/sunken-crown`) | `./tools/build-examples sunken-crown --check` | `ce08c77c66dc45d379e3c61d0074c2a9cd7f3a8c1ff780dffde9dc26a4a100c5` | No (pending NTSC session) |
| Iron Front (`games/iron-front`) | `./tools/build-examples iron-front --check` | `1cb822bd49e378d498ff17240d47c485e30f395856339be1539adce32063308b` | No (pending NTSC session) |

All four earlier Libération recipes (`liberation`, `liberation-arcade`, `liberation-album`, `liberation-crew`) rebuild bit-for-bit unchanged.

## Completed milestones

- **Libération 0.20 ([TIMING.md](games/liberation/TIMING.md), [timing-results.json](games/liberation/check/timing-results.json)):** Peak `part_first` wait reduced from scanline 222 to 190 (−32 scanlines, mean −16.07, CPU active 46.84% → 41.02%), Solo Story peak 185 → 161, Co-op Story peak 222 → 190; identical state, OAM, SRAM, 51 journey hashes, 23 captures, `MISS 00000` results meter, and 0.999864 audio RMS correlation; fixed and verified `attract.py` positive control (`MISS 00001`) and hands-free diagnostic (`MISS 00000`).
- **0.7 · Engine foundations ([tests/test_foundations.py](tests/test_foundations.py)):** Scene capacity 10, non-objective triggers (`trigger`/`use_trigger`), `until` deactivation, defeatable `stomp` enemies, `heal`, configurable `rules`, `camera` modes (`follow`/`midpoint`/`locked`/`deadzone`), `objective.require`, native `src/hooks.h` + 65816 assembly hooks, and Volt Vault standalone C + 65816 verification.
- **0.8 · Graphics and assets ([tests/test_graphics_resources.py](tests/test_graphics_resources.py)):** Shared `scene_fx` (parallax, HDMA channel 5 water tint/shimmer, ambient color-math lighting, animated particles, INIDISP fade transitions, synced player attachments, named clips), persistent `art-bible.json` offline 4bpp acceptance (`./cetras art-bible`), unified resource planning, and multi-pool overlap detection & auto-repair across VRAM, CGRAM, OAM, and DMA/HDMA channels.
- **0.9 · Complete games ([tests/test_complete_games.py](tests/test_complete_games.py)):** Multi-level `scene` progression, upgrades (`speed`/`jump`/`heart`/`shot`), ranged combat, dual-slot journaled SRAM saves with interrupted-write recovery, WAV→BRR sample import & 64 KB SPC700 ARAM planner (`tools/audio_plan.py`), and 6 reusable genre starters (`platformer`, `shmup`, `topdown`, `racing`, `rpg`, `fighter`).
- **0.10 · Agent workflow ([tests/test_agent_workflow.py](tests/test_agent_workflow.py)):** Deterministic controller-route synthesis (`./cetras simulate`), self-contained 50 ms RMS audio envelope comparison in `./cetras compare`, optional zero-dependency stdio JSON-RPC 2.0 MCP adapter (`./cetras mcp`), and updated [SKILL.md](skills/cetras/SKILL.md).
- **0.11 · Distribution ([tests/test_distribution.py](tests/test_distribution.py)):** Versioned migrations (`./cetras migrate`), reproducible MIT starter-kit archive builder (`tools/package_kit.py`), separated licensing (`LICENSES.md`), dependency pin verification, and multi-OS GitHub Actions CI (`.github/workflows/ci.yml`).
- **Arcade Overhaul — Track A (`scene_shmup` v2 + Sunken Crown 2.0) & Track B (`scene_rungun` + Iron Front) ([tests/test_shmup.py](tests/test_shmup.py), [tests/test_rungun.py](tests/test_rungun.py), [games/sunken-crown/VERIFICATION.md](games/sunken-crown/VERIFICATION.md), [games/iron-front/VERIFICATION.md](games/iron-front/VERIFICATION.md)):** Added polyphonic stereo BRR arcade SFX (`sfxboom`, `sfxzap`, `sfxclang`, `sfxroar`), hardware screen shake, hitstop, and seamless H-mirrored infinite BG1 parallax; rebuilt `scene_shmup` with 12 player shots, physical dock/launch Force Pod shield (`L`/`R`/`X`), forgiving 8×8 cockpit core hitbox, 10 enemies/turrets/destructible coral reefs, squadron formations, and 3 escalating Sunken Crown 2.0 stages (`max_wait_scanline: 179` solo / `187` co-op, `0` skipped, `33/34` slivers); built `scene_rungun` (8-way aiming + `L`/`R` aim-lock, variable-height jumps, Spread/Heavy MG/arcing Grenades/Bayonet Melee, simultaneous enemy squads & knockback deaths, destructible supply crates, and 64×64 bosses), added the `rungun` starter (`templates/scene/art/rungun_starter.json`), and shipped the 3-stage MIT showcase `games/iron-front/` (`max_wait_scanline: 153` solo / `171` co-op, `0` skipped).

## Remaining physical-hardware checks

Arrange an original NTSC SNES session with a flash cartridge and run the `./cetras console` checklists separately for:
1. Libération 0.20 playable ROM (`2995bc469a496eb3fb85a297e05e7a748ce2892e49f1721a7e6caa546b6fda73`) and hands-free diagnostic (`b9ba1412b3fe0008386bcd5b7aad53f0ef2359edceee28a1e93960c16816574c`).
2. Sunken Crown 2.0 (`ce08c77c66dc45d379e3c61d0074c2a9cd7f3a8c1ff780dffde9dc26a4a100c5`).
3. Iron Front (`1cb822bd49e378d498ff17240d47c485e30f395856339be1539adce32063308b`).
