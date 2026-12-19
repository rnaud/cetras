---
name: cetras
description: Build, edit, debug and verify native NTSC SNES games with the CETRAS CLI. Use for CETRAS projects, creator kits, controller replays, hardware budgets and local cartridge releases.
---

# CETRAS

Run from the directory containing `cetras`. Read project instructions before editing. Use `./cetras capabilities` to discover this installation. Check `./cetras doctor` for installed tools. For a fresh kit, follow [setup](../../docs/install.md). Reuse cached dependencies for offline work.

## Pick the ownership boundary

Use `./cetras new DIR --template NAME --title "UPPERCASE TITLE"` in a fresh directory. Available templates include `scene` (Relay co-op action), `circuit` (lamp puzzle), `native` (Volt Vault standalone C + 65816), and shared-system genre starters (`platformer`, `shmup`, `topdown`, `racing`, `rpg`, `fighter`). `street` is available only in the full checkout and uses Libération content. Check provenance before reusing art.

For custom mechanics, inspect `src/hooks.h` or add it to a shared game. For direct PPU, DMA, audio or controller access, the native starter owns `src/main.c` and can link project C and 65816 assembly. Review code before building it. These paths use OpenSNES. Check the starter's telemetry and wait call before changing the loop. Keep a probe for every frame. Prefer the requested ownership level even when it requires writing code.

## Change and observe

1. Run `./cetras capabilities --project DIR`. Read the schema named in `project.schema`, plus `./cetras schema replay`, game.json and the relevant replays. Add `--describe COMMAND` to capabilities to inspect flags, choices and mutually exclusive options. For MCP clients, `./cetras mcp` exposes a read-only / proposal-safe stdio JSON-RPC 2.0 adapter over the same CLI without paid flags.
2. Use `./cetras show --project DIR` to get the base revision. JSON merge patches replace whole arrays and null deletes a field. Pipe a proposed patch into `./cetras validate --project DIR --patch -`, then into `./cetras test --project DIR --patch -`. Use `./cetras simulate --project DIR --out FILE` to synthesize and verify a winning controller route for a scene project.
3. Check a targeted case with `./cetras replay CASE --project DIR --patch FILE --trace --capture`. Inspect the returned state and PNG together. Preserve a failing recording for a bug. Change expected values only for intended behavior. Run emulator jobs serially.
4. Save verified JSON with `./cetras apply --project DIR --expect REVISION --patch FILE`. On revision drift, read show again and rebase. The guard covers the game configuration. Check source and asset changes separately. Use `./cetras art-bible --project DIR --init/--accept/--verify` for offline 4bpp palette/tile acceptance and SHA-256 provenance.
5. Use `preview CASE --project DIR --stills FRAME ...` for native audio and video. Use `compare --before REPORT --after REPORT` with identical controller recordings to compare traces, video frames, scanline timings, and 50 ms RMS audio envelopes. Keep renders outside the repository when the project specifies external storage.

## Recover from a failure

Parse stdout even on a nonzero exit. Check `ok`, `issue.code` and the original evidence. For a schema failure inspect the path, field and rules. For a replay mismatch examine the first divergent frame, controller inputs, state, then the full failures list. Avoid rewriting checks just to obtain a pass.

For `layout.overlap`, validate the native project to request proposals. Each proposed patch retains the submitted edits. Compare every placement, the declared alignment, source hashes and the macro used in both register writes and uploads. VRAM addresses count words, transfer lengths count bytes. Skip proposals that violate code assumptions. Test the chosen patch and use `replay --check-vram OWNER=ASSET` where the expected data should still be resident at the final probe. Compare rendered frames and audio against the original. The planner cannot inspect arbitrary assembly or certify scanline timing.

For a linked patrol campaign use `replay CASE --campaign --require-sprite-budget` with your project and campaign patch. On `sprites.overflow`, run `./cetras repair-sprites CASE ... --project DIR --patch PLAN` with crowded and ordinary recordings. This OpenSNES check tests moving road vehicles to BG2. Inspect the reported palette, HDMA usage, pictures and gameplay evidence. Only `verified` emits a candidate campaign patch. A `within_budget` result covers the submitted inputs. Keep the original proposal and retest the candidate against the wider campaign before release. The kit omits Libération and its recordings.

## Visual direction and presentation (MANDATORY)

**Always use Nano Banana 3 (`image-generator` / `gemini-nano-banana-3`) to generate the graphics, HUDs, and illustrated title screens for every game** — never ship a game with bare placeholder/procedural-only title screens, HUDs, or sprites:
1. Run holistic exploration with Nano Banana 3 **before** authoring individual tiles or sprites: generate full-screen concept mockups (gameplay scene with HUD, heroes/karts, enemies, backgrounds, and an illustrated title screen) into `reference/` or `art/` and inspect every output visually.
2. **Always ship a proper Nano Banana 3 illustrated Mode 1 title screen (`art.title_banner`, e.g. `art/title_banner_nb3.png`) and a custom Nano Banana 3 HUD portrait/frame (`scene.hud_frame: true`)** rather than bare floating text or reused starter icons.
3. Derive backgrounds, horizons, tilesets, heroes, vehicles, creatures, items, and relics from Nano Banana 3 artwork quantized cleanly offline into SNES 4bpp/8bpp palettes, lock accepted assets with `./cetras art-bible --project DIR --accept`, and inspect every screen (Title, each Level/Circuit/Room, Victory) in Luna captures before shipping.

## Release locally

Always export built ROMs into the gitignored `roms/` directory at the repository root so they can be playtested directly in an SNES emulator. Running `./tools/build-examples` (or `./tools/build-examples <recipe>`) automatically copies each compiled `.sfc` into `roms/`.

Use `./cetras release NEW_DIRECTORY --project DIR`, then `audit NEW_DIRECTORY --project DIR` and `retest NEW_DIRECTORY --rebuild-from DIR`. Keep old releases. Record hashes, skipped updates and any missing evidence. Use `console NEW_DIRECTORY` for a physical test record. Emulator checks alone cannot establish operation on a stock console.

Keep image generation separate from offline builds and acceptance. Inspect the project's art rules, available references and authorization before using any paid flag. Preserve provenance and check new assets in the ROM. Local packaging does not authorize external publication.
