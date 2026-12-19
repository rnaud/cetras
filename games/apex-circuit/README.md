# APEX CIRCUIT

A real **SNES Mode 7 Kart Racer** built on CETRAS's reusable `scene.kart` runtime (`engine/scene_kart.h`), featuring a hardware HDMA split-screen (Mode 1 parallax 360° horizon sky & HUD on scanlines 0–79; Mode 7 perspective-mapped 1024×1024 racetrack on scanlines 80–223), 3 Grand Prix circuits, 3 AI rival karts, drift mini-turbos, turbo chevron boost pads, `?` item cubes (Nitro Boost & Homing Shell), stereo BRR SFX, 3-voice SPC700 music, and dual-slot SRAM cup saves.

## Controls

- **B / Up**: Accelerate
- **Y / Down**: Brake / Reverse
- **Left / Right**: 360° Steering
- **L / R**: Hop & Power-Slide Drift (hold through a turn for a **Drift Mini-Turbo**)
- **X / A**: Use Held Item (**Nitro Boost** or **Homing Shell**)
- **Start**: Start Race / Pause

## Circuits

1. **MEADOW CUP** — Emerald turf, red/white rumble curbs, fast sweeping corners, 2 laps.
2. **REDROCK WAY** — Sunset canyon desert, S-bend switchback, 2 laps.
3. **STARLIGHT** — Neon nebula circuit, high-speed triple boost pads, 2 laps.

## Build & Verify

```sh
./cetras build games/apex-circuit
./cetras test games/apex-circuit
```
