# Sunken Crown — Underwater R-Type Horizontal SNES Shooter

**Sunken Crown** is a complete, original 3-stage underwater horizontal shoot-'em-up for the Super Nintendo built on the shared CETRAS engine (`scene.shmup`, `scene.graphics`, `scene.hud_frame`, `art.title_banner`, `art.shmup_pack`) with zero engine fork.

![Brass submarine battles the 64x64 Kraken King boss](../../docs/screens/sunken-crown.png)

## Features
- **8-Way Free Underwater Flight (Solo & 2-Player Co-Op):** Pilot the brass-and-navy Nautilus mini-submarine (plus P2 rose-and-brass companion sub) through auto-scrolling parallax sunken Atlantean ruins with HDMA shimmering water depth tints.
- **R-Type Weapon & Charge System:**
  - **Tap `Y` / `B`:** Rapid 16×8 glowing cyan Plasma Torpedoes.
  - **Hold `Y` -> Release:** Builds the live cyan `WAVE` gauge in the HUD and unleashes a massive **32×32 piercing Crescent R-Type Wave Cannon Beam**.
  - **Force Pod Power-Up:** Upgrades to **Twin Cyan-Gold Lasers + Angled Spread Plasma Orbs**.
- **Three Giant 64×64 Multi-Phase Bosses & Chain Explosions:**
  1. **Depth 1-3 — CORAL SHELF:** Bioluminescent Jellyfish & Nautilus Drones → **BOSS 1: CORAL LEVIATHAN** (armored coral anglerfish with 3-way blazing 16×16 crimson plasma orb spreads).
  2. **Depth 2-3 — KELP TRENCH:** Emerald-tinted deep trench → **BOSS 2: ABYSSAL MANTA** (brass-and-teal dreadnought with figure-8 swoops and twin plasma cannons).
  3. **Depth 3-3 — CROWN VAULT:** Royal abyssal temple → **BOSS 3: KRAKEN KING** (horned crimson kraken wearing the Sunken Crown with 4-way plasma fans and a 45-frame 3-frame fireball/bubble chain-explosion finale).
- **1993–1994 SNES Presentation:** Mode 1 illustrated `SUNKEN CROWN` title banner, riveted antique-brass & Atlantean stone HUD with 16×16 submarine emblem, bold 3-tone metallic display font, empty-vs-filled heart sockets, live `WAVE` & `BOSS` gauges, 3-voice SPC700 soundtrack, and dual-slot journaled SRAM saves (`X + Start` to resume).

## Build and Verify

```sh
./tools/build-examples sunken-crown --check
./cetras test --project games/sunken-crown
./cetras preview games/sunken-crown/replays/voyage.json --project games/sunken-crown --stills 20 160 345 422 715 985 1150 1250
```
