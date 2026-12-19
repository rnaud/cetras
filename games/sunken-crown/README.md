# Sunken Crown — Underwater R-Type Horizontal SNES Shooter

**Sunken Crown** is a complete, original 3-stage underwater horizontal shoot-'em-up for the Super Nintendo built on the shared CETRAS engine (`scene.shmup`, `scene.graphics`, `scene.hud_frame`, `art.title_banner`, `art.shmup_pack`) with zero engine fork.

![Brass submarine battles the 64x64 Kraken King boss](../../docs/screens/sunken-crown.png)

## Features
- **8-Way Free Underwater Flight (Solo & 2-Player Co-Op):** Pilot the brass-and-navy Nautilus mini-submarine (plus P2 rose-and-brass companion sub) through expanded 3-act underwater Atlantean ruins with multi-band HDMA depth darkening, rising bubbles, and active thermal vents / ocean currents.
- **R-Type Weapon, Depth-Charge & Force Pod System:**
  - **Tap/Hold `B`:** Rapid plasma torpedoes, Twin Lasers, and Lv2 Overdrive spread (with rendered muzzle flash).
  - **Press `A`:** Gravity-arcing underwater **Depth-Charges** to bomb sea-floor mines and low coral reefs.
  - **Hold `Y` -> Release:** 2-tier live cyan `WAVE` gauge (2 bars = Tier 1, 4 bars = Tier 2 MAX with chime) firing piercing **32×32 Crescent Wave Cannon Beams** (independent co-op slots).
  - **Physical Force Pod (`L`/`R`/`X`):** Front **or** rear docking, free-park turret launch, small-bullet shield, boss ramming, and co-op sharing.
- **Three Giant 64×64 Multi-Phase Bosses with Underwater Set-Pieces:**
  1. **Depth 1-3 — CORAL SHELF:** Coral reefs, sea-mines & thermal updrafts → **BOSS 1: CORAL LEVIATHAN** (Phase 2 Abyssal Suction pull + glowing jaw spread).
  2. **Depth 2-3 — KELP TRENCH:** Emerald deep-trench downdrafts & undertow → **BOSS 2: ABYSSAL MANTA** (wide figure-8 swoops + rising sea-mines).
  3. **Depth 3-3 — CROWN VAULT:** Royal abyssal ruins & currents → **BOSS 3: KRAKEN KING** (Phase 2 HDMA Ink Cloud darken, jellyfish spawns, and 5-way aimed barrages).
- **1993–1994 SNES Presentation:** Mode 1 illustrated `SUNKEN CROWN` title banner, riveted brass HUD with live 5-digit BCD score, `WAVE` & `BOSS` gauges, Game Over stage retry (`Start`), stage-specific & Boss 3-voice SPC700 music cues, 4 stereo BRR arcade SFX samples, and dual-slot journaled SRAM saves (`X + Start` to resume).

## Build and Verify

```sh
./tools/build-examples sunken-crown --check
./cetras test --project games/sunken-crown
./cetras preview games/sunken-crown/replays/voyage.json --project games/sunken-crown --stills 20 160 345 422 715 985 1150 1250
```
